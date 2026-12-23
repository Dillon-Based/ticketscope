"""The kind stub issuer the chart ships really runs and the mcp verifier accepts its tokens
(epic-mcp-oauth story 4, R4). test_chart_auth.py checks the rendering and the claim names; this
runs the script that Helm puts in the ConfigMap, so a render that mangles it (indentation,
quoting) or a stub that drifts from the verifier's rules fails here, not on the kind cluster."""

import asyncio
import shutil
import socket
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import httpx2
import jwt
import pytest
import yaml

from tests.unit.test_chart_auth import AUDIENCE, STUB, _kind, _on
from tests.unit.test_chart_backup import TICKETSCOPE, _docs
from tests.waiting import eventually
from ticketscope.mcp import auth as mcp_auth

pytestmark = pytest.mark.skipif(shutil.which("helm") is None, reason="needs helm")


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _rendered_script() -> str:
    docs = _kind(*_on(*STUB))
    [config] = _docs(docs, "ConfigMap", "ticketscope-stub-issuer")
    return str(yaml.safe_load(config)["data"]["stub-issuer.py"])


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_the_rendered_configmap_script_is_the_chart_file_verbatim() -> None:
    source = (TICKETSCOPE / "files" / "stub-issuer.py").read_text(encoding="utf-8")
    assert _rendered_script().rstrip("\n") == source.rstrip("\n")


@pytest.fixture
def stub(tmp_path: Path) -> Iterator[str]:
    """The rendered script, run as the pod would, on a free loopback port; yields its URL."""
    script = tmp_path / "stub-issuer.py"
    port = _free_port()
    script.write_text(
        _rendered_script().replace('("0.0.0.0", 8080)', f'("127.0.0.1", {port})'),
        encoding="utf-8",
    )
    url = f"http://127.0.0.1:{port}"
    env = {"STUB_ISSUER_URL": url, "STUB_AUDIENCE": AUDIENCE, "PATH": "/usr/bin:/bin"}
    process = subprocess.Popen(
        [sys.executable, "-I", str(script)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    def ready() -> None:
        if process.poll() is not None:
            stderr = process.stderr.read().decode() if process.stderr else ""
            pytest.fail(f"stub exited: {stderr}")
        try:
            response = httpx2.get(f"{url}/healthz", timeout=1)
        except httpx2.TransportError as error:
            raise AssertionError("stub health check did not answer") from error
        assert response.status_code == 200, response.text

    try:
        eventually(ready, timeout=20, interval=0.1)
        yield url
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_the_mcp_verifier_accepts_a_token_the_running_chart_stub_mints(stub: str) -> None:
    token = httpx2.get(f"{stub}/mint", timeout=5).json()["access_token"]

    async def verify(audience: str) -> None:
        config = mcp_auth.AuthConfig(issuer=stub, audience=audience)
        async with httpx2.AsyncClient(timeout=5) as http:
            await mcp_auth.TokenVerifier(config, mcp_auth.KeyCache(stub, http)).verify(token)

    asyncio.run(verify(AUDIENCE))
    claims = jwt.decode(token, options={"verify_signature": False})
    assert claims["iss"] == stub and claims["aud"] == AUDIENCE
    with pytest.raises(mcp_auth.InvalidTokenError, match=r"^bad_audience$"):
        asyncio.run(verify("https://other.test/mcp"))


@pytest.mark.parametrize(
    ("claim", "value", "reason"),
    [
        ("exp", "1", "expired"),
        ("iss", "https://evil.test", "bad_issuer"),
        ("aud", "https://other.test/mcp", "bad_audience"),
        ("exp", "", "invalid"),
    ],
)
def test_a_minted_claim_override_is_refused_for_its_own_reason(
    stub: str, claim: str, value: str, reason: str
) -> None:
    """The signature holds, so the kind check's bad claims are refused as bad claims."""
    response = httpx2.get(f"{stub}/mint", params={claim: value}, timeout=5)
    token = response.json()["access_token"]

    async def verify() -> None:
        config = mcp_auth.AuthConfig(issuer=stub, audience=AUDIENCE)
        async with httpx2.AsyncClient(timeout=5) as http:
            await mcp_auth.TokenVerifier(config, mcp_auth.KeyCache(stub, http)).verify(token)

    with pytest.raises(mcp_auth.InvalidTokenError, match=f"^{reason}$"):
        asyncio.run(verify())
    claims = jwt.decode(token, options={"verify_signature": False})
    assert claims.get(claim) == (int(value) if value == "1" else value or None)


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_the_running_stub_serves_only_public_key_material_and_404s_the_rest(stub: str) -> None:
    jwks = httpx2.get(f"{stub}/jwks", timeout=5).json()["keys"]
    assert len(jwks) == 1
    assert not set(jwks[0]) & {"d", "p", "q", "dp", "dq", "qi"}
    discovery = httpx2.get(f"{stub}/.well-known/oauth-authorization-server", timeout=5).json()
    assert discovery == {"issuer": stub, "jwks_uri": f"{stub}/jwks"}
    assert httpx2.get(f"{stub}/nope", timeout=5).status_code == 404

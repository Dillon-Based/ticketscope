"""The chart turns mcp auth on by values, per environment (epic-mcp-oauth story 4, R4, AD-25):
off by default, the environment facts reach the mcp container as TICKETSCOPE_* variables, a
half-set config fails the render, no Secret is added, the stub issuer renders only when asked,
and the route table is the fixed one (AD-14)."""

import re
import shutil
from collections.abc import Callable

import jwt
import pytest

from tests.mcp.stub_issuer import StubIssuer
from tests.unit.test_chart_backup import (
    _IMAGE_TAGS,
    TICKETSCOPE,
    _docs,
    _render,
    _template,
)
from tests.unit.test_chart_eks import (
    BACKUP_FACTS,
    HOST,
    TICKETSCOPE_ENV_KEYS,
    _leaves,
    _load,
    _overrides,
)
from ticketscope.mcp.auth import DISCOVERY_PATH

pytestmark = pytest.mark.skipif(shutil.which("helm") is None, reason="needs helm")

ISSUER = "https://auth.example.test"
AUDIENCE = "https://ticketscope.example.test/mcp"
KIND = ["-f", str(TICKETSCOPE / "values-kind.yaml")]
EKS = ["-f", str(TICKETSCOPE / "values-eks.yaml"), "--set-string", f"hostname={HOST}"]
DEFAULT_CHART_ARGS = [*_IMAGE_TAGS, "--set", "backup.enabled=false"]
KIND_ENV_KEYS = TICKETSCOPE_ENV_KEYS | {
    "hostname",
    "mcp.tunnelHostname",
    "backup.destinationPath",
    "backup.endpointURL",
    "backup.credentials.copyFrom.namespace",
    "backup.credentials.copyFrom.secret",
    "backup.credentials.copyFrom.accessKeyIdKey",
    "backup.credentials.copyFrom.secretAccessKeyKey",
}
STUB = ("--set", "mcp.auth.stubIssuer.enabled=true")


def _kind(*args: str) -> list[str]:
    return _render(TICKETSCOPE, *KIND, *_IMAGE_TAGS[:4], *args)


def _eks(*args: str) -> list[str]:
    return _render(TICKETSCOPE, *EKS, *_IMAGE_TAGS[:4], *BACKUP_FACTS, *args)


def _env(docs: list[str]) -> dict[str, str]:
    [deploy] = _docs(docs, "Deployment", "ticketscope-mcp")
    pairs = re.findall(r'- name: (TICKETSCOPE_\w+)\n\s+value: "([^"]*)"', deploy)
    return dict(pairs)


def _on(*extra: str) -> list[str]:
    return ["--set", "mcp.auth.enabled=true", *extra]


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_auth_is_off_by_default_and_the_chart_default_holds_no_issuer() -> None:
    for docs in (_render(TICKETSCOPE, *DEFAULT_CHART_ARGS), _kind()):
        env = _env(docs)
        assert env["TICKETSCOPE_MCP_AUTH_ENABLED"] == "false"
        assert "TICKETSCOPE_MCP_AUTH_ISSUER" not in env
        assert "TICKETSCOPE_MCP_AUTH_AUDIENCE" not in env
    defaults = _leaves(_load(TICKETSCOPE / "values.yaml"))
    assert defaults["mcp.auth.enabled"] is False
    assert defaults["mcp.auth.issuer"] == "" and defaults["mcp.auth.audience"] == ""


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_auth_on_passes_issuer_and_audience_to_the_mcp_container() -> None:
    env = _env(_kind(*_on("--set-string", f"mcp.auth.issuer={ISSUER}",
                          "--set-string", f"mcp.auth.audience={AUDIENCE}")))  # fmt: skip
    assert env["TICKETSCOPE_MCP_AUTH_ENABLED"] == "true"
    assert env["TICKETSCOPE_MCP_AUTH_ISSUER"] == ISSUER
    assert env["TICKETSCOPE_MCP_AUTH_AUDIENCE"] == AUDIENCE


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
@pytest.mark.parametrize(
    ("blank", "name"), [("issuer", "mcp.auth.issuer"), ("audience", "mcp.auth.audience")]
)
@pytest.mark.parametrize("value", ["", "   "])
def test_auth_on_with_a_missing_issuer_or_audience_fails_the_render(
    blank: str, name: str, value: str
) -> None:
    sets = {"issuer": ISSUER, "audience": AUDIENCE, blank: value}
    result = _template(
        TICKETSCOPE, *_IMAGE_TAGS, *_on(),
        "--set-string", f"mcp.auth.issuer={sets['issuer']}",
        "--set-string", f"mcp.auth.audience={sets['audience']}",
    )  # fmt: skip
    assert result.returncode != 0
    assert f"{name} is required" in result.stderr


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_auth_on_with_neither_set_fails_the_render() -> None:
    result = _template(TICKETSCOPE, *_IMAGE_TAGS, *_on())
    assert result.returncode != 0 and "mcp.auth.issuer is required" in result.stderr


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_an_environment_file_overriding_a_product_default_is_refused() -> None:
    defaults = _leaves(_load(TICKETSCOPE / "values.yaml"))
    stray = _leaves(
        {
            "mcp": {
                "auth": {"stubIssuer": {"enabled": True}, "enabled": True},
                "hosts": ["extra.example.test"],
            },
            "snapshot": {"version": "x"},
            "retrieval": {"defaultMode": "keyword"},
        }
    )
    assert _overrides(stray, defaults, KIND_ENV_KEYS) == [
        "mcp.auth.stubIssuer.enabled",
        "mcp.hosts",
        "snapshot.version",
        "retrieval.defaultMode",
    ]


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_the_environment_files_set_only_the_auth_facts_and_no_stub() -> None:
    for name, allowed in (
        ("values-kind.yaml", KIND_ENV_KEYS),
        ("values-eks.yaml", TICKETSCOPE_ENV_KEYS),
    ):
        leaves = _leaves(_load(TICKETSCOPE / name))
        auth = {k for k in leaves if k.startswith("mcp.auth.")}
        assert auth == {"mcp.auth.enabled", "mcp.auth.issuer", "mcp.auth.audience"}, (name, auth)
        assert not (set(leaves) - allowed), (name, set(leaves) - allowed)


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
@pytest.mark.parametrize("hostname", [HOST, "another.example.test"])
def test_eks_renders_auth_on_with_the_real_issuer_and_the_live_audience(hostname: str) -> None:
    env = _env(_eks("--set-string", f"hostname={hostname}"))
    assert env["TICKETSCOPE_MCP_AUTH_ENABLED"] == "true"
    assert env["TICKETSCOPE_MCP_AUTH_ISSUER"] == "https://euphoric-oath-33-sandbox.authkit.app"
    assert env["TICKETSCOPE_MCP_AUTH_AUDIENCE"] == f"https://{hostname}/mcp"
    assert not env["TICKETSCOPE_MCP_AUTH_ISSUER"].endswith("/")


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_eks_without_the_audience_fails_the_render() -> None:
    result = _template(
        TICKETSCOPE, *EKS, *_IMAGE_TAGS[:4], *BACKUP_FACTS, "--set-string", "mcp.auth.audience="
    )
    assert result.returncode != 0 and "mcp.auth.audience is required" in result.stderr


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_no_stub_issuer_renders_by_default_or_with_an_external_issuer() -> None:
    on = _on(
        "--set-string", f"mcp.auth.issuer={ISSUER}", "--set-string", f"mcp.auth.audience={AUDIENCE}"
    )
    for docs in (
        _render(TICKETSCOPE, *DEFAULT_CHART_ARGS),
        _render(TICKETSCOPE, *DEFAULT_CHART_ARGS, *STUB),
        _kind(),
        _kind(*STUB),
        _eks(),
        _eks(*STUB),
        _kind(*on, *STUB),
    ):
        assert "stub-issuer" not in "\n".join(docs)


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_the_stub_issuer_renders_on_kind_only_when_asked_and_holds_no_secret() -> None:
    docs = _kind(*_on(*STUB))
    [deploy] = _docs(docs, "Deployment", "ticketscope-stub-issuer")
    assert 'command: ["python", "/stub/stub-issuer.py"]' in deploy
    assert "secretKeyRef" not in deploy
    assert _docs(docs, "Service", "ticketscope-stub-issuer")
    [config] = _docs(docs, "ConfigMap", "ticketscope-stub-issuer")
    assert "oauth-authorization-server" in config
    assert "PRIVATE KEY" not in config and "private_bytes" not in config
    env = _env(docs)
    assert env["TICKETSCOPE_MCP_AUTH_ISSUER"] == "http://ticketscope-stub-issuer.ticketscope.svc"
    assert env["TICKETSCOPE_MCP_AUTH_AUDIENCE"] == "http://ticketscope.kind.internal/mcp"


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_auth_adds_no_secret_to_the_chart() -> None:
    def names(docs: list[str]) -> list[str]:
        return re.findall(
            r"kind: Secret\nmetadata:\n  name: (\S+)", "\n".join(_docs(docs, "Secret"))
        )

    on = _kind(*_on(*STUB))
    assert names(on) == names(_kind()) == ["ticketscope-db-ro"]
    assert "secretKeyRef" not in _docs(on, "Deployment", "ticketscope-mcp")[0]
    assert not any("SECRET" in key or "KEY" in key for key in _env(on))


@pytest.mark.criterion("ticketscope--e6-s4--AC-2")
@pytest.mark.parametrize("render", [_kind, _eks])
def test_the_route_table_is_the_fixed_one(render: Callable[[], list[str]]) -> None:
    docs = render()
    [mcp] = _docs(docs, "HTTPRoute", "ticketscope-mcp")
    assert re.findall(r"type: (\w+)\n\s+value: (\S+)", mcp) == [
        ("PathPrefix", "/mcp"),
        ("Exact", "/.well-known/oauth-protected-resource"),
    ]
    assert "name: ticketscope-mcp" in mcp
    [api] = _docs(docs, "HTTPRoute", "ticketscope-api")
    assert re.findall(r"type: (\w+)\n\s+value: (\S+)", api) == [
        ("PathPrefix", "/v1"),
        ("Exact", "/"),
    ]


@pytest.mark.criterion("ticketscope--e6-s4--AC-1")
def test_the_chart_stub_issuer_serves_what_the_test_stub_and_the_verifier_use() -> None:
    """Helm cannot read tests/mcp/, so the chart carries its own stub; keep the two in step."""
    chart_stub = (TICKETSCOPE / "files" / "stub-issuer.py").read_text(encoding="utf-8")
    issuer = StubIssuer()
    claims = jwt.decode(issuer.mint(), options={"verify_signature": False})
    for claim in claims:
        assert f'"{claim}"' in chart_stub, claim
    assert DISCOVERY_PATH in chart_stub
    assert set(issuer.jwks()["keys"][0]) <= {"kty", "kid", "use", "alg", "n", "e"}
    assert all(
        f'"{field}"' in chart_stub for field in issuer.jwks()["keys"][0] if field not in "ne"
    )

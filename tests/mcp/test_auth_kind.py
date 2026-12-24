"""`mcp` with auth on, on kind: refusals, metadata and valid calls through the Gateway
(epic-mcp-oauth story 5, R1-R3).

Needs a cluster from `MCP_AUTH=1 scripts/kind-up.sh` and `TICKETSCOPE_MCP_AUTH=1`, plus what the
other tests here need. Without `TICKETSCOPE_MCP_AUTH=1` every test here skips, for local runs; CI
deselects this file from its auth-off run, so no criterion is reported as skipped. The auth state
itself is checked in both runs by `test_auth_state.py`. The refusal reasons are covered in process
(`test_auth.py`) and against the chart's stub (`tests/unit/test_chart_stub_issuer_runs.py`); the
caller sees one answer for all of them.
"""

from collections.abc import Callable
from typing import Any

import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.kind import bearer, gateway, mcp_auth_headers, mcp_auth_on, mint_token
from tests.mcp import cluster, protocol
from tests.mcp.stub_issuer import unsigned_token

pytestmark = [
    pytest.mark.kind,
    pytest.mark.skipif(not mcp_auth_on(), reason="TICKETSCOPE_MCP_AUTH is not 1"),
]

ISSUER = f"http://ticketscope-stub-issuer.{cluster.NAMESPACE}.svc"
METADATA_PATH = "/.well-known/oauth-protected-resource"
QUERY = "game crashes when I open the launcher"
FAR_FUTURE = 4102444800

on_both_hosts = pytest.mark.parametrize("tunnel", [False, True], ids=["public", "tunnel"])


def _host(tunnel: bool) -> str:
    return cluster.TUNNEL_HOST if tunnel else gateway()[1]


def _get(path: str, *, tunnel: bool = False) -> httpx2.Response:
    url, _ = gateway()
    return httpx2.get(f"{url}{path}", headers={"Host": _host(tunnel)}, timeout=30)


SEARCH_ARGUMENTS = {"query": QUERY, "mode": "keyword"}
SEARCH_CALL = protocol.tool_call("search_similar_issues", SEARCH_ARGUMENTS)


def _audience() -> str:
    return f"http://{gateway()[1]}/mcp"


def _challenge() -> str:
    """The metadata URL is on the audience's origin, whichever host was called."""
    return f'Bearer resource_metadata="http://{gateway()[1]}{METADATA_PATH}"'


@pytest.mark.criterion("ticketscope--e6-s5--AC-1")
@on_both_hosts
def test_a_call_without_a_token_is_401_naming_the_metadata_url(tunnel: bool) -> None:
    response = cluster.post("/mcp", SEARCH_CALL, host=_host(tunnel))
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == _challenge()


def _good_claims() -> dict[str, Any]:
    return {"iss": ISSUER, "aud": _audience(), "exp": FAR_FUTURE}


def _published_kid() -> str:
    return jwt.get_unverified_header(mint_token())["kid"]


def _signed_by_a_stranger(kid: str) -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return jwt.encode(_good_claims(), key, "RS256", {"kid": kid})


# Built inside the test, so no token is a test argument, which pytest prints on a failure.
BAD_TOKENS: dict[str, Callable[[], str]] = {
    "malformed": lambda: "abc",
    "unpublished-key-known-kid": lambda: _signed_by_a_stranger(_published_kid()),
    "unpublished-key-unknown-kid": lambda: _signed_by_a_stranger("stranger"),
    "expired": lambda: mint_token(exp="1"),
    "wrong-issuer": lambda: mint_token(iss="https://evil.test"),
    "wrong-audience": lambda: mint_token(aud=f"{_audience()}/other"),
    "alg-none": lambda: unsigned_token(_good_claims(), _published_kid()),
    "no-exp": lambda: mint_token(exp=""),
}


@pytest.mark.criterion("ticketscope--e6-s5--AC-1")
@pytest.mark.parametrize("case", BAD_TOKENS)
def test_a_bad_token_is_401_invalid_token_with_an_empty_body(case: str) -> None:
    response = cluster.post("/mcp", SEARCH_CALL, headers=bearer(BAD_TOKENS[case]()))
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == f'{_challenge()}, error="invalid_token"'
    assert response.content == b""


@pytest.mark.criterion("ticketscope--e6-s5--AC-2")
@on_both_hosts
def test_the_metadata_is_served_without_a_token(tunnel: bool) -> None:
    response = _get(METADATA_PATH, tunnel=tunnel)
    assert response.status_code == 200
    body = response.json()
    assert body["resource"] == _audience()
    assert body["authorization_servers"] == [ISSUER]


@pytest.mark.criterion("ticketscope--e6-s5--AC-2")
@on_both_hosts
@pytest.mark.parametrize("path", ["/mcp/", "/mcp/x"])
def test_paths_under_mcp_need_a_token(path: str, tunnel: bool) -> None:
    assert _get(path, tunnel=tunnel).status_code == 401
    assert cluster.post(path, SEARCH_CALL, host=_host(tunnel)).status_code == 401


@pytest.mark.criterion("ticketscope--e6-s5--AC-2")
@on_both_hosts
@pytest.mark.parametrize(
    "path",
    [
        "/healthz",
        "/mint",
        "/jwks",
        "/.well-known/oauth-authorization-server",
        "/.well-known/openid-configuration",
        f"{METADATA_PATH}/mcp",
    ],
)
def test_no_other_path_is_routed(path: str, tunnel: bool) -> None:
    """404 is the Gateway's: `mcp` itself answers 200 on /healthz and 401 on the rest."""
    assert _get(path, tunnel=tunnel).status_code == 404


def _call_with_a_token(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    response = cluster.post("/mcp", protocol.tool_call(tool, arguments), headers=mcp_auth_headers())
    assert response.status_code == 200, response.text
    result = protocol.result(response)
    assert result["isError"] is False, result
    return result["structuredContent"]


@pytest.mark.criterion("ticketscope--e6-s5--AC-3")
def test_both_tools_answer_a_valid_token_with_the_direct_v1_bodies() -> None:
    direct = cluster.post("/v1/search", SEARCH_ARGUMENTS)
    assert direct.status_code == 200, direct.text
    assert _call_with_a_token("search_similar_issues", SEARCH_ARGUMENTS) == direct.json()

    key = direct.json()["results"][0]["issue"]["key"]
    issue = _get(f"/v1/issues/by-key/{key}")
    assert issue.status_code == 200, issue.text
    assert _call_with_a_token("get_issue", {"key": key}) == issue.json()


@pytest.mark.criterion("ticketscope--e6-s5--AC-3")
def test_v1_and_the_page_need_no_token() -> None:
    for response in (cluster.post("/v1/search", SEARCH_ARGUMENTS), _get("/")):
        assert response.status_code == 200, response.text
        assert "www-authenticate" not in response.headers

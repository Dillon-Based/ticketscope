"""Where the kind cluster's Gateway is, for the `-m kind` tests in `tests/smoke` and `tests/mcp`,
and the bearer token `tests/mcp` sends when the cluster was brought up with `MCP_AUTH=1`."""

import json
import os
import subprocess
from urllib.parse import urlencode

import pytest


def gateway() -> tuple[str, str]:
    """The Gateway's URL and the route hostname to send as `Host`."""
    url = os.environ.get("TICKETSCOPE_GATEWAY_URL")
    host = os.environ.get("TICKETSCOPE_GATEWAY_HOST")
    if not url or not host:
        pytest.fail("TICKETSCOPE_GATEWAY_URL and TICKETSCOPE_GATEWAY_HOST must be set")
    return url.rstrip("/"), host


class _Hidden(str):
    """A string whose repr hides it: pytest prints the reprs of arguments when a test fails."""

    def __repr__(self) -> str:
        return "'<hidden>'"


def mcp_auth_on() -> bool:
    """Whether the run says `mcp` has auth on. The server is never asked, so a server that is
    off when it should be on fails the tests rather than skipping them."""
    return os.environ.get("TICKETSCOPE_MCP_AUTH") == "1"


def mint_token(**claims: str) -> str:
    """A fresh token from the stub issuer; each of `claims` overrides one, and "" drops it.

    Through the API server's service proxy, because the stub has no route on the Gateway.
    """
    namespace = os.environ.get("TICKETSCOPE_NAMESPACE", "ticketscope")
    path = f"/api/v1/namespaces/{namespace}/services/ticketscope-stub-issuer:80/proxy/mint"
    result = subprocess.run(
        ["kubectl", "get", "--raw", f"{path}?{urlencode(claims)}"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(f"the stub issuer minted no token: {result.stderr}")
    return _Hidden(json.loads(result.stdout)["access_token"])


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": _Hidden(f"Bearer {token}")}


def mcp_auth_headers() -> dict[str, str]:
    """What a `/mcp` call must add: nothing with auth off, a fresh bearer token with it on."""
    return bearer(mint_token()) if mcp_auth_on() else {}

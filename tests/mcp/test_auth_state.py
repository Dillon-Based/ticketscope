"""The `mcp` server on kind has the auth state this run was told (epic-mcp-oauth story 5, R4).

Runs with auth off and with auth on (`TICKETSCOPE_MCP_AUTH=1`), and never skips: a server in the
other state fails it.
"""

import httpx2
import pytest

from tests.kind import gateway, mcp_auth_on

pytestmark = pytest.mark.kind


@pytest.mark.criterion("ticketscope--e6-s5--AC-4")
def test_the_server_has_the_auth_state_this_run_was_told() -> None:
    url, host = gateway()
    call = httpx2.post(
        f"{url}/mcp",
        headers={
            "Host": host,
            "content-type": "application/json",
            "accept": "application/json, text/event-stream",
        },
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        timeout=30,
    )
    metadata = httpx2.get(
        f"{url}/.well-known/oauth-protected-resource", headers={"Host": host}, timeout=30
    )
    expected = (401, 200) if mcp_auth_on() else (200, 404)
    assert (call.status_code, metadata.status_code) == expected

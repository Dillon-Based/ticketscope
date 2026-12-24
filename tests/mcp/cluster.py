"""How the `-m kind` tests here reach `/mcp` through the Gateway."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from tests.kind import gateway, mcp_auth_headers
from tests.mcp import protocol

NAMESPACE = os.environ.get("TICKETSCOPE_NAMESPACE", "ticketscope")
# The stand-in in kind values; locally, the host kind-up.sh was given as TUNNEL_HOSTNAME.
TUNNEL_HOST = os.environ.get("TICKETSCOPE_TUNNEL_HOST", "tunnel.ticketscope.test")


@asynccontextmanager
async def mcp_client(
    headers: dict[str, str] | None = None, *, timeout: float
) -> AsyncIterator[Client]:
    """An MCP client on a connection of its own, with a token when the run has auth on."""
    url, host = gateway()
    sent = {"Host": host, **mcp_auth_headers(), **(headers or {})}
    async with (
        httpx2.AsyncClient(headers=sent, timeout=timeout) as http,
        Client(streamable_http_client(f"{url}/mcp", http_client=http)) as client,
    ):
        yield client


def post(
    path: str,
    body: dict[str, Any],
    *,
    host: str | None = None,
    headers: dict[str, str] | None = None,
) -> httpx2.Response:
    """A raw POST with the MCP headers, to the Gateway's own host unless `host` is given.

    It adds no token: a call that needs one passes `mcp_auth_headers()`.
    """
    url, gateway_host = gateway()
    sent = {"Host": host or gateway_host, **protocol.MCP_HEADERS, **(headers or {})}
    return httpx2.post(f"{url}{path}", headers=sent, json=body, timeout=30)

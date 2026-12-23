"""The wire format of a raw `/mcp` call: the headers, the JSON-RPC envelope and the SSE answer.

Import the module, not the names: a test's own `result` would hide `result` here.
"""

import json
from typing import Any

import httpx2

MCP_HEADERS = {"content-type": "application/json", "accept": "application/json, text/event-stream"}


def rpc(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """A JSON-RPC request; `params` is left out when None."""
    body: dict[str, Any] = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        body["params"] = params
    return body


def tool_call(
    tool: str, arguments: dict[str, Any], meta: dict[str, Any] | None = None
) -> dict[str, Any]:
    params: dict[str, Any] = {"name": tool, "arguments": arguments}
    if meta:
        params["_meta"] = meta
    return rpc("tools/call", params)


def result(response: httpx2.Response) -> dict[str, Any]:
    """The JSON-RPC `result` on the answer's first SSE `data:` line."""
    data = next(line for line in response.text.splitlines() if line.startswith("data: "))
    return json.loads(data.removeprefix("data: "))["result"]

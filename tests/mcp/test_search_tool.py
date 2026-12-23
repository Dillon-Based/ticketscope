"""An MCP client calls `search_similar_issues` through the Gateway on kind (story 4.1, R1).

Needs `TICKETSCOPE_GATEWAY_URL` (e.g. `http://172.18.0.5`) and `TICKETSCOPE_GATEWAY_HOST`
(the route hostname), plus `kubectl` on the cluster. Run with `uv run pytest -m kind tests/mcp`.
"""

import asyncio
import re
import subprocess
from typing import Any

import httpx2
import jsonschema
import pytest

from tests.kind import gateway, mcp_auth_headers
from tests.mcp import cluster, protocol
from tests.target import CHART_VALUES
from tests.waiting import eventually
from ticketscope.contract.search import IssueResponse, SearchResponse

pytestmark = pytest.mark.kind

QUERY = "game crashes when I open the launcher"
TOOL = "search_similar_issues"
GET_ISSUE = "get_issue"
FRESH_CONNECTIONS = 20


def _default_mode() -> str:
    match = re.search(r"^\s*defaultMode:\s*(\w+)", CHART_VALUES.read_text(), re.MULTILINE)
    assert match, "values.yaml has no retrieval.defaultMode"
    return match.group(1)


async def _search(arguments: dict[str, Any]) -> dict[str, Any]:
    """One call on a connection of its own; the result as structured content."""
    async with cluster.mcp_client(timeout=30) as client:
        result = await client.call_tool(TOOL, arguments)
    assert not result.is_error, result
    assert result.structured_content is not None
    return result.structured_content


def _output_schema() -> dict[str, Any]:
    async def fetch() -> dict[str, Any]:
        async with cluster.mcp_client(timeout=30) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
        tool = tools[TOOL]
        assert tool.output_schema is not None
        return tool.output_schema

    return asyncio.run(fetch())


def _direct_search(payload: dict[str, Any]) -> dict[str, Any]:
    url, host = gateway()
    response = httpx2.post(f"{url}/v1/search", json=payload, headers={"Host": host}, timeout=30)
    assert response.status_code == 200, response.text
    return response.json()


def test_tools_list_advertises_search_similar_issues() -> None:
    async def fetch() -> list[Any]:
        async with cluster.mcp_client(timeout=30) as client:
            return (await client.list_tools()).tools

    tools = {tool.name: tool for tool in asyncio.run(fetch())}
    assert set(tools) == {TOOL, GET_ISSUE}
    tool = tools[TOOL]
    assert tool.output_schema == SearchResponse.model_json_schema()


def test_a_call_without_mode_uses_the_server_default_and_matches_the_schema() -> None:
    body = asyncio.run(_search({"query": QUERY}))
    assert body["mode"] == _default_mode()
    jsonschema.validate(body, _output_schema())


def test_a_keyword_call_equals_the_direct_v1_body() -> None:
    body = asyncio.run(_search({"query": QUERY, "mode": "keyword"}))
    jsonschema.validate(body, _output_schema())
    assert body == _direct_search({"query": QUERY, "mode": "keyword"})


def test_an_unknown_mode_is_a_tool_error_with_the_api_detail() -> None:
    url, host = gateway()
    payload = {"query": QUERY, "mode": "bogus"}
    direct = httpx2.post(f"{url}/v1/search", json=payload, headers={"Host": host}, timeout=30)
    assert direct.status_code == 422, direct.text
    detail = direct.json()["detail"]

    async def call() -> Any:
        async with cluster.mcp_client(timeout=30) as client:
            return await client.call_tool(TOOL, payload)

    result = asyncio.run(call())
    assert result.is_error
    [block] = result.content
    assert block.text == detail


def test_tools_call_works_without_initialize() -> None:
    call = protocol.tool_call(TOOL, {"query": QUERY, "mode": "keyword"})
    response = cluster.post("/mcp", call, headers=mcp_auth_headers())
    assert response.status_code == 200, response.text
    result = protocol.result(response)
    assert result["isError"] is False
    assert result["structuredContent"]["mode"] == "keyword"


def _mcp_pods() -> list[str]:
    out = subprocess.run(
        [
            "kubectl",
            "-n",
            cluster.NAMESPACE,
            "get",
            "pods",
            "-l",
            "app.kubernetes.io/component=mcp",
            "-o",
            "jsonpath={.items[*].metadata.name}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return out.split()


def _pod_log(pod: str) -> str:
    return subprocess.run(
        ["kubectl", "-n", cluster.NAMESPACE, "logs", pod],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_fresh_connections_are_served_by_both_replicas() -> None:
    pods = _mcp_pods()
    assert len(pods) == 2, pods
    marker = f"tool call {TOOL}"
    before = {pod: _pod_log(pod).count(marker) for pod in pods}

    async def many() -> None:
        for _ in range(FRESH_CONNECTIONS):
            body = await _search({"query": QUERY, "mode": "keyword"})
            assert body["mode"] == "keyword"

    asyncio.run(many())

    def both_logged() -> None:
        for pod in pods:
            assert _pod_log(pod).count(marker) > before[pod], f"no new tool call logged by {pod}"

    eventually(both_logged, timeout=60, interval=2)


def _tools_list(host: str) -> httpx2.Response:
    return cluster.post("/mcp", protocol.rpc("tools/list"), host=host, headers=mcp_auth_headers())


def test_the_stand_in_tunnel_host_reaches_mcp() -> None:
    response = _tools_list(cluster.TUNNEL_HOST)
    assert response.status_code == 200, response.text
    assert TOOL in response.text


def test_the_kind_host_still_reaches_mcp() -> None:
    _, host = gateway()
    assert _tools_list(host).status_code == 200


@pytest.mark.parametrize("path", ["/v1/search", "/"])
def test_the_tunnel_host_reaches_nothing_but_mcp(path: str) -> None:
    response = cluster.post(path, {"query": QUERY}, host=cluster.TUNNEL_HOST)
    assert response.status_code == 404, (path, response.status_code)


def test_a_foreign_host_is_refused() -> None:
    response = _tools_list("evil.example")
    assert 400 <= response.status_code < 500, response.status_code
    assert "Traceback" not in response.text


def test_get_issue_round_trips_a_key_taken_from_a_search() -> None:
    hit = asyncio.run(_search({"query": QUERY, "mode": "keyword", "k": 1}))["results"][0]
    key = hit["issue"]["key"]
    assert key, "the v2 corpus gives every issue a key"

    async def call(arguments: dict[str, Any]) -> Any:
        async with cluster.mcp_client(timeout=30) as client:
            return await client.call_tool(GET_ISSUE, arguments)

    result = asyncio.run(call({"key": key}))
    assert not result.is_error, result
    body = result.structured_content
    assert body is not None
    assert body["issue"]["key"] == key
    assert body["issue"]["number"] == hit["issue"]["number"]
    assert body["outcome"] == hit["outcome"]
    jsonschema.validate(body, IssueResponse.model_json_schema())

    missing_key = "MCL-99999999999999999999"
    url, host = gateway()
    direct = httpx2.get(f"{url}/v1/issues/by-key/{missing_key}", headers={"Host": host}, timeout=30)
    assert direct.status_code == 404, direct.text
    missing = asyncio.run(call({"key": missing_key}))
    assert missing.is_error
    [block] = missing.content
    assert block.text == direct.json()["detail"]

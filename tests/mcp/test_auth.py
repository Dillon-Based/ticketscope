"""`mcp` as an OAuth 2.1 resource server, against a stub issuer (epic-mcp-oauth, story 2).

In process: the app on `ASGITransport`, the issuer and `/v1` on mock transports.
"""

import asyncio
import base64
import json
import logging
import time
from collections.abc import Callable, Iterator, MutableMapping
from typing import Any

import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from tests.mcp.stub_issuer import AUDIENCE, ISSUER, StubIssuer
from ticketscope import telemetry
from ticketscope.apiclient import ApiClient
from ticketscope.mcp import auth as mcp_auth
from ticketscope.mcp import main as mcp_main
from ticketscope.mcp.auth import AuthConfig
from ticketscope.mcp.server import build_app
from ticketscope.settings import Settings

HOST = "mcp.stub.test"
HEADERS = {
    "content-type": "application/json",
    "accept": "application/json, text/event-stream",
}
METADATA_URL = "https://mcp.stub.test/.well-known/oauth-protected-resource"
SEARCH_BODY: dict[str, Any] = {
    "mode": "hybrid",
    "score_kind": "rrf",
    "corpus_version": "v1",
    "results": [],
}
ISSUE_BODY: dict[str, Any] = {
    "issue": {
        "number": 6629,
        "title": "crash",
        "url": "https://bugs.mojang.com/browse/MCL-6629",
        "kind": "short",
        "state": "open",
        "key": "MCL-6629",
        "body": None,
    },
    "outcome": {"status": "unknown", "summary": None, "source": None, "ref": None},
}
CONFIG = AuthConfig(issuer=ISSUER, audience=AUDIENCE)


def _rpc(method: str, params: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}


SEARCH_CALL = _rpc("tools/call", {"name": "search_similar_issues", "arguments": {"query": "q"}})
ISSUE_CALL = _rpc("tools/call", {"name": "get_issue", "arguments": {"key": "MCL-6629"}})


def _result(response: httpx2.Response) -> dict[str, Any]:
    data = next(line for line in response.text.splitlines() if line.startswith("data: "))
    return json.loads(data.removeprefix("data: "))["result"]


API_CALLS: list[str] = []


def _fake_api(request: httpx2.Request) -> httpx2.Response:
    API_CALLS.append(request.url.path)
    if request.url.path.startswith("/v1/issues/by-key/"):
        return httpx2.Response(200, json=ISSUE_BODY)
    return httpx2.Response(200, json=SEARCH_BODY)


def _run(
    scenario: Callable[[httpx2.AsyncClient], Any],
    issuer: StubIssuer,
    auth: AuthConfig | None = CONFIG,
) -> Any:
    API_CALLS.clear()
    client = ApiClient("http://api", 5, transport=httpx2.MockTransport(_fake_api))
    settings = Settings(mcp_allowed_hosts=HOST, api_base_url="http://api")  # pyright: ignore[reportArgumentType]
    app = build_app(settings, client, auth, key_client=issuer.client())

    async def main() -> Any:
        async with app.router.lifespan_context(app):
            transport = httpx2.ASGITransport(app=app)
            async with httpx2.AsyncClient(transport=transport, base_url=f"http://{HOST}") as http:
                return await scenario(http)

    return asyncio.run(main())


def _bearer(token: str) -> dict[str, str]:
    return {**HEADERS, "authorization": f"Bearer {token}"}


@pytest.mark.criterion("ticketscope--e6-s2--AC-1")
def test_a_call_without_a_token_is_401_naming_the_metadata_url() -> None:
    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        return await http.post("/mcp", headers=HEADERS, json=SEARCH_CALL)

    response = _run(scenario, StubIssuer())
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == f'Bearer resource_metadata="{METADATA_URL}"'
    assert "error=" not in response.headers["www-authenticate"]


@pytest.mark.criterion("ticketscope--e6-s2--AC-1", "ticketscope--e6-s3--AC-1")
@pytest.mark.parametrize("header", ["Bearer abc", "Bearer", "Bearer a b"])
def test_a_malformed_bearer_header_is_401_invalid_token(header: str) -> None:
    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        return await http.post(
            "/mcp", headers={**HEADERS, "authorization": header}, json=SEARCH_CALL
        )

    response = _run(scenario, StubIssuer())
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == (
        f'Bearer resource_metadata="{METADATA_URL}", error="invalid_token"'
    )
    assert response.content == b""
    assert API_CALLS == []


@pytest.mark.criterion("ticketscope--e6-s3--AC-1")
@pytest.mark.parametrize("header", ["Basic x", "abc"])
def test_a_non_bearer_header_gets_a_bare_challenge(header: str) -> None:
    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        return await http.post(
            "/mcp", headers={**HEADERS, "authorization": header}, json=SEARCH_CALL
        )

    response = _run(scenario, StubIssuer())
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == f'Bearer resource_metadata="{METADATA_URL}"'
    assert response.content == b""
    assert API_CALLS == []


def _unsigned(kid: str) -> str:
    def part(value: dict[str, Any]) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).rstrip(b"=").decode()

    header = part({"alg": "none", "typ": "JWT", "kid": kid})
    return f"{header}.{part({'iss': ISSUER, 'aud': AUDIENCE, 'exp': 4102444800})}."


def _bad_tokens(issuer: StubIssuer) -> dict[str, str]:
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return {
        "expired": issuer.mint(exp=1),
        "wrong_iss": issuer.mint(iss="https://evil.test"),
        "wrong_aud": issuer.mint(aud="https://mcp.stub.test/other"),
        "wrong_aud_list": issuer.mint(aud=["https://x.test", "https://y.test"]),
        "no_exp": issuer.mint(exp=None),
        "no_iss": issuer.mint(iss=None),
        "no_aud": issuer.mint(aud=None),
        "wrong_key": issuer.mint(key=other_key),
        "alg_none": _unsigned(issuer.current_kid),
        "hs256": jwt.encode(
            {"iss": ISSUER, "aud": AUDIENCE, "exp": 4102444800},
            "x" * 64,
            "HS256",
            {"kid": issuer.current_kid},
        ),
        "no_kid": jwt.encode(
            {"iss": ISSUER, "aud": AUDIENCE, "exp": 4102444800},
            issuer.private_key(),
            "RS256",
        ),
    }


@pytest.mark.criterion("ticketscope--e6-s2--AC-1", "ticketscope--e6-s3--AC-1")
def test_every_kind_of_bad_token_is_401_without_a_reason() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> dict[str, httpx2.Response]:
        return {
            name: await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)
            for name, token in _bad_tokens(issuer).items()
        }

    for name, response in _run(scenario, issuer).items():
        assert response.status_code == 401, name
        assert response.headers["www-authenticate"].endswith('error="invalid_token"'), name
        assert response.content == b"", name
    assert API_CALLS == []


@pytest.mark.criterion("ticketscope--e6-s2--AC-1")
def test_the_refusal_is_logged_as_a_reason_code_never_the_token(
    caplog: pytest.LogCaptureFixture,
) -> None:
    issuer = StubIssuer()
    token = issuer.mint(exp=1)

    async def scenario(http: httpx2.AsyncClient) -> None:
        await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)

    with caplog.at_level("INFO", logger="ticketscope.mcp.auth"):
        _run(scenario, issuer)
    assert "reason=expired" in caplog.text
    assert token not in caplog.text


@pytest.mark.criterion("ticketscope--e6-s2--AC-2")
def test_a_valid_token_gets_the_same_bodies_as_auth_off() -> None:
    issuer = StubIssuer()

    async def with_token(http: httpx2.AsyncClient) -> list[dict[str, Any]]:
        headers = _bearer(issuer.mint())
        return [
            _result(await http.post("/mcp", headers=headers, json=call))
            for call in (SEARCH_CALL, ISSUE_CALL)
        ]

    async def without(http: httpx2.AsyncClient) -> list[dict[str, Any]]:
        return [
            _result(await http.post("/mcp", headers=HEADERS, json=call))
            for call in (SEARCH_CALL, ISSUE_CALL)
        ]

    on = _run(with_token, issuer)
    off = _run(without, issuer, auth=None)
    assert on == off
    assert on[0]["structuredContent"] == SEARCH_BODY
    assert on[1]["structuredContent"]["issue"]["key"] == "MCL-6629"


@pytest.mark.criterion("ticketscope--e6-s2--AC-2")
def test_an_audience_list_containing_the_resource_is_accepted() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        token = issuer.mint(aud=["https://other.test", AUDIENCE])
        return await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)

    assert _run(scenario, issuer).status_code == 200


@pytest.mark.criterion("ticketscope--e6-s2--AC-3")
def test_the_metadata_is_served_without_a_token() -> None:
    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        return await http.get("/.well-known/oauth-protected-resource")

    response = _run(scenario, StubIssuer())
    assert response.status_code == 200
    assert response.json() == {
        "resource": AUDIENCE,
        "authorization_servers": [ISSUER],
        "bearer_methods_supported": ["header"],
    }


@pytest.mark.criterion("ticketscope--e6-s2--AC-3")
@pytest.mark.parametrize("path", ["/", "/v1/search", "/nope", "/.well-known/other", "/mcp"])
def test_every_other_tokenless_path_is_401(path: str) -> None:
    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        return await http.get(path)

    assert _run(scenario, StubIssuer()).status_code == 401


@pytest.mark.criterion("ticketscope--e6-s2--AC-3")
def test_healthz_stays_open() -> None:
    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        return await http.get("/healthz")

    response = _run(scenario, StubIssuer())
    assert (response.status_code, response.text) == (200, "ok")


@pytest.mark.criterion("ticketscope--e6-s2--AC-4")
def test_auth_off_serves_no_metadata_and_asks_for_no_token() -> None:
    async def scenario(http: httpx2.AsyncClient) -> tuple[int, int]:
        metadata = await http.get("/.well-known/oauth-protected-resource")
        call = await http.post("/mcp", headers=HEADERS, json=SEARCH_CALL)
        return metadata.status_code, call.status_code

    issuer = StubIssuer()
    assert _run(scenario, issuer, auth=None) == (404, 200)
    assert issuer.requests == []


def test_a_key_issued_after_the_cache_fill_is_found_by_one_refetch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = StubIssuer()
    clock = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: clock[0])

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        first = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        issuer.rotate()
        clock[0] += mcp_auth.MIN_REFETCH_SECONDS + 1
        second = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        return [first.status_code, second.status_code]

    assert _run(scenario, issuer) == [200, 200]
    assert issuer.jwks_fetches == 2


@pytest.mark.criterion("ticketscope--e6-s3--AC-2")
def test_a_key_rotated_in_right_after_a_fill_is_admitted_by_one_refetch() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        first = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        issuer.rotate()
        second = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        return [first.status_code, second.status_code]

    assert _run(scenario, issuer) == [200, 200]
    assert issuer.jwks_fetches == 2


@pytest.mark.criterion("ticketscope--e6-s3--AC-2")
def test_unknown_kids_refetch_at_most_once_per_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    issuer = StubIssuer()
    clock = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: clock[0])

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        async def call() -> int:
            stranger = StubIssuer()  # a new `kid` and key each time
            response = await http.post("/mcp", headers=_bearer(stranger.mint()), json=SEARCH_CALL)
            return response.status_code

        codes = [await call() for _ in range(5)]
        assert issuer.jwks_fetches == 2  # the fill, then one refetch
        clock[0] += mcp_auth.MIN_REFETCH_SECONDS + 1
        codes.append(await call())
        return codes

    assert _run(scenario, issuer) == [401] * 6
    assert issuer.jwks_fetches == 3


@pytest.mark.criterion("ticketscope--e6-s3--AC-2")
def test_a_failed_fetch_consumes_the_refetch_window(monkeypatch: pytest.MonkeyPatch) -> None:
    issuer = StubIssuer()
    issuer.down = True
    clock = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: clock[0])

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        codes = []
        for _ in range(3):
            response = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
            codes.append(response.status_code)
        assert len(issuer.requests) == 1
        clock[0] += mcp_auth.MIN_REFETCH_SECONDS + 1
        issuer.down = False
        response = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        codes.append(response.status_code)
        return codes

    assert _run(scenario, issuer) == [503, 503, 503, 200]


def test_keys_are_cached_across_requests() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> None:
        for _ in range(4):
            await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)

    _run(scenario, issuer)
    assert issuer.jwks_fetches == 1


def test_keys_expire_after_their_lifetime(monkeypatch: pytest.MonkeyPatch) -> None:
    issuer = StubIssuer()
    clock = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: clock[0])

    async def scenario(http: httpx2.AsyncClient) -> None:
        await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)

    _run(scenario, issuer)
    assert issuer.jwks_fetches == 2


@pytest.mark.criterion("ticketscope--e6-s3--AC-2")
def test_a_key_rotated_in_right_after_an_expired_cache_refill_is_admitted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = StubIssuer()
    clock = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: clock[0])

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        codes = [
            (await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)).status_code
        ]
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        old = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        assert issuer.jwks_fetches == 2  # the refill
        issuer.rotate()
        new = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        return [*codes, old.status_code, new.status_code]

    assert _run(scenario, issuer) == [200, 200, 200]
    assert issuer.jwks_fetches == 3


@pytest.mark.criterion("ticketscope--e6-s3--AC-3")
def test_an_unreachable_issuer_with_no_cached_keys_is_503_without_a_challenge() -> None:
    issuer = StubIssuer()
    issuer.down = True

    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        return await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)

    response = _run(scenario, issuer)
    assert response.status_code == 503
    assert "www-authenticate" not in response.headers


@pytest.mark.criterion("ticketscope--e6-s3--AC-3")
def test_an_unreachable_issuer_refuses_both_calls_and_healthz_stays_up() -> None:
    issuer = StubIssuer()
    issuer.down = True

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        tokenless = await http.post("/mcp", headers=HEADERS, json=SEARCH_CALL)
        with_token = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        before = len(issuer.requests)
        health = await http.get("/healthz")
        assert len(issuer.requests) == before
        return [tokenless.status_code, with_token.status_code, health.status_code]

    assert _run(scenario, issuer) == [401, 503, 200]
    assert API_CALLS == []


def test_cached_keys_still_serve_when_the_issuer_goes_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = StubIssuer()
    clock = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: clock[0])
    token = issuer.mint()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        first = await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)
        issuer.down = True
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        before = len(issuer.requests)
        second = await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)
        assert len(issuer.requests) > before  # the refetch was tried, and failed
        return [first.status_code, second.status_code]

    assert _run(scenario, issuer) == [200, 200]


@pytest.mark.criterion("ticketscope--e6-s3--AC-1")
def test_two_authorization_headers_are_400_invalid_request() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        headers = [(k, v) for k, v in HEADERS.items()]
        headers += [("authorization", f"Bearer {issuer.mint()}")] * 2
        return await http.post("/mcp", headers=headers, json=SEARCH_CALL)

    response = _run(scenario, issuer)
    assert response.status_code == 400
    assert response.headers["www-authenticate"].endswith('error="invalid_request"')
    assert response.content == b""
    assert API_CALLS == []


def _discovery(**overrides: Any) -> dict[str, Any]:
    return {"issuer": ISSUER, "jwks_uri": f"{ISSUER}/jwks", **overrides}


@pytest.mark.criterion("ticketscope--e6-s3--AC-3")
@pytest.mark.parametrize(
    "document",
    [
        _discovery(issuer="https://evil.test"),
        _discovery(jwks_uri="http://auth.stub.test/jwks"),
        _discovery(jwks_uri=None),
    ],
)
def test_a_discovery_document_that_does_not_match_the_issuer_is_503(
    document: dict[str, Any],
) -> None:
    issuer = StubIssuer()
    issuer.discovery = document

    async def scenario(http: httpx2.AsyncClient) -> int:
        return (
            await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        ).status_code

    assert _run(scenario, issuer) == 503
    assert issuer.jwks_fetches == 0


def test_a_trailing_slash_on_the_discovery_issuer_is_ignored() -> None:
    issuer = StubIssuer()
    issuer.discovery = _discovery(issuer=ISSUER + "/")

    async def scenario(http: httpx2.AsyncClient) -> int:
        return (
            await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        ).status_code

    assert _run(scenario, issuer) == 200


def test_an_http_jwks_uri_is_allowed_under_an_http_issuer() -> None:
    issuer = StubIssuer(issuer="http://auth.stub.test")
    config = AuthConfig(issuer=issuer.issuer, audience=AUDIENCE)

    async def scenario(http: httpx2.AsyncClient) -> int:
        return (
            await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        ).status_code

    assert _run(scenario, issuer, auth=config) == 200


@pytest.mark.parametrize(
    "entry",
    [
        {"kty": "RSA", "kid": "bad", "use": "sig", "n": "!!", "e": "AQAB"},
        {"kty": "RSA", "kid": "bad"},
        {"kty": "EC", "kid": "ec", "crv": "P-256", "x": "AA", "y": "AA"},
        {"kid": "nokty"},
    ],
)
def test_a_bad_jwks_entry_is_skipped_and_the_good_key_still_verifies(
    entry: dict[str, Any],
) -> None:
    issuer = StubIssuer()
    issuer.extra_entries = [entry]

    async def scenario(http: httpx2.AsyncClient) -> int:
        return (
            await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        ).status_code

    assert _run(scenario, issuer) == 200


def test_a_key_for_encryption_is_skipped() -> None:
    issuer = StubIssuer()
    enc_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(RSAAlgorithm.to_jwk(enc_key.public_key()))
    issuer.extra_entries = [{**jwk, "kid": "enc", "use": "enc"}]

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        sig = await http.post("/mcp", headers=_bearer(issuer.mint()), json=SEARCH_CALL)
        token = issuer.mint(kid="enc", key=enc_key)
        enc = await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)
        return [sig.status_code, enc.status_code]

    assert _run(scenario, issuer) == [200, 401]


def test_a_jwks_with_no_usable_key_is_503() -> None:
    issuer = StubIssuer()
    issuer._keys.clear()
    issuer.extra_entries = [{"kty": "RSA", "kid": "bad", "use": "sig", "n": "!!", "e": "AQAB"}]

    async def scenario(http: httpx2.AsyncClient) -> int:
        token = issuer.mint(kid="bad", key=rsa.generate_private_key(65537, 2048))
        return (await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)).status_code

    assert _run(scenario, issuer) == 503


@pytest.fixture(scope="module")
def exporter() -> Iterator[InMemorySpanExporter]:
    memory = InMemorySpanExporter()
    provider = trace.get_tracer_provider()
    if not isinstance(provider, TracerProvider):
        provider = telemetry.tracer_provider(telemetry.SERVICE_MCP, "")
        trace.set_tracer_provider(provider)
    processor = SimpleSpanProcessor(memory)
    provider.add_span_processor(processor)  # pyright: ignore[reportAttributeAccessIssue]
    yield memory
    processor.shutdown()


@pytest.mark.criterion("ticketscope--e6-s3--AC-4")
def test_logs_and_spans_never_carry_a_token_header_or_key(
    caplog: pytest.LogCaptureFixture, exporter: InMemorySpanExporter
) -> None:
    issuer = StubIssuer()
    good = issuer.mint()
    bad = issuer.mint(exp=1)
    exporter.clear()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        refused = await http.post("/mcp", headers=_bearer(bad), json=SEARCH_CALL)
        admitted = await http.post("/mcp", headers=_bearer(good), json=SEARCH_CALL)
        return [refused.status_code, admitted.status_code]

    with caplog.at_level(logging.DEBUG):
        assert _run(scenario, issuer) == [401, 200]
    modulus = issuer.jwks()["keys"][0]["n"]
    secrets = [good, bad, f"Bearer {good}", f"Bearer {bad}", modulus]
    secrets += [t.split(".")[2] for t in (good, bad)]
    seen = [
        *(record.getMessage() for record in caplog.records),
        caplog.text,
        *(span.to_json() for span in exporter.get_finished_spans()),
    ]
    assert caplog.records
    assert exporter.get_finished_spans()
    for secret in secrets:
        assert not any(secret in text for text in seen)


def test_a_lowercase_bearer_scheme_is_accepted() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        headers = {**HEADERS, "authorization": f"bearer {issuer.mint()}"}
        return await http.post("/mcp", headers=headers, json=SEARCH_CALL)

    assert _run(scenario, issuer).status_code == 200


def test_the_no_token_refusal_is_logged_as_no_token(caplog: pytest.LogCaptureFixture) -> None:
    async def scenario(http: httpx2.AsyncClient) -> None:
        await http.post("/mcp", headers=HEADERS, json=SEARCH_CALL)

    with caplog.at_level("INFO", logger="ticketscope.mcp.auth"):
        _run(scenario, StubIssuer())
    assert "reason=no_token" in caplog.text
    assert "Bearer" not in caplog.text


def test_lifespan_reaches_the_app_and_websocket_is_closed_with_1008() -> None:
    reached: list[str] = []
    sent: list[Any] = []

    async def inner(scope: Any, receive: Any, send: Any) -> None:
        reached.append(scope["type"])

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(message)

    async def receive() -> MutableMapping[str, Any]:
        return {}

    issuer = StubIssuer()
    verifier = mcp_auth.TokenVerifier(CONFIG, mcp_auth.KeyCache(ISSUER, issuer.client()))
    middleware = mcp_auth.AuthMiddleware(inner, config=CONFIG, verifier=verifier)

    async def main() -> None:
        await middleware({"type": "lifespan"}, receive, send)
        await middleware({"type": "websocket", "path": "/mcp", "headers": []}, receive, send)

    asyncio.run(main())
    assert reached == ["lifespan"]
    assert sent == [{"type": "websocket.close", "code": 1008}]


def _main_env(monkeypatch: pytest.MonkeyPatch, **env: str) -> list[Any]:
    monkeypatch.setenv("TICKETSCOPE_API_BASE_URL", "http://api")
    monkeypatch.setenv("TICKETSCOPE_MCP_ALLOWED_HOSTS", HOST)
    for name in ("ENABLED", "ISSUER", "AUDIENCE"):
        monkeypatch.delenv(f"TICKETSCOPE_MCP_AUTH_{name}", raising=False)
    for name, value in env.items():
        monkeypatch.setenv(f"TICKETSCOPE_MCP_AUTH_{name}", value)
    monkeypatch.setattr(mcp_main.telemetry, "setup", lambda *a, **k: None)
    served: list[Any] = []
    monkeypatch.setattr(mcp_main.uvicorn, "run", lambda app, **kw: served.append(app))
    return served


@pytest.mark.parametrize(
    "env",
    [
        {"ENABLED": "true"},
        {"ENABLED": "true", "ISSUER": ISSUER},
        {"ENABLED": "true", "AUDIENCE": AUDIENCE},
        {"ENABLED": "true", "ISSUER": "  ", "AUDIENCE": AUDIENCE},
        {"ENABLED": "true", "ISSUER": ISSUER, "AUDIENCE": "not-a-url"},
        {"ENABLED": "true", "ISSUER": "foo", "AUDIENCE": AUDIENCE},
        {"ENABLED": "true", "ISSUER": "//auth.stub.test", "AUDIENCE": AUDIENCE},
        {"ENABLED": "true", "ISSUER": "ftp://auth.stub.test", "AUDIENCE": AUDIENCE},
        {"ENABLED": "true", "ISSUER": ISSUER + "/", "AUDIENCE": AUDIENCE},
        {"ENABLED": "true", "ISSUER": ISSUER, "AUDIENCE": "//mcp.stub.test/mcp"},
    ],
)
def test_main_refuses_auth_on_with_a_missing_issuer_or_audience(
    monkeypatch: pytest.MonkeyPatch, env: dict[str, str]
) -> None:
    served = _main_env(monkeypatch, **env)
    with pytest.raises(SystemExit):
        mcp_main.main()
    assert served == []


def test_main_serves_with_auth_off_by_default_and_on_when_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    served = _main_env(monkeypatch, ISSUER=ISSUER, AUDIENCE=AUDIENCE)
    mcp_main.main()
    assert [m.cls for m in served[0].user_middleware if m.cls is mcp_auth.AuthMiddleware] == []
    served = _main_env(monkeypatch, ENABLED="true", ISSUER=ISSUER, AUDIENCE=AUDIENCE)
    mcp_main.main()
    assert any(m.cls is mcp_auth.AuthMiddleware for m in served[0].user_middleware)


def test_a_token_whose_iat_is_ahead_of_the_pod_clock_is_accepted() -> None:
    # The issuer's clock runs ahead of the pod's; `exp` alone bounds the token.
    issuer = StubIssuer()
    token = issuer.mint(iat=int(time.time()) + 5)

    async def scenario(http: httpx2.AsyncClient) -> int:
        return (await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)).status_code

    assert _run(scenario, issuer) == 200


def test_a_cached_kid_does_not_wait_behind_a_stalled_refetch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = StubIssuer()
    clock = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: clock[0])
    stall = asyncio.Event()

    async def handle(request: httpx2.Request) -> httpx2.Response:
        if stall.is_set():
            await asyncio.sleep(3600)
        return issuer.handle(request)

    async def main() -> tuple[Any, bool]:
        cache = mcp_auth.KeyCache(
            ISSUER, httpx2.AsyncClient(transport=httpx2.MockTransport(handle))
        )
        await cache.get(issuer.current_kid)
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        stall.set()
        refetch = asyncio.create_task(cache.get(issuer.current_kid))
        await asyncio.sleep(0)  # the refetch takes the lock and stalls on the issuer
        key = await asyncio.wait_for(cache.get(issuer.current_kid), timeout=1)
        pending = not refetch.done()
        refetch.cancel()
        return key, pending

    key, pending = asyncio.run(main())
    assert key is not None
    assert pending


def test_a_hung_issuer_is_bounded_by_one_timeout_for_the_whole_fetch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(mcp_auth, "FETCH_TIMEOUT_SECONDS", 0.05)

    async def hang(request: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(3600)
        return httpx2.Response(500)

    async def main() -> None:
        cache = mcp_auth.KeyCache(ISSUER, httpx2.AsyncClient(transport=httpx2.MockTransport(hang)))
        await asyncio.wait_for(cache.get("any"), timeout=2)

    with pytest.raises(mcp_auth.KeysUnavailableError):
        asyncio.run(main())


def test_build_app_with_auth_needs_a_key_client() -> None:
    client = ApiClient("http://api", 5, transport=httpx2.MockTransport(_fake_api))
    settings = Settings(mcp_allowed_hosts=HOST, api_base_url="http://api")  # pyright: ignore[reportArgumentType]
    with pytest.raises(ValueError, match="key_client"):
        build_app(settings, client, CONFIG)


def _cached_then_failing(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[StubIssuer, list[float], str]:
    issuer = StubIssuer()
    clock = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: clock[0])
    return issuer, clock, issuer.mint(exp=int(time.time()) + 100_000)


@pytest.mark.criterion("ticketscope--e6-s3--AC-6")
@pytest.mark.parametrize(
    ("fill_delay", "refresh_start", "refresh_delay", "expected"),
    [
        (0.0, 601.0, 0.0, 200),
        (0.0, 899.0, 0.0, 200),
        (0.0, 901.0, 0.0, 503),
        (0.0, 899.0, 2.0, 503),  # the failed refresh crosses the cutoff
        (4.0, 901.0, 0.0, 200),  # the cache was filled at 4s
    ],
    ids=["stale", "near-cutoff", "after-cutoff", "crosses-cutoff", "slow-fill"],
)
def test_a_cached_key_serves_a_failing_issuer_only_within_the_stale_grace(
    monkeypatch: pytest.MonkeyPatch,
    fill_delay: float,
    refresh_start: float,
    refresh_delay: float,
    expected: int,
) -> None:
    issuer, clock, token = _cached_then_failing(monkeypatch)
    handle = issuer.handle

    def delayed_issuer(request: httpx2.Request) -> httpx2.Response:
        if issuer.down:
            clock[0] += refresh_delay
        elif request.url.path == "/jwks":
            clock[0] += fill_delay
        return handle(request)

    monkeypatch.setattr(issuer, "handle", delayed_issuer)

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        codes = [(await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)).status_code]
        issuer.down = True
        clock[0] = refresh_start
        # the failing refresh, then again inside its cooldown
        for _ in range(2):
            response = await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)
            codes.append(response.status_code)
        return codes

    assert _run(scenario, issuer) == [200, expected, expected]
    assert issuer.requests.count(mcp_auth.DISCOVERY_PATH) == 2  # fill and one failed refresh
    assert len(API_CALLS) == (3 if expected == 200 else 1)


@pytest.mark.criterion("ticketscope--e6-s3--AC-6")
def test_an_uncached_kid_is_401_again_once_the_issuer_recovers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer, clock, token = _cached_then_failing(monkeypatch)
    stranger = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        async def call(bearer: str) -> int:
            return (await http.post("/mcp", headers=_bearer(bearer), json=SEARCH_CALL)).status_code

        codes = [await call(token)]
        issuer.down = True
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        codes.append(await call(token))  # the refresh fails, the stale key answers
        issuer.down = False
        clock[0] += mcp_auth.MIN_REFETCH_SECONDS + 1
        codes.append(await call(token))  # the refetch succeeds
        codes += [await call(stranger.mint()) for _ in range(2)]
        return codes

    assert _run(scenario, issuer) == [200, 200, 200, 401, 401]


@pytest.mark.criterion("ticketscope--e6-s3--AC-6")
@pytest.mark.parametrize(("elapsed", "expected"), [(700.0, 200), (901.0, 503)])
def test_a_cached_key_while_a_refresh_is_in_flight_is_bounded_by_the_grace(
    monkeypatch: pytest.MonkeyPatch, elapsed: float, expected: int
) -> None:
    issuer = StubIssuer()
    clock = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: clock[0])
    stall = asyncio.Event()

    async def handle(request: httpx2.Request) -> httpx2.Response:
        if stall.is_set():
            await asyncio.sleep(3600)
        return issuer.handle(request)

    async def main() -> str:
        cache = mcp_auth.KeyCache(
            ISSUER, httpx2.AsyncClient(transport=httpx2.MockTransport(handle))
        )
        await cache.get(issuer.current_kid)
        clock[0] += elapsed
        stall.set()
        refetch = asyncio.create_task(cache.get(issuer.current_kid))
        await asyncio.sleep(0)
        try:
            await asyncio.wait_for(cache.get(issuer.current_kid), timeout=1)
            outcome = "admitted"
        except mcp_auth.KeysUnavailableError:
            outcome = "refused"
        refetch.cancel()
        return outcome

    assert asyncio.run(main()) == ("admitted" if expected == 200 else "refused")


@pytest.mark.criterion("ticketscope--e6-s3--AC-6")
def test_an_uncached_kid_after_a_failed_refresh_is_503_not_401(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer, clock, token = _cached_then_failing(monkeypatch)
    stranger = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)
        issuer.down = True
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        codes = []
        for _ in range(2):  # the failing fetch, then the cooldown
            response = await http.post("/mcp", headers=_bearer(stranger.mint()), json=SEARCH_CALL)
            codes.append(response.status_code)
        return codes

    assert _run(scenario, issuer) == [503, 503]
    assert issuer.requests.count(mcp_auth.DISCOVERY_PATH) == 2


@pytest.mark.criterion("ticketscope--e6-s3--AC-6")
def test_an_uncached_kid_in_the_cooldown_of_a_fresh_cache_is_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer, _clock, token = _cached_then_failing(monkeypatch)
    stranger = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)
        issuer.down = True
        codes = []
        for _ in range(2):
            response = await http.post("/mcp", headers=_bearer(stranger.mint()), json=SEARCH_CALL)
            codes.append(response.status_code)
        return codes

    assert _run(scenario, issuer) == [503, 503]
    assert issuer.requests.count(mcp_auth.DISCOVERY_PATH) == 2


@pytest.mark.criterion("ticketscope--e6-s3--AC-7")
@pytest.mark.parametrize(
    "issuer",
    [
        "https://:8443",
        "https:///path",
        "https://auth stub.test",
        "https://999.999.999.999",
        "https://auth.stub.test:abc",
        "https://auth.stub.test:99999",
    ],
)
def test_main_refuses_a_malformed_issuer_host_or_port(
    monkeypatch: pytest.MonkeyPatch, issuer: str
) -> None:
    served = _main_env(monkeypatch, ENABLED="true", ISSUER=issuer, AUDIENCE=AUDIENCE)
    with pytest.raises(SystemExit):
        mcp_main.main()
    assert served == []


@pytest.mark.criterion("ticketscope--e6-s3--AC-7")
def test_discovery_and_jwks_share_one_timeout_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_auth, "FETCH_TIMEOUT_SECONDS", 0.3)
    issuer = StubIssuer()
    attempted = []

    async def slow(request: httpx2.Request) -> httpx2.Response:
        attempted.append(request.url.path)
        await asyncio.sleep(0.2)  # each hop is inside the budget, the two together are not
        return issuer.handle(request)

    async def main() -> float:
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(slow)) as http:
            cache = mcp_auth.KeyCache(ISSUER, http)
            started = time.monotonic()
            with pytest.raises(mcp_auth.KeysUnavailableError):
                await cache.get(issuer.current_kid)
        return time.monotonic() - started

    assert asyncio.run(main()) < 0.55
    assert attempted == [mcp_auth.DISCOVERY_PATH, "/jwks"]
    assert issuer.requests == [mcp_auth.DISCOVERY_PATH]


@pytest.mark.criterion("ticketscope--e6-s3--AC-1")
def test_a_private_jwks_entry_is_skipped() -> None:
    issuer = StubIssuer()
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    signing_key = issuer.private_key()
    issuer.extra_entries = [
        {**json.loads(RSAAlgorithm.to_jwk(private)), "kid": "priv", "use": "sig"},
        {**json.loads(RSAAlgorithm.to_jwk(signing_key.public_key())), "kid": "pub", "use": "sig"},
    ]

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        good_token = issuer.mint(kid="pub", key=signing_key)
        good = await http.post("/mcp", headers=_bearer(good_token), json=SEARCH_CALL)
        token = issuer.mint(kid="priv", key=private)
        priv = await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)
        return [good.status_code, priv.status_code]

    assert _run(scenario, issuer) == [200, 401]


@pytest.mark.criterion("ticketscope--e6-s2--AC-2")
def test_a_key_without_use_is_accepted() -> None:
    issuer = StubIssuer()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(RSAAlgorithm.to_jwk(key.public_key()))
    issuer.extra_entries = [{"kty": "RSA", "kid": "bad"}, {**jwk, "kid": "nouse"}]

    async def scenario(http: httpx2.AsyncClient) -> int:
        token = issuer.mint(kid="nouse", key=key)
        return (await http.post("/mcp", headers=_bearer(token), json=SEARCH_CALL)).status_code

    assert _run(scenario, issuer) == 200


@pytest.mark.criterion("ticketscope--e6-s2--AC-2")
def test_extra_spaces_after_the_bearer_scheme_are_accepted() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> int:
        headers = {**HEADERS, "authorization": f"Bearer   {issuer.mint()}"}
        return (await http.post("/mcp", headers=headers, json=SEARCH_CALL)).status_code

    assert _run(scenario, issuer) == 200

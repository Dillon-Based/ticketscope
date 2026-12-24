"""`mcp` as an OAuth 2.1 resource server, against a stub issuer (epic-mcp-oauth, story 2).

In process: the app on `ASGITransport`, the issuer and `/v1` on mock transports.
"""

import asyncio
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
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from tests.mcp import in_process, protocol
from tests.mcp.stub_issuer import AUDIENCE, ISSUER, StubIssuer, unsigned_token
from ticketscope.apiclient import ApiClient
from ticketscope.mcp import auth as mcp_auth
from ticketscope.mcp import main as mcp_main
from ticketscope.mcp.auth import AuthConfig
from ticketscope.mcp.server import build_app
from ticketscope.settings import Settings

HOST = "mcp.stub.test"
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


SEARCH_CALL = protocol.tool_call("search_similar_issues", {"query": "q"})
ISSUE_CALL = protocol.tool_call("get_issue", {"key": "MCL-6629"})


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
    return in_process.run(app, HOST, scenario)


def _bearer(token: str) -> str:
    return f"Bearer {token}"


async def _post(
    http: httpx2.AsyncClient,
    authorization: str | None = None,
    call: dict[str, Any] = SEARCH_CALL,
) -> httpx2.Response:
    """One tool call, with this `Authorization` header or none."""
    headers = dict(protocol.MCP_HEADERS)
    if authorization is not None:
        headers["authorization"] = authorization
    return await http.post("/mcp", headers=headers, json=call)


def _post_once(
    issuer: StubIssuer, authorization: str | None = None, auth: AuthConfig | None = CONFIG
) -> httpx2.Response:
    """`_post` as the only request to a fresh app."""

    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        return await _post(http, authorization)

    return _run(scenario, issuer, auth)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The key cache's clock, stopped at 0; a test moves it by setting `clock[0]`."""
    now = [0.0]
    monkeypatch.setattr(mcp_auth, "_now", lambda: now[0])
    return now


@pytest.mark.criterion("ticketscope--e6-s2--AC-1")
def test_a_call_without_a_token_is_401_naming_the_metadata_url() -> None:
    response = _post_once(StubIssuer())
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == f'Bearer resource_metadata="{METADATA_URL}"'
    assert "error=" not in response.headers["www-authenticate"]


@pytest.mark.criterion("ticketscope--e6-s2--AC-1", "ticketscope--e6-s3--AC-1")
@pytest.mark.parametrize("header", ["Bearer abc", "Bearer", "Bearer a b"])
def test_a_malformed_bearer_header_is_401_invalid_token(header: str) -> None:
    response = _post_once(StubIssuer(), header)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == (
        f'Bearer resource_metadata="{METADATA_URL}", error="invalid_token"'
    )
    assert response.content == b""
    assert API_CALLS == []


@pytest.mark.criterion("ticketscope--e6-s3--AC-1")
@pytest.mark.parametrize("header", ["Basic x", "abc"])
def test_a_non_bearer_header_gets_a_bare_challenge(header: str) -> None:
    response = _post_once(StubIssuer(), header)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == f'Bearer resource_metadata="{METADATA_URL}"'
    assert response.content == b""
    assert API_CALLS == []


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
        "alg_none": unsigned_token(
            {"iss": ISSUER, "aud": AUDIENCE, "exp": 4102444800}, issuer.current_kid
        ),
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
            name: await _post(http, _bearer(token)) for name, token in _bad_tokens(issuer).items()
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

    with caplog.at_level("INFO", logger="ticketscope.mcp.auth"):
        _post_once(issuer, _bearer(token))
    assert "reason=expired" in caplog.text
    assert token not in caplog.text


@pytest.mark.criterion("ticketscope--e6-s2--AC-2")
def test_a_valid_token_gets_the_same_bodies_as_auth_off() -> None:
    issuer = StubIssuer()

    async def bodies(http: httpx2.AsyncClient, authorization: str | None) -> list[dict[str, Any]]:
        calls = (SEARCH_CALL, ISSUE_CALL)
        return [protocol.result(await _post(http, authorization, call)) for call in calls]

    on = _run(lambda http: bodies(http, _bearer(issuer.mint())), issuer)
    off = _run(lambda http: bodies(http, None), issuer, auth=None)
    assert on == off
    assert on[0]["structuredContent"] == SEARCH_BODY
    assert on[1]["structuredContent"]["issue"]["key"] == "MCL-6629"


@pytest.mark.criterion("ticketscope--e6-s2--AC-2")
def test_an_audience_list_containing_the_resource_is_accepted() -> None:
    issuer = StubIssuer()
    token = issuer.mint(aud=["https://other.test", AUDIENCE])
    assert _post_once(issuer, _bearer(token)).status_code == 200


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
        call = await _post(http)
        return metadata.status_code, call.status_code

    issuer = StubIssuer()
    assert _run(scenario, issuer, auth=None) == (404, 200)
    assert issuer.requests == []


def test_a_key_issued_after_the_cache_fill_is_found_by_one_refetch(clock: list[float]) -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        first = await _post(http, _bearer(issuer.mint()))
        issuer.rotate()
        clock[0] += mcp_auth.MIN_REFETCH_SECONDS + 1
        second = await _post(http, _bearer(issuer.mint()))
        return [first.status_code, second.status_code]

    assert _run(scenario, issuer) == [200, 200]
    assert issuer.jwks_fetches == 2


@pytest.mark.criterion("ticketscope--e6-s3--AC-2")
def test_a_key_rotated_in_right_after_a_fill_is_admitted_by_one_refetch() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        first = await _post(http, _bearer(issuer.mint()))
        issuer.rotate()
        second = await _post(http, _bearer(issuer.mint()))
        return [first.status_code, second.status_code]

    assert _run(scenario, issuer) == [200, 200]
    assert issuer.jwks_fetches == 2


@pytest.mark.criterion("ticketscope--e6-s3--AC-2")
def test_unknown_kids_refetch_at_most_once_per_interval(clock: list[float]) -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        async def call() -> int:
            stranger = StubIssuer()  # a new `kid` and key each time
            response = await _post(http, _bearer(stranger.mint()))
            return response.status_code

        codes = [await call() for _ in range(5)]
        assert issuer.jwks_fetches == 2  # the fill, then one refetch
        clock[0] += mcp_auth.MIN_REFETCH_SECONDS + 1
        codes.append(await call())
        return codes

    assert _run(scenario, issuer) == [401] * 6
    assert issuer.jwks_fetches == 3


@pytest.mark.criterion("ticketscope--e6-s3--AC-2")
def test_a_failed_fetch_consumes_the_refetch_window(clock: list[float]) -> None:
    issuer = StubIssuer()
    issuer.down = True

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        codes = []
        for _ in range(3):
            response = await _post(http, _bearer(issuer.mint()))
            codes.append(response.status_code)
        assert len(issuer.requests) == 1
        clock[0] += mcp_auth.MIN_REFETCH_SECONDS + 1
        issuer.down = False
        response = await _post(http, _bearer(issuer.mint()))
        codes.append(response.status_code)
        return codes

    assert _run(scenario, issuer) == [503, 503, 503, 200]


def test_keys_are_cached_across_requests() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> None:
        for _ in range(4):
            await _post(http, _bearer(issuer.mint()))

    _run(scenario, issuer)
    assert issuer.jwks_fetches == 1


def test_keys_expire_after_their_lifetime(clock: list[float]) -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> None:
        await _post(http, _bearer(issuer.mint()))
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        await _post(http, _bearer(issuer.mint()))

    _run(scenario, issuer)
    assert issuer.jwks_fetches == 2


@pytest.mark.criterion("ticketscope--e6-s3--AC-2")
def test_a_key_rotated_in_right_after_an_expired_cache_refill_is_admitted(
    clock: list[float],
) -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        codes = [(await _post(http, _bearer(issuer.mint()))).status_code]
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        old = await _post(http, _bearer(issuer.mint()))
        assert issuer.jwks_fetches == 2  # the refill
        issuer.rotate()
        new = await _post(http, _bearer(issuer.mint()))
        return [*codes, old.status_code, new.status_code]

    assert _run(scenario, issuer) == [200, 200, 200]
    assert issuer.jwks_fetches == 3


@pytest.mark.criterion("ticketscope--e6-s3--AC-3")
def test_an_unreachable_issuer_with_no_cached_keys_is_503_without_a_challenge() -> None:
    issuer = StubIssuer()
    issuer.down = True
    response = _post_once(issuer, _bearer(issuer.mint()))
    assert response.status_code == 503
    assert "www-authenticate" not in response.headers


@pytest.mark.criterion("ticketscope--e6-s3--AC-3")
def test_an_unreachable_issuer_refuses_both_calls_and_healthz_stays_up() -> None:
    issuer = StubIssuer()
    issuer.down = True

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        tokenless = await _post(http)
        with_token = await _post(http, _bearer(issuer.mint()))
        before = len(issuer.requests)
        health = await http.get("/healthz")
        assert len(issuer.requests) == before
        return [tokenless.status_code, with_token.status_code, health.status_code]

    assert _run(scenario, issuer) == [401, 503, 200]
    assert API_CALLS == []


def test_cached_keys_still_serve_when_the_issuer_goes_down(clock: list[float]) -> None:
    issuer = StubIssuer()
    token = issuer.mint()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        first = await _post(http, _bearer(token))
        issuer.down = True
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        before = len(issuer.requests)
        second = await _post(http, _bearer(token))
        assert len(issuer.requests) > before  # the refetch was tried, and failed
        return [first.status_code, second.status_code]

    assert _run(scenario, issuer) == [200, 200]


@pytest.mark.criterion("ticketscope--e6-s3--AC-1")
def test_two_authorization_headers_are_400_invalid_request() -> None:
    issuer = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> httpx2.Response:
        headers = [(k, v) for k, v in protocol.MCP_HEADERS.items()]
        headers += [("authorization", _bearer(issuer.mint()))] * 2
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
    assert _post_once(issuer, _bearer(issuer.mint())).status_code == 503
    assert issuer.jwks_fetches == 0


def test_a_trailing_slash_on_the_discovery_issuer_is_ignored() -> None:
    issuer = StubIssuer()
    issuer.discovery = _discovery(issuer=ISSUER + "/")
    assert _post_once(issuer, _bearer(issuer.mint())).status_code == 200


def test_an_http_jwks_uri_is_allowed_under_an_http_issuer() -> None:
    issuer = StubIssuer(issuer="http://auth.stub.test")
    config = AuthConfig(issuer=issuer.issuer, audience=AUDIENCE)
    assert _post_once(issuer, _bearer(issuer.mint()), auth=config).status_code == 200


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
    assert _post_once(issuer, _bearer(issuer.mint())).status_code == 200


def test_a_key_for_encryption_is_skipped() -> None:
    issuer = StubIssuer()
    enc_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(RSAAlgorithm.to_jwk(enc_key.public_key()))
    issuer.extra_entries = [{**jwk, "kid": "enc", "use": "enc"}]

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        sig = await _post(http, _bearer(issuer.mint()))
        token = issuer.mint(kid="enc", key=enc_key)
        enc = await _post(http, _bearer(token))
        return [sig.status_code, enc.status_code]

    assert _run(scenario, issuer) == [200, 401]


def test_a_jwks_with_no_usable_key_is_503() -> None:
    issuer = StubIssuer()
    issuer._keys.clear()
    issuer.extra_entries = [{"kty": "RSA", "kid": "bad", "use": "sig", "n": "!!", "e": "AQAB"}]
    token = issuer.mint(kid="bad", key=rsa.generate_private_key(65537, 2048))
    assert _post_once(issuer, _bearer(token)).status_code == 503


@pytest.fixture(scope="module")
def exporter() -> Iterator[InMemorySpanExporter]:
    with in_process.span_exporter() as memory:
        yield memory


@pytest.mark.criterion("ticketscope--e6-s3--AC-4")
def test_logs_and_spans_never_carry_a_token_header_or_key(
    caplog: pytest.LogCaptureFixture, exporter: InMemorySpanExporter
) -> None:
    issuer = StubIssuer()
    good = issuer.mint()
    bad = issuer.mint(exp=1)
    exporter.clear()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        refused = await _post(http, _bearer(bad))
        admitted = await _post(http, _bearer(good))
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
    assert _post_once(issuer, f"bearer {issuer.mint()}").status_code == 200


def test_the_no_token_refusal_is_logged_as_no_token(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level("INFO", logger="ticketscope.mcp.auth"):
        _post_once(StubIssuer())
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
    assert _post_once(issuer, _bearer(token)).status_code == 200


def test_a_cached_kid_does_not_wait_behind_a_stalled_refetch(clock: list[float]) -> None:
    issuer = StubIssuer()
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


def _outliving_the_cache(issuer: StubIssuer) -> str:
    """A token still valid after the cached keys are not."""
    return issuer.mint(exp=int(time.time()) + 100_000)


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
    clock: list[float],
    fill_delay: float,
    refresh_start: float,
    refresh_delay: float,
    expected: int,
) -> None:
    issuer = StubIssuer()
    token = _outliving_the_cache(issuer)
    handle = issuer.handle

    def delayed_issuer(request: httpx2.Request) -> httpx2.Response:
        if issuer.down:
            clock[0] += refresh_delay
        elif request.url.path == "/jwks":
            clock[0] += fill_delay
        return handle(request)

    monkeypatch.setattr(issuer, "handle", delayed_issuer)

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        codes = [(await _post(http, _bearer(token))).status_code]
        issuer.down = True
        clock[0] = refresh_start
        # the failing refresh, then again inside its cooldown
        for _ in range(2):
            response = await _post(http, _bearer(token))
            codes.append(response.status_code)
        return codes

    assert _run(scenario, issuer) == [200, expected, expected]
    assert issuer.requests.count(mcp_auth.DISCOVERY_PATH) == 2  # fill and one failed refresh
    assert len(API_CALLS) == (3 if expected == 200 else 1)


@pytest.mark.criterion("ticketscope--e6-s3--AC-6")
def test_an_uncached_kid_is_401_again_once_the_issuer_recovers(clock: list[float]) -> None:
    issuer = StubIssuer()
    token = _outliving_the_cache(issuer)
    stranger = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        async def call(bearer: str) -> int:
            return (await _post(http, _bearer(bearer))).status_code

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
    clock: list[float], elapsed: float, expected: int
) -> None:
    issuer = StubIssuer()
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
def test_an_uncached_kid_after_a_failed_refresh_is_503_not_401(clock: list[float]) -> None:
    issuer = StubIssuer()
    token = _outliving_the_cache(issuer)
    stranger = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        await _post(http, _bearer(token))
        issuer.down = True
        clock[0] += mcp_auth.KEY_LIFETIME_SECONDS + 1
        codes = []
        for _ in range(2):  # the failing fetch, then the cooldown
            response = await _post(http, _bearer(stranger.mint()))
            codes.append(response.status_code)
        return codes

    assert _run(scenario, issuer) == [503, 503]
    assert issuer.requests.count(mcp_auth.DISCOVERY_PATH) == 2


@pytest.mark.criterion("ticketscope--e6-s3--AC-6")
@pytest.mark.usefixtures("clock")
def test_an_uncached_kid_in_the_cooldown_of_a_fresh_cache_is_503() -> None:
    issuer = StubIssuer()
    token = _outliving_the_cache(issuer)
    stranger = StubIssuer()

    async def scenario(http: httpx2.AsyncClient) -> list[int]:
        await _post(http, _bearer(token))
        issuer.down = True
        codes = []
        for _ in range(2):
            response = await _post(http, _bearer(stranger.mint()))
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
        good = await _post(http, _bearer(good_token))
        token = issuer.mint(kid="priv", key=private)
        priv = await _post(http, _bearer(token))
        return [good.status_code, priv.status_code]

    assert _run(scenario, issuer) == [200, 401]


@pytest.mark.criterion("ticketscope--e6-s2--AC-2")
def test_a_key_without_use_is_accepted() -> None:
    issuer = StubIssuer()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(RSAAlgorithm.to_jwk(key.public_key()))
    issuer.extra_entries = [{"kty": "RSA", "kid": "bad"}, {**jwk, "kid": "nouse"}]
    token = issuer.mint(kid="nouse", key=key)
    assert _post_once(issuer, _bearer(token)).status_code == 200


@pytest.mark.criterion("ticketscope--e6-s2--AC-2")
def test_extra_spaces_after_the_bearer_scheme_are_accepted() -> None:
    issuer = StubIssuer()
    assert _post_once(issuer, f"Bearer   {issuer.mint()}").status_code == 200

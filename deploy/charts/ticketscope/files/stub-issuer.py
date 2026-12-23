"""A stub OAuth authorisation server for the kind integrated check. Test only.

It publishes a discovery document and a JWKS for one in-memory RSA key, and mints a token
for the configured audience at GET /mint. A query parameter of /mint overrides the claim it
names (`?exp=1`) and an empty one drops it (`?exp=`), so a check can get a bad token with a
good signature. The imitated claims are the ones the AuthKit spike recorded. The key lives in
memory and dies with the pod; nothing here is a secret worth keeping and nothing is stored.
"""

import base64
import json
import os
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

ISSUER = os.environ["STUB_ISSUER_URL"]
AUDIENCE = os.environ["STUB_AUDIENCE"]
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
KID = uuid.uuid4().hex[:8]


def _b64(number: int) -> str:
    raw = number.to_bytes((number.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _jwks() -> dict:
    numbers = KEY.public_key().public_numbers()
    entry = {"kty": "RSA", "kid": KID, "use": "sig", "alg": "RS256"}
    return {"keys": [{**entry, "n": _b64(numbers.n), "e": _b64(numbers.e)}]}


def _mint(query: str) -> str:
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + 300,
        "auth_time": now,
        "jti": uuid.uuid4().hex,
        "sid": uuid.uuid4().hex,
        "scope": "email offline_access openid profile",
        "client_id": "https://client.stub.test/client.json",
    }
    for name, value in parse_qsl(query, keep_blank_values=True):
        if value == "":
            claims.pop(name, None)
        else:
            claims[name] = int(value) if name == "exp" else value
    return jwt.encode(claims, KEY, "RS256", {"kid": KID})


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path, _, query = self.path.partition("?")
        if path == "/.well-known/oauth-authorization-server":
            body = {"issuer": ISSUER, "jwks_uri": f"{ISSUER}/jwks"}
        elif path == "/jwks":
            body = _jwks()
        elif path == "/mint":
            body = {"access_token": _mint(query)}
        elif path == "/healthz":
            body = {"status": "ok"}
        else:
            self.send_error(404)
            return
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: object) -> None:
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()

import logging
import string

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.generator import generate
from app.main import create_app

HTTPS = {"X-Forwarded-Proto": "https"}


def make_client(rate_limit=1000, secure=True):
    app = create_app(Settings(behind_tls_proxy=True, rate_limit=rate_limit))
    return TestClient(app, headers=HTTPS if secure else {}, follow_redirects=False)


def test_two_calls_differ():
    c = make_client()
    assert c.get("/password").json()["password"] != c.get("/password").json()["password"]


def test_default_length_and_shape():
    body = make_client().get("/password").json()
    assert body["length"] == 16 and len(body["password"]) == 16
    assert body["classes"] == ["lower", "upper", "digit", "symbol"]


def test_headers_on_password_response():
    r = make_client().get("/password", headers={"Accept-Encoding": "gzip, br"})
    assert r.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
    assert r.headers["cache-control"] == "no-store, no-cache, must-revalidate, private, no-transform"
    assert r.headers["pragma"] == "no-cache"
    assert "content-encoding" not in r.headers


def test_hsts_on_health():
    r = make_client().get("/health")
    assert r.json() == {"status": "ok"}
    assert "strict-transport-security" in r.headers


def test_plain_http_is_redirected():
    r = make_client(secure=False).get("/password?length=20")
    assert r.status_code == 301 and r.headers["location"].startswith("https://")


@pytest.mark.parametrize("value", ["7", "129", "abc", "", "-10", "+10", "1e1", "10.5", " 10", "０９"])
def test_bad_length(value):
    r = make_client().get("/password", params={"length": value})
    assert r.status_code == 400 and r.json()["error"] == "INVALID_LENGTH"
    assert r.headers["cache-control"].startswith("no-store")


@pytest.mark.parametrize("query", ["symbols=maybe", "foo=1", "length=10&length=11"])
def test_other_bad_parameters(query):
    r = make_client().get("/password?" + query)
    assert r.status_code == 400 and r.json()["error"] == "INVALID_PARAMETER"


def test_disabled_classes_never_appear():
    c = make_client()
    banned = string.ascii_uppercase + string.digits
    for _ in range(200):
        body = c.get("/password?length=12&uppercase=false&digits=false").json()
        assert not set(body["password"]) & set(banned)
        assert body["classes"] == ["lower", "symbol"]


def test_lowercase_optional():
    c = make_client()
    for _ in range(200):
        body = c.get("/password?length=12&lowercase=false").json()
        assert not set(body["password"]) & set(string.ascii_lowercase)
        assert body["classes"] == ["upper", "digit", "symbol"]


def test_single_class_only():
    c = make_client()
    cases = [
        ("lowercase=false&uppercase=false&symbols=false", ["digit"], string.digits),
        ("lowercase=false&digits=false&symbols=false", ["upper"], string.ascii_uppercase),
        ("uppercase=false&digits=false&symbols=false", ["lower"], string.ascii_lowercase),
        ("lowercase=false&uppercase=false&digits=false", ["symbol"], "!@#$%^&*()-_=+[]{};:,.?"),
    ]
    for query, expected_classes, allowed_chars in cases:
        body = c.get("/password?length=16&" + query).json()
        assert body["classes"] == expected_classes
        assert set(body["password"]).issubset(set(allowed_chars))


def test_all_classes_disabled_rejected():
    r = make_client().get("/password?lowercase=false&uppercase=false&digits=false&symbols=false")
    assert r.status_code == 400 and r.json()["error"] == "INVALID_PARAMETER"
    assert r.headers["cache-control"].startswith("no-store")
    with pytest.raises(ValueError):
        generate(16, lowercase=False, uppercase=False, digits=False, symbols=False)


def test_every_enabled_class_present_at_minimum_length():
    c = make_client()
    for _ in range(200):
        pw = c.get("/password?length=8").json()["password"]
        assert any(x.islower() for x in pw) and any(x.isupper() for x in pw)
        assert any(x.isdigit() for x in pw) and any(x in string.punctuation for x in pw)


def test_rate_limit():
    c = make_client(rate_limit=30)
    assert all(c.get("/password").status_code == 200 for _ in range(30))
    r = c.get("/password")
    assert r.status_code == 429 and r.json()["error"] == "RATE_LIMITED"
    assert r.json()["message"] == "30 requests per minute"
    assert r.headers["cache-control"].startswith("no-store")


def test_unknown_path_json():
    assert make_client().get("/nope").json()["error"] == "NOT_FOUND"


def test_password_never_logged(caplog):
    caplog.set_level(logging.DEBUG)
    c = make_client()
    pws = [c.get("/password?length=24").json()["password"] for _ in range(20)]
    ours = "\n".join(r.getMessage() for r in caplog.records if r.name == "hashi.access")
    assert "GET /password 200" in ours           # logging is on...
    assert "length=" not in ours                 # ...query string stripped
    assert not any(pw in caplog.text for pw in pws)  # no password in ANY log record


def test_refuses_to_start_without_tls():
    with pytest.raises(RuntimeError):
        with TestClient(create_app(Settings())):
            pass

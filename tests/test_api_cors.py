"""CORS — 환경 변수에 적은 주소에서만 켜지고, 비어 있으면 꺼진다."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.cors import add_cors, cors_origins

ORIGIN = "http://localhost:8081"


def make_app(origins):
    app = FastAPI()

    @app.get("/ping")
    def ping() -> dict:
        return {"ok": True}

    add_cors(app, origins)
    return TestClient(app)


def test_allowed_origin_gets_preflight_and_exposed_headers():
    client = make_app([ORIGIN])
    r = client.options(
        "/ping",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == ORIGIN
    r = client.get("/ping", headers={"Origin": ORIGIN})
    assert r.headers["access-control-allow-origin"] == ORIGIN
    # 웹에서 소리 길이 헤더를 읽으려면 열어 둬야 한다
    exposed = r.headers["access-control-expose-headers"]
    assert "x-duration-ms" in exposed and "x-synth-ms" in exposed


def test_other_origin_is_not_allowed():
    client = make_app([ORIGIN])
    r = client.get("/ping", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_off_by_default():
    client = make_app([])
    r = client.get("/ping", headers={"Origin": ORIGIN})
    assert "access-control-allow-origin" not in r.headers


def test_origins_come_from_env(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    assert cors_origins() == []
    monkeypatch.setenv("CORS_ORIGINS", f" {ORIGIN} , https://a.example ,, ")
    assert cors_origins() == [ORIGIN, "https://a.example"]

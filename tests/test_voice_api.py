"""음성 API 경로 — 약속(4-2) 변경 전 초안 시험."""

from fastapi.testclient import TestClient

import api.voice as api_voice
from api.main import app
from voice.fake import FakeStt, make_wav
from voice.service import load_voice_config

CFG = load_voice_config("config/voice.yaml")
SPEECH = make_wav([(800, 0), (500, 8000), (700, 0), (500, 8000)])

client = TestClient(app)


def test_api_transcribe_and_synthesize(monkeypatch):
    monkeypatch.setattr(api_voice.voice, "_stt", FakeStt(["등본이요"]))
    r = client.post(
        "/voice/transcribe?session_id=s1&npc_output_end=1000&record_start=1500",
        content=SPEECH,
        headers={"content-type": "audio/wav"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["action"] == "send" and body["metrics"]["voiced"] is True
    assert body["metrics"]["response_latency_ms"] > 500  # 500 + 앞 무음
    r = client.post(
        "/voice/synthesize", json={"text": "몇 통 필요하세요?", "speed": 0.8}
    )
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    assert int(r.headers["x-duration-ms"]) >= 300 and r.content[:4] == b"RIFF"
    assert int(r.headers["x-synth-ms"]) >= 0  # 합성 시간 (지연 측정용)


def test_api_errors():
    big = b"0" * (CFG.limits.max_audio_bytes + 1)
    assert client.post("/voice/transcribe", content=big).json() == {
        "detail": "audio_too_large"
    }
    assert client.post("/voice/synthesize", json={"text": ""}).status_code == 422
    assert (
        client.post("/voice/synthesize", json={"text": "네", "speed": 9}).status_code
        == 422
    )
    long = {"text": "가" * 300}
    assert client.post("/voice/synthesize", json=long).json() == {
        "detail": "text_too_long"
    }


def test_lab_page_is_dev_only(monkeypatch):
    monkeypatch.delenv("VOICE_LAB", raising=False)
    assert client.get("/voice/lab").status_code == 404
    monkeypatch.setenv("VOICE_LAB", "1")
    r = client.get("/voice/lab")
    assert r.status_code == 200 and "음성 엔진 시험 화면" in r.text
    assert "/voice/transcribe" in r.text and "/voice/synthesize" in r.text
    assert "innerHTML" not in r.text  # 서버가 준 글자를 HTML로 넣지 않는다

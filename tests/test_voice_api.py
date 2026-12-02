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
    monkeypatch.setattr(api_voice.get_voice(), "_stt", FakeStt(["등본이요"]))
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


def test_bad_voice_config_only_turns_off_voice_routes(monkeypatch):
    """음성 설정이 잘못돼도 글자 대화(/health · /scenarios)는 그대로, 음성 경로만 503."""
    monkeypatch.setattr(api_voice, "_engine", None)
    monkeypatch.setenv("VOICE_STT_PROVIDER", "nope")
    r = client.post("/voice/transcribe", content=SPEECH)
    assert (r.status_code, r.json()) == (503, {"detail": "voice_unavailable"})
    r = client.post("/voice/synthesize", json={"text": "네"})
    assert (r.status_code, r.json()) == (503, {"detail": "voice_unavailable"})
    assert client.get("/health").status_code == 200
    assert client.get("/scenarios").status_code == 200
    monkeypatch.delenv("VOICE_STT_PROVIDER")  # 고치면 다시 켜지 않아도 된다
    assert client.post("/voice/synthesize", json={"text": "네"}).status_code == 200


def test_server_starts_even_with_bad_voice_config():
    """가져오기만 해도 음성 엔진을 만들지 않는다: 잘못된 설정으로도 api.main이 켜진다."""
    import os
    import subprocess
    import sys

    env = {
        **os.environ,
        "VOICE_STT_PROVIDER": "nope",
        "DATABASE_URL": "sqlite://",
    }
    done = subprocess.run(
        [sys.executable, "-c", "import api.main"],
        env=env,
        capture_output=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr.decode()[-500:]

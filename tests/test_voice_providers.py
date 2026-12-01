"""실제 호출 없이 확인한다 — Whisper는 가짜 모델, Google은 로컬 가짜 서버."""

import base64
import json
import pathlib
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest
import yaml

from voice.contract import SttError, TtsError, VoiceConfigError
from voice.fake import make_wav
from voice.google_tts import GoogleTts
from voice.whisper import WhisperConfig, WhisperStt

CFG = WhisperConfig(
    **yaml.safe_load(
        (
            pathlib.Path(__file__).resolve().parent.parent / "config/voice.yaml"
        ).read_text(encoding="utf-8")
    )["whisper"]
)
KEY = "AIza-SECRET-KEY"


def seg(text, logprob=-0.2, no_speech=0.01):
    return SimpleNamespace(text=text, avg_logprob=logprob, no_speech_prob=no_speech)


class FakeModel:
    def __init__(self, segments=(), error=None):
        self.segments, self.error, self.calls = list(segments), error, []

    def transcribe(self, audio, **kw):
        self.calls.append(kw)
        if self.error:
            raise self.error
        return iter(self.segments), SimpleNamespace()


def test_whisper_joins_segments_and_scores_confidence():
    m = FakeModel([seg(" 등본 떼러"), seg("왔어요 ")])
    t = WhisperStt(CFG, model=m).transcribe(make_wav([(300, 8000)]), "audio/wav")
    assert t.text == "등본 떼러 왔어요"
    assert 0.8 < t.confidence < 0.82  # exp(-0.2)
    assert m.calls[0]["language"] == "ko"
    assert m.calls[0]["condition_on_previous_text"] is False


def test_whisper_drops_silence_hallucination():
    m = FakeModel([seg("시청해 주셔서 감사합니다", logprob=-1.4, no_speech=0.9)])
    t = WhisperStt(CFG, model=m).transcribe(b"x", "audio/wav")
    assert (t.text, t.confidence) == ("", None)
    # 확신이 낮아도 소리가 있었다면(무음 확률 낮음) 남긴다
    m = FakeModel([seg("음 네", logprob=-1.4, no_speech=0.1)])
    assert WhisperStt(CFG, model=m).transcribe(b"x", "audio/wav").text == "음 네"


def test_whisper_errors_become_stt_error():
    with pytest.raises(SttError):
        WhisperStt(CFG, model=FakeModel(error=RuntimeError("boom"))).transcribe(
            b"x", "audio/wav"
        )


class FakeGoogle:
    def __init__(self):
        self.requests, self.status = [], 200
        outer = self
        wav = make_wav([(500, 3000)])

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                n = int(self.headers.get("content-length", 0))
                outer.requests.append(
                    {
                        "headers": {k.lower(): v for k, v in self.headers.items()},
                        "path": self.path,
                        "body": json.loads(self.rfile.read(n)),
                    }
                )
                self.send_response(outer.status)
                self.end_headers()
                if outer.status == 200:
                    audio = base64.b64encode(wav).decode()
                    self.wfile.write(json.dumps({"audioContent": audio}).encode())

            def log_message(self, *a): ...

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1/text:synthesize"

    def close(self):
        self.server.shutdown()


@pytest.fixture
def google():
    g = FakeGoogle()
    yield g
    g.close()


def test_google_request_and_response(google):
    out = GoogleTts(KEY, endpoint=google.url).synthesize("안녕하세요", speed=0.8)
    assert out.mime_type == "audio/wav" and out.duration_ms == pytest.approx(500, abs=5)
    r = google.requests[0]
    assert r["headers"]["x-goog-api-key"] == KEY
    assert KEY not in r["path"]  # 주소에 키가 남지 않는다
    assert r["body"]["input"]["text"] == "안녕하세요"
    assert r["body"]["audioConfig"]["speakingRate"] == 0.8
    assert r["body"]["voice"]["languageCode"] == "ko-KR"


def test_google_errors_do_not_leak_key(google):
    google.status = 403
    with pytest.raises(TtsError) as e:
        GoogleTts(KEY, endpoint=google.url).synthesize("x")
    assert KEY not in str(e.value) and "403" in str(e.value)
    with pytest.raises(TtsError) as e:
        GoogleTts(KEY, endpoint="http://127.0.0.1:1/x", timeout=1).synthesize("x")
    assert KEY not in str(e.value)


def test_google_requires_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_TTS_API_KEY", raising=False)
    with pytest.raises(VoiceConfigError):
        GoogleTts()

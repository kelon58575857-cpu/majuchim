import httpx
import pytest

from voice.contract import SttError, VoiceConfigError
from voice.service import build_voice_engine
from voice.soundmind_stt import SoundmindStt, parse_response


def make(handler, **kw):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return SoundmindStt(api_key="sk_test.secret", client=client, **kw)


def test_parse_response_text_and_confidence_average():
    body = {
        "text": " 등본 떼러 왔어요 ",
        "segments": [
            {"confidence": 0.9},
            {"confidence": 0.0},  # 값 없음으로 본다
            {"confidence": 0.7},
        ],
    }
    text, conf = parse_response(body)
    assert text == "등본 떼러 왔어요" and conf == pytest.approx(0.8)
    assert parse_response({"text": "네", "segments": []}) == ("네", None)
    assert parse_response({}) == ("", None)


def test_transcribe_sends_wav_with_bearer_and_language():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"] = str(req.url)
        seen["auth"] = req.headers["authorization"]
        seen["body"] = req.content
        return httpx.Response(200, json={"text": "안녕하세요", "segments": []})

    t = make(handler, base_url="https://example.test:9000/").transcribe(
        b"RIFFdata", "audio/wav"
    )
    assert t.text == "안녕하세요"
    assert seen["url"].startswith("https://example.test:9000/runtime/v1/luxops/stt")
    assert "language=ko" in seen["url"]
    assert seen["auth"] == "Bearer sk_test.secret"
    assert b'name="file"' in seen["body"] and b"RIFFdata" in seen["body"]


def test_http_error_hides_key():
    def handler(req):
        return httpx.Response(422, json={"detail": "bad"})

    with pytest.raises(SttError) as e:
        make(handler).transcribe(b"x", "audio/wav")
    assert "422" in str(e.value) and "sk_test" not in str(e.value)


def test_network_error_is_stt_error():
    def handler(req):
        raise httpx.ConnectError("boom")

    with pytest.raises(SttError, match="ConnectError"):
        make(handler).transcribe(b"x", "audio/wav")


def test_requires_key(monkeypatch):
    monkeypatch.delenv("SOUNDMIND_STT_API_KEY", raising=False)
    with pytest.raises(VoiceConfigError, match="SOUNDMIND_STT_API_KEY"):
        SoundmindStt()


def test_provider_selectable(monkeypatch):
    monkeypatch.setenv("VOICE_STT_PROVIDER", "soundmind")
    monkeypatch.setenv("SOUNDMIND_STT_API_KEY", "sk_test.secret")
    engine = build_voice_engine()
    assert engine is not None


def vendor_client(handler, **kw):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return SoundmindStt(
        api_key="key1", client=client, poll_interval=0, poll_timeout=1, **kw
    )


def test_vendor_mode_submits_then_polls_until_completed():
    calls = {"polls": 0}
    done = {
        "status": "completed",
        "result": {
            "results": [
                {
                    "text": "주민등록등본 떼러 왔어요.",
                    "segments": [{"confidence": 0.95}],
                }
            ]
        },
    }

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers["x-api-key"] == "key1"
        if req.method == "POST":
            assert str(req.url) == "https://work.soundmind.life:9010/v1/transcribe"
            assert b'name="files"' in req.content and b"language" in req.content
            return httpx.Response(200, json={"job_id": "j1", "status": "queued"})
        assert str(req.url).endswith("/v1/jobs/j1/result")
        calls["polls"] += 1
        if calls["polls"] < 3:
            return httpx.Response(202, json={"status": "processing"})
        return httpx.Response(200, json=done)

    t = vendor_client(handler).transcribe(b"RIFFdata", "audio/wav")
    assert t.text == "주민등록등본 떼러 왔어요." and t.confidence == pytest.approx(0.95)
    assert calls["polls"] == 3


def test_vendor_mode_failed_job_and_timeout():
    def failed(req):
        if req.method == "POST":
            return httpx.Response(200, json={"job_id": "j1"})
        return httpx.Response(200, json={"status": "failed"})

    with pytest.raises(SttError, match="failed"):
        vendor_client(failed).transcribe(b"x", "audio/wav")

    def stuck(req):
        if req.method == "POST":
            return httpx.Response(200, json={"job_id": "j1"})
        return httpx.Response(202, json={"status": "processing"})

    with pytest.raises(SttError, match="시간 초과"):
        vendor_client(stuck).transcribe(b"x", "audio/wav")


def test_vendor_mode_http_error_hides_key():
    def handler(req):
        return httpx.Response(401, json={"detail": "bad"})

    with pytest.raises(SttError) as e:
        vendor_client(handler).transcribe(b"x", "audio/wav")
    assert "401" in str(e.value) and "key1" not in str(e.value)

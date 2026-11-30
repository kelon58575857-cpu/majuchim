import pytest

from voice import gtts_tts
from voice.contract import SttError, TtsError, VoiceConfigError
from voice.google_stt import GoogleStt, join_results
from voice.service import build_voice_engine


class Alt:
    def __init__(self, t, c):
        self.transcript, self.confidence = t, c


class Res:
    def __init__(self, *alts):
        self.alternatives = list(alts)


class Resp:
    def __init__(self, *results):
        self.results = list(results)


def test_join_results_concatenates_and_averages():
    text, conf = join_results(
        Resp(
            Res(Alt("등본", 0.9)),
            Res(),
            Res(Alt(" 떼러 왔어요 ", 0.7)),
            Res(Alt("", 0.1)),
        )
    )
    assert text == "등본 떼러 왔어요" and conf == pytest.approx(0.8)
    assert join_results(Resp(Res(Alt("네", 0.0)))) == (
        "네",
        None,
    )  # 0.0은 값 없음으로 본다
    assert join_results(Resp()) == ("", None)


def test_google_stt_wraps_errors_without_details():
    pytest.importorskip("google.cloud.speech_v2")

    class Boom:
        def recognize(self, request):
            raise RuntimeError("secret detail")

    with pytest.raises(SttError) as e:
        GoogleStt(client=Boom(), project_id="p").transcribe(b"x", "audio/wav")
    assert "secret" not in str(e.value)


def test_google_stt_transcribes_with_fake_client():
    pytest.importorskip("google.cloud.speech_v2")

    class Fake:
        def recognize(self, request):
            assert request.recognizer.endswith(
                "/recognizers/_"
            ) and request.config.language_codes == ["ko-KR"]
            return Resp(Res(Alt("안녕하세요", 0.95)))

    t = GoogleStt(client=Fake(), project_id="p").transcribe(b"x", "audio/wav")
    assert t.text == "안녕하세요" and t.confidence == pytest.approx(0.95)


def test_google_stt_needs_key_path(monkeypatch):
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    with pytest.raises(VoiceConfigError):
        GoogleStt()


def test_gtts_returns_mp3_and_maps_errors(monkeypatch):
    import sys
    import types

    calls = {}

    class FakeGTTS:
        def __init__(self, text, lang="ko", slow=False):
            calls.update(text=text, lang=lang, slow=slow)

        def write_to_fp(self, fp):
            fp.write(b"ID3mp3")

    monkeypatch.setitem(sys.modules, "gtts", types.SimpleNamespace(gTTS=FakeGTTS))
    out = gtts_tts.GttsTts().synthesize("안녕하세요", speed=0.5)
    assert (
        out.mime_type == "audio/mpeg"
        and out.audio == b"ID3mp3"
        and out.duration_ms is None
    )
    assert calls == {"text": "안녕하세요", "lang": "ko", "slow": True}

    class Bad(FakeGTTS):
        def write_to_fp(self, fp):
            raise OSError("net")

    monkeypatch.setitem(sys.modules, "gtts", types.SimpleNamespace(gTTS=Bad))
    with pytest.raises(TtsError):
        gtts_tts.GttsTts().synthesize("x")


def test_providers_are_selectable(monkeypatch):
    monkeypatch.setenv("VOICE_STT_PROVIDER", "fake")
    monkeypatch.setenv("VOICE_TTS_PROVIDER", "gtts")
    assert build_voice_engine()._tts.name.startswith("gtts")

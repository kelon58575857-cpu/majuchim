import pytest

from voice.contract import VoiceConfigError
from voice.denoise import DenoisingStt
from voice.fake import FakeStt, FakeTts, make_wav
from voice.service import VoiceEngine, load_voice_config

CFG = load_voice_config("config/voice.yaml")
SPEECH = make_wav([(1000, 0), (600, 8000), (800, 0), (600, 8000)])


class Spy:
    name = "spy"

    def __init__(self):
        self.got = None

    def transcribe(self, audio, mime_type, language="ko"):
        self.got = audio
        return FakeStt(["네"]).transcribe(audio, mime_type)


def test_stt_gets_denoised_audio_but_metrics_use_original():
    spy = Spy()
    cleaned = make_wav([(300, 0)])  # 눈에 띄게 다른 오디오
    e = VoiceEngine(DenoisingStt(spy, fn=lambda a: cleaned), FakeTts(), CFG)
    h = e.listen(SPEECH, "audio/wav")
    assert spy.got == cleaned  # 인식은 잡음제거본으로
    assert h.metrics.voiced and h.metrics.speech_span_ms > 1500  # 지표는 원본 기준


def test_denoise_failure_falls_back_to_original():
    spy = Spy()

    def boom(_):
        raise VoiceConfigError("noisereduce가 없습니다")

    assert DenoisingStt(spy, fn=boom).transcribe(SPEECH, "audio/wav").text == "네"
    assert spy.got == SPEECH


def test_non_wav_is_passed_through():
    spy = Spy()
    DenoisingStt(spy, fn=lambda a: b"x").transcribe(b"not wav", "audio/webm")
    assert spy.got == b"not wav"


def test_real_noisereduce_runs():
    pytest.importorskip("noisereduce")
    from voice.denoise import denoise_wav

    out = denoise_wav(SPEECH)
    assert out[:4] == b"RIFF" and len(out) > 1000

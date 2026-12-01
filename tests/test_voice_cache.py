"""합성 음성 저장소(캐시)."""

from voice.cache import CachedTts
from voice.fake import FakeTts


class CountingTts(FakeTts):
    name = "counting"

    def __init__(self):
        self.calls = 0

    def synthesize(self, text, voice=None, speed=1.0):
        self.calls += 1
        return super().synthesize(text, voice, speed)


def test_cache_synthesizes_once_per_line_voice_and_speed(tmp_path):
    inner = CountingTts()
    tts = CachedTts(inner, str(tmp_path))
    a = tts.synthesize("어떤 일로 오셨어요?")
    b = tts.synthesize("어떤 일로 오셨어요?")
    assert a == b and inner.calls == 1 and tts.hits == 1
    tts.synthesize("어떤 일로 오셨어요?", speed=0.8)  # 속도가 다르면 따로 저장
    assert inner.calls == 2
    assert tts.prewarm(["어떤 일로 오셨어요?", "신분증 보여주시겠어요?"] * 2) == 1
    # 새 객체여도 디스크에서 읽는다
    again = CachedTts(CountingTts(), str(tmp_path))
    again.synthesize("신분증 보여주시겠어요?")
    assert again.hits == 1 and again.misses == 0


def test_cache_key_changes_with_default_voice_env(tmp_path, monkeypatch):
    cache = CachedTts(FakeTts(), str(tmp_path))
    monkeypatch.setenv("VOICE_TTS_VOICE", "ko-KR-Neural2-A")
    a = cache._key("안녕하세요", None, 1.0)
    monkeypatch.setenv("VOICE_TTS_VOICE", "ko-KR-Neural2-B")
    assert cache._key("안녕하세요", None, 1.0) != a

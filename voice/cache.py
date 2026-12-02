"""고정 대사는 한 번만 합성해 디스크에 저장한다 — 재생 지연과 호출 비용을 줄인다."""

import hashlib
import json
import os
import pathlib

from voice.contract import SpeechAudio, TtsEngine


class CachedTts:
    def __init__(self, inner: TtsEngine, directory: str):
        self._inner, self._dir = inner, pathlib.Path(directory)
        self.name = f"{inner.name}+cache"
        self.hits = self.misses = 0

    def _key(self, text: str, voice: str | None, speed: float) -> pathlib.Path:
        # voice가 비면 제공사 기본 음성을 쓰므로, 환경 변수 음성도 키에 넣는다 (바꾸면 옛 음성이 재생되지 않게)
        voice = voice or os.environ.get("VOICE_TTS_VOICE")
        raw = json.dumps([self._inner.name, voice, speed, text], ensure_ascii=False)
        return self._dir / hashlib.sha256(raw.encode()).hexdigest()[:32]

    def synthesize(
        self, text: str, voice: str | None = None, speed: float = 1.0
    ) -> SpeechAudio:
        base = self._key(text, voice, speed)
        meta, audio = base.with_suffix(".json"), base.with_suffix(".audio")
        if meta.exists() and audio.exists():
            self.hits += 1
            m = json.loads(meta.read_text())
            return SpeechAudio(
                audio=audio.read_bytes(),
                mime_type=m["mime_type"],
                duration_ms=m["duration_ms"],
            )
        self.misses += 1
        out = self._inner.synthesize(text, voice=voice, speed=speed)
        self._dir.mkdir(parents=True, exist_ok=True)
        audio.write_bytes(out.audio)
        meta.write_text(
            json.dumps({"mime_type": out.mime_type, "duration_ms": out.duration_ms})
        )
        return out

    def prewarm(
        self, texts: list[str], voice: str | None = None, speed: float = 1.0
    ) -> int:
        """아직 없는 대사만 합성한다. 새로 만든 개수를 돌려준다."""
        before = self.misses
        for t in dict.fromkeys(texts):
            self.synthesize(t, voice=voice, speed=speed)
        return self.misses - before

"""음성 엔진 점검 도구.
  uv run python voice_cli.py stt 녹음.wav        # 글자 + 발화 지표
  uv run python voice_cli.py tts "안녕하세요" 출력.wav [--speed 0.8]
  uv run python voice_cli.py bench 녹음폴더          # 폴더의 *.wav로 변환 지연 · 지표 요약
  uv run python voice_cli.py prewarm scenarios       # 시나리오의 fallback_text를 미리 합성해 저장
VOICE_STT_PROVIDER · VOICE_TTS_PROVIDER 환경 변수가 필요하다(기본 fake).
"""

import argparse
import json
import pathlib
import statistics
import sys
import time

import yaml

from voice import build_voice_engine
from voice.cache import CachedTts
from voice.contract import VoiceError


def bench(eng, folder: pathlib.Path) -> None:
    files = sorted(folder.glob("*.wav"))
    if not files:
        print("*.wav 파일이 없습니다")
        return
    lat, rates, voiced = [], [], 0
    for f in files:
        h = eng.listen(f.read_bytes(), "audio/wav")
        lat.append(h.stt_latency_ms)
        m = h.metrics
        if m and m.voiced:
            voiced += 1
            if m.speech_rate:
                rates.append(m.speech_rate)
    lat.sort()
    p95 = lat[min(len(lat) - 1, int(len(lat) * 0.95))]
    print(f"파일 {len(files)}개 · 말소리 있음 {voiced}개")
    print(
        f"변환 지연 ms — 평균 {statistics.mean(lat):.0f} · 중앙 {statistics.median(lat):.0f} · 95% {p95} · 최대 {lat[-1]}"
    )
    if rates:
        print(
            f"발화 속도(음절/초) — 평균 {statistics.mean(rates):.2f} · 최소 {min(rates):.2f} · 최대 {max(rates):.2f}"
        )


def fallback_texts(node) -> list[str]:
    """시나리오 YAML 안의 fallback_text를 모두 모은다 (시나리오 구조를 몰라도 되게 재귀 탐색)."""
    if isinstance(node, dict):
        found = [
            v for k, v in node.items() if k == "fallback_text" and isinstance(v, str)
        ]
        return found + [t for v in node.values() for t in fallback_texts(v)]
    if isinstance(node, list):
        return [t for v in node for t in fallback_texts(v)]
    return []


def prewarm(eng, folder: pathlib.Path, speed: float) -> None:
    texts = [
        t
        for f in sorted(folder.glob("*.yaml"))
        if not f.name.startswith("_")
        for t in fallback_texts(yaml.safe_load(f.read_text(encoding="utf-8")))
    ]
    tts = eng._tts
    if not isinstance(tts, CachedTts):
        print("캐시가 꺼져 있습니다 (가짜 TTS이거나 VOICE_TTS_CACHE_DIR이 비어 있음)")
        return
    made = tts.prewarm(texts, speed=speed)
    print(f"대사 {len(set(texts))}개 중 새로 합성 {made}개")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("stt")
    s.add_argument("wav")
    t = sub.add_parser("tts")
    t.add_argument("text")
    t.add_argument("out")
    t.add_argument("--speed", type=float, default=1.0)
    b = sub.add_parser("bench")
    b.add_argument("folder")
    w = sub.add_parser("prewarm")
    w.add_argument("scenarios_dir")
    w.add_argument("--speed", type=float, default=1.0)
    args = ap.parse_args(argv)
    try:
        eng = build_voice_engine()
        if args.cmd == "bench":
            bench(eng, pathlib.Path(args.folder))
        elif args.cmd == "prewarm":
            prewarm(eng, pathlib.Path(args.scenarios_dir), args.speed)
        elif args.cmd == "stt":
            h = eng.listen(pathlib.Path(args.wav).read_bytes(), "audio/wav")
            print(json.dumps(h.model_dump(), ensure_ascii=False, indent=2))
        else:
            t0 = time.monotonic()
            out = eng.speak(args.text, speed=args.speed)
            pathlib.Path(args.out).write_bytes(out.audio)
            ms = int((time.monotonic() - t0) * 1000)
            print(f"{args.out} 저장 · 소리 길이 {out.duration_ms}ms · 합성 {ms}ms")
    except VoiceError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

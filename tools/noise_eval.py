"""소음 환경에서 잡음제거가 글자 인식에 도움이 되는지 재는 도구 (수업 W10: SNR 합성 + 글자 오류율).

사용 (깨끗한 16kHz WAV와 정답 문장이 필요하다):
  uv sync --extra audio --extra voice
  VOICE_STT_PROVIDER=whisper uv run python -m tools.noise_eval --in clean.wav --ref "등본 떼러 왔어요" --snr 20,10,5,0

주의: 문장 1개·1회 측정은 결론을 낼 수 없다. 실제 사람 목소리 여러 문장으로 반복해서 봐야 한다.
소음은 흰 잡음이라 실제 현장 소음(웅성거림, 차 소리)과 다르다.
"""

import argparse
import random

from voice.audio import read_wav
from voice.denoise import DenoisingStt, denoise_wav
from voice.fake import RATE
from voice.service import build_voice_engine


def add_noise(samples: list[int], snr_db: float, seed: int = 42) -> list[int]:
    """목표 SNR(dB)이 되도록 흰 잡음을 더한다. SNR = 10·log10(신호 전력 / 잡음 전력)."""
    power = sum(x * x for x in samples) / max(1, len(samples))
    sigma = (power / (10 ** (snr_db / 10))) ** 0.5
    rng = random.Random(seed)
    return [max(-32768, min(32767, int(x + rng.gauss(0, sigma)))) for x in samples]


def pcm_wav(samples: list[int], rate: int = RATE) -> bytes:
    import io
    import wave

    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(
            b"".join(int(x).to_bytes(2, "little", signed=True) for x in samples)
        )
    return buf.getvalue()


def cer(ref: str, hyp: str) -> float:
    """글자 오류율 = 편집거리 / 정답 글자 수."""
    ref, hyp = ref.strip(), hyp.strip()
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, a in enumerate(ref, 1):
        cur = [i]
        for j, b in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a != b)))
        prev = cur
    return prev[-1] / len(ref)


def evaluate(stt, clean_wav: bytes, ref: str, snrs: list[float]) -> list[dict]:
    """조건별로 (잡음제거 끔 / 켬) 글자 오류율을 잰다. stt는 transcribe(wav, mime)를 가진 엔진."""
    samples, rate = read_wav(clean_wav)
    cases = [("원본", clean_wav)] + [
        (f"SNR {s:g}dB", pcm_wav(add_noise(samples, s), rate)) for s in snrs
    ]
    rows = []
    for label, wav in cases:
        raw = stt.transcribe(wav, "audio/wav").text
        den = stt.transcribe(denoise_wav(wav), "audio/wav").text
        rows.append(
            {
                "조건": label,
                "끔": cer(ref, raw),
                "켬": cer(ref, den),
                "끔_인식": raw,
                "켬_인식": den,
            }
        )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--ref", required=True, help="정답 문장")
    ap.add_argument("--snr", default="20,10,5,0")
    a = ap.parse_args()
    engine = build_voice_engine()
    stt = (
        engine._stt._inner if isinstance(engine._stt, DenoisingStt) else engine._stt
    )  # 평가는 직접 제어한다
    with open(a.inp, "rb") as f:
        wav = f.read()
    print(f"엔진: {stt.name}  (문장 1개·1회 측정 — 결론 내리지 말 것)")
    print(f"{'조건':<10}{'끔 CER':>8}{'켬 CER':>8}  인식(끔 → 켬)")
    for r in evaluate(stt, wav, a.ref, [float(x) for x in a.snr.split(",")]):
        print(
            f"{r['조건']:<10}{r['끔']:>8.2f}{r['켬']:>8.2f}  {r['끔_인식']} → {r['켬_인식']}"
        )


if __name__ == "__main__":
    main()

"""음성 경로 — 얇은 층. 오디오 ↔ 글자 변환만 하고, 대화 진행은 /sessions 경로가 맡는다.
앱 순서: /voice/transcribe → (글자 확인·수정) → /sessions/{id}/turns → /voice/synthesize.
※ plan.md 4-2 약속에 없는 경로다. 병합 전에 8장 절차(contract 이슈)를 거친다.
"""

import os
import pathlib
import time

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from voice import HeardUtterance, build_voice_engine
from voice.contract import LimitExceeded, SttError, TtsError

LAB_PAGE = pathlib.Path(__file__).resolve().parent.parent / "tools" / "voice_lab.html"
router = APIRouter(prefix="/voice")
voice = build_voice_engine()


class SynthesizeRequest(BaseModel):
    text: str = Field(min_length=1)
    speed: float = Field(default=1.0, ge=0.25, le=4.0)
    voice: str | None = None


@router.post("/transcribe")
async def transcribe(
    request: Request,
    session_id: str | None = None,
    npc_output_end: int | None = None,
    record_start: int | None = None,
) -> HeardUtterance:
    """본문은 녹음 파일 그대로(Content-Type에 형식). 시각은 앱의 Date.now()(ms)."""
    audio = await request.body()
    mime = request.headers.get("content-type", "audio/wav")
    try:
        # STT는 몇 초 걸릴 수 있어 별도 스레드에서 돌린다 (안 그러면 그동안 서버 전체가 멈춘다)
        return await run_in_threadpool(
            voice.listen, audio, mime, npc_output_end=npc_output_end,
            record_start=record_start, session_id=session_id,
        )  # fmt: skip
    except LimitExceeded:
        raise HTTPException(status_code=413, detail="audio_too_large")
    except SttError:
        raise HTTPException(status_code=502, detail="stt_failed")


@router.post("/synthesize")
def synthesize(req: SynthesizeRequest) -> Response:
    t0 = time.monotonic()
    try:
        out = voice.speak(req.text, voice=req.voice, speed=req.speed)
    except LimitExceeded:
        raise HTTPException(status_code=413, detail="text_too_long")
    except TtsError:
        raise HTTPException(status_code=502, detail="tts_failed")
    return Response(
        content=out.audio,
        media_type=out.mime_type,
        headers={
            "x-duration-ms": str(out.duration_ms or ""),
            "x-synth-ms": str(
                int((time.monotonic() - t0) * 1000)
            ),  # 합성에 걸린 시간 (지연 측정용)
        },
    )


@router.get("/lab", include_in_schema=False)
def lab() -> HTMLResponse:
    """개발용 시험 화면. VOICE_LAB=1일 때만 연다 (운영에서는 404)."""
    if os.environ.get("VOICE_LAB") != "1":
        raise HTTPException(status_code=404, detail="not_found")
    return HTMLResponse(LAB_PAGE.read_text(encoding="utf-8"))

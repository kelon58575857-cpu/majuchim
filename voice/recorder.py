"""음성 입력 기록. 대화 엔진의 turn_event와 별도 표(voice_event)에 둔다.
오디오는 저장하지 않는다 (글자와 지표만). 세션 안 순서는 session_id + created_at으로 맞춘다.
"""

import datetime as dt
import json
import logging
import os
from typing import TYPE_CHECKING

from sqlalchemy import JSON, Column, DateTime
from sqlalchemy.pool import StaticPool
from sqlmodel import Field, Session, SQLModel, create_engine

if TYPE_CHECKING:
    from voice.service import HeardUtterance

DEFAULT_DATABASE_URL = "sqlite:///./majuchim.db"
logger = logging.getLogger(__name__)


class VoiceEvent(SQLModel, table=True):
    __tablename__ = "voice_event"

    id: int | None = Field(default=None, primary_key=True)
    session_id: str | None = None
    stt_provider: str
    text: str
    confidence: float | None = None
    action: str  # send | retry
    reason: str | None = None
    stt_latency_ms: int
    metrics_error: str | None = None
    recording_ms: int | None = None
    voiced: bool | None = None
    leading_silence_ms: int | None = None
    response_latency_ms: int | None = None
    speech_rate: float | None = None
    articulation_rate: float | None = None
    pause_count: int | None = None
    total_pause_ms: int | None = None
    longest_pause_ms: int | None = None
    syllable_count: int | None = None
    filler_count: int | None = None
    flags: list[str] = Field(sa_column=Column(JSON, nullable=False))
    created_at: dt.datetime = Field(
        default_factory=lambda: dt.datetime.now(dt.UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


def make_voice_db(url: str | None = None):
    url = url or os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL
    kwargs: dict = {
        "json_serializer": lambda obj: json.dumps(obj, ensure_ascii=False),
        # 저장 오류 메시지에 이용자 발화 같은 값을 싣지 않는다 (오류는 로그에 남는다)
        "hide_parameters": True,
    }
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
    db = create_engine(url, **kwargs)
    SQLModel.metadata.create_all(db, tables=[VoiceEvent.__table__])
    return db


class VoiceRecorder:
    def __init__(self, db):
        self._db = db

    def record(self, session_id: str | None, stt_provider: str, h: "HeardUtterance"):
        """기록 실패가 대화를 막지 않게 삼킨다 (엔진 기록기와 같은 규칙, P5)."""
        m = h.metrics
        try:
            ev = VoiceEvent(
                session_id=session_id,
                stt_provider=stt_provider,
                text=h.text,
                confidence=h.confidence,
                action=h.action,
                reason=h.reason,
                stt_latency_ms=h.stt_latency_ms,
                metrics_error=h.metrics_error,
                recording_ms=m.recording_ms if m else None,
                voiced=m.voiced if m else None,
                leading_silence_ms=m.leading_silence_ms if m else None,
                response_latency_ms=m.response_latency_ms if m else None,
                speech_rate=m.speech_rate if m else None,
                articulation_rate=m.articulation_rate if m else None,
                pause_count=m.pause_count if m else None,
                total_pause_ms=m.total_pause_ms if m else None,
                longest_pause_ms=m.longest_pause_ms if m else None,
                syllable_count=m.syllable_count if m else None,
                filler_count=m.filler_count if m else None,
                flags=m.flags if m else [],
            )
            with Session(self._db) as s:
                s.add(ev)
                s.commit()
        except Exception:
            logger.exception("음성 기록 저장 실패 — 대화는 계속한다")

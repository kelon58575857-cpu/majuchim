"""음성 입력 기록. 대화 엔진의 turn_event와 별도 표(voice_event)에 둔다.
오디오는 저장하지 않는다 (글자와 지표만). 세션 안 순서는 session_id + created_at으로 맞춘다.
"""

import datetime as dt
import json
import logging
import os
from typing import TYPE_CHECKING

import sqlalchemy as sa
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
    # 위기 발화 감지 라벨(self_harm, abuse). 감지·보관만 한다 — 이용자에게 보이지 않고(P6) 활용은 추후 결정
    alerts: list[str] = Field(
        default_factory=list, sa_column=Column(JSON, nullable=False)
    )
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
    _check_voice_table(db)
    SQLModel.metadata.create_all(db, tables=[VoiceEvent.__table__])
    return db


class OutdatedVoiceTable(RuntimeError):
    """voice_event 표에 칸이 빠져 있는데 표를 옮겨 보관할 수 없을 때 (서버 DB)."""


def _check_voice_table(db) -> None:
    """예전 모양의 voice_event 표가 있으면 칸이 빠진 채로 시작하지 않는다.

    create_all은 이미 있는 표에 새 칸을 붙이지 않아서, 그대로 두면 저장이 매번 실패해 기록이 0줄이 된다.
    대화 기록(turn_event 등)과 **같은 DB 파일**을 쓰므로 engine/db.py처럼 파일 전체를 옮기지 않고,
    voice_event 표만 이름을 바꿔 보관한 뒤 새로 만든다 (지우지 않는다). 서버 DB는 표를 옮기지 않고 멈춘다.
    """
    inspector = sa.inspect(db)
    if not inspector.has_table(VoiceEvent.__tablename__):
        return
    have = {c["name"] for c in inspector.get_columns(VoiceEvent.__tablename__)}
    missing = [c.name for c in VoiceEvent.__table__.columns if c.name not in have]
    if not missing:
        return
    if db.dialect.name != "sqlite":
        raise OutdatedVoiceTable(
            f"voice_event 표에 칸이 없다: {', '.join(missing)}. 예전 구조의 표다."
            " 서버 DB는 자동으로 옮기지 않는다 (기록 구조 변경은 plan.md 8장 절차)."
        )
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%d%H%M%S")
    old = f"voice_event_old_{stamp}"
    with db.begin() as conn:
        conn.execute(sa.text(f"ALTER TABLE voice_event RENAME TO {old}"))
    logger.warning(
        "예전 구조의 voice_event 표(빠진 칸: %s)를 %s로 옮겨 보관하고 새로 만든다",
        ", ".join(missing),
        old,
    )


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
                alerts=list(h.alerts),
            )
            with Session(self._db) as s:
                s.add(ev)
                s.commit()
        except Exception:
            logger.exception("음성 기록 저장 실패 — 대화는 계속한다")

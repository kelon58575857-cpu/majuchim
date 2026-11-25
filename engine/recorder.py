"""기록기 — 턴 하나를 turn_event에 저장한다 (plan.md 4-6).
힌트 단계 저장소 — 참여자 · 시나리오 · 질문(장면 의도)별 힌트 단계를 저장하고 불러온다 (plan.md 4-8).

기록 · 단계 저장에 실패해도 대화는 계속된다. 오류는 로그에만 남긴다.
"""

import datetime as dt
import logging
from typing import Protocol

from pydantic import BaseModel
from sqlmodel import Session, select

from engine.db import HintProgressRow, TurnEvent

logger = logging.getLogger(__name__)


class Recorder(Protocol):
    def record(self, event: TurnEvent) -> None: ...


class SqlRecorder:
    def __init__(self, db_engine) -> None:
        self._db = db_engine

    def record(self, event: TurnEvent) -> None:
        try:
            with Session(self._db) as session:
                session.add(event)
                session.commit()
        except Exception:
            logger.exception("기록 저장 실패 — 대화는 계속한다")


class HintProgress(BaseModel):
    """질문(장면 의도) 하나에 대한 힌트 단계 (plan.md 4-4 · 4-8)."""

    hint_stage: int  # 0 = 힌트 없음, 힌트 개수 = 모범 문장
    correct_streak: int  # 지금 단계에서 연속으로 통과한 횟수


class ProgressStore(Protocol):
    def load(
        self, participant_code: str, scenario_id: str
    ) -> dict[str, HintProgress]: ...

    def save(
        self,
        participant_code: str,
        scenario_id: str,
        question_key: str,
        progress: HintProgress,
    ) -> None: ...


class SqlProgressStore:
    def __init__(self, db_engine) -> None:
        self._db = db_engine

    def load(self, participant_code: str, scenario_id: str) -> dict[str, HintProgress]:
        """참여자 · 시나리오의 질문별 힌트 단계. 없으면 빈 dict."""
        with Session(self._db) as session:
            rows = session.exec(
                select(HintProgressRow).where(
                    HintProgressRow.participant_code == participant_code,
                    HintProgressRow.scenario_id == scenario_id,
                )
            )
            return {
                row.question_key: HintProgress(
                    hint_stage=row.hint_stage, correct_streak=row.correct_streak
                )
                for row in rows
            }

    def save(
        self,
        participant_code: str,
        scenario_id: str,
        question_key: str,
        progress: HintProgress,
    ) -> None:
        with Session(self._db) as session:
            key = (participant_code, scenario_id, question_key)
            row = session.get(HintProgressRow, key)
            if row is None:
                row = HintProgressRow(
                    participant_code=participant_code,
                    scenario_id=scenario_id,
                    question_key=question_key,
                    hint_stage=progress.hint_stage,
                    correct_streak=progress.correct_streak,
                )
            else:
                row.hint_stage = progress.hint_stage
                row.correct_streak = progress.correct_streak
                row.updated_at = dt.datetime.now(dt.UTC)
            session.add(row)
            session.commit()

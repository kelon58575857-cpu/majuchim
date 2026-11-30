"""기록기 — 턴 하나를 turn_event에 저장한다 (plan.md 4-6).
힌트 단계 선택 저장소 — 참여자 · 시나리오별로 이용자가 고른 힌트 단계를 저장하고 불러온다 (plan.md 4-8).

기록 · 단계 저장에 실패해도 대화는 계속된다. 오류는 로그에만 남긴다.
"""

import datetime as dt
import logging
from typing import Protocol

from sqlmodel import Session

from engine.db import HintChoiceRow, TurnEvent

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


class ChoiceStore(Protocol):
    def load(self, participant_code: str, scenario_id: str) -> int | None: ...

    def save(
        self, participant_code: str, scenario_id: str, hint_stage: int
    ) -> None: ...


class SqlChoiceStore:
    def __init__(self, db_engine) -> None:
        self._db = db_engine

    def load(self, participant_code: str, scenario_id: str) -> int | None:
        """고른 힌트 단계. 고른 적이 없으면 None."""
        with Session(self._db) as session:
            row = session.get(HintChoiceRow, (participant_code, scenario_id))
            return None if row is None else row.hint_stage

    def save(self, participant_code: str, scenario_id: str, hint_stage: int) -> None:
        with Session(self._db) as session:
            row = session.get(HintChoiceRow, (participant_code, scenario_id))
            if row is None:
                row = HintChoiceRow(
                    participant_code=participant_code,
                    scenario_id=scenario_id,
                    hint_stage=hint_stage,
                )
            else:
                row.hint_stage = hint_stage
                row.updated_at = dt.datetime.now(dt.UTC)
            session.add(row)
            session.commit()

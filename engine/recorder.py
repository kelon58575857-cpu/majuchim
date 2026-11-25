"""기록기 — 턴 하나를 turn_event에 저장한다 (plan.md 4-6).

기록 저장에 실패해도 대화는 계속된다. 오류는 로그에만 남긴다.
"""

import logging
from typing import Protocol

from sqlmodel import Session

from engine.db import TurnEvent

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

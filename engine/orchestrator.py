"""대화 진행 관리 — plan.md 4-4 동작 규칙의 뼈대 이어보기용 최소판.

채점은 규칙 채점기(scoring/rule.py). 직원 대사는 항상 fallback_text (AI 대사 · 안전장치 · 기록은 이후 작업).
"""

import logging
import uuid
from dataclasses import dataclass

from engine.contract import (
    ClientTimestamps,
    ScenarioInfo,
    ScenarioNotFound,
    SessionFinished,
    SessionNotFound,
    StartResult,
    TurnResult,
)
from engine.scenario import Scenario
from engine.scoring.base import Scorer
from engine.scoring.rule import RuleScorer

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Question:
    """현재 질문 — 장면의 기본 질문 또는 돌발질문 하나 (plan.md 4-4)."""

    intent: str
    required_slots: list[str]
    hints: list[str]
    fallback_text: str


@dataclass
class _Session:
    scenario: Scenario
    node_id: str
    phase: str = "main"  # main | curveball
    curveball_index: int = 0
    retry_count: int = 0
    hint_level: int = 0
    finished: bool = False


class Orchestrator:
    def __init__(
        self,
        scenarios: dict[str, Scenario],
        scorer: Scorer | None = None,
    ) -> None:
        self._scenarios = scenarios
        self._scorer: Scorer = scorer if scorer is not None else RuleScorer()
        self._sessions: dict[str, _Session] = {}

    def list_scenarios(self) -> list[ScenarioInfo]:
        """plan.md 4-4: `_`로 시작하는 시나리오는 뺀다 (start는 허용). scenario_id 오름차순."""
        return [
            ScenarioInfo(scenario_id=sid, title=sc.title)
            for sid, sc in sorted(self._scenarios.items())
            if not sid.startswith("_")
        ]

    def start(
        self, scenario_id: str, participant_code: str | None = None
    ) -> StartResult:
        scenario = self._scenarios.get(scenario_id)
        if scenario is None:
            raise ScenarioNotFound(scenario_id)
        session = _Session(scenario=scenario, node_id=scenario.start)
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = session
        npc_text, used_fallback = self._say(
            session, is_retry=False, last_user_text=None
        )
        return StartResult(
            session_id=session_id,
            node_id=session.node_id,
            npc_text=npc_text,
            used_fallback=used_fallback,
        )

    def turn(
        self, session_id: str, user_text: str, client_ts: ClientTimestamps | None = None
    ) -> TurnResult:
        session = self._sessions.get(session_id)
        if session is None:
            raise SessionNotFound(session_id)
        if session.finished:
            raise SessionFinished(session_id)

        question = self._question(session)
        # plan.md 4-4: 빈 발화·공백만 있는 발화는 채점하지 않고 실패로 본다
        result = self._scorer.score(
            question.required_slots, session.scenario.slots, user_text
        )
        passed = bool(user_text.strip()) and result.passed
        hint: str | None = None

        if passed:
            session.retry_count = 0
            session.hint_level = 0
            self._advance(session)
        else:
            session.retry_count += 1
            # 임시 (12장 Q3): 힌트를 다 쓰면 마지막 힌트를 반복
            session.hint_level = min(session.retry_count, len(question.hints))
            if session.hint_level > 0:
                hint = question.hints[session.hint_level - 1]

        npc_text, used_fallback = self._say(
            session, is_retry=not passed, last_user_text=user_text
        )
        return TurnResult(
            node_id=session.node_id,
            npc_text=npc_text,
            passed=passed,
            hint=hint,
            retry_count=session.retry_count,
            finished=session.finished,
            used_fallback=used_fallback,
        )

    def _say(
        self, session: _Session, is_retry: bool, last_user_text: str | None
    ) -> tuple[str, bool]:
        """(직원 대사, 미리 쓴 대사를 썼는가)를 돌려준다. 임시: AI 대사 생성 전이라 항상 미리 쓴 대사."""
        return self._question(session).fallback_text, True

    def _question(self, session: _Session) -> Question:
        node = session.scenario.nodes[session.node_id]
        if session.phase == "curveball" and node.curveball is not None:
            item = node.curveball.items[session.curveball_index]
            return Question(
                item.intent, item.required_slots, item.hints, item.fallback_text
            )
        return Question(
            node.npc_intent, node.required_slots, node.hints, node.fallback_text
        )

    def _advance(self, session: _Session) -> None:
        node = session.scenario.nodes[session.node_id]
        items = node.curveball.items if node.curveball else []
        if session.phase == "main" and items:
            session.phase = "curveball"
            session.curveball_index = 0
        elif session.phase == "curveball" and session.curveball_index + 1 < len(items):
            session.curveball_index += 1
        else:
            session.node_id = node.next or session.node_id
            session.phase = "main"
            session.curveball_index = 0
            session.finished = session.scenario.nodes[session.node_id].terminal

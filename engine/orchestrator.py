"""대화 진행 관리 — plan.md 4-4 동작 규칙.

채점은 규칙 채점기(scoring/rule.py). 직원 대사는 AI 생성기가 있으면 AI, 없으면 fallback_text.
힌트 단계는 첫 연습에서 모범 문장, 그 뒤로는 이용자가 고른 단계로 고정한다 (ADR-004).
"""

import logging
import time
import uuid
from dataclasses import dataclass
from typing import NamedTuple

from engine.contract import (
    HINT_BLANK,
    HINT_KEYWORD,
    HINT_MODEL,
    HINT_NONE,
    ClientTimestamps,
    ScenarioInfo,
    ScenarioNotFound,
    SessionFinished,
    SessionNotFound,
    StartResult,
    TurnResult,
)
from engine.db import TurnEvent
from engine.npc.generator import NpcGenerator
from engine.recorder import ChoiceStore, Recorder
from engine.scenario import Hints, Scenario
from engine.scoring.base import Scorer
from engine.scoring.rule import RuleScorer

logger = logging.getLogger(__name__)

HINT_STAGES = (HINT_NONE, HINT_KEYWORD, HINT_BLANK, HINT_MODEL)


@dataclass(frozen=True)
class Question:
    """현재 질문 — 장면의 기본 질문 또는 돌발질문 하나 (plan.md 4-4)."""

    key: str  # 장면 의도(질문)를 가리키는 키 — 기본 질문은 node_id, 돌발질문은 node_id#번호
    intent: str
    required_slots: list[str]
    hints: Hints | None  # 종료 장면에는 없다
    fallback_text: str


class Said(NamedTuple):
    """직원이 한 말과 그 출처 (기록용)."""

    text: str
    used_fallback: bool
    prompt_version: str  # 미리 쓴 대사만 썼으면 fallback
    model_name: str  # LLM 미사용 시 none


@dataclass
class _Session:
    scenario: Scenario
    scenario_id: str
    node_id: str
    participant_code: str | None = None
    turn_index: int = 0
    phase: str = "main"  # main | curveball
    curveball_index: int = 0
    retry_count: int = 0
    hint_stage: int = HINT_MODEL  # 이번 연습 동안 고정 (4-4)
    finished: bool = False


class Orchestrator:
    def __init__(
        self,
        scenarios: dict[str, Scenario],
        scorer: Scorer | None = None,
        recorder: Recorder | None = None,
        npc_generator: NpcGenerator | None = None,
        choice_store: ChoiceStore | None = None,
    ) -> None:
        self._scenarios = scenarios
        self._scorer: Scorer = scorer if scorer is not None else RuleScorer()
        self._recorder = recorder
        self._npc = npc_generator
        self._choices = choice_store
        self._sessions: dict[str, _Session] = {}

    def list_scenarios(self) -> list[ScenarioInfo]:
        """plan.md 4-4: `_`로 시작하는 시나리오는 뺀다 (start는 허용). scenario_id 오름차순."""
        return [
            ScenarioInfo(scenario_id=sid, title=sc.title)
            for sid, sc in sorted(self._scenarios.items())
            if not sid.startswith("_")
        ]

    def start(
        self,
        scenario_id: str,
        participant_code: str | None = None,
        hint_choice: int | None = None,
    ) -> StartResult:
        if hint_choice is not None and hint_choice not in HINT_STAGES:
            raise ValueError(f"hint_choice는 0~3이어야 한다: {hint_choice}")
        scenario = self._scenarios.get(scenario_id)
        if scenario is None:
            raise ScenarioNotFound(scenario_id)
        session = _Session(
            scenario=scenario,
            scenario_id=scenario_id,
            node_id=scenario.start,
            participant_code=participant_code,
            hint_stage=self._stage_for(participant_code, scenario_id, hint_choice),
        )
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = session
        said = self._say(session, is_retry=False, last_user_text=None)
        # start는 기록을 남기지 않는다. 기록은 사용자 발화가 있는 turn부터 (plan.md 4-4)
        return StartResult(
            session_id=session_id,
            node_id=session.node_id,
            npc_text=said.text,
            hint=self._hint(session),
            hint_stage=session.hint_stage,
            used_fallback=said.used_fallback,
        )

    def turn(
        self, session_id: str, user_text: str, client_ts: ClientTimestamps | None = None
    ) -> TurnResult:
        session = self._sessions.get(session_id)
        if session is None:
            raise SessionNotFound(session_id)
        if session.finished:
            raise SessionFinished(session_id)

        started = time.monotonic()
        question = self._question(session)
        graded_node_id = session.node_id  # 기록의 node_id는 채점한 장면
        curveball_intent = question.intent if session.phase == "curveball" else None
        # plan.md 4-4: 빈 발화·공백만 있는 발화는 채점하지 않고 실패로 본다
        result = self._scorer.score(
            question.required_slots, session.scenario.slots, user_text
        )
        passed = bool(user_text.strip()) and result.passed
        if passed:
            session.retry_count = 0
            self._advance(session)
        else:
            # 실패해도 힌트 단계는 바꾸지 않는다 (이용자가 고른 단계로 고정, 4-4)
            session.retry_count += 1

        hint = self._hint(session)
        said = self._say(session, is_retry=not passed, last_user_text=user_text)
        self._record(
            session,
            TurnEvent(
                session_id=session_id,
                participant_code=session.participant_code,
                turn_index=session.turn_index,
                scenario_id=session.scenario_id,
                scenario_version=session.scenario.version,
                node_id=graded_node_id,
                curveball_intent=curveball_intent,
                user_text=user_text,
                npc_text=said.text,
                used_fallback=said.used_fallback,
                passed=passed,
                filled_slots=result.filled_slots if user_text.strip() else [],
                scorer_used=self._scorer.name,
                # 기록의 hint_level은 사용자가 이번에 답할 때 보고 있던 힌트 단계 (plan.md 4-6)
                hint_level=session.hint_stage,
                retry_count=session.retry_count,
                client_npc_output_end=client_ts.npc_output_end if client_ts else None,
                client_user_input_start=client_ts.user_input_start
                if client_ts
                else None,
                prompt_version=said.prompt_version,
                model_name=said.model_name,
                latency_ms=int((time.monotonic() - started) * 1000),
            ),
        )
        return TurnResult(
            node_id=session.node_id,
            npc_text=said.text,
            passed=passed,
            hint=hint,
            retry_count=session.retry_count,
            finished=session.finished,
            used_fallback=said.used_fallback,
        )

    def _stage_for(
        self, participant_code: str | None, scenario_id: str, hint_choice: int | None
    ) -> int:
        """이번 연습의 힌트 단계 (4-4 · 4-8).

        고른 단계가 오면 그 단계로 하고, 참여자 코드가 있으면 저장한다.
        안 오면 저장된 단계를 쓰고, 그것도 없으면 첫 연습이라 모범 문장.
        저장 · 불러오기가 실패해도 대화는 시작한다.
        """
        if hint_choice is not None:
            if self._choices is not None and participant_code is not None:
                try:
                    self._choices.save(participant_code, scenario_id, hint_choice)
                except Exception:
                    logger.exception("힌트 단계 저장 실패 — 대화는 계속한다")
            return hint_choice
        if self._choices is not None and participant_code is not None:
            try:
                saved = self._choices.load(participant_code, scenario_id)
            except Exception:
                logger.exception("힌트 단계 불러오기 실패 — 모범 문장으로 시작한다")
                saved = None
            if saved in HINT_STAGES:
                return saved
        return HINT_MODEL

    def _hint(self, session: _Session) -> str | None:
        """지금 위치의 질문과 함께 보여줄 힌트. 종료했거나 힌트 단계가 0이면 None."""
        if session.finished or session.hint_stage == HINT_NONE:
            return None
        hints = self._question(session).hints
        if hints is None:
            return None
        return {
            HINT_MODEL: hints.model,
            HINT_BLANK: hints.blank,
            HINT_KEYWORD: hints.keyword,
        }[session.hint_stage]

    def _record(self, session: _Session, event: TurnEvent) -> None:
        session.turn_index += 1
        if self._recorder is None:
            return
        try:
            self._recorder.record(event)
        except Exception:  # 기록이 실패해도 대화는 계속한다 (plan.md 4-6)
            logger.exception("기록기 호출 실패 — 대화는 계속한다")

    def _say(
        self, session: _Session, is_retry: bool, last_user_text: str | None
    ) -> Said:
        """직원 대사를 만든다. 생성기가 없거나 실패하면 시나리오에 미리 쓴 대사를 쓴다."""
        question = self._question(session)
        if self._npc is None:
            return Said(question.fallback_text, True, "fallback", "none")
        line = self._npc.generate(
            question.intent, question.fallback_text, is_retry, last_user_text
        )
        return Said(line.text, line.used_fallback, line.prompt_version, line.model_name)

    def _question(self, session: _Session) -> Question:
        node = session.scenario.nodes[session.node_id]
        if session.phase == "curveball" and node.curveball is not None:
            item = node.curveball.items[session.curveball_index]
            return Question(
                f"{session.node_id}#{session.curveball_index}",
                item.intent,
                item.required_slots,
                item.hints,
                item.fallback_text,
            )
        return Question(
            session.node_id,
            node.npc_intent,
            node.required_slots,
            node.hints,
            node.fallback_text,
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

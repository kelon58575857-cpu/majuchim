"""대화 진행 관리 — plan.md 4-4 동작 규칙.

채점은 규칙 채점기(scoring/rule.py). 직원 대사는 AI 생성기가 있으면 AI, 없으면 fallback_text.
힌트는 처음부터 모범 문장을 주고, 연속으로 통과할수록 줄인다 (힌트 페이딩, ADR-003).
힌트 단계는 장면 의도(질문) 단위로 관리해 직원 표현이 바뀌어도 유지된다.
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import NamedTuple

from engine.contract import (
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
from engine.recorder import HintProgress, ProgressStore, Recorder
from engine.scenario import Scenario
from engine.scoring.base import Scorer
from engine.scoring.rule import RuleScorer

logger = logging.getLogger(__name__)

HINT_FADE_AFTER = (
    2  # 임시 (plan.md 12장 Q3): 연속으로 이만큼 통과하면 힌트 단계를 하나 줄인다
)


@dataclass(frozen=True)
class Question:
    """현재 질문 — 장면의 기본 질문 또는 돌발질문 하나 (plan.md 4-4)."""

    key: str  # 장면 의도(질문)를 가리키는 키 — 기본 질문은 node_id, 돌발질문은 node_id#번호
    intent: str
    required_slots: list[str]
    hints: list[str]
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
    # 질문 키 → 힌트 단계 · 연속 통과 횟수 (없는 질문은 모범 문장부터, 4-4)
    progress: dict[str, HintProgress] = field(default_factory=dict)
    finished: bool = False


class Orchestrator:
    def __init__(
        self,
        scenarios: dict[str, Scenario],
        scorer: Scorer | None = None,
        recorder: Recorder | None = None,
        npc_generator: NpcGenerator | None = None,
        progress_store: ProgressStore | None = None,
    ) -> None:
        self._scenarios = scenarios
        self._scorer: Scorer = scorer if scorer is not None else RuleScorer()
        self._recorder = recorder
        self._npc = npc_generator
        self._progress = progress_store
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
        session = _Session(
            scenario=scenario,
            scenario_id=scenario_id,
            node_id=scenario.start,
            participant_code=participant_code,
        )
        self._load_progress(session)
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = session
        said = self._say(session, is_retry=False, last_user_text=None)
        # start는 기록을 남기지 않는다. 기록은 사용자 발화가 있는 turn부터 (plan.md 4-4)
        return StartResult(
            session_id=session_id,
            node_id=session.node_id,
            npc_text=said.text,
            hint=self._hint(session),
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
        # 기록의 hint_level은 사용자가 이번에 답할 때 보고 있던 힌트 단계 (plan.md 4-6)
        progress = self._progress_of(session, question)
        shown_hint_level = progress.hint_stage

        if passed:
            session.retry_count = 0
            progress.correct_streak += 1
            if progress.correct_streak >= HINT_FADE_AFTER:  # 연속 통과 → 한 단계 줄임
                progress.hint_stage = max(progress.hint_stage - 1, 0)
                progress.correct_streak = 0
        else:
            session.retry_count += 1
            # 실패하면 지적 없이 한 단계 올린다. 모범 문장에서는 그대로 반복 (임시, Q3)
            progress.hint_stage = min(progress.hint_stage + 1, len(question.hints))
            progress.correct_streak = 0
        self._save_progress(session, question.key, progress)
        if passed:
            self._advance(session)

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
                hint_level=shown_hint_level,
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

    def _progress_of(self, session: _Session, question: Question) -> HintProgress:
        """질문 하나의 힌트 단계. 처음 만나는 질문은 모범 문장(힌트 개수 = 가장 높은 단계)부터."""
        progress = session.progress.get(question.key)
        if progress is None:
            progress = HintProgress(hint_stage=len(question.hints), correct_streak=0)
            session.progress[question.key] = progress
        return progress

    def _hint(self, session: _Session) -> str | None:
        """지금 위치의 질문과 함께 보여줄 힌트. 종료했거나 힌트 단계가 0이면 None."""
        if session.finished:
            return None
        question = self._question(session)
        level = self._progress_of(session, question).hint_stage
        return question.hints[level - 1] if level > 0 else None

    def _load_progress(self, session: _Session) -> None:
        """저장된 질문별 힌트 단계를 불러온다. 없거나 실패하면 모범 문장부터 (4-4)."""
        if self._progress is None or session.participant_code is None:
            return
        try:
            saved = self._progress.load(session.participant_code, session.scenario_id)
        except Exception:  # 불러오기가 실패해도 대화는 시작한다
            logger.exception("힌트 단계 불러오기 실패 — 모범 문장부터 시작한다")
            return
        limits = _hint_counts(session.scenario)
        for key, p in saved.items():
            if key not in limits:  # 시나리오에서 사라진 질문은 버린다
                continue
            session.progress[key] = HintProgress(
                hint_stage=min(max(p.hint_stage, 0), limits[key]),
                correct_streak=min(max(p.correct_streak, 0), HINT_FADE_AFTER - 1),
            )

    def _save_progress(
        self, session: _Session, question_key: str, progress: HintProgress
    ) -> None:
        """매 턴 그 질문의 힌트 단계를 저장한다. 참여자 코드가 없으면 저장하지 않는다 (4-8)."""
        if self._progress is None or session.participant_code is None:
            return
        try:
            self._progress.save(
                session.participant_code, session.scenario_id, question_key, progress
            )
        except Exception:  # 저장이 실패해도 대화는 계속한다
            logger.exception("힌트 단계 저장 실패 — 대화는 계속한다")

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


def _hint_counts(scenario: Scenario) -> dict[str, int]:
    """질문 키 → 그 질문의 힌트 개수 (가장 높은 힌트 단계)."""
    counts: dict[str, int] = {}
    for node_id, node in scenario.nodes.items():
        if node.terminal:
            continue
        counts[node_id] = len(node.hints)
        if node.curveball is not None:
            for i, item in enumerate(node.curveball.items):
                counts[f"{node_id}#{i}"] = len(item.hints)
    return counts

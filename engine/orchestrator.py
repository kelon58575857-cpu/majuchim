"""대화 진행 관리 — plan.md 4-4 동작 규칙.

채점은 규칙 채점기(scoring/rule.py). 직원 대사는 AI 생성기가 있으면 AI, 없으면 시나리오에 미리 쓴 대사.
힌트 단계는 첫 연습에서 모범 문장, 그 뒤로는 이용자가 고른 단계로 고정한다 (ADR-004).

한 턴은 넷 중 하나다 (ADR-004):
  통과   다음 질문으로 간다. 새 질문은 창구 말투로 처음 묻는다.
  되묻기 "뭐예요?" · "네?" · 말 없음처럼 못 알아들었다는 신호. 실패로 세지 않는다.
         직원이 쉬운 말(창구 용어 + 쉬운 풀이)로 다시 말한다. 힌트 단계는 그대로.
  실패   질문과 다른 대답. 다시 묻는 순서: 1번째 같은 말 다시(천천히) → 2번째 다른 표현 → 3번째 쉬운 말.
         한 번 쉬운 말로 바꾸면 그 질문이 끝날 때까지 쉬운 말.
  정리   한 질문에서 통과하지 못한 턴(실패 + 되묻기)이 MAX_TRIES번 쌓이면
         직원이 정리하는 말을 하고 다음 질문으로 넘어간다. 같은 자리에서 끝없이 맴돌지 않게.
언제 어떤 말로 다시 말할지는 AI가 아니라 이 코드가 정한다 (P3).

돌발질문은 회기마다 seed로 고른다 (ADR-004). 같은 seed + 같은 입력이면 같은 질문 · 같은 진행이다 (재현성).
평가용 질문(probe)은 연습 회기에서 묻지 않고, 평가 회기에서 처음 들려준다.
"""

import hashlib
import logging
import secrets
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
    NpcStyle,
    Outcome,
    ScenarioInfo,
    ScenarioNotFound,
    SessionFinished,
    SessionMode,
    SessionNotFound,
    StartResult,
    TurnResult,
)
from engine.db import TurnEvent
from engine.npc.generator import NpcGenerator
from engine.recorder import ChoiceStore, Recorder
from engine.scenario import CurveballItem, Hints, Scenario
from engine.scoring.base import Scorer
from engine.scoring.rule import RuleScorer

logger = logging.getLogger(__name__)

HINT_STAGES = (HINT_NONE, HINT_KEYWORD, HINT_BLANK, HINT_MODEL)
# 임시 (12장 Q12): 한 질문에서 통과하지 못한 턴(실패 + 되묻기)이 이만큼 쌓이면 정리하고 넘어간다
MAX_TRIES = 4

# 직원 대사 단계 (TurnResult.retry_step)
STEP_FIRST = 0  # 처음 묻기 (창구 말투)
STEP_REPEAT = 1  # 같은 말 다시 — 음성에서는 천천히
STEP_REPHRASE = 2  # 다른 표현 (같은 수준의 창구 말투)
STEP_EASY = 3  # 쉬운 말 (창구 용어 + 쉬운 풀이)

# seed를 주지 않으면 이 범위에서 새로 뽑는다 (기록 · 콘솔에서 읽기 쉽게)
SEED_RANGE = 1_000_000
# 받을 수 있는 seed 상한 — API(4-2)와 같다. 기록 칸(session_seed)이 Postgres integer라 넘치지 않게
SEED_MAX = 2_147_483_647
MODES = ("practice", "evaluation")
# 임시 (12장 Q14): 평가 회기에서 고른 단계가 없을 때의 힌트 단계
EVALUATION_HINT = HINT_NONE


def _rank(seed: int, *names: str) -> int:
    """seed와 이름으로 정하는 순서값. 파이썬 버전 · 컴퓨터가 달라도 같다 (재현성)."""
    text = ":".join([str(seed), *names])
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


def _is_int(value: object) -> bool:
    """정수인가 (True · False와 2.0 같은 실수는 정수로 보지 않는다)."""
    return isinstance(value, int) and not isinstance(value, bool)


def plan_curveballs(
    scenario: Scenario, seed: int, mode: SessionMode = "practice"
) -> dict[str, tuple[CurveballItem, ...]]:
    """장면마다 이번 회기에 물을 돌발질문 (4-4). 고른 질문은 파일에 적힌 순서대로 묻는다.

    연습: 평가용(probe)이 아닌 질문 중에서 fixed_order는 모두, seeded_sample은 seed로 count개.
    평가: 그 장면에 평가용 질문이 있으면 평가용 질문을 모두, 없으면 연습과 같다.
    seed로 고를 때는 질문마다 (seed, 장면, 질문 id)로 순서값을 매긴다. 묶음에 질문을 더해도
    다른 질문끼리의 순서는 그대로라, 같은 seed로 고른 질문이 크게 바뀌지 않는다.
    """
    plan: dict[str, tuple[CurveballItem, ...]] = {}
    for node_id, node in scenario.nodes.items():
        if node.curveball is None:
            continue
        items = node.curveball.items
        probes = [item for item in items if item.probe]
        practice = [item for item in items if not item.probe]
        if mode == "evaluation" and probes:
            chosen = probes
        elif node.curveball.policy == "seeded_sample":
            ranked = sorted(practice, key=lambda item: _rank(seed, node_id, item.id))
            picked = {item.id for item in ranked[: node.curveball.count]}
            chosen = [item for item in practice if item.id in picked]
        else:
            chosen = practice
        plan[node_id] = tuple(chosen)
    return plan


@dataclass(frozen=True)
class Question:
    """현재 질문 — 장면의 기본 질문 또는 돌발질문 하나 (plan.md 4-4). 종료 장면은 대사만 있다."""

    key: str  # 질문 키 — 기본 질문은 node_id, 돌발질문은 node_id#돌발질문 id
    intent: str
    required_slots: list[str]
    hints: Hints | None  # 종료 장면에는 없다
    fallback_text: str
    form: str = "open"  # open 자기 말로 답하기 · choice 둘 중 하나 고르기
    retry_texts: tuple[str, ...] = ()  # 다른 표현 (종료 장면에는 없다)
    easy_text: str = ""  # 쉬운 말 (종료 장면에는 없다)
    wrap_text: str = ""  # 정리하고 넘어가는 말 (종료 장면에는 없다)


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
    seed: int
    mode: SessionMode
    curveballs: dict[
        str, tuple[CurveballItem, ...]
    ]  # 장면마다 이번 회기에 묻는 돌발질문
    participant_code: str | None = None
    turn_index: int = 0
    phase: str = "main"  # main | curveball
    curveball_index: int = 0  # curveballs[node_id] 안에서 몇 번째인가
    hint_stage: int = HINT_MODEL  # 이번 연습 동안 고정 (4-4)
    finished: bool = False
    # 지금 질문에서의 상태 — 다음 질문으로 가면 처음으로 돌아간다
    retry_count: int = 0  # 실패 횟수 (되묻기는 세지 않는다)
    tries: int = 0  # 통과하지 못한 턴 수 (실패 + 되묻기) — MAX_TRIES에 닿으면 정리
    easy: bool = False  # 쉬운 말로 바꿨는가 — 바꾼 뒤에는 이 질문 동안 쉬운 말
    clarified: bool = False  # 되묻기(또는 말 없음)가 있었는가
    last_said: Said | None = None  # 이 질문을 마지막으로 물은 말 (같은 말 다시 하기용)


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
        seed: int | None = None,
        mode: SessionMode = "practice",
    ) -> StartResult:
        if hint_choice is not None and not (
            _is_int(hint_choice) and hint_choice in HINT_STAGES
        ):
            raise ValueError(f"hint_choice는 정수 0~3이어야 한다: {hint_choice!r}")
        if mode not in MODES:
            raise ValueError(f"mode는 practice 또는 evaluation이어야 한다: {mode!r}")
        if seed is not None and not (_is_int(seed) and 0 <= seed <= SEED_MAX):
            raise ValueError(f"seed는 정수 0~{SEED_MAX}이어야 한다: {seed!r}")
        scenario = self._scenarios.get(scenario_id)
        if scenario is None:
            raise ScenarioNotFound(scenario_id)
        seed = secrets.randbelow(SEED_RANGE) if seed is None else seed
        session = _Session(
            scenario=scenario,
            scenario_id=scenario_id,
            node_id=scenario.start,
            seed=seed,
            mode=mode,
            curveballs=plan_curveballs(scenario, seed, mode),
            participant_code=participant_code,
            hint_stage=self._stage_for(
                participant_code, scenario_id, hint_choice, mode
            ),
        )
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = session
        said = self._ask_first(session, last_user_text=None)
        session.last_said = said
        # start는 기록을 남기지 않는다. 기록은 사용자 발화가 있는 turn부터 (plan.md 4-4)
        return StartResult(
            session_id=session_id,
            node_id=session.node_id,
            npc_text=said.text,
            hint=self._hint(session),
            hint_stage=session.hint_stage,
            seed=session.seed,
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
        prior_tries = (
            session.tries
        )  # 이번 턴 전에 이 질문에서 통과하지 못한 턴 수 (기록용)
        result = self._scorer.score(
            question.required_slots,
            session.scenario.slots,
            user_text,
            form=question.form,
        )
        blank = not user_text.strip()
        passed = not blank and result.passed
        # 말이 없거나("잘 모르겠어요" 버튼 포함) 되묻는 말이면 못 알아들었다는 신호다
        asked_back = not passed and (blank or result.clarify)
        clarified = (
            session.clarified or asked_back
        )  # 기록용: 이 질문에서 되묻기가 있었는가

        outcome: Outcome
        style: NpcStyle = "counter"
        if passed:
            outcome, step, failures = "pass", STEP_FIRST, 0
            self._next_question(session)
            said = asked = self._ask_first(session, user_text)
        else:
            session.tries += 1
            if not asked_back:
                session.retry_count += 1
            failures = session.retry_count
            if session.tries >= MAX_TRIES:
                # 같은 질문에서 맴돌지 않게 직원이 정리하고 다음 질문으로 넘어간다
                outcome, step = "wrap", STEP_FIRST
                self._next_question(session)
                asked = self._ask_first(session, user_text)
                said = asked._replace(text=f"{question.wrap_text} {asked.text}")
            elif asked_back:
                # 되묻기는 실패가 아니다. 쉬운 말로 다시 말하고, 이 질문 동안 쉬운 말을 유지한다
                outcome, step, style = "clarify", STEP_EASY, "easy"
                session.easy = session.clarified = True
                said = asked = self._easy(question)
            else:
                outcome = "fail"
                step = STEP_EASY if session.easy else min(failures, STEP_EASY)
                if step == STEP_EASY:
                    session.easy, style = True, "easy"
                    said = asked = self._easy(question)
                elif step == STEP_REPEAT:
                    said = asked = session.last_said or self._fallback(
                        question.fallback_text
                    )
                else:
                    said = asked = self._rephrase(session, question, user_text)
        session.last_said = asked  # 정리하는 말은 빼고, 질문을 물은 말만 기억한다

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
                filled_slots=[] if blank else result.filled_slots,
                scorer_used=self._scorer.name,
                # 기록의 hint_level은 사용자가 이번에 답할 때 보고 있던 힌트 단계 (plan.md 4-6)
                hint_level=session.hint_stage,
                retry_count=failures,
                client_npc_output_end=client_ts.npc_output_end if client_ts else None,
                client_user_input_start=client_ts.user_input_start
                if client_ts
                else None,
                prompt_version=said.prompt_version,
                model_name=said.model_name,
                latency_ms=int((time.monotonic() - started) * 1000),
                outcome=outcome,
                clarified=clarified,
                prior_tries=prior_tries,
                npc_style=style,
                retry_step=step,
                question_key=question.key,
                session_seed=session.seed,
                session_mode=session.mode,
            ),
        )
        return TurnResult(
            node_id=session.node_id,
            npc_text=said.text,
            passed=passed,
            hint=self._hint(session),
            retry_count=session.retry_count,
            finished=session.finished,
            used_fallback=said.used_fallback,
            outcome=outcome,
            npc_style=style,
            retry_step=step,
        )

    def _stage_for(
        self,
        participant_code: str | None,
        scenario_id: str,
        hint_choice: int | None,
        mode: SessionMode = "practice",
    ) -> int:
        """이번 회기의 힌트 단계 (4-4 · 4-8).

        고른 단계가 오면 그 단계로 하고, 참여자 코드가 있으면 저장한다.
        안 오면 저장된 단계를 쓰고, 그것도 없으면 첫 연습이라 모범 문장.
        평가 회기는 연습 설정을 쓰지도 바꾸지도 않는다: 고른 단계가 없으면 EVALUATION_HINT.
        저장 · 불러오기가 실패해도 대화는 시작한다.
        """
        if mode == "evaluation":
            return EVALUATION_HINT if hint_choice is None else hint_choice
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

    @staticmethod
    def _fallback(text: str) -> Said:
        return Said(text, True, "fallback", "none")

    def _ask_first(self, session: _Session, last_user_text: str | None) -> Said:
        """지금 위치의 질문을 창구 말투로 처음 묻는다 (종료 장면이면 마무리 인사)."""
        question = self._question(session)
        if self._npc is None:
            return self._fallback(question.fallback_text)
        line = self._npc.generate(
            question.intent,
            question.fallback_text,
            last_user_text=last_user_text,
            form=question.form,
        )
        return Said(line.text, line.used_fallback, line.prompt_version, line.model_name)

    def _rephrase(
        self, session: _Session, question: Question, last_user_text: str
    ) -> Said:
        """같은 뜻을 다른 표현으로 다시 묻는다 (같은 수준의 창구 말투, 질문 모양 유지).

        미리 쓴 다른 표현이 여러 개면 seed로 하나를 고른다 (회기마다 다르게, 같은 seed면 같게).
        """
        texts = question.retry_texts or (question.fallback_text,)
        alternative = texts[_rank(session.seed, question.key, "retry") % len(texts)]
        if self._npc is None:
            return self._fallback(alternative)
        line = self._npc.generate(
            question.intent,
            alternative,
            rephrase=True,
            last_user_text=last_user_text,
            prev_npc_text=session.last_said.text if session.last_said else None,
            form=question.form,
        )
        return Said(line.text, line.used_fallback, line.prompt_version, line.model_name)

    def _easy(self, question: Question) -> Said:
        """쉬운 말로 다시 말한다. 뜻이 틀리면 안 되므로 시나리오 파일에 검수해 둔 문장을 그대로 쓴다."""
        return self._fallback(question.easy_text)

    def _question(self, session: _Session) -> Question:
        node = session.scenario.nodes[session.node_id]
        if session.phase == "curveball":
            item = session.curveballs[session.node_id][session.curveball_index]
            return Question(
                f"{session.node_id}#{item.id}",
                item.intent,
                item.required_slots,
                item.hints,
                item.fallback_text,
                item.form,
                tuple(item.retry_texts),
                item.easy_text,
                item.wrap_text,
            )
        return Question(
            session.node_id,
            node.npc_intent,
            node.required_slots,
            node.hints,
            node.fallback_text,
            node.form,
            tuple(node.retry_texts),
            node.easy_text or "",
            node.wrap_text or "",
        )

    def _next_question(self, session: _Session) -> None:
        """다음 질문으로 간다. 질문마다의 상태(실패 · 쉬운 말 · 되묻기)는 처음으로."""
        session.retry_count = session.tries = 0
        session.easy = session.clarified = False
        self._advance(session)

    def _advance(self, session: _Session) -> None:
        node = session.scenario.nodes[session.node_id]
        items = session.curveballs.get(session.node_id, ())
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

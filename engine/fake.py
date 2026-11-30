"""가짜 엔진 — 앱 · API 개발이 진짜 엔진을 기다리지 않게 하는 대역 (plan.md 5-2, R6).

정해진 대본으로만 답한다. 미리 쓴 대사 대체(used_fallback)는 일어나지 않으므로 항상 False. 시나리오 파일은 읽지 않고, 특정 상황의 내용도 담지 않는다 (P2).
빈 입력은 되묻기로 처리해서, 앱이 '쉬운 말로 다시 말하기'(4-4)와 힌트 표시 화면을 만들어 볼 수 있게 한다.
"""

import uuid
from dataclasses import dataclass

from engine.contract import (
    HINT_MODEL,
    HINT_NONE,
    ClientTimestamps,
    ScenarioInfo,
    ScenarioNotFound,
    SessionFinished,
    SessionMode,
    SessionNotFound,
    StartResult,
    TurnResult,
)

FAKE_SCENARIO_ID = "fake_scenario"
_STEPS = ["step_1", "step_2", "step_3", "done"]
_NPC_TEXTS = {
    "step_1": "첫 번째 질문입니다.",
    "step_2": "두 번째 질문입니다.",
    "step_3": "세 번째 질문입니다.",
    "done": "마쳤습니다. 수고하셨어요.",
}
_EASY_TEXT = "쉬운 말로 다시 말하는 대사입니다. 아무 말이나 입력해 보세요."
_HINT = "도움말입니다. 아무 말이나 입력해 보세요."


@dataclass
class _FakeSession:
    index: int = 0
    hint_stage: int = HINT_MODEL


class FakeEngine:
    def __init__(self) -> None:
        self._sessions: dict[str, _FakeSession] = {}

    def list_scenarios(self) -> list[ScenarioInfo]:
        return [ScenarioInfo(scenario_id=FAKE_SCENARIO_ID, title="가짜 시나리오")]

    def start(
        self,
        scenario_id: str,
        participant_code: str | None = None,
        hint_choice: int | None = None,
        seed: int | None = None,
        mode: SessionMode = "practice",
    ) -> StartResult:
        if scenario_id != FAKE_SCENARIO_ID:
            raise ScenarioNotFound(scenario_id)
        # 첫 연습은 모범 문장, 고른 단계가 오면 그 단계로 고정 (4-4)
        stage = HINT_MODEL if hint_choice is None else hint_choice
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = _FakeSession(hint_stage=stage)
        return StartResult(
            session_id=session_id,
            node_id=_STEPS[0],
            npc_text=_NPC_TEXTS[_STEPS[0]],
            hint=self._hint(stage),
            hint_stage=stage,
            seed=0 if seed is None else seed,  # 가짜 엔진은 돌발질문을 고르지 않는다
            used_fallback=False,
        )

    def turn(
        self, session_id: str, user_text: str, client_ts: ClientTimestamps | None = None
    ) -> TurnResult:
        session = self._sessions.get(session_id)
        if session is None:
            raise SessionNotFound(session_id)
        if _STEPS[session.index] == "done":
            raise SessionFinished(session_id)

        if not user_text.strip():  # 되묻기 시연: 위치 유지 + 쉬운 말 (실패로 세지 않음)
            return TurnResult(
                node_id=_STEPS[session.index],
                npc_text=_EASY_TEXT,
                passed=False,
                hint=self._hint(session.hint_stage),
                retry_count=0,
                finished=False,
                used_fallback=False,
                outcome="clarify",
                npc_style="easy",
                retry_step=3,
            )

        session.index += 1
        node_id = _STEPS[session.index]
        finished = node_id == "done"
        return TurnResult(
            node_id=node_id,
            npc_text=_NPC_TEXTS[node_id],
            passed=True,
            hint=None if finished else self._hint(session.hint_stage),
            retry_count=0,
            finished=finished,
            used_fallback=False,
            outcome="pass",
            npc_style="counter",
            retry_step=0,
        )

    @staticmethod
    def _hint(stage: int) -> str | None:
        # 힌트 단계는 연습 동안 고정이라, '힌트 없음'을 고르지 않았으면 매 질문에 힌트가 나온다
        return None if stage == HINT_NONE else _HINT

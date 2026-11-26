"""가짜 엔진 — 앱 · API 개발이 진짜 엔진을 기다리지 않게 하는 대역 (plan.md 5-2, R6).

정해진 대본으로만 답한다. 미리 쓴 대사 대체(used_fallback)는 일어나지 않으므로 항상 False. 시나리오 파일은 읽지 않고, 특정 상황의 내용도 담지 않는다 (P2).
빈 입력은 실패 처리해서 앱이 hint 표시 화면을 만들어 볼 수 있게 한다.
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
_HINT = "도움말입니다. 아무 말이나 입력해 보세요."


@dataclass
class _FakeSession:
    index: int = 0
    retry_count: int = 0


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
    ) -> StartResult:
        if scenario_id != FAKE_SCENARIO_ID:
            raise ScenarioNotFound(scenario_id)
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = _FakeSession()
        stage = (
            HINT_MODEL if hint_choice is None else hint_choice
        )  # 첫 연습은 모범 문장 (4-4)
        return StartResult(
            session_id=session_id,
            node_id=_STEPS[0],
            npc_text=_NPC_TEXTS[_STEPS[0]],
            # 처음부터 힌트를 보여주는 흐름(4-4)을 앱이 만들어 볼 수 있게. '힌트 없음'을 고르면 없음
            hint=None if stage == HINT_NONE else _HINT,
            hint_stage=stage,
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

        if not user_text.strip():  # 실패 경로 시연: 위치 유지 + 힌트
            session.retry_count += 1
            node_id = _STEPS[session.index]
            return TurnResult(
                node_id=node_id,
                npc_text=_NPC_TEXTS[node_id],
                passed=False,
                hint=_HINT,
                retry_count=session.retry_count,
                finished=False,
                used_fallback=False,
            )

        session.retry_count = 0
        session.index += 1
        node_id = _STEPS[session.index]
        return TurnResult(
            node_id=node_id,
            npc_text=_NPC_TEXTS[node_id],
            passed=True,
            hint=None,
            retry_count=0,
            finished=node_id == "done",
            used_fallback=False,
        )

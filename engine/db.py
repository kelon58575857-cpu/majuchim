"""DB 연결 · 테이블 모델 (plan.md 4-6, 7-4 DB 규칙).

DB는 SQLModel로만 접근한다. 시간은 UTC, 시간대 포함. JSON 칸은 저장하고 읽기만 한다.
1차는 SQLite, 12월 1주 Supabase(Postgres) 전환 때는 DATABASE_URL만 바꾼다.
"""

import datetime as dt
import json
import os

from sqlalchemy import JSON, BigInteger, Column, DateTime
from sqlalchemy.pool import StaticPool
from sqlmodel import Field, SQLModel, create_engine

DEFAULT_DATABASE_URL = "sqlite:///./majuchim.db"


class TurnEvent(SQLModel, table=True):
    """턴 하나의 기록 (plan.md 4-6). 칸을 빼거나 이름을 바꾸려면 8장 절차를 거친다."""

    __tablename__ = "turn_event"

    id: int | None = Field(default=None, primary_key=True)
    session_id: str
    participant_code: str | None = None  # 시범 사용 참여자 익명 코드 (개발 중 null)
    turn_index: int  # 세션 안 순번 (0부터)
    scenario_id: str
    scenario_version: str
    node_id: str  # 이번 턴에서 채점한 장면
    curveball_intent: str | None = None  # 채점한 질문이 돌발질문이면 그 의도
    user_text: str
    npc_text: str  # 사용자에게 실제로 나간 대사
    used_fallback: bool
    passed: bool
    filled_slots: list[str] = Field(sa_column=Column(JSON, nullable=False))
    scorer_used: str  # rule (12월부터 ai 추가)
    hint_level: int
    retry_count: int
    # 앱이 보낸 시각 (ms epoch, 약 1.7조). Postgres integer(약 21억까지)를 넘으므로 BIGINT
    client_npc_output_end: int | None = Field(default=None, sa_type=BigInteger)
    client_user_input_start: int | None = Field(default=None, sa_type=BigInteger)
    prompt_version: str  # 예: npc_v1 (미리 쓴 대사만 썼으면 fallback)
    model_name: str  # LLM 모델 이름 (LLM 미사용 시 none)
    latency_ms: int  # 엔진 처리 시간 (LLM 대기 포함 — 임시 해석, 문서 빈칸)
    # 이번 턴의 결과: pass 통과 · clarify 되묻기 · fail 실패 · wrap 정리하고 넘어감 (ADR-004)
    outcome: str
    # 이 질문에서 되묻기(또는 침묵)가 있었는가 (이번 턴 포함) — '되묻고 통과'를 가린다
    clarified: bool
    # 이 질문에서 이번 턴 전에 통과하지 못한 턴 수 (실패 + 되묻기). 통과 줄에서 0이면 한 번에 통과
    prior_tries: int
    # 아래 둘은 이번 발화 '뒤에' 나간 직원 대사의 것이다. 이용자가 듣고 답한 대사는 앞 줄을 본다
    npc_style: str  # 말투: counter 창구 말투 · easy 쉬운 말
    retry_step: int  # 0 처음 · 1 같은 말 · 2 다른 표현 · 3 쉬운 말
    # 채점한 질문 — 기본 질문은 node_id, 돌발질문은 node_id#돌발질문 id
    question_key: str
    session_seed: int  # 이 회기의 seed — 같은 seed + 같은 입력이면 같은 진행 (재현성)
    session_mode: str  # practice 연습 · evaluation 평가
    created_at: dt.datetime = Field(
        default_factory=lambda: dt.datetime.now(dt.UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class HintChoiceRow(SQLModel, table=True):
    """참여자 · 시나리오별로 이용자가 고른 힌트 단계 (plan.md 4-8). 다시 연습할 때 이 단계로 시작한다.

    잃어버려도 첫 연습처럼 모범 문장부터 다시 시작할 뿐이라 '버려도 되는 기록'이다 (7-4 DB 규칙 4).
    """

    __tablename__ = "hint_choice"

    participant_code: str = Field(primary_key=True)
    scenario_id: str = Field(primary_key=True)
    hint_stage: int  # 고른 힌트 단계 (3 모범 문장, 2 빈칸 문장, 1 핵심 단어, 0 없음)
    updated_at: dt.datetime = Field(
        default_factory=lambda: dt.datetime.now(dt.UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


def make_engine(url: str | None = None):
    """DB 엔진을 만들고 테이블이 없으면 만든다. url이 없으면 환경 변수 DATABASE_URL을 쓴다."""
    url = url or os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL
    # 한글을 \uXXXX로 바꾸지 않고 읽을 수 있게 저장한다
    kwargs: dict = {"json_serializer": lambda obj: json.dumps(obj, ensure_ascii=False)}
    if url.startswith("sqlite"):
        # FastAPI는 요청마다 다른 스레드에서 같은 DB를 본다. 메모리 DB는 연결을 하나로 고정한다.
        kwargs["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)
    SQLModel.metadata.create_all(engine)
    return engine

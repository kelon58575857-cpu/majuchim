"""DB 연결 · 테이블 모델 (plan.md 4-6, 7-4 DB 규칙).

DB는 SQLModel로만 접근한다. 시간은 UTC, 시간대 포함. JSON 칸은 저장하고 읽기만 한다.
1차는 SQLite, 12월 1주 Supabase(Postgres) 전환 때는 DATABASE_URL만 바꾼다.
"""

import datetime as dt
import json
import logging
import os
import pathlib

import sqlalchemy as sa
from sqlalchemy import JSON, BigInteger, Column, DateTime
from sqlalchemy.pool import StaticPool
from sqlmodel import Field, SQLModel, create_engine

DEFAULT_DATABASE_URL = "sqlite:///./majuchim.db"

logger = logging.getLogger(__name__)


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


def _create(url: str):
    kwargs: dict = {
        # 한글을 \uXXXX로 바꾸지 않고 읽을 수 있게 저장한다
        "json_serializer": lambda obj: json.dumps(obj, ensure_ascii=False),
        # 저장 오류 메시지에 이용자 발화 같은 값을 싣지 않는다 (오류는 로그에 남는다)
        "hide_parameters": True,
    }
    if url.startswith("sqlite"):
        # FastAPI는 요청마다 다른 스레드에서 같은 DB를 본다. 메모리 DB는 연결을 하나로 고정한다.
        kwargs["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)
    SQLModel.metadata.create_all(engine)
    return engine


def make_engine(url: str | None = None):
    """DB 엔진을 만들고 테이블이 없으면 만든다. url이 없으면 환경 변수 DATABASE_URL을 쓴다.

    표가 이미 있으면 create_all은 새 칸을 붙이지 않는다. 칸이 빠진 채로 시작하면 턴마다 저장이
    실패하고 기록이 조용히 사라지므로(대화는 계속된다, 4-6) 시작할 때 확인한다.
    예전 구조의 SQLite 파일은 지우지 않고 보관용 파일로 옮긴 뒤 새로 만든다 (7-4 DB 규칙 5).
    """
    url = url or os.environ.get("DATABASE_URL") or DEFAULT_DATABASE_URL
    engine = _create(url)
    missing, narrow = _outdated_columns(engine)
    if narrow:  # 서버 DB에서만 생긴다. 파일이 아니라 옮길 수 없으니 고칠 문장을 알려 주고 멈춘다
        engine.dispose()
        fixes = " ".join(
            f"ALTER TABLE {t} ALTER COLUMN {c} TYPE BIGINT;" for t, c in narrow
        )
        raise OutdatedDatabase(
            "DB 칸 종류가 지금 기록 구조와 다르다 (BIGINT여야 함: "
            + ", ".join(f"{t}.{c}" for t, c in narrow)
            + "). 이대로면 앱 기록이 저장될 때마다 실패한다. 한 번 실행하라: "
            + fixes
            + " (파일로는 migrations/ 폴더, plan.md 7-4 DB 규칙 5)"
        )
    if missing:
        engine.dispose()  # 파일을 옮기기 전에 연결을 닫는다
        archived = archive_outdated_file(url, missing)
        logger.warning(
            "예전 구조의 DB 파일(빠진 칸: %s)을 %s로 옮겨 보관하고 새로 만든다",
            ", ".join(missing),
            archived,
        )
        engine = _create(url)
    return engine


class OutdatedDatabase(RuntimeError):
    """DB의 표가 지금 기록 구조(4-6 · 4-8)보다 칸이 적은데, 파일로 옮겨 보관할 수 없을 때."""


def _outdated_columns(engine) -> tuple[list[str], list[tuple[str, str]]]:
    """지금 기록 구조와 맞지 않는 칸: (없는 칸 '표.칸' 목록, BIGINT여야 하는데 좁은 칸 (표, 칸) 목록).

    표가 이미 있으면 create_all은 칸을 붙이지도, 종류를 바꾸지도 않는다. 칸 종류는 서버 DB만 본다:
    SQLite 정수는 늘 64비트라 앱 시각(ms, 약 1.7조)이 들어간다. Postgres integer는 약 21억까지다.
    """
    inspector = sa.inspect(engine)
    server = engine.dialect.name != "sqlite"
    missing: list[str] = []
    narrow: list[tuple[str, str]] = []
    for table in SQLModel.metadata.sorted_tables:
        have = {c["name"]: c["type"] for c in inspector.get_columns(table.name)}
        for col in table.columns:
            if col.name not in have:
                missing.append(f"{table.name}.{col.name}")
            elif (
                server
                and isinstance(col.type, sa.BigInteger)
                and not isinstance(have[col.name], sa.BigInteger)
            ):
                narrow.append((table.name, col.name))
    return missing, narrow


def archive_outdated_file(url: str, missing: list[str]) -> pathlib.Path:
    """예전 구조의 SQLite 파일을 같은 폴더의 보관용 파일로 옮긴다 (지우지 않는다).

    예: majuchim.db → majuchim.20261130-051700.old.db (시각은 UTC). 옮긴 파일 경로를 돌려준다.
    서버 DB(Postgres · Supabase)는 파일이 아니라서 옮길 수 없다: 칸을 바꾸는 일은 8장 절차로 한다.
    """
    db_path = sa.engine.make_url(url).database
    if not url.startswith("sqlite") or db_path in (None, "", ":memory:"):
        raise OutdatedDatabase(
            f"DB 표에 칸이 없다: {', '.join(missing)}. 예전 구조의 DB다."
            " 파일이 아니라서 옮겨 보관할 수 없다 (기록 구조 변경은 plan.md 8장 절차)."
        )
    path = pathlib.Path(db_path)
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.stem}.{stamp}.old{path.suffix}")
    n = 1
    while target.exists():  # 같은 초에 두 번 옮길 때
        target = path.with_name(f"{path.stem}.{stamp}-{n}.old{path.suffix}")
        n += 1
    try:
        path.rename(target)
    except OSError as exc:
        # Windows는 다른 프로그램이 연 파일의 이름을 바꿀 수 없다 (WinError 32). 파일은 그대로 남는다
        raise OutdatedDatabase(
            f"예전 구조의 DB 파일({path})을 보관용 파일로 옮기지 못했다:"
            " 다른 프로그램이 DB 파일을 쓰고 있다."
            " 예전 서버 · DB Browser 같은 프로그램을 닫고 다시 실행하라."
            f" (빠진 칸: {', '.join(missing)}, 원인: {type(exc).__name__})"
        ) from None
    return target

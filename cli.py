"""개발용 콘솔 — 앱 없이 대화 엔진을 글자로 직접 돌려본다 (plan.md 3-1, 6-5).

API를 거치지 않고 build_engine()으로 엔진을 직접 부른다. 개발자 도구라서 통과 여부 · 재시도 ·
직원 대사 말투 같은 내부 값을 보여준다 (사용자 화면에는 보이지 않는다, P6).

사용 (.env를 읽으려면 --env-file .env를 꼭 붙인다. 빼면 LLM 키가 있어도 미리 쓴 대사만 나온다, plan.md 5-3):
    uv run --env-file .env python cli.py community_center_certificate
    uv run --env-file .env python cli.py --list
    uv run --env-file .env python cli.py _dummy --no-db        # 기록을 파일에 남기지 않음
    uv run --env-file .env python cli.py community_center_certificate --hint 2   # 힌트 단계를 골라 시작
    uv run --env-file .env python cli.py community_center_certificate --seed 7   # 돌발질문을 seed 7로 (다시 보기)
    uv run --env-file .env python cli.py community_center_certificate --evaluation   # 평가 회기 (평가용 돌발질문)
    uv run --env-file .env python cli.py --llm-bench 10        # 실제 LLM으로 대사 10번 만들어 다양성 · 응답 시간 측정
대화 중에 /quit 을 입력하거나 Ctrl+C 를 누르면 끝낸다. 그냥 엔터는 '빈 발화'로 처리된다.
"""

import argparse
import os
import sys
import time
from collections.abc import Callable

from engine import build_engine
from engine.contract import DialogueEngine, ScenarioNotFound, SessionMode, TurnResult
from engine.npc.generator import NpcGenerator
from engine.npc.guardrail import load_guardrail
from engine.npc.llm_client import build_llm_client
from engine.orchestrator import SEED_MAX

HINT_NAMES = {3: "모범 문장", 2: "빈칸 문장", 1: "핵심 단어", 0: "힌트 없음"}
OUTCOME_NAMES = {"pass": "통과", "clarify": "되묻기", "fail": "실패", "wrap": "정리"}
STYLE_NAMES = {"counter": "창구 말투", "easy": "쉬운 말"}
STEP_NAMES = {0: "처음", 1: "같은 말(천천히)", 2: "다른 표현", 3: "쉬운 말"}


def _yn(value: bool) -> str:
    return "예" if value else "아니오"


def run_session(
    engine: DialogueEngine,
    scenario_id: str,
    read: Callable[[str], str] = input,
    write: Callable[[str], None] = print,
    participant_code: str | None = None,
    hint_choice: int | None = None,
    seed: int | None = None,
    mode: SessionMode = "practice",
) -> list[TurnResult]:
    """시나리오 하나를 처음부터 끝까지(또는 /quit까지) 진행하고 턴 결과 목록을 돌려준다."""
    start = engine.start(scenario_id, participant_code, hint_choice, seed, mode)
    write(f"[시나리오] {scenario_id}  (세션 {start.session_id[:8]})")
    write(f"직원: {start.npc_text}")
    write(
        f"  [시작 장면={start.node_id} 힌트단계={start.hint_stage}"
        f"({HINT_NAMES[start.hint_stage]}) seed={start.seed}"
        f"{' 평가회기' if mode == 'evaluation' else ''}"
        f" 미리쓴대사={_yn(start.used_fallback)}]"
    )
    if start.hint:  # 힌트는 처음부터 나올 수 있다 (4-4)
        write(f"  [힌트] {start.hint}")

    results: list[TurnResult] = []
    elapsed_ms: list[int] = []
    while True:
        try:
            text = read("나: ")
        except (EOFError, KeyboardInterrupt):
            write("")
            write("(입력 종료)")
            break
        if text.strip() == "/quit":
            break
        began = time.monotonic()
        result = engine.turn(start.session_id, text)
        ms = int((time.monotonic() - began) * 1000)
        results.append(result)
        elapsed_ms.append(ms)
        write(f"직원: {result.npc_text}")
        write(
            f"  [{OUTCOME_NAMES[result.outcome]}] 다음장면={result.node_id}"
            f" 재시도={result.retry_count} 말투={STYLE_NAMES[result.npc_style]}"
            f" 대사={STEP_NAMES[result.retry_step]}"
            f" 미리쓴대사={_yn(result.used_fallback)} {ms}ms"
        )
        if result.hint:
            write(f"  [힌트] {result.hint}")
        if result.finished:
            write("(시나리오 끝)")
            break

    if results:
        counts = {k: sum(r.outcome == k for r in results) for k in OUTCOME_NAMES}
        write(
            f"[요약] 턴 {len(results)}개, "
            + ", ".join(f"{OUTCOME_NAMES[k]} {n}개" for k, n in counts.items())
            + f", 미리쓴대사 {sum(r.used_fallback for r in results)}개, "
            f"평균 {sum(elapsed_ms) // len(elapsed_ms)}ms, 최대 {max(elapsed_ms)}ms"
        )
    return results


def llm_bench(count: int, write: Callable[[str], None] = print) -> int:
    """실제 LLM으로 같은 의도의 대사를 count번 만들어 다양성(완료 기준 4)과 응답 시간(11)을 잰다."""
    client = build_llm_client()
    if client is None:
        write(
            "LLM이 설정되지 않았다. .env에 LLM_PROVIDER, LLM_MODEL, LLM_API_KEY를 넣고"
            " uv run --env-file .env python cli.py --llm-bench로 실행해 주세요."
        )
        return 2
    cfg = load_guardrail()
    npc = NpcGenerator(client, cfg)
    intent, fallback = "방문 목적을 묻는다", "어떻게 오셨어요?"
    write(
        f"[LLM] 모델={client.model_name} 시간 제한={cfg.timeout_seconds}초 {count}번 호출"
    )
    texts, times, fallbacks = [], [], 0
    for i in range(1, count + 1):
        began = time.monotonic()
        line = npc.generate(intent, fallback)
        ms = int((time.monotonic() - began) * 1000)
        times.append(ms)
        fallbacks += line.used_fallback
        texts.append(line.text)
        write(
            f"  {i:>2}. {ms:>5}ms {'[미리쓴대사]' if line.used_fallback else '            '} {line.text}"
        )
    distinct = len(set(texts))
    write(
        f"[결과] 서로 다른 대사 {distinct}종 (기준 5종 이상: {'충족' if distinct >= 5 else '미충족'}), "
        f"평균 {sum(times) // len(times)}ms · 최대 {max(times)}ms "
        f"(기준 평균 3000ms, 최대 4000ms: "
        f"{'충족' if sum(times) / len(times) <= 3000 and max(times) <= 4000 else '미충족'}), "
        f"미리쓴대사 {fallbacks}번"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="마주침 개발용 콘솔")
    parser.add_argument("scenario_id", nargs="?", help="시작할 시나리오 ID")
    parser.add_argument(
        "--list", action="store_true", help="시나리오 목록을 보고 끝낸다"
    )
    parser.add_argument(
        "--participant", help="참여자 코드 (시범 사용 구분용, 개발 중에는 생략)"
    )
    parser.add_argument(
        "--hint",
        type=int,
        choices=[3, 2, 1, 0],
        help="힌트 단계 (3 모범 문장, 2 빈칸 문장, 1 핵심 단어, 0 없음). 생략하면 첫 연습처럼 모범 문장",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="돌발질문 · 다른 표현을 고르는 seed (0~2147483647). 생략하면 새로 뽑는다. 같은 seed면 같은 진행",
    )
    parser.add_argument(
        "--evaluation",
        action="store_true",
        help="평가 회기: 평가용 돌발질문을 들려준다. 힌트는 --hint가 없으면 없음 (임시)",
    )
    parser.add_argument(
        "--no-db",
        action="store_true",
        help="기록을 메모리 DB에만 남기고 파일을 만들지 않는다",
    )
    parser.add_argument(
        "--llm-bench",
        type=int,
        metavar="N",
        help="실제 LLM으로 대사 N번 만들어 측정하고 끝낸다",
    )
    args = parser.parse_args(argv)
    if args.seed is not None and not 0 <= args.seed <= SEED_MAX:
        parser.error(f"--seed는 0~{SEED_MAX}이어야 한다")

    if args.no_db:
        os.environ["DATABASE_URL"] = "sqlite://"
    if args.llm_bench:
        return llm_bench(args.llm_bench)
    engine = build_engine()

    if args.list or not args.scenario_id:
        for info in engine.list_scenarios():
            print(f"{info.scenario_id}  -  {info.title}")
        return 0 if args.list else 2
    try:
        run_session(
            engine,
            args.scenario_id,
            participant_code=args.participant,
            hint_choice=args.hint,
            seed=args.seed,
            mode="evaluation" if args.evaluation else "practice",
        )
    except ScenarioNotFound:
        print(f"시나리오 '{args.scenario_id}'를 찾을 수 없다. 목록:", file=sys.stderr)
        for info in engine.list_scenarios():
            print(f"  {info.scenario_id}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

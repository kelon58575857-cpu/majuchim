import pytest
from conftest import TEST_SEED as SEED

import cli
from engine import build_engine

SID = "community_center_certificate"
INPUTS = ["등본이요", "여기요", "한 통이요", "회사에 낼 거예요", "안 나오게 해 주세요"]


def scripted(lines):
    it = iter(lines)

    def read(prompt):
        try:
            return next(it)
        except StopIteration:
            raise EOFError from None

    return read


def play(lines, scenario_id=SID):
    out: list[str] = []
    results = cli.run_session(
        build_engine(), scenario_id, scripted(lines), out.append, seed=SEED
    )
    return results, "\n".join(out)


def test_full_session_shows_dev_values():
    results, out = play(INPUTS)
    assert [r.node_id for r in results] == [
        "id_check",
        "detail",
        "detail",
        "detail",
        "done",
    ]
    assert "직원: 어떻게 오셨어요?" in out
    assert "[통과]" in out and "미리쓴대사=예" in out and "(시나리오 끝)" in out
    assert "[요약] 턴 5개, 통과 5개" in out


def test_hint_is_shown_from_the_start_and_on_retry():
    results, out = play(["음", "", "등본이요"])
    assert [r.passed for r in results] == [False, False, True]
    assert "[실패]" in out and "대사=같은 말(천천히)" in out
    assert "[되묻기]" in out and "말투=쉬운 말" in out and "재시도=1" in out
    assert "통과 1개, 되묻기 1개, 실패 1개, 정리 0개" in out
    lines = out.splitlines()
    # 처음부터 모범 문장 힌트를 보여준다 (4-4 힌트 페이딩). 힌트는 직원 대사와 따로 표시
    assert lines[1] == "직원: 어떻게 오셨어요?"
    assert (
        lines[3]
        == "  [힌트] 무슨 일로 왔는지 묻는 말이에요. '등본 떼러 왔어요'라고 해 보세요"
    )


def test_chosen_hint_stage_is_used_and_shown():
    out: list[str] = []
    cli.run_session(
        build_engine(), SID, scripted(["등본이요"]), out.append, hint_choice=0
    )
    assert "힌트단계=0(힌트 없음)" in out[2]
    assert not any("[힌트]" in line for line in out)


def test_seed_and_evaluation_options():
    out: list[str] = []
    cli.run_session(build_engine(), SID, scripted([]), out.append, seed=42)
    assert "seed=42" in out[2] and "평가회기" not in out[2]
    out = []
    cli.run_session(build_engine(), SID, scripted([]), out.append, mode="evaluation")
    assert "평가회기" in out[2] and "힌트단계=0" in out[2]


@pytest.mark.parametrize("seed", ["-1", "2147483648"])
def test_seed_out_of_range_is_rejected(capsys, seed):
    with pytest.raises(SystemExit) as exc:
        cli.main([SID, "--seed", seed, "--no-db"])
    assert exc.value.code == 2 and "0~2147483647" in capsys.readouterr().err


def test_quit_and_eof_end_without_error():
    results, out = play(["등본이요", "/quit"])
    assert len(results) == 1 and "(시나리오 끝)" not in out
    results, out = play([])  # 바로 입력 종료
    assert results == [] and "(입력 종료)" in out


def test_console_path_gives_same_scene_order_as_direct_engine():
    """동일성 테스트의 콘솔 쪽 절반: 콘솔 진행 = 엔진 직접 호출 (API 쪽은 api 브랜치)."""
    eng = build_engine()
    s = eng.start(SID, seed=SEED)  # play()와 같은 seed
    direct = [eng.turn(s.session_id, t).node_id for t in INPUTS]
    results, _ = play(INPUTS)
    assert [r.node_id for r in results] == direct


def test_main_list_unknown_and_missing_argument(capsys):
    assert cli.main(["--list"]) == 0
    assert SID in capsys.readouterr().out
    assert cli.main(["nope"]) == 2
    assert "찾을 수 없다" in capsys.readouterr().err
    assert cli.main([]) == 2


def test_dummy_scenario_can_be_started_from_console():
    results, _ = play(["우유", "괜찮아요"], scenario_id="_dummy")
    assert results[-1].finished

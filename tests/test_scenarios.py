import copy
import pathlib

import pytest
import yaml

from engine import build_engine
from engine.scenario import ScenarioFormatError, load_scenarios, validate_scenario

SID = "community_center_certificate"
SRC = yaml.safe_load(pathlib.Path(f"scenarios/{SID}.yaml").read_text(encoding="utf-8"))


def problems_for(mutate):
    data = copy.deepcopy(SRC)
    mutate(data)
    return validate_scenario(data, SID)


def has(problems, text):
    return any(text in p for p in problems)


def test_real_scenarios_pass():
    assert validate_scenario(SRC, SID) == []
    assert set(load_scenarios("scenarios")) == {SID, "_dummy"}


def test_rule1_scenario_name_must_match_file():
    assert has(problems_for(lambda d: d.update(scenario="other")), "파일 이름")
    assert validate_scenario(SRC, "other_file")  # 파일 이름 쪽이 다른 경우


def test_rule2_every_node_needs_intent_and_fallback():
    assert has(
        problems_for(lambda d: d["nodes"]["greeting"].pop("npc_intent")), "npc_intent"
    )
    assert has(
        problems_for(lambda d: d["nodes"]["done"].pop("fallback_text")), "fallback_text"
    )


def test_rule3_non_terminal_needs_slots_hints_next():
    assert has(
        problems_for(lambda d: d["nodes"]["greeting"].pop("required_slots")),
        "required_slots",
    )
    assert has(problems_for(lambda d: d["nodes"]["greeting"].update(hints=[])), "hints")
    assert has(problems_for(lambda d: d["nodes"]["greeting"].pop("next")), "next")


def test_hints_need_model_blank_keyword_and_a_blank_mark():
    greeting = lambda d: d["nodes"]["greeting"]
    assert has(problems_for(lambda d: greeting(d)["hints"].pop("blank")), "hints.blank")
    assert has(
        problems_for(lambda d: greeting(d)["hints"].update(blank="빈칸이 없는 문장")),
        "___",
    )
    assert has(
        problems_for(lambda d: greeting(d)["hints"].update(extra="x")), "알 수 없는 키"
    )
    assert has(problems_for(lambda d: greeting(d).update(hints=["옛 목록"])), "매핑")


def test_rule3_terminal_must_not_have_next():
    assert has(
        problems_for(lambda d: d["nodes"]["done"].update(next="greeting")), "종료 장면"
    )


def test_rule4_next_and_start_must_exist_and_reach_the_end():
    assert has(
        problems_for(lambda d: d["nodes"]["greeting"].update(next="nowhere")),
        "nodes에 없다",
    )
    assert has(problems_for(lambda d: d.update(start="nowhere")), "start")

    def loop(d):  # 종료 장면에 도달하지 못하는 순환
        d["nodes"]["detail"]["next"] = "greeting"

    assert has(problems_for(loop), "도달하지 못")


def test_rule5_required_slots_must_exist_in_slots():
    assert has(problems_for(lambda d: d["slots"].pop("수량")), "'수량'")

    def curveball_slot(d):
        d["nodes"]["detail"]["curveball"]["items"][0]["required_slots"] = ["없는슬롯"]

    assert has(problems_for(curveball_slot), "'없는슬롯'")


def test_rule6_curveball_items_need_all_four_keys():
    for key in ("intent", "required_slots", "hints", "fallback_text"):
        probs = problems_for(
            lambda d, k=key: d["nodes"]["detail"]["curveball"]["items"][0].pop(k)
        )
        assert has(probs, key), key


def test_re_ask_lines_are_required_for_every_question():
    # 다시 묻기 · 되묻기 대사 (ADR-004): 다른 표현 1개 이상, 쉬운 말, 정리하는 말
    item = lambda d: d["nodes"]["detail"]["curveball"]["items"][0]
    for key in ("retry_texts", "easy_text", "wrap_text"):
        assert has(problems_for(lambda d, k=key: d["nodes"]["greeting"].pop(k)), key)
        assert has(problems_for(lambda d, k=key: item(d).pop(k)), key)
    assert has(
        problems_for(lambda d: d["nodes"]["greeting"].update(retry_texts=[])),
        "retry_texts",
    )
    assert has(problems_for(lambda d: item(d).update(form="yesno")), "form")
    # 종료 장면은 대사만 있으면 된다
    assert (
        validate_scenario(SRC, SID) == [] and "retry_texts" not in SRC["nodes"]["done"]
    )


def test_either_or_question_lines_must_offer_both_options():
    def rrn(d):
        return d["nodes"]["detail"]["curveball"]["items"][1]

    assert rrn(SRC)["form"] == "choice"
    assert has(
        problems_for(lambda d: rrn(d).update(easy_text="뒷자리 보이게 할까요?")),
        "양자택일",
    )
    assert has(
        problems_for(lambda d: rrn(d)["retry_texts"].append("가릴까요?")), "양자택일"
    )


def test_rule7_policy_and_count():
    cb = lambda d: d["nodes"]["detail"]["curveball"]
    assert SRC["nodes"]["detail"]["curveball"]["policy"] == "seeded_sample"
    assert has(problems_for(lambda d: cb(d).update(policy="random")), "seeded_sample")
    assert has(problems_for(lambda d: cb(d).pop("count")), "count")  # count가 없다
    for bad in (0, 4, True, "2"):  # 연습용 돌발질문이 3개라 1~3만 된다
        assert has(problems_for(lambda d, c=bad: cb(d).update(count=c)), "count"), bad
    assert problems_for(lambda d: cb(d).update(count=3)) == []
    fixed = problems_for(lambda d: cb(d).update(policy="fixed_order"))
    assert has(fixed, "seeded_sample에서만")  # fixed_order에는 count가 없다
    assert (
        problems_for(lambda d: (cb(d).update(policy="fixed_order"), cb(d).pop("count")))
        == []
    )
    assert has(problems_for(lambda d: cb(d).update(order="x")), "알 수 없는 키")


def test_rule7_practice_needs_a_non_probe_curveball():
    def all_probe(d):
        for item in d["nodes"]["detail"]["curveball"]["items"]:
            item["probe"] = True

    assert has(problems_for(all_probe), "probe가 아닌")
    item = lambda d: d["nodes"]["detail"]["curveball"]["items"][1]
    assert problems_for(lambda d: item(d).update(probe=True)) == []
    assert has(problems_for(lambda d: item(d).update(probe="yes")), "probe")


def test_rule9_curveball_ids_are_fixed_and_unique():
    items = lambda d: d["nodes"]["detail"]["curveball"]["items"]
    assert has(problems_for(lambda d: items(d)[0].pop("id")), "id")
    assert has(problems_for(lambda d: items(d)[0].update(id="낼곳")), "id")
    assert has(problems_for(lambda d: items(d)[1].update(id="submit_to")), "겹친다")


def test_version_must_be_quoted_string_and_unknown_keys_rejected():
    assert has(problems_for(lambda d: d.update(version=0.1)), "version")
    assert has(
        problems_for(lambda d: d["nodes"]["greeting"].update(hint=["오타"])),
        "알 수 없는 키",
    )
    assert has(problems_for(lambda d: d.update(extra="x")), "알 수 없는 키")


def test_invalid_file_stops_loading_before_engine_starts(tmp_path):
    (tmp_path / "bad.yaml").write_text("scenario: bad\ntitle: x\n", encoding="utf-8")
    with pytest.raises(ScenarioFormatError) as err:
        build_engine(str(tmp_path))
    assert "bad.yaml" in str(err.value)
    (tmp_path / "bad.yaml").write_text("scenario: [", encoding="utf-8")
    with pytest.raises(ScenarioFormatError):
        load_scenarios(str(tmp_path))


def test_dummy_scenario_runs_with_no_engine_change():
    """완료 기준 8의 '동작' 부분: _dummy.yaml만으로 새 상황이 끝까지 돈다 (시간 측정은 수동)."""
    eng = build_engine()
    s = eng.start("_dummy")
    assert s.npc_text == "무엇을 드릴까요?"
    r1 = eng.turn(s.session_id, "우유")
    r2 = eng.turn(s.session_id, "괜찮아요")
    assert (r1.node_id, r2.node_id, r2.finished) == ("ask_bag", "done", True)
    assert "_dummy" not in [i.scenario_id for i in eng.list_scenarios()]

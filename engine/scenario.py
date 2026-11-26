"""시나리오 로더 — 파일을 읽고 plan.md 4-3 양식 규칙을 검사한다.

어긋난 파일이 하나라도 있으면 ScenarioFormatError로 엔진 시작 전에 거부한다.
"""

import pathlib
import re
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

from engine.npc.guardrail import is_choice_question

# 다시 묻기 · 되묻기에 쓰는 대사 (ADR-004): 질문 모양 · 다른 표현 · 쉬운 말 · 정리하고 넘어가기
_SPEECH_KEYS = {"form", "retry_texts", "easy_text", "wrap_text"}
_NODE_KEYS = {
    "npc_intent",
    "required_slots",
    "hints",
    "fallback_text",
    "next",
    "terminal",
    "curveball",
} | _SPEECH_KEYS
_ITEM_KEYS = {
    "id",
    "probe",
    "intent",
    "required_slots",
    "hints",
    "fallback_text",
} | _SPEECH_KEYS
# 질문 모양: open 자기 말로 답하는 질문 · choice 둘 중 하나를 고르는 질문
_FORMS = ("open", "choice")
# 돌발질문 묻는 법 (4-3 규칙 7): fixed_order 위에서부터 모두 · seeded_sample seed로 count개를 골라 위에서부터
_POLICIES = ("fixed_order", "seeded_sample")
_CURVEBALL_KEYS = {"policy", "count", "items"}
_ITEM_ID = re.compile(r"[a-z][a-z0-9_]*")  # 돌발질문 id: 영문 소문자 · 숫자 · _
_TOP_KEYS = {"scenario", "title", "version", "anchor", "start", "nodes", "slots"}
# 힌트 단계별 문구 (4-4): 모범 문장 · 빈칸 문장(빈칸 낱말 쉬운 풀이 포함) · 핵심 단어
_HINT_KEYS = ("model", "blank", "keyword")
BLANK_MARK = "___"  # 빈칸 문장에서 비운 자리


class ScenarioFormatError(Exception):
    """시나리오 파일이 4-3 양식 규칙에 어긋날 때."""

    def __init__(self, filename: str, problems: list[str]) -> None:
        self.filename = filename
        self.problems = problems
        super().__init__(f"{filename}: " + " / ".join(problems))


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Hints(_Strict):
    model: str  # 모범 문장 (힌트 단계 3)
    blank: str  # 빈칸 문장 + 빈칸 낱말의 쉬운 풀이 (힌트 단계 2)
    keyword: str  # 핵심 단어 (힌트 단계 1)


class CurveballItem(_Strict):
    id: str  # 장면 안에서 겹치지 않는 고정 id — 질문 키는 node_id#id (순서가 바뀌어도 같은 질문)
    probe: bool = False  # 평가용 질문: 연습에서는 묻지 않고 평가 회기에서 처음 들려준다
    intent: str
    required_slots: list[str]
    hints: Hints
    fallback_text: str
    form: Literal["open", "choice"] = "open"
    retry_texts: list[str]  # 다른 표현으로 다시 묻기 (같은 수준의 창구 말투)
    easy_text: (
        str  # 쉬운 말로 다시 말하기 (창구 용어 + 쉬운 풀이, 검수한 문장 그대로 쓴다)
    )
    wrap_text: str  # 다시 묻기 상한에 걸리면 직원이 정리하고 넘어가는 말


class Curveball(_Strict):
    policy: Literal["fixed_order", "seeded_sample"]
    count: int | None = None  # seeded_sample에서 한 회기에 묻는 개수
    items: list[CurveballItem]


class Node(_Strict):
    npc_intent: str
    fallback_text: str
    required_slots: list[str] = []
    hints: Hints | None = None  # 종료 장면에는 없다
    next: str | None = None
    terminal: bool = False
    curveball: Curveball | None = None
    form: Literal["open", "choice"] = "open"
    retry_texts: list[str] = []  # 아래 셋은 종료 장면에는 없다
    easy_text: str | None = None
    wrap_text: str | None = None


class Scenario(_Strict):
    scenario: str
    title: str
    version: str
    anchor: dict | None = None
    start: str
    nodes: dict[str, Node]
    slots: dict[str, list[str]]


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _text_list(value: object) -> bool:
    return isinstance(value, list) and all(_text(v) for v in value)


def _check_slot_names(
    where: str, names: object, slots: dict, problems: list[str]
) -> None:
    if not _text_list(names):
        problems.append(f"{where}: required_slots는 글자 목록이어야 한다")
        return
    for name in names:  # 규칙 5
        if name not in slots:
            problems.append(f"{where}: required_slots의 '{name}'가 slots에 없다")


def _check_hints(where: str, hints: object, problems: list[str]) -> None:
    """힌트는 단계별 문구 3개(model · blank · keyword)를 모두 가진다. 빈칸 문장에는 ___ 자리가 있다."""
    if not isinstance(hints, dict):
        problems.append(
            f"{where}: hints는 model · blank · keyword를 가진 매핑이어야 한다"
        )
        return
    for key in sorted(set(hints) - set(_HINT_KEYS)):
        problems.append(f"{where}: hints에 알 수 없는 키 '{key}'")
    for key in _HINT_KEYS:
        if not _text(hints.get(key)):
            problems.append(f"{where}: hints.{key}가 없다")
    if _text(hints.get("blank")) and BLANK_MARK not in hints["blank"]:
        problems.append(f"{where}: hints.blank에 빈칸 자리 {BLANK_MARK}가 없다")


def _check_speech(where: str, q: dict, problems: list[str]) -> None:
    """다시 묻기 · 되묻기 대사 (ADR-004). 양자택일 질문은 바꿔 말해도 둘 중 하나를 고르는 모양이어야 한다."""
    form = q.get("form", "open")
    if form not in _FORMS:
        problems.append(f"{where}: form은 open 또는 choice여야 한다")
    if not _text_list(q.get("retry_texts")) or not q.get("retry_texts"):
        problems.append(f"{where}: retry_texts는 1개 이상이어야 한다")
    for key in ("easy_text", "wrap_text"):
        if not _text(q.get(key)):
            problems.append(f"{where}: {key}가 없다")
    if form == "choice":
        lines = [
            q.get("fallback_text"),
            q.get("easy_text"),
            *(q.get("retry_texts") or []),
        ]
        for line in lines:
            if _text(line) and not is_choice_question(line):
                problems.append(
                    f"{where}: 양자택일 질문인데 '{line}'이 '~할까요, ~할까요?' 모양이 아니다"
                )


def _check_curveball(where: str, cb: object, slots: dict, problems: list[str]) -> None:
    if not isinstance(cb, dict):
        problems.append(f"{where}: curveball은 매핑이어야 한다")
        return
    for key in sorted(set(cb) - _CURVEBALL_KEYS):
        problems.append(f"{where}.curveball: 알 수 없는 키 '{key}'")
    policy = cb.get("policy")
    if policy not in _POLICIES:  # 규칙 7
        problems.append(
            f"{where}: curveball.policy는 fixed_order 또는 seeded_sample이어야 한다"
        )
    items = cb.get("items")
    if not isinstance(items, list) or not items:
        problems.append(f"{where}: curveball.items는 1개 이상의 목록이어야 한다")
        return
    practice = [i for i in items if not (isinstance(i, dict) and i.get("probe"))]
    if not practice:  # 규칙 7: 연습 회기에 물을 질문이 있어야 한다
        problems.append(
            f"{where}: 연습에 쓰는(probe가 아닌) 돌발질문이 1개 이상 있어야 한다"
        )
    count = cb.get("count")
    if policy == "seeded_sample":
        if (
            not isinstance(count, int)
            or isinstance(count, bool)
            or not 1 <= count <= len(practice)
        ):
            problems.append(
                f"{where}: seeded_sample의 count는 1 이상,"
                f" 연습용 돌발질문 수({len(practice)}) 이하여야 한다"
            )
    elif "count" in cb:
        problems.append(f"{where}: count는 seeded_sample에서만 쓴다")
    seen: set[str] = set()
    for i, item in enumerate(items):
        w = f"{where}.curveball.items[{i}]"
        if not isinstance(item, dict):
            problems.append(f"{w}: 매핑이어야 한다")
            continue
        for key in sorted(set(item) - _ITEM_KEYS):
            problems.append(f"{w}: 알 수 없는 키 '{key}'")
        item_id = item.get("id")  # 규칙 9
        if not isinstance(item_id, str) or not _ITEM_ID.fullmatch(item_id):
            problems.append(
                f"{w}: id는 영문 소문자 · 숫자 · _로 써야 한다 (예: submit_to)"
            )
        elif item_id in seen:
            problems.append(f"{w}: id '{item_id}'가 겹친다")
        else:
            seen.add(item_id)
        if "probe" in item and not isinstance(item["probe"], bool):
            problems.append(f"{w}: probe는 true 또는 false여야 한다")
        for key in ("intent", "fallback_text"):  # 규칙 6
            if not _text(item.get(key)):
                problems.append(f"{w}: {key}가 없다")
        if "hints" not in item:
            problems.append(f"{w}: hints가 없다")
        else:
            _check_hints(w, item["hints"], problems)
        if "required_slots" not in item:
            problems.append(f"{w}: required_slots가 없다")
        else:
            _check_slot_names(w, item["required_slots"], slots, problems)
        _check_speech(w, item, problems)


def _check_node(
    node_id: str, node: object, nodes: dict, slots: dict, problems: list[str]
) -> None:
    where = f"nodes.{node_id}"
    if not isinstance(node, dict):
        problems.append(f"{where}: 매핑이어야 한다")
        return
    for key in sorted(set(node) - _NODE_KEYS):
        problems.append(f"{where}: 알 수 없는 키 '{key}'")
    for key in ("npc_intent", "fallback_text"):  # 규칙 2
        if not _text(node.get(key)):
            problems.append(f"{where}: {key}가 없다")
    if node.get("terminal") is True:  # 규칙 3 (종료 장면)
        if "next" in node:
            problems.append(f"{where}: 종료 장면에는 next가 없어야 한다")
    else:  # 규칙 3 (그 외 장면)
        if "required_slots" not in node:
            problems.append(f"{where}: required_slots가 없다")
        else:
            _check_slot_names(where, node["required_slots"], slots, problems)
        if "hints" not in node:
            problems.append(f"{where}: hints가 없다")
        else:
            _check_hints(where, node["hints"], problems)
        _check_speech(where, node, problems)
        nxt = node.get("next")
        if not _text(nxt):
            problems.append(f"{where}: next가 없다")
        elif nxt not in nodes:  # 규칙 4
            problems.append(f"{where}: next '{nxt}'가 nodes에 없다")
    if "curveball" in node:
        _check_curveball(where, node["curveball"], slots, problems)


def _check_reaches_terminal(start: str, nodes: dict, problems: list[str]) -> None:
    """규칙 4: start에서 next를 따라가면 종료 장면에 도달해야 한다."""
    seen: set[str] = set()
    current = start
    while current in nodes and current not in seen:
        seen.add(current)
        node = nodes[current]
        if isinstance(node, dict) and node.get("terminal") is True:
            return
        current = node.get("next") if isinstance(node, dict) else None
    problems.append(f"start '{start}'에서 종료 장면에 도달하지 못한다 (끊김 또는 순환)")


def validate_scenario(data: object, stem: str) -> list[str]:
    """원본 데이터가 4-3 양식 규칙을 지키는지 검사하고, 어긋난 점 목록을 돌려준다."""
    if not isinstance(data, dict):
        return ["최상위가 매핑이 아니다"]
    problems: list[str] = []
    for key in sorted(set(data) - _TOP_KEYS):
        problems.append(f"알 수 없는 키 '{key}'")
    if data.get("scenario") != stem:  # 규칙 1
        problems.append(
            f"scenario 값 '{data.get('scenario')}'가 파일 이름 '{stem}'과 다르다"
        )
    if not _text(data.get("title")):
        problems.append("title이 없다")
    if not isinstance(data.get("version"), str):
        problems.append('version은 따옴표로 감싼 문자열이어야 한다 (예: "0.1")')
    slots = data.get("slots")
    if not isinstance(slots, dict) or not all(
        _text_list(v) and v for v in slots.values()
    ):
        problems.append("slots는 {이름: 표현 목록(1개 이상)} 이어야 한다")
        slots = {}
    nodes = data.get("nodes")
    if not isinstance(nodes, dict) or not nodes:
        problems.append("nodes가 없다")
        return problems
    start = data.get("start")
    if start not in nodes:  # 규칙 4
        problems.append(f"start '{start}'가 nodes에 없다")
    for node_id, node in nodes.items():
        _check_node(node_id, node, nodes, slots, problems)
    if start in nodes and not problems:
        _check_reaches_terminal(start, nodes, problems)
    return problems


def load_scenarios(scenarios_dir: str) -> dict[str, Scenario]:
    """폴더의 모든 *.yaml을 읽는다. 하나라도 양식에 어긋나면 ScenarioFormatError."""
    result: dict[str, Scenario] = {}
    for path in sorted(pathlib.Path(scenarios_dir).glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise ScenarioFormatError(
                path.name, [f"YAML을 읽을 수 없다: {exc}"]
            ) from exc
        problems = validate_scenario(data, path.stem)
        if problems:
            raise ScenarioFormatError(path.name, problems)
        result[path.stem] = Scenario(**data)
    return result

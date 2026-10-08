"""임시 최소 로더 — 읽기만 한다 (양식 검사 없음). 주 담당은 성욱: 검사 포함 버전으로 교체한다."""

import pathlib

import yaml
from pydantic import BaseModel


class CurveballItem(BaseModel):
    intent: str
    required_slots: list[str]
    hints: list[str]
    fallback_text: str


class Curveball(BaseModel):
    policy: str = "fixed_order"
    items: list[CurveballItem] = []


class Node(BaseModel):
    npc_intent: str
    fallback_text: str
    required_slots: list[str] = []
    hints: list[str] = []
    next: str | None = None
    terminal: bool = False
    curveball: Curveball | None = None


class Scenario(BaseModel):
    scenario: str
    title: str
    version: str
    start: str
    nodes: dict[str, Node]
    slots: dict[str, list[str]] = {}


def load_scenarios(scenarios_dir: str) -> dict[str, Scenario]:
    result: dict[str, Scenario] = {}
    for path in sorted(pathlib.Path(scenarios_dir).glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        result[path.stem] = Scenario(**data)
    return result

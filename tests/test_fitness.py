# tests/test_fitness.py
import ast
import pathlib

SCENARIO_WORDS = ["주민센터", "등본", "은행", "적금"]
API_ALLOWED = {"engine", "engine.contract", "engine.fake"}


def _sources(root):
    for f in pathlib.Path(root).rglob("*.py"):
        yield f, f.read_text(encoding="utf-8")


def _imports(text):
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module


def test_engine_does_not_know_web():  # ① P1
    for f, text in _sources("engine"):
        for mod in _imports(text):
            assert mod.split(".")[0] not in {"fastapi", "starlette", "api"}, (
                f"{f}: {mod} import 금지 (P1)"
            )


def test_engine_has_no_scenario_content():  # ② P2
    for f, text in _sources("engine"):
        for word in SCENARIO_WORDS:
            assert word not in text, f"{f}: 시나리오 내용 '{word}' 금지 (P2)"


def test_api_uses_only_public_engine():  # ③ P4
    for f, text in _sources("api"):
        for mod in _imports(text):
            if mod.split(".")[0] == "engine":
                assert mod in API_ALLOWED, f"{f}: 엔진 내부 {mod} 직접 사용 금지 (P4)"

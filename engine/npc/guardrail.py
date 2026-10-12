"""안전장치 — AI 대사 검사 6종 (plan.md 4-5). 하나라도 걸리면 미리 쓴 대사를 쓴다."""

import json
import pathlib
import re
from dataclasses import dataclass

import yaml


@dataclass(frozen=True)
class GuardrailConfig:
    timeout_seconds: float
    min_length: int
    max_length: int
    max_sentences: int
    max_questions: int
    forbidden_words: list[str]


def load_guardrail(path: str = "config/guardrail.yaml") -> GuardrailConfig:
    data = yaml.safe_load(pathlib.Path(path).read_text(encoding="utf-8"))
    return GuardrailConfig(**data)


def _count_sentences(text: str) -> int:
    return len([s for s in re.split(r"(?<=[.!?。])\s*", text.strip()) if s.strip()])


def check_npc_output(
    raw: str, elapsed_seconds: float, config: GuardrailConfig
) -> tuple[str | None, str | None]:
    """(통과한 직원 대사, None) 또는 (None, 걸린 검사 이름)을 돌려준다."""
    if elapsed_seconds > config.timeout_seconds:  # 시간
        return None, "timeout"
    try:  # 형식
        text = json.loads(raw)["npc_text"]
    except (ValueError, KeyError, TypeError):
        return None, "format"
    if not isinstance(text, str):
        return None, "format"
    text = text.strip()
    if not config.min_length <= len(text) <= config.max_length:  # 길이
        return None, "length"
    if _count_sentences(text) > config.max_sentences:  # 문장 수
        return None, "sentences"
    if text.count("?") + text.count("？") > config.max_questions:  # 질문 수
        return None, "questions"
    if any(word in text for word in config.forbidden_words):  # 금칙어
        return None, "forbidden_word"
    return text, None

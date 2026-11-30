"""안전장치 — AI 대사 검사 (plan.md 4-5). 하나라도 걸리면 미리 쓴 대사를 쓴다.

형식 · 길이 · 문장 수 · 질문 수 · 금칙어 · 시간 · 질문 모양(양자택일)을 여기서 본다.
'다른 표현인데 앞에서 한 말과 같은가'는 앞에서 한 말을 아는 생성기(generator.py)가 본다.
"""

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


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?？。])\s+")
_BOTH_OPTIONS = re.compile(r"까요\s*[,，].+까요\s*[?？]$")


def is_choice_question(text: str) -> bool:
    """둘 중 하나를 고르는 질문 모양인가 (ADR-004, 4-3 규칙 8).

    마지막 의문문에 두 갈래가 '~까요, ~까요?'로 함께 있거나 '아니면'이 있어야 한다.
    바꿔 말하다가 예/아니요 질문("잠시만요, ~드릴까요?")이 되면, 뜻을 모르고 하는 "네"가 다시 대답이 된다.
    """
    questions = [
        s.strip()
        for s in _SENTENCE_SPLIT.split(text.strip())
        if s.strip().endswith(("?", "？"))
    ]
    if not questions:
        return False
    last = questions[-1]
    return "아니면" in last or bool(_BOTH_OPTIONS.search(last))


def _count_sentences(text: str) -> int:
    return len([s for s in re.split(r"(?<=[.!?。])\s*", text.strip()) if s.strip()])


def check_npc_output(
    raw: str,
    elapsed_seconds: float,
    config: GuardrailConfig,
    choice_form: bool = False,
) -> tuple[str | None, str | None]:
    """(통과한 직원 대사, None) 또는 (None, 걸린 검사 이름)을 돌려준다.

    choice_form이면 둘 중 하나를 고르는 질문 모양도 검사한다 (ADR-004).
    """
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
    if choice_form and not is_choice_question(text):  # 질문 모양 (양자택일 유지)
        return None, "choice_form"
    return text, None

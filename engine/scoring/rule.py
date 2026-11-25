"""규칙 채점기 — plan.md 4-4 정답 판정 규칙 (정규화 · 포함 · 부정 처리).

정답은 단어가 아니라 의미(정답 표현 목록)로 판정한다 (P7). 같은 입력은 항상 같은 결과를 낸다.
"""

import functools
import pathlib

import yaml

from engine.scoring.base import ScoreResult

# 문장부호 품사: 비교에서 뺀다
_PUNCT_TAGS = {"SF", "SP", "SS", "SSO", "SSC", "SE", "SO", "SW"}


@functools.lru_cache(maxsize=1)
def _kiwi():
    from kiwipiepy import Kiwi  # 불러오는 데 약 1초: 처음 쓸 때 한 번만

    return Kiwi()


@functools.lru_cache(maxsize=4096)
def _tokens(text: str) -> tuple[tuple[str, str], ...]:
    """정규화: 문장부호를 지우고 형태소로 나눈 (형태, 품사) 열. 어간 기준이라 조사 · 어미가 갈린다."""
    return tuple(
        (t.form, t.tag) for t in _kiwi().tokenize(text) if t.tag not in _PUNCT_TAGS
    )


def _is_function_word(tag: str) -> bool:
    """조사(J..), 어미(E..), 이다(VCP)는 의미 있는 말을 세지 않고 건너뛴다."""
    return tag.startswith(("J", "E")) or tag == "VCP"


class RuleScorer:
    name = "rule"

    def __init__(self, config_path: str = "config/scorer.yaml") -> None:
        cfg = yaml.safe_load(pathlib.Path(config_path).read_text(encoding="utf-8"))
        self._negations = set(cfg["negation_words"])
        self._refusals = set(cfg["refusal_words"])
        self._window = int(cfg["negation_window"])
        _tokens(
            "준비"
        )  # 형태소 분석기 모델을 미리 불러와 첫 턴이 느려지지 않게 한다 (응답 시간)

    def score(
        self, required_slots: list[str], slots: dict[str, list[str]], user_text: str
    ) -> ScoreResult:
        tokens = _tokens(user_text.strip()) if user_text.strip() else ()
        filled = [
            name
            for name in required_slots
            if any(self._matches(tokens, expr) for expr in slots.get(name, []))
        ]
        passed = bool(tokens) and len(filled) == len(required_slots)
        return ScoreResult(passed=passed, filled_slots=filled, uncertain=False)

    def _matches(self, tokens: tuple[tuple[str, str], ...], expression: str) -> bool:
        """포함 판정 + 부정 처리: 정답 표현이 발화에 들어 있고 무효가 되지 않았는가."""
        expr = [form for form, _ in _tokens(expression)]
        if not expr:
            return False
        forms = [form for form, _ in tokens]
        exempt = any(f in self._refusals or f in self._negations for f in expr)
        for i in range(len(forms) - len(expr) + 1):
            if forms[i : i + len(expr)] == expr and (
                exempt or not self._negated_after(tokens, i + len(expr))
            ):
                return True
        return False

    def _negated_after(self, tokens: tuple[tuple[str, str], ...], end: int) -> bool:
        """정답 표현 바로 뒤(조사 · 어미는 건너뜀)에 부정 표현이 오는가."""
        seen = 0
        for form, tag in tokens[end:]:
            if _is_function_word(tag):
                continue
            if form in self._negations:
                return True
            seen += 1
            if seen >= self._window:
                return False
        return False

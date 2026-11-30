"""규칙 채점기 — plan.md 4-4 정답 판정 규칙 (정규화 · 포함 · 부정 처리).

정답은 단어가 아니라 의미(정답 표현 목록)로 판정한다 (P7). 같은 입력은 항상 같은 결과를 낸다.
"""

import functools
import pathlib
import re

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


_SPACE_AND_PUNCT = re.compile(r"[\s\W_]+")


def _flat(text: str) -> str:
    """띄어쓰기 · 문장부호를 뺀 글자 ("다시 한 번요?" → "다시한번요")."""
    return _SPACE_AND_PUNCT.sub("", text)


def _is_question(text: str) -> bool:
    """물음표로 끝나는가 (글자 입력의 끝 억양). 음성 단계에서는 억양 신호로 대신한다 (ADR-004 8장)."""
    return text.rstrip().endswith(("?", "？"))


def _is_request(tokens: tuple[tuple[str, str], ...]) -> bool:
    """부탁 · 허락 구하기 모양인가: '-어 주다'("가려 주시겠어요?") 또는 '-어도 되다'("가려도 돼요?").

    실제 창구에서는 이런 말을 들으면 직원이 그대로 해 준다. 물음표로 끝나도 고른 답이다 (규칙 6).
    """
    for i, (form, tag) in enumerate(tokens):
        if form == "주" and tag == "VX":
            return True
        if (
            form == "어도"
            and tag == "EC"
            and i + 1 < len(tokens)
            and tokens[i + 1][0] == "되"
        ):
            return True
    return False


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
        self._clarify = [(p, _flat(p)) for p in cfg.get("clarify_phrases", [])]
        words = "|".join(re.escape(w) for w in cfg.get("pardon_words", []))
        self._pardon = re.compile(rf"\s*(?:{words})\s*[?？]+\s*") if words else None
        _tokens(
            "준비"
        )  # 형태소 분석기 모델을 미리 불러와 첫 턴이 느려지지 않게 한다 (응답 시간)

    def score(
        self,
        required_slots: list[str],
        slots: dict[str, list[str]],
        user_text: str,
        *,
        form: str = "open",
    ) -> ScoreResult:
        tokens = _tokens(user_text.strip()) if user_text.strip() else ()
        filled = [
            name
            for name in required_slots
            if any(self._matches(tokens, expr) for expr in slots.get(name, []))
        ]
        passed = bool(tokens) and len(filled) == len(required_slots)
        asks_back = self._asks_back(user_text, tokens)
        echoes = _is_question(user_text) and not _is_request(tokens)
        if passed and form == "choice" and (asks_back or echoes):
            # 양자택일 질문은 직원이 두 갈래 낱말(표시 · 가려)을 먼저 말해 준다. 그 낱말을 되묻는 말
            # ("표시요?" · "표시가 뭐예요?")은 정답 표현이 들어 있어도 대답이 아니라 되묻기다 (규칙 6).
            # 부탁 · 허락 구하기("가려 주시겠어요?" · "가려도 돼요?")는 물음표로 끝나도 고른 답이다
            return ScoreResult(
                passed=False, filled_slots=filled, uncertain=False, clarify=True
            )
        return ScoreResult(
            passed=passed,
            filled_slots=filled,
            uncertain=False,
            clarify=not passed and asks_back,
        )

    def _asks_back(self, user_text: str, tokens: tuple[tuple[str, str], ...]) -> bool:
        """되묻기: "네?"처럼 짧게 되묻거나, 못 알아들었다는 말(clarify_phrases)이 들어 있는가.

        못 알아들었다는 말은 형태소가 끊김 없이 들어 있거나(몰라요 → 모르),
        띄어쓰기 · 문장부호를 뺀 글자가 그대로 들어 있으면(뭐라고요 → 뭐라고) 찾은 것으로 본다.
        """
        if self._pardon is not None and self._pardon.fullmatch(user_text):
            return True
        forms = [form for form, _ in tokens]
        flat = _flat(user_text)
        for phrase, flat_phrase in self._clarify:
            if flat_phrase and flat_phrase in flat:
                return True
            expr = [form for form, _ in _tokens(phrase)]
            if expr and any(
                forms[i : i + len(expr)] == expr
                for i in range(len(forms) - len(expr) + 1)
            ):
                return True
        return False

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

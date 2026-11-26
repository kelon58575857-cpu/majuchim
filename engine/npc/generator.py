"""AI 대사 생성 (plan.md 4-5 · ADR-004).

AI에게는 의도 · 처음 묻는지 다르게 다시 묻는지 · 직전 발화 1개 · 질문 모양만 준다 (P3).
AI는 창구 말투로 처음 묻기와 '다른 표현으로 다시 묻기'만 맡는다. 같은 말 다시 하기와
쉬운 말로 다시 말하기는 진행 관리가 시나리오 파일에 검수해 둔 문장으로 한다.
"""

import logging
import pathlib
import time
from dataclasses import dataclass

from engine.npc.guardrail import GuardrailConfig, check_npc_output
from engine.npc.llm_client import LLMClient

logger = logging.getLogger(__name__)

_MAX_USER_TEXT = 100  # 프롬프트에 넣는 직전 발화 길이 상한
_FIRST = "처음 묻는다."
_REPHRASE = '손님이 알아듣지 못했다. 같은 뜻을 다른 표현으로 다시 묻는다. 앞에서 한 말: "{prev}"'
_FORM_RULES = {
    "choice": "둘 중 하나를 고르는 질문입니다. '~할까요, ~할까요?'처럼 두 가지를 모두 말합니다.",
    "open": "손님이 자기 말로 답할 수 있게 말합니다.",
}


@dataclass(frozen=True)
class NpcLine:
    text: str
    used_fallback: bool
    prompt_version: str  # 예: npc_v2 (미리 쓴 대사만 썼으면 fallback)
    model_name: str  # LLM 미사용 시 none


def _quote_safe(text: str | None) -> str:
    return (text or "").replace('"', "'").replace("\n", " ")[:_MAX_USER_TEXT]


class NpcGenerator:
    def __init__(
        self,
        client: LLMClient | None,
        guardrail: GuardrailConfig,
        prompt_path: str = "prompts/npc_v2.txt",
    ) -> None:
        self._client = client
        self._guardrail = guardrail
        path = pathlib.Path(prompt_path)
        self._prompt_version = path.stem
        self._template = path.read_text(encoding="utf-8")

    def render_prompt(
        self,
        intent: str,
        rephrase: bool,
        last_user_text: str | None,
        prev_npc_text: str | None = None,
        form: str = "open",
    ) -> str:
        situation = (
            _REPHRASE.format(prev=_quote_safe(prev_npc_text)) if rephrase else _FIRST
        )
        return (
            self._template.replace("{{intent}}", intent)
            .replace("{{situation}}", situation)
            .replace("{{last_user_text}}", _quote_safe(last_user_text))
            .replace("{{form_rule}}", _FORM_RULES.get(form, _FORM_RULES["open"]))
        )

    def generate(
        self,
        intent: str,
        fallback_text: str,
        *,
        rephrase: bool = False,
        last_user_text: str | None = None,
        prev_npc_text: str | None = None,
        form: str = "open",
    ) -> NpcLine:
        """창구 말투 대사. 늦거나 안전장치에 걸리면 fallback_text를 쓴다."""
        fallback = NpcLine(fallback_text, True, "fallback", "none")
        if self._client is None:
            return fallback
        prompt = self.render_prompt(
            intent, rephrase, last_user_text, prev_npc_text, form
        )
        started = time.monotonic()
        try:
            raw = self._client.complete(prompt, self._guardrail.timeout_seconds)
        except (
            Exception
        ):  # 시간 초과 · 연결 오류 모두 바로 미리 쓴 대사로 간다 (재시도 없음)
            logger.warning("LLM 호출 실패 — 미리 쓴 대사 사용", exc_info=True)
            return fallback
        text, reason = check_npc_output(
            raw,
            time.monotonic() - started,
            self._guardrail,
            choice_form=form == "choice",
        )
        if text is None:
            logger.warning("안전장치 걸림(%s) — 미리 쓴 대사 사용", reason)
            return fallback
        if rephrase and prev_npc_text and text == prev_npc_text.strip():
            logger.warning("다르게 다시 묻기인데 같은 말 — 미리 쓴 다른 표현 사용")
            return fallback
        return NpcLine(text, False, self._prompt_version, self._client.model_name)

"""AI 대사 생성 (plan.md 4-5). AI에게는 의도 · 다시 묻기 여부 · 직전 발화 1개만 준다 (P3)."""

import logging
import pathlib
import time
from dataclasses import dataclass

from engine.npc.guardrail import GuardrailConfig, check_npc_output
from engine.npc.llm_client import LLMClient

logger = logging.getLogger(__name__)

_MAX_USER_TEXT = 100  # 프롬프트에 넣는 직전 발화 길이 상한


@dataclass(frozen=True)
class NpcLine:
    text: str
    used_fallback: bool
    prompt_version: str  # 예: npc_v1 (미리 쓴 대사만 썼으면 fallback)
    model_name: str  # LLM 미사용 시 none


class NpcGenerator:
    def __init__(
        self,
        client: LLMClient | None,
        guardrail: GuardrailConfig,
        prompt_path: str = "prompts/npc_v1.txt",
    ) -> None:
        self._client = client
        self._guardrail = guardrail
        path = pathlib.Path(prompt_path)
        self._prompt_version = path.stem
        self._template = path.read_text(encoding="utf-8")

    def render_prompt(
        self, intent: str, is_retry: bool, last_user_text: str | None
    ) -> str:
        situation = (
            "앞에서 물은 것을 다시 묻는다. 처음과 다른 표현으로, 더 쉽게 바꿔 묻는다."
            if is_retry
            else "처음 묻는다."
        )
        user_text = (last_user_text or "").replace('"', "'").replace("\n", " ")
        return (
            self._template.replace("{{intent}}", intent)
            .replace("{{situation}}", situation)
            .replace("{{last_user_text}}", user_text[:_MAX_USER_TEXT])
        )

    def generate(
        self,
        intent: str,
        fallback_text: str,
        is_retry: bool,
        last_user_text: str | None,
    ) -> NpcLine:
        fallback = NpcLine(fallback_text, True, "fallback", "none")
        if self._client is None:
            return fallback
        prompt = self.render_prompt(intent, is_retry, last_user_text)
        started = time.monotonic()
        try:
            raw = self._client.complete(prompt, self._guardrail.timeout_seconds)
        except (
            Exception
        ):  # 시간 초과 · 연결 오류 모두 바로 미리 쓴 대사로 간다 (재시도 없음)
            logger.warning("LLM 호출 실패 — 미리 쓴 대사 사용", exc_info=True)
            return fallback
        text, reason = check_npc_output(
            raw, time.monotonic() - started, self._guardrail
        )
        if text is None:
            logger.warning("안전장치 걸림(%s) — 미리 쓴 대사 사용", reason)
            return fallback
        return NpcLine(text, False, self._prompt_version, self._client.model_name)

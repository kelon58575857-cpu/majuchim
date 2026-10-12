"""LLM 호출 — 외부 LLM은 이 파일 한 곳에서만 부른다 (plan.md 5-1).

12장 Q1(제공사 · 모델)이 미결정이라 실제 제공사 연결은 아직 없다. 키가 없거나 제공사가
연결되어 있지 않으면 None을 돌려주고, 이때 엔진은 항상 미리 쓴 대사를 쓴다 (4-5).
"""

import logging
import os
from typing import Protocol

logger = logging.getLogger(__name__)


class LLMClient(Protocol):
    model_name: str

    def complete(self, prompt: str, timeout_seconds: float) -> str:
        """프롬프트를 보내 응답 글자를 받는다. timeout_seconds는 전체 대기 시간 상한이다."""
        ...


def build_llm_client() -> LLMClient | None:
    if not os.environ.get("LLM_API_KEY"):
        return None
    # TODO(Q1): LLM_PROVIDER 확정 후 이 자리에 제공사 연결을 넣는다. 지금은 임시로 사용 안 함.
    logger.warning(
        "LLM_API_KEY는 있지만 제공사가 연결되지 않았다 (Q1 미결정). 미리 쓴 대사를 쓴다."
    )
    return None

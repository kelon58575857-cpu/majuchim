"""LLM 호출 — 외부 LLM은 이 파일 한 곳에서만 부른다 (plan.md 5-1).

제공사는 환경 변수로 고른다 (12장 Q1은 미결정이라 기본값을 두지 않는다).
    LLM_PROVIDER = anthropic | openai | gemini
    LLM_MODEL    = 사용할 모델 이름 (필수)
    LLM_API_KEY  = API 키 (필수, 코드나 로그에 남기지 않는다)
    LLM_BASE_URL = (선택) 호출 주소를 바꿀 때. 로컬 시험용 가짜 서버 등
세 값 중 하나라도 없으면 클라이언트를 만들지 않고, 엔진은 항상 미리 쓴 대사를 쓴다 (4-5).

새 라이브러리 없이 표준 라이브러리만 쓴다. 시간 제한은 '전체 대기 시간' 상한이라서
스레드에서 호출하고 시간이 지나면 기다리지 않는다 (재시도 없음).
"""

import concurrent.futures
import json
import logging
import os
import re
import urllib.error
import urllib.request
from typing import Protocol

logger = logging.getLogger(__name__)

_ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
_OPENAI_URL = "https://api.openai.com/v1/chat/completions"
# 답은 60자 이하지만, 추론(thinking)을 하는 모델은 추론에 토큰을 먼저 써서 200이면 답이 비는 경우가 있었다
# (claude-haiku-5-5, max_tokens로 끊겨 text 블록 없음). 상한일 뿐이라 요금은 실제 사용량만큼 나온다.
_MAX_TOKENS = 1024
_GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)
_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="llm")


class LLMClient(Protocol):
    model_name: str

    def complete(self, prompt: str, timeout_seconds: float) -> str:
        """프롬프트를 보내 응답 글자를 받는다. timeout_seconds는 전체 대기 시간 상한이다."""
        ...


class LLMError(Exception):
    """호출 실패. 메시지에는 키나 사용자 발화를 넣지 않는다."""


def _strip_code_fence(text: str) -> str:
    """모델이 ```json ... ``` 로 감싸 보내는 경우만 벗긴다 (내용은 바꾸지 않는다)."""
    m = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", text, flags=re.DOTALL)
    return m.group(1) if m else text


class _HttpClient:
    def __init__(self, model: str, api_key: str, url: str) -> None:
        self.model_name = model
        self._api_key = api_key
        self._url = url

    def _request(self, prompt: str) -> urllib.request.Request:
        raise NotImplementedError

    def _parse(self, body: dict) -> str:
        raise NotImplementedError

    def complete(self, prompt: str, timeout_seconds: float) -> str:
        request = self._request(prompt)
        # 소켓 시간 제한도 같이 걸어 두어, 늦은 응답을 기다리는 스레드가 오래 남지 않게 한다
        future = _POOL.submit(self._call, request, timeout_seconds)
        try:
            text = future.result(timeout=timeout_seconds)
        except concurrent.futures.TimeoutError:
            # 전체 대기 시간을 넘겼다 (Windows는 닫힌 포트에 연결할 때 약 2초 재시도해서 여기로 온다)
            raise LLMError("LLM 시간 초과") from None
        return _strip_code_fence(text)

    def _call(self, request: urllib.request.Request, timeout_seconds: float) -> str:
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise LLMError(
                f"LLM HTTP {exc.code}"
            ) from None  # 응답 본문은 로그에 남기지 않는다
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LLMError(f"LLM 연결 실패: {type(exc).__name__}") from None
        try:
            return self._parse(body)
        except (KeyError, IndexError, TypeError):
            raise LLMError("LLM 응답 형식을 읽을 수 없다") from None


class AnthropicClient(_HttpClient):
    def _request(self, prompt: str) -> urllib.request.Request:
        payload = {
            "model": self.model_name,
            "max_tokens": _MAX_TOKENS,
            "messages": [{"role": "user", "content": prompt}],
        }
        return urllib.request.Request(
            self._url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )

    def _parse(self, body: dict) -> str:
        return "".join(b["text"] for b in body["content"] if b.get("type") == "text")


class OpenAIClient(_HttpClient):
    def _request(self, prompt: str) -> urllib.request.Request:
        payload = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
        }
        return urllib.request.Request(
            self._url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )

    def _parse(self, body: dict) -> str:
        return body["choices"][0]["message"]["content"]


class GeminiClient(_HttpClient):
    def _request(self, prompt: str) -> urllib.request.Request:
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "maxOutputTokens": _MAX_TOKENS,
                # 추론을 최소로 둔다. 한 줄 대사에 깊은 추론은 필요 없고, 2.5초 제한 안에 들어와야 한다
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        return urllib.request.Request(
            self._url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "content-type": "application/json",
                "x-goog-api-key": self._api_key,  # 키를 주소에 넣지 않는다
            },
            method="POST",
        )

    def _parse(self, body: dict) -> str:
        parts = body["candidates"][0]["content"]["parts"]
        return "".join(p["text"] for p in parts if not p.get("thought") and "text" in p)


def build_llm_client() -> LLMClient | None:
    """환경 변수로 클라이언트를 만든다. 설정이 부족하면 None (항상 미리 쓴 대사)."""
    provider = (os.environ.get("LLM_PROVIDER") or "").strip().lower()
    model = (os.environ.get("LLM_MODEL") or "").strip()
    key = (os.environ.get("LLM_API_KEY") or "").strip()
    base_url = (os.environ.get("LLM_BASE_URL") or "").strip()
    if not (provider and model and key):
        return None
    if provider == "anthropic":
        return AnthropicClient(model, key, base_url or _ANTHROPIC_URL)
    if provider == "openai":
        return OpenAIClient(model, key, base_url or _OPENAI_URL)
    if provider == "gemini":
        return GeminiClient(model, key, base_url or _GEMINI_URL.format(model=model))
    logger.warning("알 수 없는 LLM_PROVIDER '%s' — 미리 쓴 대사만 쓴다", provider)
    return None

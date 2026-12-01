"""LLM 클라이언트 시험 — 실제 호출 없이 로컬 가짜 HTTP 서버로 확인한다."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import cli
from engine.npc.generator import NpcGenerator
from engine.npc.guardrail import load_guardrail
from engine.npc.llm_client import (
    AnthropicClient,
    GeminiClient,
    LLMError,
    OpenAIClient,
    build_llm_client,
)
from engine.orchestrator import Orchestrator
from engine.scenario import load_scenarios

KEY = "sk-test-SECRET-123"
SID = "community_center_certificate"


class FakeServer:
    """요청을 기록하고, 설정한 응답 · 지연 · 상태 코드로 답한다."""

    def __init__(self):
        self.requests: list[dict] = []
        self.reply_text = json.dumps(
            {"npc_text": "어떤 일로 오셨어요?"}, ensure_ascii=False
        )
        self.delay = 0.0
        self.status = 200
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("content-length", 0))
                body = json.loads(self.rfile.read(length))
                headers = {
                    k.lower(): v for k, v in self.headers.items()
                }  # 대소문자 구분 없이
                outer.requests.append(
                    {"path": self.path, "headers": headers, "body": body}
                )
                time.sleep(outer.delay)
                if outer.status != 200:
                    self.send_response(outer.status)
                    self.end_headers()
                    self.wfile.write(b'{"error": "secret detail"}')
                    return
                if self.path.endswith(":generateContent"):
                    payload = {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {"text": "생각", "thought": True},
                                        {"text": outer.reply_text},
                                    ]
                                }
                            }
                        ]
                    }
                elif self.path.endswith("/messages"):
                    payload = {"content": [{"type": "text", "text": outer.reply_text}]}
                else:
                    payload = {"choices": [{"message": {"content": outer.reply_text}}]}
                data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def server():
    with FakeServer() as s:
        yield s


def test_anthropic_request_shape_and_response(server):
    client = AnthropicClient("m-1", KEY, f"{server.base}/v1/messages")
    text = client.complete("프롬프트", 2.5)
    assert json.loads(text) == {"npc_text": "어떤 일로 오셨어요?"}
    req = server.requests[0]
    assert req["headers"]["x-api-key"] == KEY
    assert "anthropic-version" in req["headers"]
    assert req["body"]["model"] == "m-1"
    assert req["body"]["messages"] == [{"role": "user", "content": "프롬프트"}]


def test_openai_request_shape_and_response(server):
    client = OpenAIClient("m-2", KEY, f"{server.base}/v1/chat/completions")
    assert json.loads(client.complete("프롬프트", 2.5))["npc_text"]
    req = server.requests[0]
    assert req["headers"]["authorization"] == f"Bearer {KEY}"
    assert req["body"]["model"] == "m-2"


def test_gemini_request_shape_and_response(server):
    client = GeminiClient(
        "m-3", KEY, f"{server.base}/v1beta/models/m-3:generateContent"
    )
    assert json.loads(client.complete("프롬프트", 2.5))["npc_text"]  # 추론 조각은 뺀다
    req = server.requests[0]
    assert req["headers"]["x-goog-api-key"] == KEY
    assert KEY not in req["path"]  # 주소에 키가 남지 않는다
    assert req["body"]["contents"] == [{"parts": [{"text": "프롬프트"}]}]
    assert req["body"]["generationConfig"]["maxOutputTokens"] >= 1024
    assert req["body"]["generationConfig"]["thinkingConfig"] == {
        "thinkingLevel": "minimal"
    }


def test_code_fence_is_stripped_but_content_is_not_changed(server):
    server.reply_text = '```json\n{"npc_text": "신분증 보여주시겠어요?"}\n```'
    client = AnthropicClient("m", KEY, f"{server.base}/v1/messages")
    assert json.loads(client.complete("p", 2.5)) == {
        "npc_text": "신분증 보여주시겠어요?"
    }
    server.reply_text = "그냥 글자"
    assert client.complete("p", 2.5) == "그냥 글자"


def test_total_timeout_does_not_wait_for_slow_response(server):
    server.delay = 1.5
    client = AnthropicClient("m", KEY, f"{server.base}/v1/messages")
    started = time.monotonic()
    with pytest.raises(
        LLMError
    ):  # 시간 초과도 LLMError로 (호출하는 쪽은 LLMError만 받는다)
        client.complete("p", 0.3)
    assert time.monotonic() - started < 1.0


def test_total_timeout_is_an_llm_error_on_every_os(monkeypatch):
    # 연결이 오래 걸려 전체 대기 시간을 넘기는 경우 (Windows는 닫힌 포트에 약 2초 재시도한다)
    monkeypatch.setattr(
        AnthropicClient, "_call", lambda self, request, timeout: time.sleep(1)
    )
    client = AnthropicClient("m", KEY, "http://127.0.0.1:9/v1/messages")
    with pytest.raises(LLMError, match="시간 초과"):
        client.complete("p", 0.2)


def test_http_error_raises_without_leaking_key_or_body(server):
    server.status = 500
    client = AnthropicClient("m", KEY, f"{server.base}/v1/messages")
    with pytest.raises(LLMError) as err:
        client.complete("p", 2.5)
    assert KEY not in str(err.value) and "secret detail" not in str(err.value)
    assert "500" in str(err.value)


def test_connection_failure_raises_llm_error():
    client = AnthropicClient("m", KEY, "http://127.0.0.1:9/v1/messages")  # 닫힌 포트
    with pytest.raises(LLMError):
        client.complete("p", 1.0)


def test_build_client_from_env(monkeypatch):
    for name in ("LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY", "LLM_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    assert build_llm_client() is None  # 아무 것도 없으면 미사용
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("LLM_API_KEY", KEY)
    assert build_llm_client() is None  # 모델이 없으면 미사용 (기본값을 두지 않는다)
    monkeypatch.setenv("LLM_MODEL", "m-1")
    assert isinstance(build_llm_client(), AnthropicClient)
    monkeypatch.setenv("LLM_PROVIDER", "OpenAI")
    assert isinstance(build_llm_client(), OpenAIClient)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    assert isinstance(build_llm_client(), GeminiClient)
    monkeypatch.setenv("LLM_PROVIDER", "unknown")
    assert build_llm_client() is None


def test_engine_uses_real_http_client_and_survives_failures(server):
    npc = NpcGenerator(
        AnthropicClient("m", KEY, f"{server.base}/v1/messages"), load_guardrail()
    )
    eng = Orchestrator(load_scenarios("scenarios"), npc_generator=npc)
    s = eng.start(SID)
    assert (s.npc_text, s.used_fallback) == ("어떤 일로 오셨어요?", False)

    server.reply_text = json.dumps(
        {"npc_text": "정답이 틀렸어요."}, ensure_ascii=False
    )  # 금칙어
    r = eng.turn(s.session_id, "등본이요")
    assert (r.npc_text, r.used_fallback) == (
        "신분증 보여주시겠어요?",
        True,
    )  # 미리 쓴 대사
    assert r.node_id == "id_check"  # 진행은 AI와 무관

    server.status = 500
    r = eng.turn(s.session_id, "여기요")
    assert r.used_fallback is True and r.node_id == "detail"


def test_llm_bench_reports_diversity_and_latency(server, monkeypatch, capsys):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("LLM_MODEL", "m")
    monkeypatch.setenv("LLM_API_KEY", KEY)
    monkeypatch.setenv("LLM_BASE_URL", f"{server.base}/v1/messages")
    assert cli.main(["--llm-bench", "3"]) == 0
    out = capsys.readouterr().out
    assert "서로 다른 대사 1종" in out and "미충족" in out  # 같은 답만 내는 가짜 서버
    assert KEY not in out


def test_llm_bench_without_config_explains(monkeypatch, capsys):
    for name in ("LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    assert cli.main(["--llm-bench", "3"]) == 2
    assert "LLM_API_KEY" in capsys.readouterr().out

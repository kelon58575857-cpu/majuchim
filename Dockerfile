# 팀 서버(1 vCPU / 1GB)용. 로컬 Whisper(faster-whisper)는 넣지 않는다 — STT는 Google(--extra cloud)을 쓴다.
# 서버는 워커 1개로 실행한다 (세션이 메모리에 있음, plan.md 4-1).
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --extra cloud
COPY api ./api
COPY engine ./engine
COPY voice ./voice
COPY config ./config
COPY prompts ./prompts
COPY scenarios ./scenarios
COPY tools ./tools
# VOICE_LAB(개발용 시험 화면)은 이미지에 넣지 않는다 — 인터넷에 열리면 안 된다
ENV PATH="/app/.venv/bin:$PATH" DATABASE_URL=sqlite:////data/majuchim.db \
    VOICE_STT_PROVIDER=google VOICE_TTS_PROVIDER=gtts \
    GOOGLE_APPLICATION_CREDENTIALS=/secrets/key.json VOICE_TTS_CACHE_DIR=/data/tts
EXPOSE 9021
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "9021", "--workers", "1"]

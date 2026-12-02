"""웹 앱이 서버와 다른 주소(예: localhost:8081)에서 열릴 때만 켜는 CORS 설정 (plan.md 4-2 경로 · 요청 · 응답은 그대로).

환경 변수 CORS_ORIGINS="http://localhost:8081,https://..." (쉼표 구분). 비어 있으면 CORS를 켜지 않는다.
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 브라우저 JS가 읽을 수 있게 열어 줄 응답 헤더. 열지 않으면 웹에서는 읽을 수 없다.
EXPOSE_HEADERS = [
    "x-duration-ms",
    "x-synth-ms",
]  # x-synth-ms: 음성 합성 지연 (#31 승인 대기)


def cors_origins() -> list[str]:
    return [
        o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()
    ]


def add_cors(app: FastAPI, origins: list[str] | None = None) -> None:
    origins = cors_origins() if origins is None else origins
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "POST"],
            allow_headers=["*"],
            expose_headers=EXPOSE_HEADERS,
        )

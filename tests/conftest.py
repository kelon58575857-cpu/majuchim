"""테스트는 항상 SQLite 메모리 DB를 쓴다 (plan.md 7-4). 테스트가 DB 파일을 만들지 않게 한다."""

import os

os.environ["DATABASE_URL"] = "sqlite://"  # 다른 모듈을 불러오기 전에 설정해야 한다

import pytest

from engine.db import make_engine


@pytest.fixture
def db_engine():
    return make_engine("sqlite://")

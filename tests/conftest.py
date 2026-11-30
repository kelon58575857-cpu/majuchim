"""테스트는 항상 SQLite 메모리 DB를 쓴다 (plan.md 7-4). 테스트가 DB 파일을 만들지 않게 한다."""

import os

os.environ["DATABASE_URL"] = "sqlite://"  # 다른 모듈을 불러오기 전에 설정해야 한다

import pytest

from engine.db import make_engine

# 테스트용 seed: 주민센터 돌발질문이 '낼 곳 → 뒷자리'로 나오고, 다른 표현은 각 목록의 첫 번째가 나온다.
# 테스트의 입력 열(INPUTS)이 이 순서에 맞춰져 있다. 진행이 seed에 달린 테스트는 이 값을 직접 넘긴다
# (from conftest import TEST_SEED). 여러 seed로 보는 테스트는 test_integration.py에 있다.
TEST_SEED = 25


@pytest.fixture(autouse=True)
def fixed_seed(monkeypatch):
    """안전망: seed를 주지 않고 시작한 회기도 테스트에서는 TEST_SEED로 시작한다 (실제로는 회기마다 새로 뽑는다).

    기준 테스트(완료 기준 5 · 9, 동일성)는 이 고정에 기대지 않고 seed를 직접 넘긴다.
    새로 뽑는 동작을 보는 테스트는 monkeypatch.undo()로 이 고정을 푼다.
    """
    monkeypatch.setattr("engine.orchestrator.secrets.randbelow", lambda n: TEST_SEED)


@pytest.fixture
def db_engine():
    return make_engine("sqlite://")

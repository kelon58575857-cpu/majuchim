from fastapi.testclient import TestClient

from api.main import app
from engine import build_engine

SID = "community_center_certificate"
INPUTS = ["등본이요", "여기요", "한 통이요", "빼주세요", "그냥 여기서 할게요"]
client = TestClient(app)


def test_health_and_scenarios():
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/scenarios").json() == [
        {"scenario_id": SID, "title": "주민센터에서 주민등록등본 떼기"}
    ]


def test_session_errors():
    r = client.post("/sessions", json={"scenario_id": "nope"})
    assert (r.status_code, r.json()) == (404, {"detail": "scenario_not_found"})
    r = client.post("/sessions/nope/turns", json={"user_text": "x"})
    assert (r.status_code, r.json()) == (404, {"detail": "session_not_found"})
    assert client.post("/sessions", json={"scenario_id": SID}).status_code == 200
    sid = client.post("/sessions", json={"scenario_id": SID}).json()["session_id"]
    assert client.post(f"/sessions/{sid}/turns", json={}).status_code == 422
    for t in INPUTS:
        client.post(f"/sessions/{sid}/turns", json={"user_text": t})
    r = client.post(f"/sessions/{sid}/turns", json={"user_text": "또"})
    assert (r.status_code, r.json()) == (409, {"detail": "session_finished"})


def test_client_ts_optional_and_accepted():
    sid = client.post("/sessions", json={"scenario_id": SID}).json()["session_id"]
    ts = {"npc_output_end": 1759370000000, "user_input_start": 1759370004200}
    r = client.post(
        f"/sessions/{sid}/turns", json={"user_text": "등본", "client_ts": ts}
    )
    assert r.status_code == 200 and r.json()["node_id"] == "id_check"


def test_direct_path_equals_api_path():
    eng = build_engine()
    s = eng.start(SID)
    direct = [eng.turn(s.session_id, t).node_id for t in INPUTS]
    sid = client.post("/sessions", json={"scenario_id": SID}).json()["session_id"]
    via_api = [
        client.post(f"/sessions/{sid}/turns", json={"user_text": t}).json()["node_id"]
        for t in INPUTS
    ]
    assert direct == via_api


def test_response_has_used_fallback_and_blank_text_is_not_422():
    sid_resp = client.post("/sessions", json={"scenario_id": SID}).json()
    assert sid_resp["used_fallback"] is True
    r = client.post(
        f"/sessions/{sid_resp['session_id']}/turns", json={"user_text": " "}
    )
    assert r.status_code == 200 and r.json()["passed"] is False and r.json()["hint"]


def test_start_response_carries_first_hint():
    # 약속 v0.1: 첫 질문과 함께 보여줄 힌트를 시작 응답에 싣는다 (4-1 · 4-4 힌트 페이딩)
    started = client.post("/sessions", json={"scenario_id": SID}).json()
    assert started["hint"] == "'등본 떼러 왔어요'라고 말해보세요"
    assert started["hint"] not in started["npc_text"]  # 직원 대사와 따로 (D14)


def test_client_ts_is_strict():
    sid = client.post("/sessions", json={"scenario_id": SID}).json()["session_id"]
    url = f"/sessions/{sid}/turns"
    bad = [
        {"npcOutputEnd": 1},  # 모르는 키
        {"npc_output_end": 1.5},  # 소수
        {"npc_output_end": "123"},  # 문자열
    ]
    for ts in bad:
        assert (
            client.post(url, json={"user_text": "x", "client_ts": ts}).status_code
            == 422
        ), ts
    assert (
        client.post(url, json={"user_text": "x", "client_ts": None}).status_code == 200
    )

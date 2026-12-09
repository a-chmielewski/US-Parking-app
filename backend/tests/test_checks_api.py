from fastapi.testclient import TestClient

from parking.main import app

client = TestClient(app)

BODY = {
    "stay": {
        "start": "2026-12-09T10:00:00-08:00",
        "end": "2026-12-09T12:00:00-08:00",
        "time_zone": "America/Los_Angeles",
    },
    "vehicle_location": {"point": {"lat": 37.7749, "lon": -122.4194}},
}


def test_healthz():
    assert client.get("/healthz").json() == {"status": "ok"}


def test_mock_check_is_simulated_and_never_claims_free_or_allowed():
    resp = client.post("/v1/checks", json=BODY)
    assert resp.status_code == 201
    d = resp.json()
    assert d["simulated"] is True
    assert d["parking_status"] == "unknown"
    assert d["payment_status"] == "unknown"
    assert d["answer_mode"] == "insufficient_evidence"


def test_get_check_roundtrip_and_404():
    d = client.post("/v1/checks", json=BODY).json()
    assert client.get(f"/v1/checks/{d['decision_id']}").json() == d
    assert client.get("/v1/checks/does-not-exist").status_code == 404


def test_idempotency_key_returns_same_decision_and_rejects_mismatch():
    h = {"Idempotency-Key": "abc-123"}
    first = client.post("/v1/checks", json=BODY, headers=h).json()
    again = client.post("/v1/checks", json=BODY, headers=h).json()
    assert first["decision_id"] == again["decision_id"]
    other = {**BODY, "notes": "different"}
    assert client.post("/v1/checks", json=other, headers=h).status_code == 409


def test_feedback():
    d = client.post("/v1/checks", json=BODY).json()
    r = client.post(f"/v1/checks/{d['decision_id']}/feedback", json={"verdict": "correct"})
    assert r.status_code == 202

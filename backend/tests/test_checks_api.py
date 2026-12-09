from conftest import SIGN_CASES

STAY = {
    "start": "2026-12-07T10:00:00-08:00",
    "end": "2026-12-07T11:30:00-08:00",
    "time_zone": "America/Los_Angeles",
}
LOCATION_ONLY = {"stay": STAY, "vehicle_location": {"point": {"lat": 37.7749, "lon": -122.4194}}}


def upload(client, data: bytes, content_type: str = "image/jpeg"):
    return client.post("/v1/photos", files={"file": ("sign.jpg", data, content_type)})


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_location_only_is_insufficient_and_never_free(client):
    resp = client.post("/v1/checks", json=LOCATION_ONLY)
    assert resp.status_code == 201
    d = resp.json()
    assert d["parking_status"] == "unknown"
    assert d["payment_status"] == "unknown"
    assert d["answer_mode"] == "insufficient_evidence"
    assert d["confidence"] == "none"


def test_get_check_roundtrip_and_404(client):
    d = client.post("/v1/checks", json=LOCATION_ONLY).json()
    assert client.get(f"/v1/checks/{d['decision_id']}").json() == d
    assert client.get("/v1/checks/does-not-exist").status_code == 404


def test_idempotency_key_returns_same_decision_and_rejects_mismatch(client):
    h = {"Idempotency-Key": "abc-123"}
    first = client.post("/v1/checks", json=LOCATION_ONLY, headers=h).json()
    again = client.post("/v1/checks", json=LOCATION_ONLY, headers=h).json()
    assert first["decision_id"] == again["decision_id"]
    other = {**LOCATION_ONLY, "notes": "different"}
    assert client.post("/v1/checks", json=other, headers=h).status_code == 409


def test_feedback(client):
    d = client.post("/v1/checks", json=LOCATION_ONLY).json()
    r = client.post(f"/v1/checks/{d['decision_id']}/feedback", json={"verdict": "correct"})
    assert r.status_code == 202


def test_upload_rejects_unsupported_type_and_empty(client):
    assert upload(client, b"hello", "text/plain").status_code == 415
    assert upload(client, b"").status_code == 400


def test_photo_check_end_to_end_with_fixture_extractor(client, extractor):
    image = b"fake-jpeg-bytes-meter-sign"
    extractor.register(image, SIGN_CASES["illus-meter-2hr-except-permit"]["truth"])
    photo_id = upload(client, image).json()["photo_id"]

    body = {
        "stay": STAY,
        "photos": [{"photo_id": photo_id, "role": "sign_stack_wide"}],
        "user_confirms_only_signs": True,
    }
    d = client.post("/v1/checks", json=body).json()
    assert d["simulated"] is True
    assert d["answer_mode"] == "sign_based"
    assert d["parking_status"] == "allowed"
    assert d["payment_status"] == "required"
    assert d["total_price"] == {"amount_cents": 450, "currency": "USD"}
    assert d["max_stay_minutes"] == 120
    assert d["confidence"] == "medium"
    assert d["explanation"].startswith("[Simulated] Payment is required")
    assert any(a["action"] == "pay" for a in d["next_actions"])


def test_photo_check_without_confirmation_cannot_say_allowed(client, extractor):
    image = b"fake-jpeg-bytes-meter-sign-2"
    extractor.register(image, SIGN_CASES["illus-meter-2hr-except-permit"]["truth"])
    photo_id = upload(client, image).json()["photo_id"]
    d = client.post("/v1/checks", json={"stay": STAY, "photos": [{"photo_id": photo_id}]}).json()
    assert d["parking_status"] == "unknown"
    assert d["payment_status"] == "required"
    assert d["confidence"] == "low"
    assert "Is this the only sign that governs your space?" in [a["prompt"] for a in d["next_actions"]]


def test_unknown_photo_is_insufficient(client):
    photo_id = upload(client, b"never-labelled").json()["photo_id"]
    d = client.post("/v1/checks", json={"stay": STAY, "photos": [{"photo_id": photo_id}]}).json()
    assert d["answer_mode"] == "insufficient_evidence"
    assert d["parking_status"] == "unknown"
    assert d["payment_status"] == "unknown"
    assert any(m["kind"] == "unreadable_sign" for m in d["missing_context"])


def test_missing_photo_id_is_reported(client):
    d = client.post("/v1/checks", json={"stay": STAY, "photos": [{"photo_id": "0" * 32}]}).json()
    assert d["answer_mode"] == "insufficient_evidence"
    assert any("not found" in m["detail"] for m in d["missing_context"])


def test_cors_allows_expo_web_dev_origin(client):
    r = client.options(
        "/v1/checks",
        headers={
            "Origin": "http://localhost:8081",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,idempotency-key",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:8081"

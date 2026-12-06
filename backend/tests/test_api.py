from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_estimate_endpoint_returns_ledger():
    response = client.post("/v1/claims/estimate", json={
        "lines": [{"id": "a", "description": "Hospital charges", "amount": "10000.00", "potentially_admissible": True}],
        "sum_insured_remaining": "20000.00",
        "deductible": "1000.00",
        "copay_rate": "0.10"
    })
    assert response.status_code == 200
    body = response.json()
    assert body["insurer_estimate"] == "8100.00"
    assert body["customer_liability"] == "1900.00"
    assert body["ledger"][-1]["kind"] == "customer_liability"


def test_estimate_endpoint_rejects_negative_amount():
    response = client.post("/v1/claims/estimate", json={
        "lines": [{"id": "a", "description": "Bad line", "amount": "-10", "potentially_admissible": True}],
        "sum_insured_remaining": "1000"
    })
    assert response.status_code == 422

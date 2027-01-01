import pytest
from fastapi.testclient import TestClient

from matcher.api import main

VALID = {
    "candidate_resume": "BSCS grad skilled in Python, SQL, FastAPI, Git.",
    "candidate_years_exp": 1.5,
    "job_title": "Junior AI Engineer",
    "required_skills": ["python", "fastapi", "sql", "docker"],
    "preferred_skills": ["pytest", "redis"],
}


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as test_client:
        yield test_client


def test_healthz(client):
    body = client.get("/healthz").json()
    assert body["status"] == "ok" and body["model_version"]


def test_valid_match_and_missing_skill(client):
    response = client.post("/api/v1/match", json=VALID)
    assert response.status_code == 200
    body = response.json()
    assert body["matched_required"] == ["fastapi", "python", "sql"]
    assert body["missing_required"] == ["docker"]
    assert 0 <= body["score"] <= 100 and body["latency_ms"] >= 0
    assert body["request_id"].startswith("req_")


@pytest.mark.parametrize("change", [
    {"candidate_years_exp": -1},
    {"candidate_years_exp": "2"},
    {"required_skills": []},
    {"required_skills": ["python"] * 101},
    {"preferred_skills": ["x" * 101]},
    {"candidate_resume": "x" * 50_001},
    {"candidate_resume": "é" * 30_000},
    {"job_title": "   "},
    {"unknown_field": 1},
])
def test_invalid_payloads(client, change):
    response = client.post("/api/v1/match", json={**VALID, **change})
    assert response.status_code == 422
    assert len(response.content) < 2_000  # input is not echoed back


def test_missing_field(client):
    body = {k: v for k, v in VALID.items() if k != "job_title"}
    assert client.post("/api/v1/match", json=body).status_code == 422


def test_malformed_json(client):
    response = client.post("/api/v1/match", content="{bad",
                           headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_model_is_loaded_only_once(monkeypatch):
    calls = []
    real = main.build_matcher
    monkeypatch.setattr(main, "build_matcher", lambda: calls.append(1) or real())
    with TestClient(main.app) as local:
        local.post("/api/v1/match", json=VALID)
        local.post("/api/v1/match", json=VALID)
    assert len(calls) == 1

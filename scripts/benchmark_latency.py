import sys
import time
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from matcher.api.main import app  # noqa: E402

PAYLOAD = {
    "candidate_resume": "BSCS grad skilled in Python, SQL, FastAPI, Git.",
    "candidate_years_exp": 1.5,
    "job_title": "Junior AI Engineer",
    "required_skills": ["python", "fastapi", "sql", "docker"],
    "preferred_skills": ["pytest", "redis"],
}


def call(client):
    start = time.perf_counter()
    client.post("/api/v1/match", json=PAYLOAD).raise_for_status()
    return (time.perf_counter() - start) * 1000


def report(name, times):
    p50, p95, p99 = np.percentile(times, [50, 95, 99])
    print(f"{name}: p50={p50:.2f} ms, p95={p95:.2f} ms, p99={p99:.2f} ms")


with TestClient(app) as client:
    for _ in range(5):  # warm-up
        call(client)
    report("Single match (100 requests)", [call(client) for _ in range(100)])
    report("20-job list (100 runs)", [sum(call(client) for _ in range(20)) for _ in range(100)])
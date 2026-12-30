import hashlib
import json
from pathlib import Path

import pytest

from matcher.ranking.hybrid_matcher import HybridMatcher, load_config

ROOT = Path(__file__).resolve().parents[1]
JOB = {"job_id": "J1", "title": "Junior Python Developer",
       "required_skills": ["Python", "FastAPI", "SQL", "Git"],
       "preferred_skills": ["Docker", "Redis"]}


@pytest.fixture(scope="module")
def matcher():
    return HybridMatcher([JOB])


def cand(skills, text="", years=0):
    return {"candidate_id": "C1", "raw_skills": skills, "resume_text": text, "years_exp": years}


def test_cap_below_half_mandatory(matcher):
    text = "Junior Python Developer FastAPI SQL Git Docker Redis"
    result = matcher.score(cand(["Python", "Docker", "Redis"]), JOB)
    assert result.score <= 55.0
    # Force a total above 55 so the cap itself is exercised.
    config = load_config()
    config["weights"] = {"mandatory_skills": 0.1, "preferred_skills": 0.8,
                         "text_similarity": 0.0, "experience_alignment": 0.1}
    capped = HybridMatcher([JOB], config).score(cand(["Python", "Docker", "Redis"], text), {**JOB, "required_skills": ["Java", "Go", "Rust"]})
    assert capped.cap_applied and capped.score == 55.0
    assert capped.score_breakdown["cap_adjustment"] < 0


def test_no_cap_at_exactly_half(matcher):
    result = matcher.score(cand(["Python", "FastAPI", "Docker", "Redis"]), JOB)
    assert not result.cap_applied and result.score > 55.0


@pytest.mark.parametrize("candidate", [
    cand([]),
    cand(["Python", "FastAPI", "SQL", "Git", "Docker", "Redis"], "Junior Python Developer", 20),
    cand(["python"] * 500, "python " * 1000, -3),
])
def test_bounds(matcher, candidate):
    result = matcher.score(candidate, JOB)
    assert 0.0 <= result.score <= 100.0
    assert sum(result.score_breakdown.values()) == pytest.approx(result.score, abs=0.05)
    assert all(v >= 0 for k, v in result.score_breakdown.items() if k != "cap_adjustment")


def test_attribution_and_aliases(matcher):
    result = matcher.score(cand(["python ", "Fast API", "postgres"]), JOB)
    assert result.matched_required == ["fastapi", "python"]
    assert result.missing_required == ["git", "sql"]


def test_deterministic(matcher):
    c = cand(["Python"], "Built APIs with FastAPI.")
    assert matcher.score(c, JOB) == matcher.score(c, JOB)


def test_invalid_inputs(matcher):
    with pytest.raises(ValueError):
        matcher.score(cand([]), {**JOB, "required_skills": []})
    with pytest.raises(ValueError):
        matcher.score(cand([], "x" * 50_001), JOB)


def test_bad_weights_rejected(tmp_path):
    config = load_config()
    config["weights"]["mandatory_skills"] = 0.9
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError):
        load_config(path)


def test_golden_set_is_frozen():
    data = (ROOT / "eval" / "golden_v1.jsonl").read_bytes()
    assert hashlib.sha256(data).hexdigest() == (ROOT / "eval" / "golden_v1.sha256").read_text().strip()
    assert len(data.splitlines()) == 120

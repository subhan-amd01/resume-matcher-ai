from datetime import datetime

from matcher.data_gen import END, START, generate, write_jsonl


def test_same_seed_is_byte_identical(tmp_path):
    write_jsonl(generate(42), tmp_path / "a")
    write_jsonl(generate(42), tmp_path / "b")
    for name in ("candidates", "jobs", "outcomes"):
        first = (tmp_path / "a" / f"{name}.jsonl").read_bytes()
        second = (tmp_path / "b" / f"{name}.jsonl").read_bytes()
        assert first == second


def test_different_seed_changes_data():
    assert generate(42) != generate(7)


def test_counts_and_schema():
    data = generate(42)
    assert [len(data[k]) for k in ("candidates", "jobs", "outcomes")] == [300, 60, 1200]
    assert set(data["candidates"][0]) == {"candidate_id", "city", "years_exp", "raw_skills", "resume_text"}
    assert set(data["jobs"][0]) == {"job_id", "title", "required_skills", "preferred_skills", "created_at"}
    assert set(data["outcomes"][0]) == {"candidate_id", "job_id", "applied_at", "shortlisted"}


def test_outcomes_are_consistent():
    data = generate(42)
    cands = {c["candidate_id"] for c in data["candidates"]}
    created = {j["job_id"]: datetime.fromisoformat(j["created_at"]) for j in data["jobs"]}
    pairs = set()
    for o in data["outcomes"]:
        applied = datetime.fromisoformat(o["applied_at"])
        assert o["candidate_id"] in cands
        assert START <= created[o["job_id"]] <= applied <= END
        assert o["shortlisted"] in (0, 1)
        pairs.add((o["candidate_id"], o["job_id"]))
    assert len(pairs) == 1200
    months = {o["applied_at"][:7] for o in data["outcomes"]}
    assert len(months) == 6


def test_messiness_present():
    data = generate(42)
    skills = [s for c in data["candidates"] for s in c["raw_skills"]]
    assert any(s != s.strip() for s in skills)
    assert any(s == "python" for s in skills) and any(s == "Python" for s in skills)
    assert any(s.lower().strip() == "nodejs" for s in skills)
    assert any(c["years_exp"] == 0 and len(c["raw_skills"]) <= 2 for c in data["candidates"])

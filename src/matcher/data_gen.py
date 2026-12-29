"""Seeded synthetic data: candidates, jobs and application outcomes.

Run:  python src/matcher/data_gen.py [--seed 42] [--out data/synthetic]

Determinism rules: one local random.Random(seed), no wall-clock time,
no iteration over sets, fixed JSON key order and LF line endings.
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

N_CANDIDATES, N_JOBS, N_OUTCOMES = 300, 60, 1200
# Fixed six-month window (never use datetime.now()).
START = datetime(2026, 1, 1)
END = datetime(2026, 6, 30, 23, 59, 59)

CITIES = ["Lahore", "Karachi", "Islamabad", "Rawalpindi", "Faisalabad",
          "Sargodha", "Multan", "Peshawar", "Remote"]

ROLES = {
    "Backend Developer": ["Python", "FastAPI", "Django", "PostgreSQL", "Docker", "REST API", "Git", "Redis"],
    "Frontend Developer": ["JavaScript", "TypeScript", "React", "HTML", "CSS", "Git", "Next.js"],
    "Full Stack Developer": ["JavaScript", "Node.js", "React", "MongoDB", "REST API", "Docker", "Git"],
    "Data Analyst": ["SQL", "Excel", "Python", "Pandas", "Power BI", "Statistics"],
    "ML Engineer": ["Python", "Scikit-learn", "PyTorch", "Pandas", "SQL", "Docker", "Machine Learning"],
    "DevOps Engineer": ["Linux", "Docker", "Kubernetes", "AWS", "CI/CD", "Git", "Python"],
}

ALIASES = {
    "Node.js": ["NodeJS", "node js"],
    "JavaScript": ["JS", "Javascript"],
    "TypeScript": ["TS"],
    "PostgreSQL": ["Postgres", "postgre sql"],
    "React": ["ReactJS", "React.js"],
    "Scikit-learn": ["sklearn", "scikit learn"],
    "Machine Learning": ["ML"],
    "Kubernetes": ["k8s"],
    "REST API": ["REST APIs", "RESTful API"],
    "Power BI": ["PowerBI"],
    "Next.js": ["NextJS"],
}


def _messy(rng: random.Random, skill: str) -> str:
    """Randomly apply an alias, odd casing or stray whitespace."""
    if skill in ALIASES and rng.random() < 0.35:
        skill = rng.choice(ALIASES[skill])
    roll = rng.random()
    if roll < 0.15:
        return skill.lower()
    if roll < 0.20:
        return skill.upper()
    if roll < 0.28:
        return skill.lower() + " "
    if roll < 0.32:
        return " " + skill
    return skill


def _timestamp(rng: random.Random, start: datetime, end: datetime) -> datetime:
    return start + timedelta(seconds=rng.randint(0, int((end - start).total_seconds())))


def _candidates(rng: random.Random) -> tuple[list[dict], dict[str, list[str]]]:
    """Return candidate records plus their clean skills (used only for labels)."""
    records, clean = [], {}
    for i in range(1, N_CANDIDATES + 1):
        cid = f"C{i:04d}"
        role = rng.choice(list(ROLES))
        fresh = rng.random() < 0.25
        years = 0 if fresh else rng.randint(1, 12)
        sparse = rng.random() < (0.40 if fresh else 0.05)
        count = rng.randint(0, 2) if sparse else rng.randint(3, len(ROLES[role]))
        skills = rng.sample(ROLES[role], count)
        raw = [_messy(rng, s) for s in skills]
        city = rng.choice(CITIES)

        if sparse:
            text = rng.choice(["Fresh graduate looking for an opportunity.",
                               f"Interested in {role} roles.", ""])
        else:
            intro = "Fresh graduate" if fresh else f"{years} years of experience"
            text = f"{intro} targeting {role} roles. Skills: {', '.join(raw)}."

        clean[cid] = skills
        records.append({"candidate_id": cid, "city": city, "years_exp": years,
                        "raw_skills": raw, "resume_text": text})
    return records, clean


def _jobs(rng: random.Random) -> tuple[list[dict], dict[str, tuple]]:
    records, clean = [], {}
    for i in range(1, N_JOBS + 1):
        jid = f"J{i:03d}"
        role = rng.choice(list(ROLES))
        picked = rng.sample(ROLES[role], rng.randint(4, 6))
        cut = rng.randint(2, 4)
        required, preferred = picked[:cut], picked[cut:]
        # Leave the last month free so every job has time to receive applications.
        created = _timestamp(rng, START, END - timedelta(days=30))
        clean[jid] = (required, preferred, created)
        records.append({"job_id": jid,
                        "title": f"{rng.choice(['Junior', 'Mid-level', 'Senior'])} {role}",
                        "required_skills": [_messy(rng, s) for s in required],
                        "preferred_skills": [_messy(rng, s) for s in preferred],
                        "created_at": created.isoformat()})
    return records, clean


def _outcomes(rng: random.Random, candidates: list[dict], cand_skills: dict,
              job_skills: dict) -> list[dict]:
    years = {c["candidate_id"]: c["years_exp"] for c in candidates}
    pairs = [(c, j) for c in cand_skills for j in job_skills]
    records = []
    for cid, jid in rng.sample(pairs, N_OUTCOMES):  # unique pairs
        required, preferred, created = job_skills[jid]
        have = cand_skills[cid]
        req = sum(s in have for s in required) / len(required)
        pref = sum(s in have for s in preferred) / len(preferred) if preferred else 0.0
        # Noisy label that depends on fit, so later ranking has a signal to learn.
        prob = 0.05 + 0.60 * req + 0.15 * pref + 0.10 * min(years[cid], 5) / 5
        records.append({"candidate_id": cid, "job_id": jid,
                        "applied_at": _timestamp(rng, created, END).isoformat(),
                        "shortlisted": int(rng.random() < prob)})
    records.sort(key=lambda r: (r["applied_at"], r["candidate_id"], r["job_id"]))
    return records


def generate(seed: int = 42) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    candidates, cand_skills = _candidates(rng)
    jobs, job_skills = _jobs(rng)
    outcomes = _outcomes(rng, candidates, cand_skills, job_skills)
    return {"candidates": candidates, "jobs": jobs, "outcomes": outcomes}


def write_jsonl(data: dict[str, list[dict]], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in data.items():
        with open(out_dir / f"{name}.jsonl", "w", encoding="utf-8", newline="\n") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic data.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("data/synthetic"))
    args = parser.parse_args()
    data = generate(args.seed)
    write_jsonl(data, args.out)
    print(", ".join(f"{k}: {len(v)}" for k, v in data.items()))


if __name__ == "__main__":
    main()

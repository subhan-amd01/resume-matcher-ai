# resume-matcher-ai

Reproducible synthetic data for a resume-to-job matcher. Runs on a laptop CPU, no API keys. Requires Python 3.12 (tested with 3.12.3).

## Setup

1. Create a virtual environment:
   `python -m venv .venv` then `source .venv/bin/activate` (Windows: `.venv\Scripts\activate`)
2. Install: `pip install -r requirements.txt`
3. Generate data and test: `python src/matcher/data_gen.py` then `pytest`

## Output (`data/synthetic/`)

| File | Rows | Fields |
|---|---|---|
| candidates.jsonl | 300 | candidate_id, city, years_exp, raw_skills, resume_text |
| jobs.jsonl | 60 | job_id, title, required_skills, preferred_skills, created_at |
| outcomes.jsonl | 1200 | candidate_id, job_id, applied_at, shortlisted |

## Design notes

- A local `random.Random(seed)` (default 42) and a fixed date window (Jan to Jun 2026) keep output byte-identical.
- Data is deliberately messy: mixed casing, stray spaces, aliases, sparse fresh-grad profiles.
- `shortlisted` is a noisy function of skill overlap and experience, so it is a synthetic signal, not real hiring behaviour.
- No names, gender or age are generated.

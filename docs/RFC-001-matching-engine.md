# RFC-001: Smart Resume-to-Job Matching Assistant

**Author:** Subhan Ahmed | **Status:** Proposed | **Scale:** 50,000 candidates, 5,000 active jobs

**Goal:** Replace an unexplained "64% Match" with a score that shows matched skills, missing skills and how the points were earned. The score measures job fit; it is not a hiring decision or a probability of hiring.

## 1. Two-Stage Architecture

```
candidate profile -> skill normalizer
  -> Stage 1: inverted index + vector search -> top-100 jobs
  -> Stage 2: explainable re-ranker          -> top-10 jobs as JSON
```

Scoring all 250 million candidate-job pairs on each change is wasteful, so recall and ranking are separated.

**Stage 1, fast recall (budget < 25 ms)**
- An inverted index maps each canonical skill to the active job IDs that ask for it (required skills weigh double).
- Job embeddings (`all-MiniLM-L6-v2`, 384 dimensions) are precomputed. 5,000 vectors are small enough for exact cosine search in NumPy, so no vector database is needed yet.
- Candidate embeddings are computed when a profile is saved, not at request time.
- The two result lists are merged, deduplicated and cut to 100.

**Stage 2, explainable re-ranking (budget < 125 ms)**

| Component | Points | Definition |
|---|---|---|
| Required skills | 60 | matched required / total required |
| Preferred skills | 15 | matched preferred / total preferred |
| Semantic similarity | 15 | cosine similarity, clipped to 0-1 |
| Experience fit | 10 | min(1, candidate years / target years); targets Junior 0, Mid 3, Senior 5 (target 0 gives 1) |

The score (0-100) is the sum of the four parts. Jobs without preferred skills have the 15 points moved to required skills. These weights are the v1 baseline. A later learned ranker must beat it on validation data, with non-negative weights and probability calibration (Platt scaling) fitted on the validation month.

## 2. Canonical Skill Taxonomy

Normalization: lowercase, trim, collapse spaces, then exact alias lookup. Unknown skills are kept as typed and logged for review; no fuzzy guessing (so `java` never becomes `javascript`).

| Raw input | Canonical |
|---|---|
| `Vue3`, `Vue.js` | `vue` |
| `sklearn`, `scikit learn`, `Scikit-learn` | `scikit-learn` |
| `Postgres`, `PostgreSQL`, `postgre sql` | `postgresql` |
| `NodeJS`, `node js`, `Node.js` | `node.js` |
| `JS`, `Javascript` | `javascript` |
| `TS` | `typescript` |
| `ReactJS`, `React.js` | `react` |
| `k8s` | `kubernetes` |
| `ML` | `machine-learning` |
| `RESTful API`, `REST APIs` | `rest-api` |
| `PowerBI`, `Power BI` | `power-bi` |

**Mandatory vs. nice-to-have:** taken from the job's `required_skills` and `preferred_skills`. Required skills carry four times the points of preferred ones. A skill listed in both counts only as required. Missing preferred skills are shown as suggestions, never as disqualifiers.

## 3. Explainable API Contract

`GET /v1/candidates/{candidate_id}/matches?limit=10` (illustrative values)

```json
{
  "candidate_id": "C0001",
  "status": "ok",
  "model_version": "hybrid-1.0.0",
  "degraded": false,
  "matches": [
    {
      "job_id": "J017",
      "title": "Junior Backend Developer",
      "score": 68.3,
      "matched_required": ["python", "fastapi"],
      "missing_required": ["postgresql"],
      "matched_preferred": ["docker"],
      "missing_preferred": ["redis"],
      "score_breakdown": {
        "required_skills": 40.0,
        "preferred_skills": 7.5,
        "semantic_similarity": 10.8,
        "experience_fit": 10.0
      },
      "upskilling_tip": "Learn PostgreSQL: it is the only required skill you are missing for this role."
    }
  ]
}
```

`upskilling_tip` comes from a template using the first missing required skill (else preferred), so it cannot invent facts. A profile with no usable skills returns `status: "insufficient_profile"`, an empty `matches` list and a request to add skills. An unknown candidate returns 404.

## 4. Leakage, Fairness and Fallback

**Chronological split on `applied_at`:** train Jan-Apr 2026, validation May, test June. A random split would let the model learn from later applications to predict earlier ones, including job popularity and demand trends that were unknown at the time, and would inflate offline scores. Aggregate features use only events before each application. Test data is used once, for the final report. Metrics: NDCG@10 and precision@10 per job, compared with the rule baseline.

**Excluded from scoring and embeddings:** name, gender, age, date of birth, graduation year, photo, city, university name. Raw `resume_text` is not embedded because it can carry these; only canonical skills and target role are. Years of experience can act as an age proxy, so its effect is capped at 10 points and stops growing at the target. City may be a filter the user chooses, never a score input.

**Audit:** Week 4 tests change only a proxy field and require an identical score. Historical shortlist labels may carry human bias, so feature exclusion alone does not prove fairness. Current data is synthetic and says nothing about real hiring.

**Fallback:** if the embedding model fails to load or times out, use deterministic rules: required 70, preferred 18, experience 12. Stage 1 uses the inverted index only. The response sets `degraded: true` and `model_version: "rules-1.0.0"`. Ties are ordered by `job_id`. No LLM is in the scoring path.

## Operational Targets (to be measured, not yet verified)

- End-to-end p95 < 150 ms on a laptop-class CPU; Stage 1 p95 < 25 ms, Stage 2 p95 < 125 ms, with stage targets tightened if API overhead breaks the total.
- Log per request: latency per stage, model version, degraded flag. No resume text in logs.
- Index and job embeddings refresh when a job is added, edited or closed; closed jobs are filtered before returning results.

# Golden Evaluation Set Specification v1

Purpose: score the keyword baseline and the Week 3 hybrid ranker on the same frozen, human-labeled pairs.

## 1. Labeling Rubric (0 to 3)

Every job record states one core language or stack, required skills and seniority. Reviewers judge only what is written, and apply these rules in order:

1. Core language or stack is absent: label 0, whatever the job title says.
2. Less than 50% of required skills are present, or there is no project or work evidence in the role family: label 1.
3. All required skills plus at least one relevant project or job: label 3.
4. Otherwise: label 2.

Seniority cap: if the candidate is 2 or more years below the target (Junior 0, Mid 3, Senior 5), the label cannot exceed 1. Extra experience does not lower a label.

An equivalent framework (Flask or Django for FastAPI) counts as role evidence, not as the missing skill itself. Aliases are normalized first (sklearn equals scikit-learn).

Boundary examples for a Junior Python/FastAPI job requiring Python, FastAPI, SQL, Pytest:
- 3: all four skills and a deployed REST API project.
- 2: Python, SQL and a Flask or Django project, no FastAPI or Pytest.
- 1: Python with Pandas and NumPy, no backend or API experience.
- 0: "Backend Engineer" with Java Spring Boot and Oracle, no Python.

Agreement target: two people label independently. Require at least 85% exact agreement and weighted Cohen's kappa of at least 0.70. A third reviewer settles disagreements. If the target is missed, fix the rubric and relabel.

## 2. Dataset Composition

120 synthetic pairs: 4 role families (AI/ML, Backend, Frontend, Data), 3 jobs per family, 10 candidates per job. Grouping by job allows NDCG.

Per job: two label 3, two label 2, two label 1, four label 0. Three of the four zeros are hard negatives, giving 36 of 120 pairs (30%).

Hard negative types:
- Stack mismatch: similar title, wrong core language (Java backend for a Python job).
- Keyword stuffing: copies the job title and buzzwords but lacks the core skill.
- Adjacent family: Data Analyst profile for an ML Engineer job without Python.

Seniority-gap cases (label 1) and sparse fresh-grad resumes appear in every family. At least 40% of candidates are fresh grads and at least 20% of resumes are sparse (under 30 words).

No real resumes, names, gender, age, city or university names.

## 3. Evaluation Slices and Metrics

Slices: fresh grad vs experienced, short (under 30 words) vs long resume, each role family, and pairs with hard negatives.

Metrics, averaged over jobs: NDCG@5 (primary), NDCG@10, precision@5 (label 2 or higher counts as relevant) and the share of jobs with a hard negative in the top 3.

Release rule: the hybrid ranker must beat the keyword baseline on NDCG@5 by at least 0.05, with no slice falling by more than 0.02. With only 12 jobs, also report per-job results, since small differences may be noise.

## 4. Versioning and Anti-Leakage

- Store the holdout in eval/golden_v1.jsonl and its SHA-256 in eval/golden_v1.sha256, using LF line endings.
- A pytest check recomputes the hash and fails on any change.
- The file is never edited. Corrections create golden_v2 with a changelog, and all models are re-scored.
- Golden candidates and jobs are written separately from the Week 1 training data, with their own ID prefixes (GC, GJ).
- Tuning uses a separate dev set of 4 jobs and 40 pairs. The holdout is run once per release and never used to choose weights or hyperparameters.
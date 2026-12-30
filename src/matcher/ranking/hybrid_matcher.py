"""Explainable hybrid ranker: skill coverage + TF-IDF similarity + experience."""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from matcher.taxonomy.normalizer import TAXONOMY_PATH, extract_skills

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "ranking.json"


@dataclass(frozen=True)
class MatchResult:
    score: float
    matched_required: list[str]
    missing_required: list[str]
    matched_preferred: list[str]
    missing_preferred: list[str]
    score_breakdown: dict[str, float]
    cap_applied: bool
    model_version: str

    def to_dict(self) -> dict:
        return asdict(self)


@lru_cache(maxsize=1)
def _alias_lookup() -> dict[str, str]:
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    return {alias: skill for skill, aliases in taxonomy.items() for alias in [skill, *aliases]}


def canonical_skills(skills: list[str]) -> set[str]:
    """Normalize an explicit skill list. Unknown skills are kept, lower-cased."""
    lookup = _alias_lookup()
    cleaned = (" ".join(s.lower().split()) for s in skills)
    return {lookup.get(s, s) for s in cleaned if s}


def load_config(path: Path = CONFIG_PATH) -> dict:
    config = json.loads(path.read_text(encoding="utf-8"))
    weights = config["weights"].values()
    if any(w < 0 for w in weights) or not math.isclose(sum(weights), 1.0):
        raise ValueError("weights must be non-negative and sum to 1")
    return config


class HybridMatcher:
    """TF-IDF is fitted once on the job texts, so a candidate's score does not
    depend on which other candidates are scored in the same request."""

    def __init__(self, jobs: list[dict], config: dict | None = None) -> None:
        self.config = config or load_config()
        tfidf = dict(self.config["tfidf"])
        tfidf["ngram_range"] = tuple(tfidf["ngram_range"])
        self.vectorizer = TfidfVectorizer(**tfidf).fit([self._job_text(j) for j in jobs])

    @staticmethod
    def _job_text(job: dict) -> str:
        parts = [job["title"], *job["required_skills"], *job.get("preferred_skills", [])]
        return ". ".join(parts + [job.get("description", "")])

    def _target_years(self, title: str) -> int:
        words = title.lower().split()
        for level, years in self.config["target_years"].items():
            if any(word.startswith(level) for word in words):
                return years
        return 0

    def score(self, candidate: dict, job: dict) -> MatchResult:
        text = candidate.get("resume_text", "")
        if len(text) > self.config["max_resume_chars"]:
            raise ValueError("resume_text is too long")
        required = canonical_skills(job["required_skills"])
        if not required:
            raise ValueError("job needs at least one required skill")
        preferred = canonical_skills(job.get("preferred_skills", [])) - required

        have = canonical_skills(candidate.get("raw_skills", []))
        have |= set(extract_skills(text)["canonical_skills"])

        mandatory = len(required & have) / len(required)
        nice = len(preferred & have) / len(preferred) if preferred else mandatory

        vectors = self.vectorizer.transform([self._job_text(job), text])
        similarity = min(1.0, max(0.0, float(cosine_similarity(vectors[0], vectors[1])[0, 0])))

        target = self._target_years(job["title"])
        years = max(0, candidate.get("years_exp", 0))
        experience = min(1.0, years / target) if target else 1.0

        values = {
            "mandatory_skills": mandatory,
            "preferred_skills": nice,
            "text_similarity": similarity,
            "experience_alignment": experience,
        }
        points = {k: 100 * self.config["weights"][k] * v for k, v in values.items()}
        total = sum(points.values())
        cap = self.config["cap"]
        capped = mandatory < cap["min_mandatory_coverage"] and total > cap["max_score"]
        final = cap["max_score"] if capped else total

        breakdown = {k: round(v, 2) for k, v in points.items()}
        breakdown["cap_adjustment"] = round(final - total, 2)
        return MatchResult(
            score=round(min(100.0, max(0.0, final)), 2),
            matched_required=sorted(required & have),
            missing_required=sorted(required - have),
            matched_preferred=sorted(preferred & have),
            missing_preferred=sorted(preferred - have),
            score_breakdown=breakdown,
            cap_applied=capped,
            model_version=self.config["model_version"],
        )

    def rank(self, job: dict, candidates: list[dict]) -> list[tuple[str, MatchResult]]:
        scored = [(c["candidate_id"], self.score(c, job)) for c in candidates]
        return sorted(scored, key=lambda item: (-item[1].score, item[0]))

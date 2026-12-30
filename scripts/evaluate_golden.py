"""Compare keyword-overlap baseline and hybrid matcher on the golden set."""
import hashlib
import json
import re
import sys
from pathlib import Path

from sklearn.metrics import ndcg_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from matcher.ranking.hybrid_matcher import HybridMatcher  # noqa: E402


def load():
    path = ROOT / "eval" / "golden_v1.jsonl"
    expected = (ROOT / "eval" / "golden_v1.sha256").read_text().strip()
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise SystemExit("golden set hash mismatch")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def tokens(text):
    return set(re.findall(r"[a-z0-9+#.]*[a-z0-9+#]", text.lower()))


def baseline(candidate, job):
    """Share of job keywords found anywhere in the resume. No aliases."""
    wanted = tokens(" ".join([job["title"], *job["required_skills"], *job["preferred_skills"]]))
    return len(wanted & tokens(candidate["resume_text"])) / len(wanted)


def evaluate(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["job"]["job_id"], []).append(row)
    matcher = HybridMatcher([g[0]["job"] for g in groups.values()])
    scorers = {"Baseline (keyword overlap)": baseline,
               "Hybrid matcher": lambda c, j: matcher.score(c, j).score}
    report = {}
    for name, scorer in scorers.items():
        p5, n5, n10, hard = [], [], [], []
        for group in groups.values():
            scores = [scorer(r["candidate"], r["job"]) for r in group]
            labels = [r["label"] for r in group]
            order = sorted(range(len(group)),
                           key=lambda i: (-scores[i], group[i]["candidate"]["candidate_id"]))
            p5.append(sum(labels[i] >= 2 for i in order[:5]) / 5)
            hard.append(any(group[i]["type"].startswith("hn_") for i in order[:3]))
            n5.append(ndcg_score([labels], [scores], k=5))
            n10.append(ndcg_score([labels], [scores], k=10))
        report[name] = [sum(v) / len(v) for v in (p5, n5, n10, hard)]
    return report


if __name__ == "__main__":
    print("| Model | Precision@5 | NDCG@5 | NDCG@10 | Hard negative in top 3 |")
    print("|---|---|---|---|---|")
    for name, (p5, n5, n10, hard) in evaluate(load()).items():
        print(f"| {name} | {p5:.3f} | {n5:.3f} | {n10:.3f} | {hard:.0%} |")

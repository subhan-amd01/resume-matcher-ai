"""Build eval/golden_v1.jsonl: 12 jobs x 10 synthetic candidates.

Labels are assigned by applying the Week 2 rubric rules to the intended
profile of each candidate. They are NOT yet verified by human reviewers.
The file is frozen: do not regenerate it to improve a model's score.
"""
import hashlib
import json
import random
from pathlib import Path

# family, title, core, required (core first), preferred, unrelated stack
JOBS = [
    ("aiml", "Junior Machine Learning Engineer", "Python", ["Python", "scikit-learn", "Pandas", "SQL"], ["PyTorch", "Docker"], ["Java", "Spring Boot", "MySQL"]),
    ("aiml", "Junior NLP Engineer", "Python", ["Python", "NLP", "PyTorch", "Git"], ["FastAPI", "Docker"], ["PHP", "Laravel", "MySQL"]),
    ("aiml", "Mid-level Computer Vision Engineer", "Python", ["Python", "OpenCV", "Deep Learning", "NumPy"], ["TensorFlow", "AWS"], ["C#", ".NET", "Azure"]),
    ("backend", "Junior Python Backend Developer", "Python", ["Python", "FastAPI", "SQL", "Git"], ["Docker", "Redis"], ["Java", "Spring Boot", "MySQL"]),
    ("backend", "Junior Node.js Backend Developer", "Node.js", ["Node.js", "Express.js", "MongoDB", "REST API"], ["Docker", "Redis"], ["PHP", "Laravel", "MySQL"]),
    ("backend", "Mid-level Java Backend Developer", "Java", ["Java", "Spring Boot", "MySQL", "REST API"], ["Kafka", "Docker"], ["Python", "Django", "SQLite"]),
    ("frontend", "Junior React Developer", "JavaScript", ["JavaScript", "React", "HTML", "CSS"], ["TypeScript", "Redux"], ["Python", "Django", "Linux"]),
    ("frontend", "Junior Vue Developer", "JavaScript", ["JavaScript", "Vue", "HTML", "CSS"], ["Tailwind", "Git"], ["Java", "Kotlin", "SQLite"]),
    ("frontend", "Mid-level Angular Developer", "TypeScript", ["TypeScript", "Angular", "HTML", "CSS"], ["GraphQL", "Git"], ["PHP", "Laravel", "MySQL"]),
    ("data", "Junior Data Analyst", "SQL", ["SQL", "Excel", "Power BI", "Statistics"], ["Python", "Tableau"], ["HTML", "CSS", "Bootstrap"]),
    ("data", "Junior Data Engineer", "SQL", ["SQL", "Python", "ETL", "Airflow"], ["Spark", "AWS"], ["Swift", "Dart", "Git"]),
    ("data", "Mid-level Analytics Engineer", "SQL", ["SQL", "PostgreSQL", "Python", "ETL"], ["Airflow", "Docker"], ["C#", ".NET", "Redis"]),
]
FILLER = ("I enjoy learning new things, work well with a team, communicate clearly, "
          "meet deadlines and document my work so that others can follow it easily.")


def profiles(title, core, required, preferred, other, target):
    """(type, label, skills, years, resume_text, sparse) for ten candidates."""
    senior_ok = target  # years that fully meet the seniority target
    low = max(0, target - 2)
    role = title.split(" ", 1)[1]

    def text(intro, skills, work, sparse=False):
        base = f"{intro} Skills: {', '.join(skills)}. {work}"
        return base if sparse else f"{base} {FILLER}"

    built = f"Built and deployed a {role.lower()} project using {core}."
    r = required
    others_only = [s for s in r if s != core]
    return [
        ("ideal", 3, r + preferred, senior_ok + 1, text("Hands-on developer.", r + preferred, built), False),
        ("ideal", 3, r + preferred[:1], senior_ok, text("Motivated candidate.", r + preferred[:1], built), False),
        ("strong", 2, r[:3] + preferred[:1], senior_ok, text("Practical builder.", r[:3] + preferred[:1], built), False),
        ("strong", 2, r[:2], senior_ok, text("Keen developer.", r[:2], built, True), True),
        ("stretch", 1, [core, other[2]], senior_ok, text("Fresh learner.", [core, other[2]], "Completed coursework.", True), True),
        ("seniority_or_evidence_gap", 1, r if target >= 2 else r[:2], low,
         text("Early career.", r if target >= 2 else r[:2],
              built if target >= 2 else "Completed online courses only, no projects yet."), False),
        ("hn_stack_mismatch", 0, other, senior_ok + 1,
         text(f"{role} with strong experience.", other, f"Built production systems using {other[0]}."), False),
        ("hn_keyword_stuffing", 0, [others_only[-1]], 0,
         text(f"{title}. {title}. Passionate {role}.", [others_only[-1]],
              f"Looking for {title} jobs. Expert {role} mindset."), False),
        ("hn_adjacent", 0, others_only[1:], senior_ok,
         text("Specialist from a related field.", others_only[1:], "Delivered reporting and support work."), False),
        ("unrelated", 0, ["Communication", "Sales"], 0, "Fresh graduate. Skills: Communication, Sales.", True),
    ]


def main():
    rng = random.Random(2026)
    targets = {"Junior": 0, "Mid-level": 3}
    rows = []
    for j, (family, title, core, required, preferred, other) in enumerate(JOBS, 1):
        job = {"job_id": f"GJ{j:02d}", "family": family, "title": title,
               "required_skills": required, "preferred_skills": preferred}
        people = profiles(title, core, required, preferred, other, targets[title.split()[0]])
        rng.shuffle(people)  # candidate IDs must not reveal the label
        for i, (kind, label, skills, years, resume, sparse) in enumerate(people, 1):
            cand = {"candidate_id": f"GC{j:02d}{i:02d}", "years_exp": years,
                    "raw_skills": skills, "resume_text": resume}
            rows.append({"job": job, "candidate": cand, "label": label, "type": kind})
    out = Path("eval/golden_v1.jsonl")
    out.write_bytes("".join(json.dumps(r) + "\n" for r in rows).encode("utf-8"))
    Path("eval/golden_v1.sha256").write_bytes(
        (hashlib.sha256(out.read_bytes()).hexdigest() + "\n").encode())


if __name__ == "__main__":
    main()

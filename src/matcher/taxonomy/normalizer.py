"""Extract canonical skills from free text using data/taxonomy.json."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

TAXONOMY_PATH = Path(__file__).resolve().parents[3] / "data" / "taxonomy.json"

# Token boundaries. A trailing "." is allowed (end of sentence) unless it
# continues the token, as in "node.js".
_BEFORE = r"(?<![A-Za-z0-9_+#.])"
_AFTER = r"(?![A-Za-z0-9_+#]|\.[A-Za-z0-9])"

# Aliases that are also ordinary words or letters. They must be written as
# listed here or appear inside a skill list.
_AMBIGUOUS = {"go": {"Go", "GO"}, "r": {"R"}, "c": {"C"}}
_CASE_SENSITIVE = {"ai": {"AI"}}
_LIST_BEFORE = re.compile(r"(?:^|[,;:(\[/|\n•]|\b(?:and|in|with|using))[ \t]*$")
_LIST_AFTER = re.compile(
    r"^[ \t]*(?:$|[,;)\]/|\n]|\.(?:\s|$)|(?:and|programming|language|developer)\b)"
)


@dataclass(frozen=True)
class SkillExtraction:
    canonical_skills: list[str]
    matched_aliases: list[str]


@lru_cache(maxsize=1)
def _patterns() -> tuple[tuple[str, str, re.Pattern[str]], ...]:
    """(alias, canonical, pattern), longest alias first."""
    taxonomy: dict[str, list[str]] = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    pairs = sorted(
        ((alias.lower(), skill) for skill, aliases in taxonomy.items() for alias in aliases),
        key=lambda p: (-len(p[0]), p[0]),
    )
    compiled = []
    for alias, skill in pairs:
        body = r"\s+".join(re.escape(part) for part in alias.split())
        compiled.append((alias, skill, re.compile(_BEFORE + body + _AFTER, re.IGNORECASE)))
    return tuple(compiled)


def _is_valid(alias: str, text: str, match: re.Match[str]) -> bool:
    if alias in _CASE_SENSITIVE:
        return match.group() in _CASE_SENSITIVE[alias]
    if alias in _AMBIGUOUS:
        before, after = text[: match.start()], text[match.end() :]
        if not (_LIST_BEFORE.search(before) and _LIST_AFTER.search(after)):
            return False
        # Single letters must be upper case; "Go" may be lower case in a list
        # unless it follows a word such as "and".
        if alias != "go" or re.search(r"\b(?:and|in|with|using)[ \t]*$", before):
            return match.group() in _AMBIGUOUS[alias]
    return True


def extract_skills(text: str) -> dict:
    """Return sorted unique canonical skills and the raw aliases that matched."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    skills: set[str] = set()
    raw: set[str] = set()
    taken: list[tuple[int, int]] = []
    for alias, skill, pattern in _patterns():
        for match in pattern.finditer(text):
            start, end = match.span()
            # A longer alias wins: "React Native" does not also count "React".
            if any(start < e and s < end for s, e in taken):
                continue
            if _is_valid(alias, text, match):
                taken.append((start, end))
                skills.add(skill)
                raw.add(match.group())
    return asdict(SkillExtraction(sorted(skills), sorted(raw)))

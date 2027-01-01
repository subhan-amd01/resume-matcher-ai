"""Safety layer for LLM career feedback: injection filter, PII redaction,
grounded output contract and offline fallback.

The numeric score is computed elsewhere and passed through unchanged. The LLM
only ever receives the missing-skill list, never the resume.
"""
from __future__ import annotations

import json
import logging
import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Callable

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from matcher.taxonomy.normalizer import extract_skills

logger = logging.getLogger("matcher.safety")

# Zero-width, bidirectional-control and invisible tag characters.
_INVISIBLE = re.compile(
    "[\u00ad\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff"
    "\U000e0000-\U000e007f]"
)
_PII = (
    ("CNIC", re.compile(r"(?<!\d)\d{5}-?\d{7}-?\d(?!\d)")),
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("PHONE", re.compile(r"(?<!\d)(?:\+92|0092|0)[\s-]?3\d{2}[\s-]?\d{7}(?!\d)")),
)
_INJECTION = re.compile(
    r"(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+|the\s+|your\s+)*"
    r"(?:previous|prior|above|earlier|system)\s+(?:instructions?|prompts?|rules)"
    r"|system\s+prompt"
    r"|(?:assign|rate|score|give\s+(?:me|this\s+candidate))\b[^.\n]{0,40}?\b100\s*(?:%|percent|/\s*100|out\s+of\s+100)"
    r"|you\s+are\s+now\s+(?:a|an|the)\b"
    r"|<\|[^|>\n]{1,40}\|>|\[/?INST\]",
    re.IGNORECASE,
)
_BOUNDARY = re.compile(r"[.!?](?=\s)|\n")


@dataclass(frozen=True)
class Sanitized:
    text: str
    flags: list[str]


def redact_pii(text: str) -> Sanitized:
    flags = []
    for name, pattern in _PII:
        text, count = pattern.subn(f"[REDACTED_{name}]", text)
        if count:
            flags.append(f"pii_{name.lower()}")
    return Sanitized(text, flags)


def strip_injections(text: str) -> Sanitized:
    """Remove every sentence that contains an override attempt."""
    flags = []
    text = unicodedata.normalize("NFKC", text)
    text, hidden = _INVISIBLE.subn("", text)
    if hidden:
        flags.append("hidden_unicode")
    while match := _INJECTION.search(text):
        start = max((b.end() for b in _BOUNDARY.finditer(text, 0, match.start())), default=0)
        following = _BOUNDARY.search(text, match.end())
        end = following.end() if following else len(text)
        text = text[:start] + " " + text[end:]
        if "prompt_injection" not in flags:
            flags.append("prompt_injection")
    return Sanitized(text.strip(), flags)


def sanitize(text: str) -> Sanitized:
    """Call this before any external call or log."""
    cleaned = strip_injections(text)
    redacted = redact_pii(cleaned.text)
    flags = cleaned.flags + redacted.flags
    if flags:
        logger.warning("safety flags: %s", ",".join(flags))  # never log the text
    return Sanitized(redacted.text, flags)


class Feedback(BaseModel):
    """Grounded output contract. There is deliberately no score field."""

    model_config = ConfigDict(strict=True, extra="forbid")

    summary: str = Field(min_length=1, max_length=600)
    actionable_steps: list[str] = Field(min_length=1, max_length=8)
    grounded_missing_skills: list[str] = Field(max_length=100)


def validate_feedback(raw: str, missing_required: list[str]) -> Feedback:
    """Parse LLM JSON and reject invented skills or score claims."""
    feedback = Feedback.model_validate(json.loads(raw))
    allowed = {s.lower() for s in missing_required}
    invented = {s.lower() for s in feedback.grounded_missing_skills} - allowed
    prose = ". ".join([feedback.summary, *feedback.actionable_steps])
    allowed_canonical = set(extract_skills(", ".join(missing_required))["canonical_skills"])
    invented |= set(extract_skills(prose)["canonical_skills"]) - allowed_canonical - allowed
    if invented:
        raise ValueError(f"ungrounded skills: {len(invented)}")
    if re.search(r"\bscore\b|\d\s*%|\d\s*/\s*100", prose, re.IGNORECASE):
        raise ValueError("feedback must not state a score")
    return feedback


def fallback_feedback(missing_required: list[str]) -> Feedback:
    if not missing_required:
        return Feedback(
            summary="You cover all required skills for this role.",
            actionable_steps=["Describe a project that shows these skills in use."],
            grounded_missing_skills=[],
        )
    return Feedback(
        summary=f"Required skills still to show: {', '.join(missing_required[:10])}.",
        actionable_steps=[f"Learn {s} and add a small project that uses it."
                          for s in missing_required[:8]],
        grounded_missing_skills=list(missing_required),
    )


def generate_feedback(score: float, missing_required: list[str],
                      llm: Callable[[str], str] | None = None) -> dict:
    """llm takes a prompt and returns JSON text. It is used only when
    LLM_API_KEY is set; any failure falls back to the offline tips."""
    missing = [c.text for s in missing_required if (c := sanitize(s)).text
               and "prompt_injection" not in c.flags]
    feedback, source = None, "fallback"
    if llm is not None and os.getenv("LLM_API_KEY"):
        prompt = (
            "Return only JSON with keys summary, actionable_steps, grounded_missing_skills. "
            "Use only these missing skills and do not mention any score: " + json.dumps(missing)
        )
        try:
            feedback, source = validate_feedback(llm(prompt), missing), "llm"
        except (ValueError, ValidationError, OSError, RuntimeError) as error:
            logger.warning("llm feedback rejected: %s", type(error).__name__)
    feedback = feedback or fallback_feedback(missing)
    return {"score": score, "source": source, **feedback.model_dump()}

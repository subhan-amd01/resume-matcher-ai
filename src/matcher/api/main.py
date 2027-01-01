"""FastAPI service around the hybrid matcher."""
from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from matcher.ranking.hybrid_matcher import HybridMatcher, load_config
from matcher.taxonomy.normalizer import extract_skills

JOBS_PATH = Path(__file__).resolve().parents[3] / "data" / "synthetic" / "jobs.jsonl"
MAX_RESUME_BYTES = 50_000
MAX_SKILLS = 100
logger = logging.getLogger("matcher.api")

Skill = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class MatchRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    candidate_resume: str = Field(min_length=1, max_length=MAX_RESUME_BYTES)
    candidate_years_exp: float = Field(ge=0, le=60, allow_inf_nan=False)
    job_title: Title
    required_skills: list[Skill] = Field(min_length=1, max_length=MAX_SKILLS)
    preferred_skills: list[Skill] = Field(default_factory=list, max_length=MAX_SKILLS)

    @field_validator("candidate_resume")
    @classmethod
    def limit_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8", errors="replace")) > MAX_RESUME_BYTES:
            raise ValueError(f"resume is larger than {MAX_RESUME_BYTES} bytes")
        return value


class MatchResponse(BaseModel):
    score: float = Field(ge=0, le=100)
    matched_required: list[str]
    missing_required: list[str]
    model_version: str
    latency_ms: float
    request_id: str


def build_matcher() -> HybridMatcher:
    """Load the taxonomy and fit TF-IDF. Called once, at startup."""
    jobs = [json.loads(line) for line in JOBS_PATH.read_text(encoding="utf-8").splitlines()]
    extract_skills("warm up")  # compile and cache the normalizer patterns
    return HybridMatcher(jobs, load_config())


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.matcher = build_matcher()
    yield


app = FastAPI(title="Resume Matcher API", version="1.0.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Do not echo the input back: it may be a large or private resume.
    errors = [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/healthz")
def healthz(request: Request) -> dict[str, str]:
    return {"status": "ok", "model_version": request.app.state.matcher.config["model_version"]}


@app.post("/api/v1/match", response_model=MatchResponse)
def match(payload: MatchRequest, request: Request) -> MatchResponse:
    started = time.perf_counter()
    request_id = f"req_{uuid.uuid4().hex[:12]}"
    result = request.app.state.matcher.score(
        {"resume_text": payload.candidate_resume, "years_exp": payload.candidate_years_exp},
        {"title": payload.job_title, "required_skills": payload.required_skills,
         "preferred_skills": payload.preferred_skills},
    )
    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    logger.info("request_id=%s latency_ms=%s", request_id, latency_ms)
    return MatchResponse(
        score=result.score,
        matched_required=result.matched_required,
        missing_required=result.missing_required,
        model_version=result.model_version,
        latency_ms=latency_ms,
        request_id=request_id,
    )

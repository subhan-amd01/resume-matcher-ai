# Cost, Latency and Caching Brief: Resume Matcher

## 1. Measured Local Latency

Method: scripts/benchmark_latency.py on my Windows laptop (Python 3.14), FastAPI TestClient in process, one sample payload, 5 warm-up calls. Network time is not included.

- Single POST /api/v1/match (100 requests): p50 5.57 ms, p95 7.98 ms, p99 26.82 ms
- 20-job list as 20 sequential requests (100 runs): p50 108.95 ms, p95 117.71 ms, p99 172.30 ms

Reading the results: a single match is well within a 150 ms target. The list page is the bottleneck because it costs 20 separate requests, and it misses a 25 ms list target. A batch endpoint that scores 20 jobs while parsing the resume once is the next step to test. I have not profiled the components separately. With 100 samples, p99 rests on very few slow calls.

## 2. Monthly LLM Cost at 100,000 Page Views

Per call: 900 input tokens x $0.15 per 1M = $0.000135, plus 250 output tokens x $0.60 per 1M = $0.000150, total $0.000285.

(a) Naive eager, LLM on all 20 listed jobs
- 100,000 x 20 = 2,000,000 calls
- LLM: $570.00. With $25 VPS: $595.00

(b) Tiered lazy, LLM only on 2 clicked jobs, 45% cache hit rate
- 100,000 x 2 = 200,000 requests for advice
- 200,000 x 0.55 = 110,000 paid calls
- LLM: $31.35. With $25 VPS: $56.35

Saving: $538.65 per month, 94.5% of LLM spend and 90.5% of total cost. Lazy loading alone gives $57.00 LLM cost; the cache brings it to $31.35. The 45% hit rate is an assumption, not a measurement.

The list page shows only local scores. The reference LLM p95 of about 900 ms applies only after a click on a cache miss.

## 3. Cache Design (proposed, not yet implemented)

Key: sha256 of a canonical JSON with sorted normalized candidate skills, job_id, model_version, a hash of the job's required and preferred skills, prompt version and LLM model name.

Value: only validated advice. No name, contact detail, resume text or user ID. The LLM receives only missing skill names, so two users with the same key can safely share advice. Scores are always computed fresh.

Invalidate when:
- model_version, skill taxonomy, prompt, LLM model or guardrail rules change
- a job's skills are edited, or the job is closed
- an entry is older than 30 days

A change in a candidate's skills creates a new key. Rejected LLM output and fallback text after a timeout are never cached.

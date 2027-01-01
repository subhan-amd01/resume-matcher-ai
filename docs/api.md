# Resume Matcher API

Run from the project folder:

    uvicorn matcher.api.main:app --app-dir src --reload

Swagger UI: http://127.0.0.1:8000/docs

## Example

    curl -X POST http://127.0.0.1:8000/api/v1/match -H "Content-Type: application/json" -d '{"candidate_resume":"BSCS grad skilled in Python, SQL, FastAPI, Git.","candidate_years_exp":1.5,"job_title":"Junior AI Engineer","required_skills":["python","fastapi","sql","docker"],"preferred_skills":["pytest","redis"]}'

Response (latency_ms and request_id change on every call):

    {"score":56.7,"matched_required":["fastapi","python","sql"],"missing_required":["docker"],"model_version":"hybrid-tfidf-1.0.0","latency_ms":1.97,"request_id":"req_b222e38b0319"}

## Limits

- Resume: up to 50,000 bytes. Each skill list: up to 100 items of 100 characters.
- Invalid input returns 422 without echoing the input back.

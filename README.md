# Resume Evaluation Agent API

An English-language FastAPI service that evaluates full-text resumes against job descriptions and returns autonomous `approve` or `reject` decisions. Swagger UI is available at `/docs`.

The assigned host URL is `http://localhost:8001` (Swagger: `http://localhost:8001/docs`). From another Docker container, use `http://host.docker.internal:8001`.

## Decision policy

- Mandatory criteria are extracted from explicit `required`, `must`, `minimum`, and `essential` language in the job description.
- Missing mandatory evidence causes rejection. Missing information is treated as not demonstrated.
- Approval requires every mandatory criterion and a minimum score of **70/100**.
- Scoring weights:
  - Mandatory qualifications: 60 points
  - Relevant experience: 20 points
  - Preferred qualifications: 10 points
  - Evidence quality and specificity: 10 points
- Experience receives full credit when the documented relevant duration meets or exceeds the requirement. Below-minimum experience is scored proportionally and causes rejection when the minimum is mandatory.
- Protected and sensitive traits are explicitly excluded from the decision.
- The model makes the final decision. This is appropriate for the requested MVP, but production hiring deployments should undergo legal review, bias testing, monitoring, and preferably human oversight.

## Endpoints

```text
POST   /jobs
GET    /jobs
GET    /jobs/{job_id}

POST   /jobs/{job_id}/applications
GET    /jobs/{job_id}/applications

POST   /jobs/{job_id}/evaluate
GET    /evaluation-runs/{run_id}
GET    /evaluation-runs/{run_id}/results

GET    /health
POST   /run
```

`candidate_reference` is unique within a job. Repeating the same candidate reference for the same job returns `409 Conflict`; the same candidate may still apply to a different job.

`POST /jobs/{job_id}/evaluate` processes every application synchronously and returns the completed structured result:

```json
{
  "run_id": "run_123",
  "status": "completed",
  "total_applications": 25,
  "processed_applications": 25,
  "results": [
    {
      "application_id": "app_001",
      "flag": "approve",
      "improve": null,
      "result_description": "All mandatory criteria are demonstrated.",
      "score": 87,
      "confidence": 0.93
    }
  ]
}
```

`POST /run` accepts one job plus one candidate (including `candidate_name` and the complete resume as text), always creates a new unique `run_id`, and accepts repeated identical requests. Read the decision from `results[0].flag` and the reason from `results[0].result_description`. The response also includes `tools_used` in execution order. Every JSONL runtime event for that call has the same `run_id` and its own unique `event_id`.

Rejected applications return structured advice:

```json
{
  "application_id": "app_002",
  "flag": "reject",
  "improve": {
    "summary": "The resume does not demonstrate all mandatory requirements.",
    "items": [
      {
        "area": "django",
        "advice": "Add a truthful Django project example with responsibilities, duration, and measurable results."
      }
    ]
  },
  "result_description": "The required Django evidence is missing.",
  "score": 54,
  "confidence": 0.9
}
```

## Run with Docker

1. Create the environment file:

   ```bash
   cp .env.example .env
   ```

2. Put your OpenAI API key in `.env`:

   ```dotenv
   OPENAI_API_KEY=your-key
   OPENAI_MODEL=gpt-5.6-terra
   EVALUATOR_MODE=openai
   ```

3. Start the API:

   ```bash
   docker compose up --build
   ```

4. Open [http://localhost:8001/docs](http://localhost:8001/docs).

Do not commit `.env` or API keys.

## Seed the supplied datasets

The `data` folder contains the job descriptions and synthetic resumes created for this project. Seed one job per covered synthetic role and 25 applications per job:

```bash
python scripts/seed_data.py --applications-per-job 25
```

The seed script does not call OpenAI. Evaluation begins only when `/jobs/{job_id}/evaluate` is called.

## Local development

```bash
python -m venv .venv
.venv/Scripts/activate
pip install -r requirements-dev.txt
set EVALUATOR_MODE=mock
set DATABASE_PATH=resume_agent.db
uvicorn app.main:app --reload --port 8001
```

Use `EVALUATOR_MODE=mock` only for development and tests. It performs deterministic keyword matching and is not a hiring-quality evaluator.

Run tests:

```bash
pytest -q
```

## Input format

Applications accept JSON resumes so the client controls the schema:

```json
{
  "candidate_reference": "candidate-001",
  "resume": {
    "summary": "Backend developer with four years of experience.",
    "skills": ["Python", "Django", "PostgreSQL"],
    "experience": [
      {
        "title": "Backend Developer",
        "duration_years": 4,
        "achievements": ["Reduced API response time by 30%"]
      }
    ],
    "education": ["B.Sc. Computer Engineering"]
  }
}
```

## Quick Swagger test data

Create a job with `POST /jobs`:

```json
{
  "title": "Python Backend Developer",
  "description": "Required: Python, FastAPI, PostgreSQL, Git, REST APIs, and 2 years of backend experience. Docker is preferred."
}
```

Add a strong application with `POST /jobs/{job_id}/applications`:

```json
{
  "candidate_reference": "candidate-strong",
  "resume": {
    "summary": "Backend developer with 4 years of experience.",
    "skills": ["Python", "FastAPI", "PostgreSQL", "Git", "REST API", "Docker"]
  }
}
```

Add a weak application:

```json
{
  "candidate_reference": "candidate-weak",
  "resume": {
    "summary": "Administrative assistant with 3 years of experience.",
    "skills": ["Excel", "Customer Service"]
  }
}
```

Run both applications with `POST /jobs/{job_id}/evaluate`.

## Important limitations

- Synthetic labels are test fixtures, not validated hiring outcomes.
- Model confidence is not a calibrated probability of correctness.
- Fully automated employment decisions can be legally restricted and can amplify bias. Conduct jurisdiction-specific legal review, fairness testing, audit logging, access control, retention controls, and production monitoring before real use.

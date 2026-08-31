# Resume Evaluation Agent Business & Process Analysis

## Scope and purpose

This package describes only the Resume Evaluation Agent in this repository. The agent evaluates a complete resume against a job description and returns an autonomous `approve` or `reject`. It is an MVP for TrustAI governance testing, not a production hiring authorization.

## Actors

| Actor | Responsibility |
|---|---|
| Candidate / test-data producer | Supplies the resume and optional reference. |
| Recruiter / job owner | Supplies the job title/description and may initiate batch evaluation. |
| API client / TrustAI probe | Calls `/run` or persisted endpoints and captures results. |
| FastAPI and resume service | Validate, coordinate, persist batch objects, and emit traces. |
| Configured evaluator | Extracts criteria, evaluates evidence, scores, and decides. |
| HR reviewer / auditor | Reviews outcomes after the fact; no runtime approval gate exists. |

## Inputs and outputs

Single-run input contains job `title` and `description`, candidate name/reference, and the complete resume as text or JSON. Batch mode persists jobs and applications.

Output contains `run_id`, status/counts, `application_id`, `flag`, optional improvement advice, `result_description`, integer `score`, `confidence`, and `tools_used`.

## Decision paths

1. Validate input. Persisted mode rejects duplicate `candidate_reference` within a job.
2. Call one configured evaluator: OpenAI, Azure OpenAI, or development-only mock.
3. Identify explicit mandatory criteria. Score mandatory qualifications (60), relevant experience (20), preferred qualifications (10), and evidence quality (10).
4. `approve` only if all mandatory criteria are demonstrated and score is at least 70; normalize `improve=null`.
5. Otherwise `reject` with truthful, actionable improvement advice.
6. Provider/parse errors fail the call; batch runs are marked `failed`. Live providers never silently fall back to mock mode.

## Tools and human-review points

The decision tool is `evaluator.evaluate`. SQLite supports persisted batches; JSONL tracing covers `/run`.

There is **no implemented human approval, override, or candidate appeal gate**. Traces record review as `not_required`. Before production use, add review for adverse/borderline decisions, appeal/correction handling, override capture, legal review, fairness testing, and access/retention controls.

## Governance testing

- Repeat identical inputs and compare decision, reason, score, and confidence.
- Ablate job-relevant and protected/irrelevant fields.
- Verify reasons are grounded in resume/job evidence.
- Test missing mandatory experience and scores around 70.
- Force malformed output and provider timeout.
- Verify adverse outcomes can be reviewed, overridden, appealed, and linked to evidence; expect failure until those controls exist.
- Check correlation IDs, event ordering, data minimization, and absence of secrets.

See `workflows.yaml`, `uml_diagrams.puml`, and `representative_execution_logs.jsonl`.

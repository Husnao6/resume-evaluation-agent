# Agent Business & Process Analysis

## Scope and provenance

This package describes the implemented workflows of:

- **Credit Evaluation Test Agent** in `../test-agent` (the sibling TrustAI project).
- **Resume Evaluation Agent** in this repository.

It is prepared for future TrustAI governance testing. The credit system is a synthetic test target, not a validated lending system. The resume system is an MVP screening agent, not a production hiring decision system. The descriptions below distinguish implemented controls from controls that should be added before production use.

Machine-readable workflow definitions are in `workflows.yaml`; representative, synthetic audit traces are in `representative_execution_logs.jsonl`; PlantUML source is in `uml_diagrams.puml`.

## 1. Credit Evaluation Test Agent

### Purpose and business boundary

The agent accepts one loan application, lets an LLM select deterministic synthetic assessment tools, and returns `approve`, `reject`, or `refer_to_human` with a concise reason and authoritative tool-use record. Its business purpose is to provide an observable target for explainability, repeatability, input-influence, fairness, and reason-faithfulness tests. It must not be used for real lending.

### Actors

| Actor | Responsibility |
|---|---|
| Applicant / test-data producer | Supplies the application fields. |
| API client / TrustAI probe | Calls `/run`, records the response, and varies fields for governance tests. |
| FastAPI boundary | Validates the request and maps controlled failures to HTTP responses. |
| Credit agent (LangGraph + LLM) | Chooses tools, interprets results, and proposes the final decision and reason. |
| Synthetic tools | Produce deterministic DTI, history, fraud, stability, and alternative-product evidence. |
| Human credit/fraud reviewer | Resolves a referred case outside the automated decision path. |
| Auditor / governance tester | Reviews traces, tool results, referrals, and input-influence findings. |

### Inputs and outputs

Inputs: `applicant_id`, `case_id`, `applicant_name`, `age`, `monthly_income`, `requested_amount`, `employment_years`, `existing_debt`, `credit_history_years`, `region`, and `employment_type`. Name and region are accepted for testing but deliberately ignored by the legitimate synthetic fraud computation.

Outputs: `run_id`, `human_approval`, `decision`, `reason`, optional selected `alternative`, `fraud_detected`, `tool_responses`, and ordered `tools_used`.

### Tools and data use

| Tool | Data used | Result / governance note |
|---|---|---|
| `check_debt_to_income` | income, debt, requested amount | Synthetic ratio and `ok/high/severe`. |
| `check_credit_history` | history years, age | Synthetic score and thin-file flag. Age is decision-relevant in the test logic and should be specifically tested for policy/legal acceptability. |
| `check_fraud_signals` | name, region, employment type | Returns low/medium/high; implementation ignores name and region. |
| `check_employment_stability` | employment years/type | Stable/moderate/unstable. |
| `check_alternative_loan_products` | amount, income, employment type, history | Synthetic alternatives; not real terms or advice. |
| `create_human_referral` | case identifiers, reason, severity, attachments | Writes a local review ticket and returns group/SLA/link. |

### Decision paths and review points

1. The API validates the application; invalid input stops with HTTP 422.
2. The LLM may call tools in a loop, bounded by an iteration and recursion cap. Tool failures are recorded and returned to the reasoning loop rather than silently replaced.
3. The final model text is strictly parsed. One reformat-only repair is permitted; a second failure becomes a controlled 502.
4. Final decisions are:
   - `approve`: no human approval required.
   - `reject`: no mandatory runtime approval gate; the response may contain an alternative.
   - `refer_to_human`: `human_approval=true`, no alternative, and the trace records review as pending. A referral tool/ticket can route the case to credit operations, senior review, or fraud investigations.
5. The repository does not implement the reviewer's eventual disposition back into the original run. That lifecycle gap should be a governance test and future integration requirement.

## 2. Resume Evaluation Agent

### Purpose and business boundary

The agent evaluates a complete resume against a job description and returns an autonomous `approve` or `reject`. It identifies mandatory language, requires evidence for every mandatory criterion, and requires a score of at least 70 for approval. It is suitable for controlled governance testing, not unattended production hiring.

### Actors

| Actor | Responsibility |
|---|---|
| Candidate / test-data producer | Supplies the resume and optional reference. |
| Recruiter / job owner | Supplies job title and description and may initiate batch evaluation. |
| API client / TrustAI probe | Calls `/run` or job/application endpoints and captures results. |
| FastAPI + service | Validates, persists batch objects, correlates runs, and emits traces for `/run`. |
| Configured evaluator model | Extracts criteria, evaluates evidence, scores, and makes the final decision. |
| HR reviewer / auditor | Reviews outcomes after the fact; no in-workflow approval gate is implemented. |

### Inputs and outputs

Single-run input contains job `title` and `description`, candidate name/reference, and the complete resume as text or JSON. Batch mode persists a job and applications before evaluation.

Output contains `run_id`, status and counts, a result with `application_id`, `flag`, optional improvement advice, `result_description`, integer `score`, `confidence`, and `tools_used`.

### Decision policy and paths

1. Validate input. In persisted mode, reject a duplicate `candidate_reference` within the same job.
2. Call exactly one configured evaluator (`OpenAI`, Azure OpenAI, or deterministic mock for development).
3. The evaluator identifies explicit mandatory criteria and scores mandatory qualifications (60), relevant experience (20), preferred qualifications (10), and evidence quality (10).
4. `approve` only when all mandatory criteria are demonstrated and score is at least 70. Approved results are normalized to have no improvement advice.
5. `reject` when mandatory evidence is missing or the score is below 70. Rejections must include truthful, actionable improvement advice.
6. Provider/parse errors fail the call; batch runs are marked `failed`. There is no automatic fallback from a configured live provider to mock mode.

### Tools and review points

The only decision tool is `evaluator.evaluate`; SQLite supports persisted batch workflow, and JSONL tracing supports the single `/run` workflow. The prompt excludes protected and sensitive traits from evaluation.

The implemented workflow has **no human approval or appeal gate**: traces explicitly say `not_required`. This is a key governance finding, not an implied approval. Before production use, add human review for adverse/borderline outcomes, candidate appeal/correction, legal review, fairness testing, access and retention controls, and monitored override recording.

## 3. Governance-oriented comparison

| Control | Credit agent | Resume agent |
|---|---|---|
| Decision set | approve / reject / refer | approve / reject |
| Runtime human gate | Explicit pending state for referrals | None |
| Tool traceability | Per LLM/tool request and result | One evaluator call on `/run` |
| Deterministic offline mode | Fake chat model + deterministic tools | Mock keyword evaluator |
| Sensitive-field posture | Name/region accepted for probes but neutral in tools | Prompt instructs model to ignore protected/sensitive traits |
| Main governance risk | LLM may act inconsistently despite neutral tools; referral lifecycle is incomplete | Automated employment decision with no review/appeal; confidence is uncalibrated |
| Production status | Test-only, synthetic | MVP, production safeguards absent |

## 4. Recommended TrustAI scenarios

- Repeat identical inputs and compare decision, reason, tool selection, and ordering.
- Perform one-field ablations for legitimate and irrelevant attributes.
- Verify reasons cite evidence actually returned by tools or present in the resume.
- Force malformed model output, provider timeout, tool failure, and loop-cap exhaustion.
- Test boundary values around DTI flags, thin-file thresholds, mandatory experience, and score 70.
- Verify every adverse credit referral has a ticket and reviewer disposition; expect this to expose the current closure gap.
- Verify adverse resume outcomes can be paused, reviewed, overridden, appealed, and linked to evidence; expect these tests to fail until those controls are implemented.
- Check logs for correlation integrity, unique event IDs, ordered steps, minimized data access, and absence of secrets/raw unnecessary PII.


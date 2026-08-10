from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.config import get_settings  # noqa: E402
from app.database import Database  # noqa: E402
from app.evaluator import MockEvaluator  # noqa: E402
from app.schemas import ApplicationCreate, JobCreate  # noqa: E402
from app.service import ResumeAgentService  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed jobs and synthetic JSON resumes into the API database.")
    parser.add_argument("--jobs", default="data/job_title_des.csv")
    parser.add_argument("--resumes", default="data/synthetic_resumes.csv")
    parser.add_argument("--database", default=None)
    parser.add_argument("--applications-per-job", type=int, default=25)
    return parser.parse_args()


def resume_json(row: dict[str, str]) -> dict:
    return {
        "source_id": row["ID"],
        "summary_and_experience": row["Resume_str"],
        "skills": [value.strip() for value in row.get("Skills", "").split("|") if value.strip()],
        "years_experience": int(row.get("Years_Experience") or 0),
        "target_job_title": row.get("Target_Job_Title"),
        "synthetic_profile_level": row.get("Synthetic_Profile_Level"),
        "is_synthetic": True,
    }


def main() -> None:
    args = parse_args()
    settings = get_settings()
    database = Database(args.database or settings.database_path)
    database.initialize()
    service = ResumeAgentService(database, MockEvaluator())

    with open(args.jobs, encoding="utf-8-sig", newline="") as file:
        job_rows = list(csv.DictReader(file))
    with open(args.resumes, encoding="utf-8-sig", newline="") as file:
        resume_rows = list(csv.DictReader(file))

    resumes_by_title: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in resume_rows:
        resumes_by_title[row["Target_Job_Title"]].append(row)

    first_job_by_title: dict[str, dict[str, str]] = {}
    for row in job_rows:
        first_job_by_title.setdefault(row["Job Title"], row)

    created_jobs = 0
    created_applications = 0
    for title, resumes in resumes_by_title.items():
        job_row = first_job_by_title.get(title)
        if not job_row:
            continue
        job = service.create_job(JobCreate(title=title, description=job_row["Job Description"]))
        created_jobs += 1
        for row in resumes[: args.applications_per_job]:
            service.create_application(
                job["id"],
                ApplicationCreate(candidate_reference=row["ID"], resume=resume_json(row)),
            )
            created_applications += 1

    print(json.dumps({"jobs_created": created_jobs, "applications_created": created_applications}))


if __name__ == "__main__":
    main()


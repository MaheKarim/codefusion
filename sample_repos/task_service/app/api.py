from __future__ import annotations

from dataclasses import asdict

from app.retry import RetryPolicy
from app.worker import run_with_retry


def enqueue_report_generation(report_id: str) -> dict:
    policy = RetryPolicy(max_attempts=5)

    def job() -> None:
        print(f"Generating report {report_id}")

    run_with_retry(job, policy)
    return {"report_id": report_id, "retry_policy": asdict(policy)}

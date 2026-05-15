from __future__ import annotations

import time
from collections.abc import Callable

from app.retry import RetryPolicy, calculate_backoff, should_retry


def run_with_retry(job: Callable[[], None], policy: RetryPolicy | None = None) -> None:
    retry_policy = policy or RetryPolicy()
    attempt = 1

    while True:
        try:
            job()
            return
        except Exception as exc:
            if not should_retry(attempt, exc, retry_policy):
                raise
            time.sleep(calculate_backoff(attempt, retry_policy))
            attempt += 1

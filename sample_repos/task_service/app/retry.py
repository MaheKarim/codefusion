from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from random import random


class BackoffStrategy(str, Enum):
    FIXED = "fixed"
    LINEAR = "linear"
    EXPONENTIAL = "exponential"


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    strategy: BackoffStrategy = BackoffStrategy.EXPONENTIAL
    base_delay_seconds: float = 1.0
    jitter: bool = True


def calculate_backoff(attempt: int, policy: RetryPolicy) -> float:
    if attempt <= 0:
        raise ValueError("attempt starts at 1")

    if policy.strategy == BackoffStrategy.FIXED:
        delay = policy.base_delay_seconds
    elif policy.strategy == BackoffStrategy.LINEAR:
        delay = policy.base_delay_seconds * attempt
    elif policy.strategy == BackoffStrategy.EXPONENTIAL:
        delay = policy.base_delay_seconds * (2 ** (attempt - 1))
    else:
        raise ValueError(f"Unsupported retry backoff strategy: {policy.strategy}")

    if policy.jitter:
        delay = delay + random()
    return delay


def should_retry(attempt: int, error: Exception, policy: RetryPolicy) -> bool:
    transient_errors = (TimeoutError, ConnectionError)
    return attempt < policy.max_attempts and isinstance(error, transient_errors)

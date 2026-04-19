from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from fincorp_engine.settings import get_settings

T = TypeVar("T")


@dataclass(frozen=True)
class RetryPolicy:
    max_retries: int
    backoff_base_seconds: float
    backoff_max_seconds: float

    @classmethod
    def from_settings(cls) -> RetryPolicy:
        settings = get_settings()
        return cls(
            max_retries=settings.orchestrator_external_max_retries,
            backoff_base_seconds=settings.orchestrator_retry_backoff_base_seconds,
            backoff_max_seconds=settings.orchestrator_retry_backoff_max_seconds,
        )


class CircuitBreaker:
    def __init__(self) -> None:
        settings = get_settings()
        self._failure_threshold = settings.orchestrator_circuit_breaker_failure_threshold
        self._recovery_seconds = settings.orchestrator_circuit_breaker_recovery_seconds
        self._failure_count = 0
        self._opened_until = 0.0

    def is_open(self) -> bool:
        now = time.monotonic()
        if now >= self._opened_until:
            return False
        return True

    def record_success(self) -> None:
        self._failure_count = 0
        self._opened_until = 0.0

    def record_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self._failure_threshold:
            self._opened_until = time.monotonic() + self._recovery_seconds

    @property
    def state(self) -> str:
        return "OPEN" if self.is_open() else "CLOSED"


async def run_with_retries(
    operation: Callable[[], Awaitable[T]],
    *,
    retry_policy: RetryPolicy,
    is_retryable: Callable[[Exception], bool],
) -> tuple[T, int]:
    attempts = 0
    while True:
        attempts += 1
        try:
            result = await operation()
            return result, attempts
        except Exception as exc:
            if attempts > retry_policy.max_retries or not is_retryable(exc):
                raise

            base = retry_policy.backoff_base_seconds * (2 ** (attempts - 1))
            jitter = random.uniform(0.0, retry_policy.backoff_base_seconds)
            delay = min(base + jitter, retry_policy.backoff_max_seconds)
            await asyncio.sleep(delay)
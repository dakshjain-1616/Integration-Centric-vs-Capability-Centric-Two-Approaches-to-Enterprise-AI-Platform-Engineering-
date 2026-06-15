"""Retry with exponential backoff for transient failures."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from typing import Any, Awaitable, Callable, TypeVar

T = TypeVar("T")
logger = logging.getLogger("neo_mcp.reliability.retry")


async def retry_with_backoff(
    func: Callable[..., Awaitable[T]],
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    backoff_factor: float = 2.0,
    jitter: bool = True,
    retryable_exceptions: tuple[type[Exception], ...] | None = None,
    *args: Any,
    **kwargs: Any,
) -> T:
    """Execute an async function with exponential backoff retry.

    Args:
        func: Async function to execute
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay in seconds
        max_delay: Maximum delay in seconds
        backoff_factor: Multiplier for delay after each retry
        jitter: Add random jitter to delay
        retryable_exceptions: Tuple of exception types to retry on (default: all exceptions)
        *args, **kwargs: Passed to func

    Returns:
        Function result

    Raises:
        Last exception encountered if all retries fail
    """
    retryable_exceptions = retryable_exceptions or (Exception,)
    last_exception: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            if attempt > 0:
                delay = min(base_delay * (backoff_factor ** (attempt - 1)), max_delay)
                if jitter:
                    delay *= 0.5 + random.random() * 0.5
                logger.info(f"Retry attempt {attempt}/{max_retries} after {delay:.1f}s")
                await asyncio.sleep(delay)

            return await func(*args, **kwargs)

        except retryable_exceptions as e:
            last_exception = e
            if attempt < max_retries:
                logger.warning(f"Attempt {attempt + 1}/{max_retries + 1} failed: {e}")
            else:
                logger.error(f"All {max_retries + 1} attempts failed: {e}")
                raise

    raise last_exception  # type: ignore[misc]


class RetryHandler:
    """Configurable retry handler with exponential backoff."""

    def __init__(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 30.0) -> None:
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay

    async def execute(self, func: Callable[..., Awaitable[T]], *args: Any, **kwargs: Any) -> T:
        return await retry_with_backoff(
            func,
            max_retries=self.max_retries,
            base_delay=self.base_delay,
            max_delay=self.max_delay,
            *args,
            **kwargs,
        )
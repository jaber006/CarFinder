"""Retry utilities for network operations.

Adapted from PharmacyFinder utils/retry.py, made self-contained (stdlib
logging, defaults from carfinder.config.SCRAPER_CONFIG).
"""
import functools
import logging
import time
from typing import Callable, Optional, Tuple, Type

import requests

logger = logging.getLogger(__name__)

DEFAULT_RETRY_EXCEPTIONS: Tuple[Type[Exception], ...] = (
    requests.exceptions.RequestException,
    requests.exceptions.Timeout,
    requests.exceptions.ConnectionError,
    requests.exceptions.HTTPError,
)


def retry_on_failure(
    max_retries: Optional[int] = None,
    delay: Optional[float] = None,
    backoff: float = 2.0,
    exceptions: Tuple[Type[Exception], ...] = DEFAULT_RETRY_EXCEPTIONS,
):
    """Decorator to retry a function on specified exceptions with exponential backoff."""

    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            from carfinder import config

            _max_retries = (
                max_retries
                if max_retries is not None
                else config.SCRAPER_CONFIG.get("max_retries", 3)
            )
            _delay = (
                delay
                if delay is not None
                else config.SCRAPER_CONFIG.get("rate_limit_delay", 2.0)
            )

            last_exception = None
            current_delay = _delay

            for attempt in range(_max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < _max_retries:
                        logger.warning(
                            f"Attempt {attempt + 1}/{_max_retries + 1} failed for "
                            f"{func.__name__}. Retrying in {current_delay:.1f}s..."
                        )
                        time.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        logger.error(
                            f"All {_max_retries + 1} attempts failed for {func.__name__}"
                        )

            raise last_exception

        return wrapper

    return decorator


def retry_request(
    url: str,
    method: str = "GET",
    max_retries: int = 3,
    delay: float = 2.0,
    backoff: float = 2.0,
    **kwargs,
) -> requests.Response:
    """Make an HTTP request with automatic retries. Raises the last exception on failure."""
    last_exception = None
    current_delay = delay

    for attempt in range(max_retries + 1):
        try:
            response = requests.request(method, url, **kwargs)
            response.raise_for_status()
            return response
        except DEFAULT_RETRY_EXCEPTIONS as e:
            last_exception = e
            if attempt < max_retries:
                logger.warning(
                    f"Request attempt {attempt + 1}/{max_retries + 1} failed for {url}. "
                    f"Retrying in {current_delay:.1f}s..."
                )
                time.sleep(current_delay)
                current_delay *= backoff
            else:
                logger.error(f"All {max_retries + 1} attempts failed for {url}")

    raise last_exception

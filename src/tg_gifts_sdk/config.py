"""
Configuration for tg-gifts-sdk.

Provides retry/backoff, rate limiting, and proxy configuration.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import httpx
from tenacity import retry_if_exception_type


@dataclass
class RetryConfig:
    """Configuration for retry behavior with tenacity."""

    max_attempts: int = 3
    wait_min: float = 1.0  # seconds
    wait_max: float = 10.0  # seconds
    wait_multiplier: float = 2.0
    retry_on_status: tuple[int, ...] = (429, 500, 502, 503, 504)
    jitter: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for tenacity."""
        return {
            "stop_after_attempt": self.max_attempts,
            "wait_min": self.wait_min,
            "wait_max": self.wait_max,
            "wait_exponential_multiplier": self.wait_multiplier,
            "retry": retry_if_exception_type(httpx.HTTPStatusError),
            "reraise": True,
            "jitter": self.jitter,
        }


@dataclass
class RateLimitConfig:
    """Configuration for per-venue rate limiting."""

    requests_per_second: float = 5.0
    burst: int = 10
    lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    @property
    def delay(self) -> float:
        """Delay between requests in seconds."""
        return 1.0 / self.requests_per_second


@dataclass
class ProxyConfig:
    """Proxy configuration for HTTP requests."""

    url: str = ""
    auth: Optional[httpx.Proxy] = None

    def to_proxy(self) -> Optional[str]:
        """Get proxy URL for httpx."""
        if self.url:
            return self.url
        return None

    @classmethod
    def from_url(cls, url: str) -> ProxyConfig:
        """Create from URL string."""
        return cls(url=url)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProxyConfig:
        """Create from dictionary."""
        return cls(
            url=data.get("url", ""),
            auth=data.get("auth"),
        )


@dataclass
class ClientConfig:
    """
    Main configuration for the SDK client.

    Aggregates all configuration options.
    """

    # Timeout settings
    timeout: float = 30.0  # seconds
    connect_timeout: float = 10.0  # seconds

    # Retry settings
    retry: RetryConfig = field(default_factory=RetryConfig)

    # Rate limiting (per venue)
    rate_limits: dict[str, RateLimitConfig] = field(default_factory=dict)

    # Proxy
    proxy: Optional[ProxyConfig] = None

    # User agent
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    )

    # Limits
    max_concurrent_requests: int = 10

    def __post_init__(self) -> None:
        """Initialize default rate limits for each venue."""
        if not self.rate_limits:
            self.rate_limits = {
                "tonnel": RateLimitConfig(requests_per_second=5.0),
                "portals": RateLimitConfig(requests_per_second=5.0),
                "fragment": RateLimitConfig(requests_per_second=3.0),
            }

    def get_timeout(self) -> httpx.Timeout:
        """Get httpx Timeout configuration."""
        return httpx.Timeout(
            timeout=self.timeout,
            connect=self.connect_timeout,
        )

    def get_proxy(self) -> Optional[str]:
        """Get proxy URL."""
        if self.proxy:
            return self.proxy.to_proxy()
        return None

    def get_rate_limit(self, venue: str) -> RateLimitConfig:
        """Get rate limit config for a venue."""
        return self.rate_limits.get(venue, RateLimitConfig())


class RateLimiter:
    """
    Async rate limiter using semaphore and delay.

    Ensures requests stay within configured rate limits.
    """

    def __init__(self, config: RateLimitConfig) -> None:
        self.config = config
        self.semaphore: asyncio.Semaphore = asyncio.Semaphore(config.burst)
        self.last_request: float = 0.0
        self.lock: asyncio.Lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Acquire a rate limit slot, waiting if necessary."""
        await self.semaphore.acquire()
        async with self.lock:
            now = asyncio.get_event_loop().time()
            elapsed = now - self.last_request
            if elapsed < self.config.delay:
                await asyncio.sleep(self.config.delay - elapsed)
            self.last_request = asyncio.get_event_loop().time()

    def release(self) -> None:
        """Release the acquired slot."""
        self.semaphore.release()


# Default configuration
DEFAULT_CONFIG = ClientConfig()

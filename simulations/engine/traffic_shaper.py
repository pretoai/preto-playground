"""Traffic shaper for scheduling requests over time.

Phase 1 (v1): Flat burst mode - all requests sent immediately.
Phase 2 additions:
- Off-peak staging bias: staging/dev requests pre-assigned to 00:00–06:00 UTC window
  when persona.staging_off_peak_bias is True.
"""

import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class ScheduledRequest:
    """A request scheduled for execution.

    Attributes:
        index: Request index (0-based)
        feature_tag: Feature tag for this request
        scheduled_at: When to send the request (seconds from start, None = immediate)
        forced_environment: Pre-assigned environment override (used for off-peak bias)
    """

    index: int
    feature_tag: str
    scheduled_at: Optional[float] = None
    forced_environment: Optional[str] = None


def _random_off_peak_hour_offset() -> float:
    """Return a seconds offset placing the request in the 00:00–06:00 UTC window.

    Calculated from the start of the current UTC day so that ClickHouse logs show
    traffic during off-peak hours, enabling Rule 8 (time-of-day waste) detection.
    """
    now = datetime.now(timezone.utc)
    # Calculate seconds until the next 00:00 UTC window start
    seconds_since_midnight = now.hour * 3600 + now.minute * 60 + now.second
    seconds_until_midnight = 86400 - seconds_since_midnight
    # Spread randomly within the 6-hour off-peak window (0–21600 seconds after midnight)
    off_peak_offset = random.uniform(0, 6 * 3600)
    return seconds_until_midnight + off_peak_offset


def shape_traffic(
    feature_requests: dict[str, int],
    mode: str = "burst",
    staging_off_peak_bias: bool = False,
    environment_distribution: Optional[dict[str, int]] = None,
) -> list[ScheduledRequest]:
    """Shape traffic by scheduling requests over time.

    Args:
        feature_requests: Dict mapping feature tags to request counts
        mode: Traffic shaping mode (v1 only supports "burst")
        staging_off_peak_bias: When True, 80% of staging/dev requests get
            off-peak scheduled_at values to simulate night-time staging traffic
        environment_distribution: Persona's environment weight dict; required when
            staging_off_peak_bias is True to pre-assign environments

    Returns:
        List of ScheduledRequest objects

    Example:
        feature_requests = {
            "customer-chat": 700,  # 70% weight
            "order-lookup": 200,   # 20% weight
            "product-desc": 100,   # 10% weight
        }
        result = shape_traffic(feature_requests)
        # Returns 1000 ScheduledRequest objects with scheduled_at = None (burst mode)
    """
    if mode != "burst":
        raise ValueError(f"Unsupported traffic shaping mode: {mode}. Only 'burst' is supported in v1.")

    # Build environment selection pools for off-peak bias
    if staging_off_peak_bias and environment_distribution:
        env_names = list(environment_distribution.keys())
        env_weights = list(environment_distribution.values())
    else:
        env_names = None
        env_weights = None

    scheduled_requests: list[ScheduledRequest] = []
    request_index = 0

    # Build flat list of requests in weighted order
    for feature_tag, count in feature_requests.items():
        for _ in range(count):
            forced_env: Optional[str] = None
            scheduled_at: Optional[float] = None

            if staging_off_peak_bias and env_names and env_weights:
                # Pre-assign environment using persona's distribution
                chosen_env = random.choices(env_names, weights=env_weights, k=1)[0]
                forced_env = chosen_env
                # Bias 80% of staging/dev requests to off-peak window
                if chosen_env in ("staging", "development") and random.random() < 0.8:
                    scheduled_at = _random_off_peak_hour_offset()

            scheduled_requests.append(
                ScheduledRequest(
                    index=request_index,
                    feature_tag=feature_tag,
                    scheduled_at=scheduled_at,
                    forced_environment=forced_env,
                )
            )
            request_index += 1

    return scheduled_requests


def estimate_duration(
    total_requests: int,
    concurrency: int,
    avg_request_duration_seconds: float = 2.0,
) -> float:
    """Estimate how long a simulation will take.

    Args:
        total_requests: Total number of requests
        concurrency: Number of concurrent requests
        avg_request_duration_seconds: Average time per request (default: 2s)

    Returns:
        Estimated duration in seconds

    Example:
        estimate_duration(1000, 10, 2.0) -> 200.0 seconds (3.3 minutes)
    """
    # In burst mode: duration = (total_requests / concurrency) * avg_duration
    return (total_requests / concurrency) * avg_request_duration_seconds

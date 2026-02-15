"""Traffic shaper for scheduling requests over time.

Phase 1 (v1): Flat burst mode - all requests sent immediately.
Future versions may add:
- Peak hours (business hours traffic patterns)
- Bell curve distribution
- Jitter and variance
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class ScheduledRequest:
    """A request scheduled for execution.

    Attributes:
        index: Request index (0-based)
        feature_tag: Feature tag for this request
        scheduled_at: When to send the request (seconds from start, None = immediate)
    """

    index: int
    feature_tag: str
    scheduled_at: Optional[float] = None


def shape_traffic(
    feature_requests: dict[str, int],
    mode: str = "burst",
) -> list[ScheduledRequest]:
    """Shape traffic by scheduling requests over time.

    Args:
        feature_requests: Dict mapping feature tags to request counts
        mode: Traffic shaping mode (v1 only supports "burst")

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

    scheduled_requests: list[ScheduledRequest] = []
    request_index = 0

    # Build flat list of requests in weighted order
    for feature_tag, count in feature_requests.items():
        for _ in range(count):
            scheduled_requests.append(
                ScheduledRequest(
                    index=request_index,
                    feature_tag=feature_tag,
                    scheduled_at=None,  # v1: No time distribution, send immediately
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

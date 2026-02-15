"""Error scenario injector.

Injects error scenarios into requests based on persona's error_injection config.

Supported error types:
1. invalid_model - Use non-existent model (triggers 404/400 from OpenAI)
2. rate_limit_429 - No special injection needed; natural rate limits from burst traffic
3. timeout - Use very large max_tokens or very long prompts
"""

import random
from typing import Any


def inject_errors(
    requests: list[dict[str, Any]],
    error_injection_config: dict[str, Any],
) -> list[dict[str, Any]]:
    """Inject error scenarios into requests.

    Args:
        requests: List of request dicts
        error_injection_config: Dict mapping error types to configs
            Example: {"invalid_model": {"rate": 0.05}, "timeout": {"rate": 0.02}}

    Returns:
        Modified request list with error scenarios injected
    """
    if not error_injection_config:
        return requests

    # Track which requests have been modified (avoid double injection)
    modified_indices = set()

    for error_type, config in error_injection_config.items():
        rate = config.get("rate", 0.0)
        if rate <= 0:
            continue

        # Calculate how many requests to inject this error into
        num_to_inject = int(len(requests) * rate)

        # Select random requests that haven't been modified yet
        available_indices = [i for i in range(len(requests)) if i not in modified_indices]
        if not available_indices:
            break  # All requests already modified

        num_to_inject = min(num_to_inject, len(available_indices))
        indices_to_inject = random.sample(available_indices, num_to_inject)

        # Mark error type for these requests
        for idx in indices_to_inject:
            requests[idx]["error_type"] = error_type
            modified_indices.add(idx)

    return requests


def should_inject_timeout(error_type: str | None) -> bool:
    """Check if timeout error should be injected for this request.

    Note: Timeout injection is handled by using large max_tokens,
    which is applied in the request builder.
    """
    return error_type == "timeout"

"""Duplicate prompt injector.

Before execution, modifies request list to inject duplicate prompts.
This produces identical prompt_hash values in ClickHouse, triggering
the duplicate caching recommendation (Rule 2).
"""

import random
from typing import Any


def inject_duplicates(
    requests: list[dict[str, Any]],
    duplicate_rate: float,
    duplicate_pool: list[Any],  # List of PromptTemplate objects
) -> list[dict[str, Any]]:
    """Inject duplicate prompts into a list of requests.

    Args:
        requests: List of request dicts with 'feature', 'prompt_template', 'variables'
        duplicate_rate: Percentage of requests to replace (0.0-1.0, e.g., 0.3 = 30%)
        duplicate_pool: List of PromptTemplate objects marked as is_duplicate_pool=True

    Returns:
        Modified request list with duplicates injected

    Example:
        If duplicate_rate = 0.3 and len(requests) = 100:
        - 30 requests will have their prompt_template replaced with random choices
          from duplicate_pool
        - System prompt remains identical
        - Variables still resolve randomly, but template content is duplicated
    """
    if not duplicate_pool:
        return requests  # No duplicate pool, return unchanged

    if duplicate_rate <= 0:
        return requests  # No injection needed

    # Calculate how many requests to modify
    num_to_modify = int(len(requests) * duplicate_rate)

    # Safety check: can't modify more requests than we have
    num_to_modify = min(num_to_modify, len(requests))

    if num_to_modify == 0:
        return requests  # No requests to modify

    # Randomly select requests to modify
    indices_to_modify = random.sample(range(len(requests)), num_to_modify)

    # Replace prompt templates for selected requests
    for idx in indices_to_modify:
        # Pick a random template from duplicate pool
        duplicate_template = random.choice(duplicate_pool)
        requests[idx]["prompt_template"] = duplicate_template

    return requests

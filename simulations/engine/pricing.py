"""Model pricing table for cost estimation.

Mirrors preto-proxy's pricing configuration but owned by preto-playground
to avoid cross-repo dependencies.

Prices are in USD per 1K tokens (input and output).
"""

from typing import TypedDict


class ModelPricing(TypedDict):
    """Pricing for a specific model."""

    input_per_1k: float  # USD per 1K input tokens
    output_per_1k: float  # USD per 1K output tokens


# Model pricing table (as of 2024-2025)
MODEL_PRICING: dict[str, ModelPricing] = {
    # OpenAI Chat Models
    "gpt-4": {
        "input_per_1k": 0.03,
        "output_per_1k": 0.06,
    },
    "gpt-4-turbo": {
        "input_per_1k": 0.01,
        "output_per_1k": 0.03,
    },
    "gpt-4o": {
        "input_per_1k": 0.0025,
        "output_per_1k": 0.01,
    },
    "gpt-4o-mini": {
        "input_per_1k": 0.00015,
        "output_per_1k": 0.0006,
    },
    "gpt-3.5-turbo": {
        "input_per_1k": 0.0005,
        "output_per_1k": 0.0015,
    },
    # OpenAI Embeddings Models
    "text-embedding-3-small": {
        "input_per_1k": 0.00002,
        "output_per_1k": 0.0,  # Embeddings have no output cost
    },
    "text-embedding-3-large": {
        "input_per_1k": 0.00013,
        "output_per_1k": 0.0,
    },
    "text-embedding-ada-002": {
        "input_per_1k": 0.0001,
        "output_per_1k": 0.0,
    },
    # Anthropic Models
    "claude-sonnet-4-5": {
        "input_per_1k": 0.003,
        "output_per_1k": 0.015,
    },
    "claude-haiku-4-5": {
        "input_per_1k": 0.0008,
        "output_per_1k": 0.004,
    },
    "claude-opus-4": {
        "input_per_1k": 0.015,
        "output_per_1k": 0.075,
    },
}


def get_model_pricing(provider: str, model: str) -> ModelPricing | None:
    """Get pricing for a model.

    Uses prefix matching to handle versioned models (e.g., 'gpt-4-0613' → 'gpt-4').

    Args:
        provider: Provider name ('openai' or 'anthropic')
        model: Model name (e.g., 'gpt-4', 'gpt-4-0613', 'claude-sonnet-4-5-20250929')

    Returns:
        ModelPricing dict or None if not found

    Example:
        get_model_pricing("openai", "gpt-4-0613") -> {"input_per_1k": 0.03, "output_per_1k": 0.06}
        get_model_pricing("openai", "gpt-4o-mini-2024-07-18") -> {"input_per_1k": 0.00015, ...}
    """
    # Try exact match first
    if model in MODEL_PRICING:
        return MODEL_PRICING[model]

    # Try prefix matching (longest prefix first)
    matching_keys = [k for k in MODEL_PRICING if model.startswith(k)]
    if matching_keys:
        # Return the longest matching prefix
        longest_match = max(matching_keys, key=len)
        return MODEL_PRICING[longest_match]

    return None


def estimate_request_cost(
    provider: str,
    model: str,
    avg_input_tokens: int,
    avg_output_tokens: int,
) -> float:
    """Estimate cost for a single request.

    Args:
        provider: Provider name ('openai' or 'anthropic')
        model: Model name
        avg_input_tokens: Average input tokens per request
        avg_output_tokens: Average output tokens per request

    Returns:
        Estimated cost in USD

    Example:
        estimate_request_cost("openai", "gpt-4", 500, 200)
        -> (500/1000 * 0.03) + (200/1000 * 0.06) = 0.015 + 0.012 = $0.027
    """
    pricing = get_model_pricing(provider, model)
    if not pricing:
        return 0.0  # Unknown model, return 0

    input_cost = (avg_input_tokens / 1000) * pricing["input_per_1k"]
    output_cost = (avg_output_tokens / 1000) * pricing["output_per_1k"]

    return input_cost + output_cost


def estimate_token_count(text: str) -> int:
    """Rough estimate of token count from text.

    Uses simple heuristic: 1 token ≈ 0.75 words (or 1 word ≈ 1.3 tokens)

    Args:
        text: Text to estimate tokens for

    Returns:
        Estimated token count

    Example:
        estimate_token_count("Hello world") -> 3 (2 words * 1.3 ≈ 2.6 ≈ 3)
    """
    word_count = len(text.split())
    return int(word_count * 1.3)

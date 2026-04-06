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


# Model pricing table (as of 2025-2026)
# Keys are model name prefixes — get_model_pricing() uses longest-prefix matching,
# so versioned IDs like 'claude-sonnet-4-5-20250929' or 'llama-3.1-70b-instruct'
# resolve automatically without needing an exact entry here.
MODEL_PRICING: dict[str, ModelPricing] = {
    # -------------------------------------------------------------------------
    # OpenAI Chat Models
    # -------------------------------------------------------------------------
    "gpt-4o-mini": {
        "input_per_1k": 0.00015,
        "output_per_1k": 0.0006,
    },
    "gpt-4o": {
        "input_per_1k": 0.0025,
        "output_per_1k": 0.01,
    },
    "gpt-4-turbo": {
        "input_per_1k": 0.01,
        "output_per_1k": 0.03,
    },
    "gpt-4": {
        "input_per_1k": 0.03,
        "output_per_1k": 0.06,
    },
    "gpt-3.5-turbo": {
        "input_per_1k": 0.0005,
        "output_per_1k": 0.0015,
    },
    # -------------------------------------------------------------------------
    # OpenAI Embeddings Models
    # -------------------------------------------------------------------------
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
    # -------------------------------------------------------------------------
    # Anthropic — Claude 4.x (current)
    # -------------------------------------------------------------------------
    "claude-opus-4": {
        "input_per_1k": 0.015,
        "output_per_1k": 0.075,
    },
    "claude-sonnet-4-5": {
        "input_per_1k": 0.003,
        "output_per_1k": 0.015,
    },
    "claude-haiku-4-5": {
        "input_per_1k": 0.0008,
        "output_per_1k": 0.004,
    },
    # -------------------------------------------------------------------------
    # Anthropic — Claude 3.x (legacy)
    # -------------------------------------------------------------------------
    "claude-3-opus": {
        "input_per_1k": 0.015,
        "output_per_1k": 0.075,
    },
    "claude-3-sonnet": {
        "input_per_1k": 0.003,
        "output_per_1k": 0.015,
    },
    "claude-3-haiku": {
        "input_per_1k": 0.00025,
        "output_per_1k": 0.00125,
    },
    # -------------------------------------------------------------------------
    # Google Gemini (as of 2025-2026, per 1K tokens)
    # Note: gemini-2.5-pro/flash have thinking token cost equal to output_per_1k
    # -------------------------------------------------------------------------
    "gemini-2.5-pro": {
        "input_per_1k": 0.00125,   # $1.25/1M input tokens (<=200K ctx)
        "output_per_1k": 0.01,     # $10/1M output tokens (non-thinking)
    },
    "gemini-2.5-flash": {
        "input_per_1k": 0.000075,  # $0.075/1M input tokens
        "output_per_1k": 0.0003,   # $0.30/1M output tokens (non-thinking)
    },
    "gemini-2.5-flash-lite": {
        "input_per_1k": 0.00001,   # $0.01/1M input tokens
        "output_per_1k": 0.00004,  # $0.04/1M output tokens
    },
    "gemini-1.5-pro": {
        "input_per_1k": 0.00125,
        "output_per_1k": 0.005,
    },
    "gemini-1.5-flash": {
        "input_per_1k": 0.000075,
        "output_per_1k": 0.0003,
    },
    "gemini-1.5-flash-8b": {
        "input_per_1k": 0.0000375,
        "output_per_1k": 0.00015,
    },
    # -------------------------------------------------------------------------
    # Meta LLaMA 3.x — pricing via Together AI / NVIDIA NIM (per 1K tokens)
    # Both bare ('llama-3.1-70b') and NVIDIA-prefixed ('meta-llama-3.1-70b')
    # variants are listed so prefix matching works for either naming convention.
    # -------------------------------------------------------------------------
    # LLaMA 3.1
    "llama-3.1-405b": {
        "input_per_1k": 0.0035,
        "output_per_1k": 0.0035,
    },
    "meta-llama-3.1-405b": {
        "input_per_1k": 0.0035,
        "output_per_1k": 0.0035,
    },
    "llama-3.1-70b": {
        "input_per_1k": 0.00088,
        "output_per_1k": 0.00088,
    },
    "meta-llama-3.1-70b": {
        "input_per_1k": 0.00088,
        "output_per_1k": 0.00088,
    },
    "llama-3.1-8b": {
        "input_per_1k": 0.00018,
        "output_per_1k": 0.00018,
    },
    "meta-llama-3.1-8b": {
        "input_per_1k": 0.00018,
        "output_per_1k": 0.00018,
    },
    # LLaMA 3.2
    "llama-3.2-90b": {
        "input_per_1k": 0.0012,
        "output_per_1k": 0.0012,
    },
    "meta-llama-3.2-90b": {
        "input_per_1k": 0.0012,
        "output_per_1k": 0.0012,
    },
    "llama-3.2-11b": {
        "input_per_1k": 0.00018,
        "output_per_1k": 0.00018,
    },
    "meta-llama-3.2-11b": {
        "input_per_1k": 0.00018,
        "output_per_1k": 0.00018,
    },
    "llama-3.2-3b": {
        "input_per_1k": 0.00006,
        "output_per_1k": 0.00006,
    },
    "meta-llama-3.2-3b": {
        "input_per_1k": 0.00006,
        "output_per_1k": 0.00006,
    },
    "llama-3.2-1b": {
        "input_per_1k": 0.00004,
        "output_per_1k": 0.00004,
    },
    "meta-llama-3.2-1b": {
        "input_per_1k": 0.00004,
        "output_per_1k": 0.00004,
    },
    # LLaMA 3.3
    "llama-3.3-70b": {
        "input_per_1k": 0.00088,
        "output_per_1k": 0.00088,
    },
    "meta-llama-3.3-70b": {
        "input_per_1k": 0.00088,
        "output_per_1k": 0.00088,
    },
    # -------------------------------------------------------------------------
    # Mistral — pricing via Mistral AI API
    # -------------------------------------------------------------------------
    "mistral-large": {
        "input_per_1k": 0.002,
        "output_per_1k": 0.006,
    },
    "mistral-medium": {
        "input_per_1k": 0.00027,
        "output_per_1k": 0.00081,
    },
    "mistral-small": {
        "input_per_1k": 0.0002,
        "output_per_1k": 0.0006,
    },
    "mistral-7b": {
        "input_per_1k": 0.00025,
        "output_per_1k": 0.00025,
    },
    "open-mistral-7b": {
        "input_per_1k": 0.00025,
        "output_per_1k": 0.00025,
    },
    "mixtral-8x22b": {
        "input_per_1k": 0.002,
        "output_per_1k": 0.006,
    },
    "open-mixtral-8x22b": {
        "input_per_1k": 0.002,
        "output_per_1k": 0.006,
    },
    "mixtral-8x7b": {
        "input_per_1k": 0.0007,
        "output_per_1k": 0.0007,
    },
    "open-mixtral-8x7b": {
        "input_per_1k": 0.0007,
        "output_per_1k": 0.0007,
    },
}


def get_model_pricing(provider: str, model: str) -> ModelPricing | None:
    """Get pricing for a model.

    Uses longest-prefix matching to handle versioned/suffixed model IDs.

    Args:
        provider: Provider name ('openai', 'anthropic', 'meta', 'mistral', etc.)
        model: Model name — exact or versioned (e.g., 'claude-sonnet-4-5-20250929',
               'llama-3.1-70b-instruct', 'gpt-4o-mini-2024-07-18')

    Returns:
        ModelPricing dict or None if not found

    Example:
        get_model_pricing("openai", "gpt-4-0613")              -> gpt-4 pricing
        get_model_pricing("anthropic", "claude-sonnet-4-5-20250929") -> claude-sonnet-4-5 pricing
        get_model_pricing("meta", "meta-llama-3.1-70b-instruct")     -> meta-llama-3.1-70b pricing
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

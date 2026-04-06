"""HTTP request builder for OpenAI and Anthropic APIs.

Builds request dictionaries with proper headers and body structure.
"""

import random
from typing import Any


def build_openai_chat_request(
    feature_tag: str,
    model: str,
    messages: list[dict[str, str]],
    preto_api_key: str,
    openai_api_key: str,
    user_id: str,
    environment: str,
    streaming: bool = False,
    temperature: float | None = None,
    max_tokens: int | None = None,
    request_config: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build an OpenAI /chat/completions request.

    Args:
        feature_tag: Feature tag for X-Preto-Feature header
        model: OpenAI model name (e.g., 'gpt-4', 'gpt-4o-mini')
        messages: List of message dicts with 'role' and 'content'
        preto_api_key: Preto API key for X-Preto-Key header
        openai_api_key: OpenAI API key for Authorization header
        user_id: User ID for X-Preto-User-Id header
        environment: Environment for X-Preto-Environment header
        streaming: Whether to enable streaming
        temperature: Optional temperature (0.0-2.0)
        max_tokens: Optional max output tokens

    Returns:
        Request dictionary with 'url', 'headers', and 'body'
    """
    # Build request body
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
    }

    # Add optional fields only if set
    if streaming:
        body["stream"] = True
    if temperature is not None:
        body["temperature"] = temperature
    if max_tokens is not None:
        body["max_tokens"] = max_tokens
    if request_config:
        body.update(request_config)

    # Build headers
    headers = {
        "Content-Type": "application/json",
        "X-Preto-Key": preto_api_key,
        "Authorization": f"Bearer {openai_api_key}",
        "X-Preto-Feature": feature_tag,
        "X-Preto-User-Id": user_id,
        "X-Preto-Environment": environment,
    }
    if extra_headers:
        headers.update(extra_headers)

    return {
        "url": "/v1/openai/chat/completions",
        "headers": headers,
        "body": body,
    }


def build_openai_embeddings_request(
    feature_tag: str,
    model: str,
    input_text: str | list[str],
    preto_api_key: str,
    openai_api_key: str,
    user_id: str,
    environment: str,
    request_config: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build an OpenAI /embeddings request.

    Args:
        feature_tag: Feature tag for X-Preto-Feature header
        model: OpenAI embeddings model (e.g., 'text-embedding-3-large')
        input_text: Text or list of texts to embed
        preto_api_key: Preto API key for X-Preto-Key header
        openai_api_key: OpenAI API key for Authorization header
        user_id: User ID for X-Preto-User-Id header
        environment: Environment for X-Preto-Environment header

    Returns:
        Request dictionary with 'url', 'headers', and 'body'
    """
    body: dict[str, Any] = {
        "model": model,
        "input": input_text,
    }
    if request_config:
        body.update(request_config)

    headers = {
        "Content-Type": "application/json",
        "X-Preto-Key": preto_api_key,
        "Authorization": f"Bearer {openai_api_key}",
        "X-Preto-Feature": feature_tag,
        "X-Preto-User-Id": user_id,
        "X-Preto-Environment": environment,
    }
    if extra_headers:
        headers.update(extra_headers)

    return {
        "url": "/v1/openai/embeddings",
        "headers": headers,
        "body": body,
    }


def build_anthropic_messages_request(
    feature_tag: str,
    model: str,
    messages: list[dict[str, str]],
    system_prompt: str,
    preto_api_key: str,
    anthropic_api_key: str,
    user_id: str,
    environment: str,
    streaming: bool = False,
    temperature: float | None = None,
    max_tokens: int | None = None,
    request_config: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build an Anthropic /messages request.

    Args:
        feature_tag: Feature tag for X-Preto-Feature header
        model: Anthropic model name (e.g., 'claude-sonnet-4-5')
        messages: List of message dicts with 'role' and 'content'
        system_prompt: System prompt (required for Anthropic)
        preto_api_key: Preto API key for X-Preto-Key header
        anthropic_api_key: Anthropic API key for x-api-key header
        user_id: User ID for X-Preto-User-Id header
        environment: Environment for X-Preto-Environment header
        streaming: Whether to enable streaming
        temperature: Optional temperature (0.0-1.0 for Anthropic)
        max_tokens: Optional max output tokens (required for Anthropic)

    Returns:
        Request dictionary with 'url', 'headers', and 'body'
    """
    # Build request body (Anthropic schema)
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens or 1024,  # Anthropic requires max_tokens
    }

    # System prompt is separate in Anthropic API
    if system_prompt:
        body["system"] = system_prompt

    # Add optional fields
    if streaming:
        body["stream"] = True
    if temperature is not None:
        body["temperature"] = temperature
    if request_config:
        body.update(request_config)

    # Build headers (Anthropic uses different header names)
    headers = {
        "Content-Type": "application/json",
        "anthropic-version": "2023-06-01",
        "x-api-key": anthropic_api_key,
        "X-Preto-Key": preto_api_key,
        "X-Preto-Feature": feature_tag,
        "X-Preto-User-Id": user_id,
        "X-Preto-Environment": environment,
    }
    if extra_headers:
        headers.update(extra_headers)

    return {
        "url": "/v1/anthropic/messages",
        "headers": headers,
        "body": body,
    }


def build_nvidia_request(
    feature_tag: str,
    model: str,
    messages: list[dict[str, str]],
    preto_api_key: str,
    nvidia_api_key: str,
    user_id: str,
    environment: str,
    streaming: bool = False,
    temperature: float | None = None,
    max_tokens: int | None = None,
    request_config: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build an NVIDIA NIM /chat/completions request.

    Routes through the preto-proxy at /v1/nvidia/chat/completions, which
    forwards to https://integrate.api.nvidia.com/v1.  The body schema is
    OpenAI-compatible.  Auth uses 'Authorization: Bearer nvapi-...' which
    the proxy strips before forwarding (same mechanism as OpenAI).

    Args:
        feature_tag: Feature tag for X-Preto-Feature header
        model: NVIDIA model name (e.g., 'nvidia/llama-3.1-nemotron-ultra-253b-v1',
               'meta/llama-3.1-405b-instruct')
        messages: List of message dicts with 'role' and 'content'
        preto_api_key: Preto API key for X-Preto-Key header
        nvidia_api_key: NVIDIA NIM API key ('nvapi-...')
        user_id: User ID for X-Preto-User-Id header
        environment: Environment for X-Preto-Environment header
        streaming: Whether to enable streaming
        temperature: Optional temperature (0.0-1.0)
        max_tokens: Optional max output tokens

    Returns:
        Request dictionary with 'url', 'headers', 'body'
    """
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
    }

    if streaming:
        body["stream"] = True
    if temperature is not None:
        body["temperature"] = temperature
    if max_tokens is not None:
        body["max_tokens"] = max_tokens
    if request_config:
        body.update(request_config)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {nvidia_api_key}",
        "X-Preto-Key": preto_api_key,
        "X-Preto-Feature": feature_tag,
        "X-Preto-User-Id": user_id,
        "X-Preto-Environment": environment,
    }
    if extra_headers:
        headers.update(extra_headers)

    return {
        "url": "/v1/nvidia/chat/completions",
        "headers": headers,
        "body": body,
    }


def build_gemini_request(
    feature_tag: str,
    model: str,
    messages: list[dict[str, str]],
    preto_api_key: str,
    gemini_api_key: str,
    user_id: str,
    environment: str,
    streaming: bool = False,
    temperature: float | None = None,
    max_tokens: int | None = None,
    request_config: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build a Google Gemini /chat/completions request (OpenAI-compatible path).

    Routes through the preto-proxy at /v1/gemini/chat/completions, which
    forwards to Google's OpenAI-compatible endpoint. Body schema is
    OpenAI-compatible (messages[].role + content).

    Args:
        feature_tag: Feature tag for X-Preto-Feature header
        model: Gemini model name (e.g., 'gemini-2.5-flash', 'gemini-2.5-pro')
        messages: List of message dicts with 'role' and 'content'
        preto_api_key: Preto API key for X-Preto-Key header
        gemini_api_key: Google Gemini API key for Authorization header
        user_id: User ID for X-Preto-User-Id header
        environment: Environment for X-Preto-Environment header
        streaming: Whether to enable streaming
        temperature: Optional temperature (0.0-2.0)
        max_tokens: Optional max output tokens

    Returns:
        Request dictionary with 'url', 'headers', and 'body'
    """
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
    }

    if streaming:
        body["stream"] = True
    if temperature is not None:
        body["temperature"] = temperature
    if max_tokens is not None:
        body["max_tokens"] = max_tokens
    if request_config:
        body.update(request_config)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {gemini_api_key}",
        "X-Preto-Key": preto_api_key,
        "X-Preto-Feature": feature_tag,
        "X-Preto-User-Id": user_id,
        "X-Preto-Environment": environment,
    }
    if extra_headers:
        headers.update(extra_headers)

    return {
        "url": "/v1/gemini-openai/chat/completions",
        "headers": headers,
        "body": body,
    }


def build_openai_tts_request(
    feature_tag: str,
    model: str,
    input_text: str,
    voice: str,
    preto_api_key: str,
    openai_api_key: str,
    user_id: str,
    environment: str,
    request_config: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build an OpenAI /audio/speech request."""
    body: dict[str, Any] = {
        "model": model,
        "input": input_text,
        "voice": voice,
    }
    if request_config:
        body.update(request_config)

    headers = {
        "Content-Type": "application/json",
        "X-Preto-Key": preto_api_key,
        "Authorization": f"Bearer {openai_api_key}",
        "X-Preto-Feature": feature_tag,
        "X-Preto-User-Id": user_id,
        "X-Preto-Environment": environment,
    }
    if extra_headers:
        headers.update(extra_headers)

    return {
        "url": "/v1/openai/audio/speech",
        "headers": headers,
        "body": body,
    }


def build_elevenlabs_tts_request(
    feature_tag: str,
    model: str,
    input_text: str,
    endpoint: str,
    preto_api_key: str,
    elevenlabs_api_key: str,
    user_id: str,
    environment: str,
    request_config: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build an ElevenLabs text-to-speech request."""
    body: dict[str, Any] = {
        "text": input_text,
        "model_id": model,
    }
    if request_config:
        body.update(request_config)

    headers = {
        "Content-Type": "application/json",
        "xi-api-key": elevenlabs_api_key,
        "X-Preto-Key": preto_api_key,
        "X-Preto-Feature": feature_tag,
        "X-Preto-User-Id": user_id,
        "X-Preto-Environment": environment,
    }
    if extra_headers:
        headers.update(extra_headers)

    return {
        "url": f"/v1/elevenlabs{endpoint}",
        "headers": headers,
        "body": body,
    }


def build_deepgram_tts_request(
    feature_tag: str,
    model: str,
    input_text: str,
    endpoint: str,
    preto_api_key: str,
    deepgram_api_key: str,
    user_id: str,
    environment: str,
    request_config: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build a Deepgram /speak request."""
    body: dict[str, Any] = {
        "text": input_text,
    }
    if request_config:
        body.update(request_config)

    url = f"/v1/deepgram{endpoint}"
    if model and "model=" not in endpoint:
        separator = "&" if "?" in endpoint else "?"
        url = f"{url}{separator}model={model}"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Token {deepgram_api_key}",
        "X-Preto-Key": preto_api_key,
        "X-Preto-Feature": feature_tag,
        "X-Preto-User-Id": user_id,
        "X-Preto-Environment": environment,
    }
    if extra_headers:
        headers.update(extra_headers)

    return {
        "url": url,
        "headers": headers,
        "body": body,
    }


def select_random_user_id(user_id_pool: list[str]) -> str:
    """Select a random user ID from the pool."""
    return random.choice(user_id_pool)


def select_random_environment(environment_distribution: dict[str, int]) -> str:
    """Select a random environment based on weighted distribution.

    Args:
        environment_distribution: Dict mapping environment to weight
            (weights should sum to 100)

    Returns:
        Selected environment name

    Example:
        distribution = {"production": 70, "staging": 30}
        # Returns "production" 70% of the time, "staging" 30% of the time
    """
    environments = list(environment_distribution.keys())
    weights = list(environment_distribution.values())
    return random.choices(environments, weights=weights, k=1)[0]

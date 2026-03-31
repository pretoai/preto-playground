"""Tests for request_builder module."""

import pytest

from simulations.engine.request_builder import (
    build_openai_chat_request,
    build_openai_embeddings_request,
    select_random_environment,
    select_random_user_id,
)


class TestBuildOpenAIChatRequest:
    """Tests for build_openai_chat_request function."""

    def test_basic_request(self):
        """Test building a basic chat request."""
        messages = [{"role": "user", "content": "Hello"}]
        request = build_openai_chat_request(
            feature_tag="test-feature",
            model="gpt-4",
            messages=messages,
            preto_api_key="pk_test_123",
            openai_api_key="sk_test_456",
            user_id="user-1",
            environment="production",
        )

        assert request["url"] == "/v1/openai/chat/completions"
        assert request["headers"]["X-Preto-Key"] == "pk_test_123"
        assert request["headers"]["Authorization"] == "Bearer sk_test_456"
        assert request["headers"]["X-Preto-Feature"] == "test-feature"
        assert request["headers"]["X-Preto-User-Id"] == "user-1"
        assert request["headers"]["X-Preto-Environment"] == "production"
        assert request["body"]["model"] == "gpt-4"
        assert request["body"]["messages"] == messages

    def test_optional_fields(self):
        """Test that optional fields are only included when set."""
        messages = [{"role": "user", "content": "Hello"}]

        # Without optional fields
        request = build_openai_chat_request(
            feature_tag="test-feature",
            model="gpt-4",
            messages=messages,
            preto_api_key="pk_test_123",
            openai_api_key="sk_test_456",
            user_id="user-1",
            environment="production",
        )
        assert "temperature" not in request["body"]
        assert "max_tokens" not in request["body"]
        assert "stream" not in request["body"]

        # With optional fields
        request = build_openai_chat_request(
            feature_tag="test-feature",
            model="gpt-4",
            messages=messages,
            preto_api_key="pk_test_123",
            openai_api_key="sk_test_456",
            user_id="user-1",
            environment="production",
            streaming=True,
            temperature=0.7,
            max_tokens=100,
        )
        assert request["body"]["stream"] is True
        assert request["body"]["temperature"] == 0.7
        assert request["body"]["max_tokens"] == 100


class TestBuildOpenAIEmbeddingsRequest:
    """Tests for build_openai_embeddings_request function."""

    def test_basic_request(self):
        """Test building a basic embeddings request."""
        request = build_openai_embeddings_request(
            feature_tag="test-feature",
            model="text-embedding-3-large",
            input_text="Hello world",
            preto_api_key="pk_test_123",
            openai_api_key="sk_test_456",
            user_id="user-1",
            environment="production",
        )

        assert request["url"] == "/v1/openai/embeddings"
        assert request["headers"]["X-Preto-Key"] == "pk_test_123"
        assert request["headers"]["Authorization"] == "Bearer sk_test_456"
        assert request["body"]["model"] == "text-embedding-3-large"
        assert request["body"]["input"] == "Hello world"

    def test_list_input(self):
        """Test embeddings request with list input."""
        request = build_openai_embeddings_request(
            feature_tag="test-feature",
            model="text-embedding-3-large",
            input_text=["Hello", "World"],
            preto_api_key="pk_test_123",
            openai_api_key="sk_test_456",
            user_id="user-1",
            environment="production",
        )

        assert request["body"]["input"] == ["Hello", "World"]


class TestSelectHelpers:
    """Tests for user ID and environment selection helpers."""

    def test_select_random_user_id(self):
        """Test selecting random user ID from pool."""
        pool = ["user-1", "user-2", "user-3"]
        result = select_random_user_id(pool)
        assert result in pool

    def test_select_random_environment(self):
        """Test selecting environment based on weighted distribution."""
        distribution = {"production": 70, "staging": 30}

        # Run multiple times to test distribution
        results = [select_random_environment(distribution) for _ in range(100)]

        # Should only return valid environments
        assert all(r in distribution for r in results)

        # Both environments should be represented (probabilistically)
        assert "production" in results
        assert "staging" in results

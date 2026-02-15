"""Tests for duplicate_injector module."""

import pytest

from simulations.engine.duplicate_injector import inject_duplicates


class MockPromptTemplate:
    """Mock PromptTemplate for testing."""

    def __init__(self, content):
        self.content = content


class TestInjectDuplicates:
    """Tests for inject_duplicates function."""

    def test_inject_duplicates_basic(self):
        """Test basic duplicate injection."""
        # Create mock requests
        original_template = MockPromptTemplate("Original prompt")
        requests = [
            {
                "feature": "test",
                "prompt_template": original_template,
                "variables": {},
            }
            for _ in range(100)
        ]

        # Create duplicate pool
        duplicate_template = MockPromptTemplate("Duplicate prompt")
        duplicate_pool = [duplicate_template]

        # Inject 30% duplicates
        result = inject_duplicates(requests, 0.3, duplicate_pool)

        # Count duplicates
        duplicate_count = sum(
            1 for r in result if r["prompt_template"] == duplicate_template
        )

        # Should be approximately 30
        assert 25 <= duplicate_count <= 35

    def test_no_duplicate_pool(self):
        """Test injection with empty duplicate pool."""
        requests = [
            {"feature": "test", "prompt_template": "template", "variables": {}}
            for _ in range(10)
        ]

        result = inject_duplicates(requests, 0.3, [])

        # Should return unchanged
        assert result == requests

    def test_zero_rate(self):
        """Test injection with zero rate."""
        requests = [
            {"feature": "test", "prompt_template": "template", "variables": {}}
            for _ in range(10)
        ]
        duplicate_pool = [MockPromptTemplate("Duplicate")]

        result = inject_duplicates(requests, 0.0, duplicate_pool)

        # Should return unchanged
        assert result == requests

    def test_full_injection(self):
        """Test 100% duplicate injection."""
        original_template = MockPromptTemplate("Original")
        requests = [
            {"feature": "test", "prompt_template": original_template, "variables": {}}
            for _ in range(10)
        ]

        duplicate_template = MockPromptTemplate("Duplicate")
        duplicate_pool = [duplicate_template]

        result = inject_duplicates(requests, 1.0, duplicate_pool)

        # All should be duplicates
        assert all(r["prompt_template"] == duplicate_template for r in result)

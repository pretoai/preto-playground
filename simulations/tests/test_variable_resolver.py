"""Tests for variable_resolver module."""

import os
from unittest.mock import patch

import pytest

from simulations.engine.variable_resolver import (
    reset_sequential_counters,
    resolve_env_var,
    resolve_template,
    resolve_variable,
)


class TestResolveVariable:
    """Tests for resolve_variable function."""

    def test_random_choice(self):
        """Test random_choice variable type."""
        config = {"values": ["A", "B", "C"]}
        result = resolve_variable("test", "random_choice", config)
        assert result in ["A", "B", "C"]

    def test_random_int(self):
        """Test random_int variable type."""
        config = {"min": 1, "max": 10}
        result = resolve_variable("test", "random_int", config)
        assert 1 <= int(result) <= 10

    def test_random_float(self):
        """Test random_float variable type."""
        config = {"min": 1.0, "max": 10.0, "decimals": 2}
        result = resolve_variable("test", "random_float", config)
        value = float(result)
        assert 1.0 <= value <= 10.0
        # Check decimals
        assert len(result.split(".")[1]) <= 2

    def test_sequential(self):
        """Test sequential variable type."""
        reset_sequential_counters()
        config = {"values": ["A", "B", "C"]}

        # Should cycle through values
        assert resolve_variable("seq1", "sequential", config) == "A"
        assert resolve_variable("seq1", "sequential", config) == "B"
        assert resolve_variable("seq1", "sequential", config) == "C"
        assert resolve_variable("seq1", "sequential", config) == "A"  # Cycles back

    def test_uuid(self):
        """Test uuid variable type."""
        result = resolve_variable("test", "uuid", {})
        # Should be a valid UUID format
        assert len(result) == 36
        assert result.count("-") == 4

    def test_timestamp(self):
        """Test timestamp variable type."""
        config = {"format": "%Y-%m-%d"}
        result = resolve_variable("test", "timestamp", config)
        # Should match format (e.g., "2024-01-01")
        assert len(result) == 10
        assert result.count("-") == 2

    def test_faker(self):
        """Test faker variable type."""
        config = {"method": "name"}
        result = resolve_variable("test", "faker", config)
        # Should return a non-empty string
        assert isinstance(result, str)
        assert len(result) > 0

    def test_unknown_type(self):
        """Test unknown variable type raises error."""
        with pytest.raises(ValueError, match="Unknown variable type"):
            resolve_variable("test", "unknown_type", {})


class TestResolveTemplate:
    """Tests for resolve_template function."""

    def test_single_variable(self):
        """Test resolving a template with single variable."""
        template = "Hello {{name}}!"
        variables = {"name": ("random_choice", {"values": ["World"]})}
        result = resolve_template(template, variables)
        assert result == "Hello World!"

    def test_multiple_variables(self):
        """Test resolving a template with multiple variables."""
        template = "Order #{{order_id}} for {{product}}"
        variables = {
            "order_id": ("random_choice", {"values": ["12345"]}),
            "product": ("random_choice", {"values": ["Widget"]}),
        }
        result = resolve_template(template, variables)
        assert result == "Order #12345 for Widget"

    def test_no_variables(self):
        """Test template with no variables."""
        template = "Hello World!"
        variables = {}
        result = resolve_template(template, variables)
        assert result == "Hello World!"

    def test_unused_variable(self):
        """Test template with unused variable in dict."""
        template = "Hello {{name}}!"
        variables = {
            "name": ("random_choice", {"values": ["World"]}),
            "unused": ("random_choice", {"values": ["Unused"]}),
        }
        result = resolve_template(template, variables)
        assert result == "Hello World!"


class TestResolveEnvVar:
    """Tests for resolve_env_var function."""

    def test_env_var_reference(self):
        """Test resolving ${ENV_VAR} reference."""
        with patch.dict(os.environ, {"TEST_VAR": "test_value"}):
            result = resolve_env_var("${TEST_VAR}")
            assert result == "test_value"

    def test_literal_value(self):
        """Test passing through literal value."""
        result = resolve_env_var("literal_value")
        assert result == "literal_value"

    def test_empty_string(self):
        """Test empty string returns empty."""
        result = resolve_env_var("")
        assert result == ""

    def test_missing_env_var(self):
        """Test missing environment variable raises error."""
        with pytest.raises(ValueError, match="Environment variable.*not found"):
            resolve_env_var("${MISSING_VAR}")


class TestSequentialCounters:
    """Tests for sequential counter management."""

    def test_reset_sequential_counters(self):
        """Test resetting sequential counters."""
        config = {"values": ["A", "B", "C"]}

        # Advance counter
        resolve_variable("seq1", "sequential", config)
        resolve_variable("seq1", "sequential", config)

        # Reset
        reset_sequential_counters()

        # Should start from beginning
        assert resolve_variable("seq1", "sequential", config) == "A"

    def test_sequential_scope_is_isolated(self):
        """Test sequential counters are isolated by explicit scope."""
        reset_sequential_counters()
        config = {"values": ["A", "B", "C"]}

        assert resolve_variable("seq1", "sequential", config, scope="feature-a") == "A"
        assert resolve_variable("seq1", "sequential", config, scope="feature-a") == "B"
        assert resolve_variable("seq1", "sequential", config, scope="feature-b") == "A"

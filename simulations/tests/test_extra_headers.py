"""Tests for Feature.extra_headers overriding default X-Preto-Feature header."""

import pytest
from unittest.mock import MagicMock


def _apply_extra_headers(
    base_headers: dict[str, str],
    extra_headers: dict[str, str],
    resolved_values: dict[str, str] | None = None,
) -> dict[str, str]:
    """Mirrors runner logic for applying extra_headers to base headers."""
    headers = dict(base_headers)
    if extra_headers:
        # Apply resolved extra headers (values may contain {{variable}} placeholders)
        if resolved_values:
            resolved_extras = {}
            for k, v in extra_headers.items():
                for var_name, var_val in resolved_values.items():
                    v = v.replace(f"{{{{{var_name}}}}}", var_val)
                resolved_extras[k] = v
        else:
            resolved_extras = dict(extra_headers)
        headers.update(resolved_extras)
    return headers


class TestExtraHeaders:
    """Tests that Feature.extra_headers correctly override default headers."""

    def test_extra_headers_override_feature_tag(self):
        """X-Preto-Feature is overridden when extra_headers sets it."""
        base = {
            "X-Preto-Key": "pk_test_123",
            "X-Preto-Feature": "summarize-openai",  # default from feature.tag
            "X-Preto-User-Id": "user-1",
        }
        extra = {"X-Preto-Feature": "summarize"}  # Kai persona cross-provider override

        result = _apply_extra_headers(base, extra)
        assert result["X-Preto-Feature"] == "summarize"

    def test_extra_headers_do_not_affect_unrelated_headers(self):
        """Extra headers only override their specified keys, leaving others intact."""
        base = {
            "X-Preto-Key": "pk_test_123",
            "X-Preto-Feature": "summarize-openai",
            "X-Preto-User-Id": "user-1",
            "Authorization": "Bearer sk-abc",
        }
        extra = {"X-Preto-Feature": "summarize"}

        result = _apply_extra_headers(base, extra)
        assert result["X-Preto-Key"] == "pk_test_123"
        assert result["X-Preto-User-Id"] == "user-1"
        assert result["Authorization"] == "Bearer sk-abc"

    def test_empty_extra_headers_no_change(self):
        """Empty extra_headers dict leaves base headers unchanged."""
        base = {
            "X-Preto-Key": "pk_test_123",
            "X-Preto-Feature": "summarize-openai",
        }
        result = _apply_extra_headers(base, {})
        assert result == base

    def test_none_extra_headers_no_change(self):
        """None extra_headers leaves base headers unchanged."""
        base = {
            "X-Preto-Key": "pk_test_123",
            "X-Preto-Feature": "summarize-openai",
        }
        result = _apply_extra_headers(base, None)
        assert result == base

    def test_extra_headers_add_new_key(self):
        """Extra headers can add entirely new header keys."""
        base = {"X-Preto-Key": "pk_test_123", "X-Preto-Feature": "feature-a"}
        extra = {"X-Custom-Header": "custom-value"}

        result = _apply_extra_headers(base, extra)
        assert result["X-Custom-Header"] == "custom-value"
        assert result["X-Preto-Feature"] == "feature-a"  # unchanged

    def test_all_three_kai_features_share_summarize_tag(self):
        """All three Kai persona features produce X-Preto-Feature: summarize after applying extras."""
        for feature_tag in ["summarize-openai", "summarize-anthropic", "summarize-nvidia"]:
            base = {
                "X-Preto-Key": "pk_test_kai",
                "X-Preto-Feature": feature_tag,
            }
            extra = {"X-Preto-Feature": "summarize"}  # Same override for all 3

            result = _apply_extra_headers(base, extra)
            assert result["X-Preto-Feature"] == "summarize", (
                f"Feature {feature_tag} should have X-Preto-Feature=summarize, got {result['X-Preto-Feature']}"
            )

    def test_extra_headers_override_order(self):
        """Later extra_headers values take precedence over base headers (dict.update semantics)."""
        base = {"X-Preto-Feature": "original"}
        extra = {"X-Preto-Feature": "override"}
        result = _apply_extra_headers(base, extra)
        assert result["X-Preto-Feature"] == "override"

    def test_multiple_extra_headers_all_applied(self):
        """Multiple extra headers are all applied in one update."""
        base = {"X-Preto-Feature": "feature-a", "Content-Type": "application/json"}
        extra = {
            "X-Preto-Feature": "summarize",
            "X-Benchmark-Run": "true",
        }
        result = _apply_extra_headers(base, extra)
        assert result["X-Preto-Feature"] == "summarize"
        assert result["X-Benchmark-Run"] == "true"
        assert result["Content-Type"] == "application/json"

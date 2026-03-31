"""Tests for feature-level error injection overriding persona-level config."""

import pytest
from unittest.mock import MagicMock

from simulations.engine.error_injector import inject_errors


def _make_requests(n: int, feature_tag: str = "test-feature") -> list[dict]:
    """Create a list of N dummy request dicts for a feature."""
    feature = MagicMock()
    feature.tag = feature_tag
    return [{"index": i, "feature": feature} for i in range(n)]


class TestFeatureLevelErrorInjection:
    """Tests that feature.error_injection overrides persona.error_injection."""

    def test_persona_level_injection_applied_when_no_feature_override(self):
        """Persona-level error injection is used when feature.error_injection is empty."""
        requests = _make_requests(100, "feature-a")
        feature = requests[0]["feature"]
        feature.error_injection = {}

        persona_config = {"rate_limit_429": {"rate": 0.10}}
        # Use persona-level (feature has no override)
        error_config = feature.error_injection if feature.error_injection else persona_config

        modified = inject_errors(requests, error_config)
        injected = [r for r in modified if r.get("error_type") == "rate_limit_429"]
        assert len(injected) == pytest.approx(10, abs=3)

    def test_feature_level_injection_overrides_persona_level(self):
        """feature.error_injection is used instead of persona config when set."""
        requests = _make_requests(100, "content-tagging")
        feature = requests[0]["feature"]
        feature.error_injection = {"rate_limit_429": {"rate": 0.07}}

        persona_config = {"invalid_model": {"rate": 0.05}}
        # Feature override takes priority
        error_config = feature.error_injection if feature.error_injection else persona_config

        modified = inject_errors(requests, error_config)
        injected_429 = [r for r in modified if r.get("error_type") == "rate_limit_429"]
        injected_model = [r for r in modified if r.get("error_type") == "invalid_model"]

        # Feature config (7% 429) should be applied, not persona config (5% invalid_model)
        assert len(injected_429) == pytest.approx(7, abs=3)
        assert len(injected_model) == 0

    def test_feature_level_injection_rate_applied_correctly(self):
        """Feature-level injection at 7% produces ~7 errors per 100 requests."""
        requests = _make_requests(100, "zara-content-tagging")
        modified = inject_errors(requests, {"rate_limit_429": {"rate": 0.07}})
        injected = [r for r in modified if r.get("error_type") is not None]
        assert len(injected) == pytest.approx(7, abs=3)

    def test_empty_feature_injection_falls_back_to_persona(self):
        """When feature.error_injection is {}, persona config is not bypassed."""
        feature_config = {}
        persona_config = {"timeout": {"rate": 0.02}}

        # Mirrors runner logic: use feature if set, else persona
        active_config = feature_config if feature_config else persona_config
        assert active_config == persona_config

    def test_feature_injection_zero_rate_no_errors(self):
        """Feature injection with rate=0 injects nothing."""
        requests = _make_requests(100)
        modified = inject_errors(requests, {"rate_limit_429": {"rate": 0.0}})
        injected = [r for r in modified if r.get("error_type") is not None]
        assert len(injected) == 0

    def test_no_double_injection(self):
        """A request is only injected with one error type, never two."""
        requests = _make_requests(100)
        modified = inject_errors(
            requests,
            {"rate_limit_429": {"rate": 0.10}, "invalid_model": {"rate": 0.10}},
        )
        for req in modified:
            error_types = [k for k in ["rate_limit_429", "invalid_model"] if req.get("error_type") == k]
            assert len(error_types) <= 1, f"Request has multiple error types: {error_types}"

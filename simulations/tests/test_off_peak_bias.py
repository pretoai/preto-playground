"""Tests for staging_off_peak_bias routing in traffic_shaper."""

import pytest

from simulations.engine.traffic_shaper import shape_traffic, ScheduledRequest


FEATURE_REQUESTS = {
    "nl-to-sql": 500,
    "data-export": 300,
    "report-gen": 200,
}

ENV_DIST_WITH_STAGING = {"production": 70, "staging": 20, "development": 10}
ENV_DIST_PROD_ONLY = {"production": 100}


class TestOffPeakBias:
    """Tests for staging_off_peak_bias in shape_traffic."""

    def test_no_bias_all_scheduled_at_none(self):
        """Without off-peak bias, all scheduled_at values are None (burst mode)."""
        result = shape_traffic(FEATURE_REQUESTS, mode="burst")
        for req in result:
            assert req.scheduled_at is None

    def test_bias_enabled_produces_some_scheduled_requests(self):
        """With off-peak bias and staging in distribution, some requests get scheduled_at set."""
        result = shape_traffic(
            FEATURE_REQUESTS,
            mode="burst",
            staging_off_peak_bias=True,
            environment_distribution=ENV_DIST_WITH_STAGING,
        )
        scheduled = [r for r in result if r.scheduled_at is not None]
        # ~30% staging/dev × 80% bias = ~24% of requests should have scheduled_at
        assert len(scheduled) > 0, "Expected some scheduled (off-peak) requests"

    def test_bias_disabled_no_forced_environment(self):
        """Without off-peak bias, forced_environment is always None."""
        result = shape_traffic(
            FEATURE_REQUESTS,
            mode="burst",
            staging_off_peak_bias=False,
        )
        for req in result:
            assert req.forced_environment is None

    def test_bias_enabled_forces_environment_on_requests(self):
        """With off-peak bias, forced_environment is pre-assigned for all requests."""
        result = shape_traffic(
            FEATURE_REQUESTS,
            mode="burst",
            staging_off_peak_bias=True,
            environment_distribution=ENV_DIST_WITH_STAGING,
        )
        for req in result:
            assert req.forced_environment in {"production", "staging", "development"}, (
                f"Unexpected forced_environment: {req.forced_environment}"
            )

    def test_only_staging_and_dev_get_off_peak_times(self):
        """Production requests never get scheduled_at set; only staging/dev do."""
        result = shape_traffic(
            FEATURE_REQUESTS,
            mode="burst",
            staging_off_peak_bias=True,
            environment_distribution=ENV_DIST_WITH_STAGING,
        )
        for req in result:
            if req.forced_environment == "production":
                assert req.scheduled_at is None, (
                    "Production requests should never have off-peak scheduled_at"
                )

    def test_prod_only_distribution_no_off_peak(self):
        """Production-only environment distribution produces no off-peak scheduled_at."""
        result = shape_traffic(
            FEATURE_REQUESTS,
            mode="burst",
            staging_off_peak_bias=True,
            environment_distribution=ENV_DIST_PROD_ONLY,
        )
        scheduled = [r for r in result if r.scheduled_at is not None]
        assert len(scheduled) == 0

    def test_80_percent_of_staging_requests_biased(self):
        """Approximately 80% of staging requests get off-peak scheduled_at."""
        # Use a large number for statistical stability
        large_requests = {"feature-a": 2000}
        result = shape_traffic(
            large_requests,
            mode="burst",
            staging_off_peak_bias=True,
            environment_distribution={"production": 50, "staging": 50},
        )
        staging_reqs = [r for r in result if r.forced_environment == "staging"]
        if not staging_reqs:
            pytest.skip("No staging requests generated (statistical sample too small)")

        off_peak = [r for r in staging_reqs if r.scheduled_at is not None]
        ratio = len(off_peak) / len(staging_reqs)
        # Allow ±15% tolerance around 80%
        assert 0.65 <= ratio <= 0.95, f"Off-peak ratio was {ratio:.2f}, expected ~0.80"

    def test_scheduled_at_positive_offset(self):
        """Scheduled off-peak times are positive offsets (seconds from now)."""
        result = shape_traffic(
            {"feature-a": 100},
            mode="burst",
            staging_off_peak_bias=True,
            environment_distribution={"production": 50, "staging": 50},
        )
        for req in result:
            if req.scheduled_at is not None:
                assert req.scheduled_at > 0, f"scheduled_at should be positive, got {req.scheduled_at}"

    def test_total_request_count_unchanged(self):
        """Off-peak bias does not change the total number of scheduled requests."""
        result_no_bias = shape_traffic(FEATURE_REQUESTS, mode="burst")
        result_with_bias = shape_traffic(
            FEATURE_REQUESTS,
            mode="burst",
            staging_off_peak_bias=True,
            environment_distribution=ENV_DIST_WITH_STAGING,
        )
        assert len(result_no_bias) == len(result_with_bias)
        assert len(result_with_bias) == sum(FEATURE_REQUESTS.values())

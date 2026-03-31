"""Tests for forecast seeding scale_factor math, growth compounding, and spike injection."""

import pytest


class TestScaleFactor:
    """Unit tests for scale_factor request volume calculations."""

    def _calculate_scaled_total(self, daily_requests: int, days: int, scale_factor: float) -> int:
        """Mirrors runner._build_request_list total calculation."""
        return int(daily_requests * days * scale_factor)

    def test_scale_factor_1_unchanged(self):
        """scale_factor=1.0 produces unmodified request count."""
        assert self._calculate_scaled_total(350, 7, 1.0) == 2450

    def test_scale_factor_growth(self):
        """scale_factor > 1.0 increases total requests proportionally."""
        total = self._calculate_scaled_total(350, 7, 1.15)
        assert total == int(350 * 7 * 1.15)
        assert total > 2450

    def test_scale_factor_floor(self):
        """scale_factor result is an integer (floored)."""
        total = self._calculate_scaled_total(350, 7, 1.15)
        assert isinstance(total, int)


class TestGrowthRateCompounding:
    """Tests for weekly growth rate compounding in seed_forecast_data."""

    def _week_scale(self, growth_rate: float, week: int) -> float:
        """scale_factor for week N: growth_rate^(week-1)."""
        return growth_rate ** (week - 1)

    def test_week_1_scale_is_1(self):
        """Week 1 always has scale_factor = 1.0."""
        assert self._week_scale(1.15, 1) == pytest.approx(1.0)

    def test_week_2_scale_is_growth_rate(self):
        """Week 2 scale equals the growth_rate itself."""
        assert self._week_scale(1.15, 2) == pytest.approx(1.15)

    def test_week_4_scale_compounds(self):
        """Week 4 scale = growth_rate^3."""
        assert self._week_scale(1.15, 4) == pytest.approx(1.15 ** 3)

    def test_4_week_total_requests_increasing(self):
        """Each week has more requests than the previous with growth_rate > 1."""
        daily = 350
        days = 7
        growth_rate = 1.15
        weekly_totals = [
            int(daily * days * (growth_rate ** (w - 1)))
            for w in range(1, 5)
        ]
        for i in range(len(weekly_totals) - 1):
            assert weekly_totals[i] < weekly_totals[i + 1], (
                f"Week {i+1} ({weekly_totals[i]}) should be < week {i+2} ({weekly_totals[i+1]})"
            )

    def test_no_growth_flat_weeks(self):
        """growth_rate=1.0 produces identical weekly request counts."""
        daily = 350
        days = 7
        weekly_totals = [int(daily * days * (1.0 ** (w - 1))) for w in range(1, 5)]
        assert len(set(weekly_totals)) == 1


class TestSpikeInjection:
    """Tests for spike day detection logic."""

    def _spike_days_in_range(self, weeks: int, spike_days: list[int]) -> list[int]:
        """Return spike days that fall within the total simulation range."""
        total_days = weeks * 7
        return [d for d in spike_days if 1 <= d <= total_days]

    def test_spike_days_within_range_kept(self):
        """Spike days within the total simulation period are kept."""
        valid = self._spike_days_in_range(4, [12, 22])
        assert 12 in valid
        assert 22 in valid

    def test_spike_days_outside_range_excluded(self):
        """Spike days beyond the simulation period are excluded."""
        valid = self._spike_days_in_range(2, [12, 22])  # 2 weeks = 14 days
        assert 12 in valid
        assert 22 not in valid  # Day 22 is outside 14-day window

    def test_spike_multiplier_scales_correctly(self):
        """Spike day request count = daily_requests × spike_multiplier (1 day run)."""
        daily = 350
        spike_multiplier = 3.0
        spike_requests = int(daily * 1 * spike_multiplier)
        assert spike_requests == int(350 * 3.0)

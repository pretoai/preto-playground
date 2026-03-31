"""Tests for simulation runner request allocation."""

from types import SimpleNamespace

from simulations.engine.runner import SimulationRunner


class TestSimulationRunnerRequestAllocation:
    """Tests for proportional request allocation across selected features."""

    def test_feature_filter_counts_are_renormalized(self):
        run = SimpleNamespace(id=1)
        runner = SimulationRunner(run)
        runner.features = [
            SimpleNamespace(tag="a", weight=70),
            SimpleNamespace(tag="b", weight=30),
        ]

        counts = runner._calculate_feature_request_counts(100)

        assert counts == {"a": 70, "b": 30}

    def test_subset_counts_use_selected_weight_total(self):
        run = SimpleNamespace(id=1)
        runner = SimulationRunner(run)
        runner.features = [
            SimpleNamespace(tag="customer-chat", weight=70),
            SimpleNamespace(tag="product-search", weight=5),
        ]

        counts = runner._calculate_feature_request_counts(100)

        assert counts == {"customer-chat": 93, "product-search": 7}

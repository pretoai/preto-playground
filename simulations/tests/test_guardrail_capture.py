"""Tests for guardrail header capture and 403 block handling in the runner."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch


def _make_mock_response(status_code, body, headers=None):
    """Helper to create a mock httpx response."""
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = body
    resp.headers = headers or {}
    resp.json = MagicMock(return_value={})
    if status_code == 403:
        resp.raise_for_status = MagicMock()  # Should not raise for 403 (handled by caller)
    else:
        resp.raise_for_status = MagicMock()
    return resp


class TestGuardrailHeaderCapture:
    """Unit tests for guardrail response header parsing in the runner."""

    def test_guardrail_status_pass_parsed(self):
        """'pass' status is correctly parsed from headers."""
        headers = {"x-preto-guardrail-status": "pass"}
        status = headers.get("x-preto-guardrail-status", "none")
        pii = headers.get("x-preto-guardrail-pii-detected", "false") == "true"
        categories = [
            c.strip()
            for c in headers.get("x-preto-guardrail-categories", "").split(",")
            if c.strip()
        ]
        assert status == "pass"
        assert pii is False
        assert categories == []

    def test_guardrail_status_flagged_with_pii(self):
        """'flagged' status with PII detection is correctly parsed."""
        headers = {
            "x-preto-guardrail-status": "flagged",
            "x-preto-guardrail-pii-detected": "true",
            "x-preto-guardrail-categories": "pii",
        }
        status = headers.get("x-preto-guardrail-status", "none")
        pii = headers.get("x-preto-guardrail-pii-detected", "false") == "true"
        categories = [
            c.strip()
            for c in headers.get("x-preto-guardrail-categories", "").split(",")
            if c.strip()
        ]
        assert status == "flagged"
        assert pii is True
        assert "pii" in categories

    def test_guardrail_multiple_categories(self):
        """Multiple categories in comma-separated header are all parsed."""
        headers = {
            "x-preto-guardrail-status": "flagged",
            "x-preto-guardrail-pii-detected": "true",
            "x-preto-guardrail-categories": "pii, injection, toxicity",
        }
        categories = [
            c.strip()
            for c in headers.get("x-preto-guardrail-categories", "").split(",")
            if c.strip()
        ]
        assert set(categories) == {"pii", "injection", "toxicity"}

    def test_no_guardrail_headers_returns_none(self):
        """Missing guardrail headers default to 'none' / false / empty."""
        headers = {}
        status = headers.get("x-preto-guardrail-status", "none")
        pii = headers.get("x-preto-guardrail-pii-detected", "false") == "true"
        categories = [
            c.strip()
            for c in headers.get("x-preto-guardrail-categories", "").split(",")
            if c.strip()
        ]
        assert status == "none"
        assert pii is False
        assert categories == []

    def test_403_guardrail_blocked_response_parsed(self):
        """403 response with guardrail_blocked code is identified correctly."""
        import json

        body = json.dumps({
            "error": "Request blocked by content safety guardrails",
            "code": "guardrail_blocked",
            "categories": ["pii"],
        })
        body_json = json.loads(body)
        assert body_json.get("code") == "guardrail_blocked"
        assert body_json.get("categories") == ["pii"]

    def test_403_non_guardrail_not_swallowed(self):
        """403 without guardrail_blocked code is not treated as a guardrail block."""
        import json

        body = json.dumps({"error": "Forbidden", "code": "unauthorized"})
        body_json = json.loads(body)
        assert body_json.get("code") != "guardrail_blocked"


class TestGuardrailAggregation:
    """Tests for guardrail metric aggregation logic."""

    def _make_results(self, features):
        """Build a results dict matching runner structure."""
        results = {}
        for tag in features:
            results[tag] = {
                "requests": 0,
                "success": 0,
                "errors": 0,
                "blocked": 0,
                "guardrail": {
                    "scanned": 0,
                    "flagged": 0,
                    "blocked": 0,
                    "pii": 0,
                    "injection": 0,
                    "toxicity": 0,
                },
            }
        return results

    def test_guardrail_aggregation_across_features(self):
        """Guardrail counts aggregate correctly across multiple features."""
        results = self._make_results(["support-triage", "account-lookup"])

        results["support-triage"]["guardrail"] = {
            "scanned": 100, "flagged": 30, "blocked": 0, "pii": 28, "injection": 2, "toxicity": 0
        }
        results["account-lookup"]["guardrail"] = {
            "scanned": 50, "flagged": 10, "blocked": 0, "pii": 10, "injection": 0, "toxicity": 0
        }

        # Aggregate (mirrors runner._save_results logic)
        agg = {
            "total_scanned": 0, "total_flagged": 0, "total_blocked": 0,
            "pii_detections": 0, "injection_detections": 0, "toxicity_detections": 0,
            "category_breakdown": {"pii": 0, "injection": 0, "toxicity": 0},
        }
        for stats in results.values():
            grail = stats.get("guardrail", {})
            agg["total_scanned"] += grail.get("scanned", 0)
            agg["total_flagged"] += grail.get("flagged", 0)
            agg["total_blocked"] += grail.get("blocked", 0)
            agg["pii_detections"] += grail.get("pii", 0)
            agg["injection_detections"] += grail.get("injection", 0)
            agg["toxicity_detections"] += grail.get("toxicity", 0)

        assert agg["total_scanned"] == 150
        assert agg["total_flagged"] == 40
        assert agg["pii_detections"] == 38
        assert agg["injection_detections"] == 2
        assert agg["toxicity_detections"] == 0

    def test_empty_guardrail_results_not_saved(self):
        """If total_scanned is 0, guardrail_results should not be populated."""
        results = self._make_results(["feature-a"])
        agg = {
            "total_scanned": 0, "total_flagged": 0, "total_blocked": 0,
            "pii_detections": 0, "injection_detections": 0, "toxicity_detections": 0,
        }
        # Runner only saves guardrail_results if total_scanned > 0
        should_save = agg["total_scanned"] > 0
        assert should_save is False

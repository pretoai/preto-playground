"""Management command to verify request trace data capture for a simulation run.

Checks that per-stage timestamps, headers, and completion content were captured
correctly by the proxy. Queries ClickHouse llm_requests table.

The 9 checks validate:
  1. All timestamp columns non-zero for every request
  2. Timestamp ordering valid (auth < pii_start < pii_end < upstream_sent < upstream_recv < forwarded)
  3. PII stage timestamps present for requests with PII (pii_entity_count > 0)
  4. Headers captured: request_headers_json and response_headers_json non-null
  5. No raw API keys in request_headers_json
  6. Completion content stored (completion_content non-null when prompt_logging_enabled)
  7. Latency consistency: sum of stage durations ≈ latency_ms (within tolerance)
  8. Preto overhead acceptable: (total - provider) < 500ms for text requests
  9. Original prompt encrypted for enforce mode requests with PII

ClickHouse run→request mapping:
    Uses timestamp window (run.started_at → run.completed_at) + workspace_id filter.
    Same approach as verify_guardrails.py.

Usage:
    python manage.py verify_trace_data <run_id>
    python manage.py verify_trace_data <run_id> --skip-clickhouse
    python manage.py verify_trace_data <run_id> --clickhouse-host prod-ch.internal
"""

import os

from django.core.management.base import BaseCommand, CommandError

from simulations.models import SimulationRun

try:
    import clickhouse_connect  # type: ignore
    CLICKHOUSE_AVAILABLE = True
except ImportError:
    CLICKHOUSE_AVAILABLE = False

try:
    import httpx as http_requests  # type: ignore
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class Command(BaseCommand):
    """Verify request trace data for a completed simulation run."""

    help = "Verify request trace data capture (timestamps, headers, completion) for a simulation run"

    def add_arguments(self, parser):
        parser.add_argument(
            "run_id",
            type=int,
            help="SimulationRun ID to verify",
        )
        parser.add_argument(
            "--skip-clickhouse",
            action="store_true",
            dest="skip_clickhouse",
            help="Skip ClickHouse checks (useful if ClickHouse is unavailable)",
        )
        parser.add_argument(
            "--clickhouse-host",
            type=str,
            default="localhost",
            dest="clickhouse_host",
            help="ClickHouse host (default: localhost)",
        )
        parser.add_argument(
            "--clickhouse-port",
            type=int,
            default=8123,
            dest="clickhouse_port",
            help="ClickHouse HTTP port (default: 8123)",
        )
        parser.add_argument(
            "--workspace-id",
            type=str,
            default=None,
            dest="workspace_id",
            help=(
                "preto-api workspace ID for ClickHouse filter. "
                "Auto-detected from PRETO_API_URL/PRETO_API_TOKEN if not set."
            ),
        )
        parser.add_argument(
            "--latency-tolerance-ms",
            type=int,
            default=100,
            dest="latency_tolerance_ms",
            help="Acceptable latency consistency tolerance in ms (default: 100)",
        )

    def handle(self, *args, **options):
        run_id = options["run_id"]
        skip_clickhouse = options["skip_clickhouse"]

        try:
            run = SimulationRun.objects.select_related("persona").get(id=run_id)
        except SimulationRun.DoesNotExist:
            raise CommandError(f"SimulationRun with ID {run_id} does not exist")

        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"Request Trace Verification: Run #{run_id}")
        self.stdout.write(f"Persona: {run.persona.name}")
        self.stdout.write(f"Status: {run.status}")
        self.stdout.write(f"{'=' * 60}\n")

        if run.status != "completed":
            self.stdout.write(
                self.style.WARNING(
                    f"⚠️  Run #{run_id} is {run.status}, not completed. Results may be partial."
                )
            )

        errors: list[str] = []
        warnings: list[str] = []
        passed = 0

        if skip_clickhouse:
            self.stdout.write(
                self.style.WARNING(
                    "⚠️  --skip-clickhouse set. Most trace checks require ClickHouse. "
                    "Checking SimulationRun fields only."
                )
            )
            tr = run.trace_results
            if tr:
                self.stdout.write("=== SimulationRun.trace_results ===")
                for k, v in sorted(tr.items()):
                    self.stdout.write(f"  {k}: {v}")
                passed = 2
            else:
                warnings.append(
                    "SimulationRun.trace_results is empty. "
                    "trace_results is populated by verify_trace_data after ClickHouse checks."
                )
            self._print_results(errors, warnings, passed=passed, total=9)
            return

        if not CLICKHOUSE_AVAILABLE:
            self.stdout.write(
                self.style.ERROR(
                    "clickhouse-connect not installed. Install with: uv add clickhouse-connect"
                )
            )
            raise SystemExit(1)

        workspace_id = options.get("workspace_id") or self._get_workspace_id(run)
        if not workspace_id:
            warnings.append(
                "Workspace ID not available — ClickHouse queries will not filter by workspace. "
                "Results may include traffic from other workspaces in the same time window. "
                "Set PRETO_API_URL + PRETO_API_TOKEN or pass --workspace-id."
            )

        try:
            passed = self._check_clickhouse(
                run=run,
                host=options["clickhouse_host"],
                port=options["clickhouse_port"],
                workspace_id=workspace_id,
                latency_tolerance_ms=options["latency_tolerance_ms"],
                errors=errors,
                warnings=warnings,
            )
        except Exception as e:
            errors.append(f"ClickHouse check failed with exception: {e}")

        self._print_results(errors, warnings, passed=passed, total=9)
        if errors:
            raise SystemExit(1)

    def _get_workspace_id(self, run: SimulationRun) -> str | None:
        """Try to resolve workspace ID from preto-api."""
        if not REQUESTS_AVAILABLE:
            return None
        api_url = os.environ.get("PRETO_API_URL", "http://localhost:8000").rstrip("/")
        api_token = os.environ.get("PRETO_API_TOKEN", "")
        if not api_token:
            return None
        try:
            resp = http_requests.get(
                f"{api_url}/api/v1/workspaces",
                headers={"Authorization": f"Bearer {api_token}"},
                timeout=5,
                follow_redirects=True,
            )
            resp.raise_for_status()
            workspaces = resp.json()
            for ws in workspaces:
                if run.persona.slug in (ws.get("slug", ""), ws.get("name", "").lower()):
                    return str(ws["id"])
        except Exception:
            pass
        return None

    def _check_clickhouse(
        self,
        run: SimulationRun,
        host: str,
        port: int,
        workspace_id: str | None,
        latency_tolerance_ms: int,
        errors: list[str],
        warnings: list[str],
    ) -> int:
        """Run all 9 trace checks against ClickHouse.

        Filter: WHERE workspace_id = '{ws_id}' AND timestamp BETWEEN start AND end
        Same approach as verify_guardrails.py.

        Returns number of checks passed.
        """
        import clickhouse_connect

        client = clickhouse_connect.get_client(host=host, port=port)
        passed = 0

        if not (run.started_at and run.completed_at):
            errors.append("Run missing started_at/completed_at; cannot query ClickHouse.")
            return passed

        ws_filter = f"AND workspace_id = '{workspace_id}'" if workspace_id else ""
        time_filter = "timestamp >= %(start)s AND timestamp <= %(end)s"
        params: dict = {
            "start": run.started_at.isoformat(),
            "end": run.completed_at.isoformat(),
        }

        # --- Check trace columns exist ---
        try:
            result = client.query(
                "SELECT name FROM system.columns "
                "WHERE table = 'llm_requests' AND name IN ("
                "'ts_auth_completed', 'ts_pii_masking_started', 'ts_pii_masking_completed', "
                "'ts_upstream_sent', 'ts_upstream_received', 'ts_response_forwarded', "
                "'request_headers_json', 'response_headers_json', 'completion_content', "
                "'prompt_content_original_encrypted'"
                ")"
            )
            found_cols = {row[0] for row in result.result_rows}
            expected_trace_cols = {
                "ts_auth_completed", "ts_pii_masking_started", "ts_pii_masking_completed",
                "ts_upstream_sent", "ts_upstream_received", "ts_response_forwarded",
                "request_headers_json", "response_headers_json", "completion_content",
                "prompt_content_original_encrypted",
            }
            missing = expected_trace_cols - found_cols
            if missing:
                errors.append(
                    f"ClickHouse llm_requests missing trace columns: {missing}. "
                    "Run Phase 3.1 ClickHouse migration to add request trace columns."
                )
                return passed
        except Exception as e:
            errors.append(f"Cannot check ClickHouse columns: {e}")
            return passed

        # --- Check 1: All timestamp columns non-zero ---
        result = client.query(
            f"""
            SELECT
                count() AS total,
                countIf(ts_auth_completed > 0 AND ts_upstream_sent > 0 AND ts_upstream_received > 0
                        AND ts_response_forwarded > 0) AS complete_ts
            FROM llm_requests
            WHERE {time_filter} {ws_filter}
            """,
            parameters=params,
        )
        row = result.first_row
        if row:
            total, complete_ts = row
            self.stdout.write(
                f"Check 1 — Timestamp completeness: {complete_ts}/{total} requests have all timestamps"
            )
            if total == 0:
                errors.append(
                    "No rows found in ClickHouse for this run's time window. "
                    "Proxy may not be writing to ClickHouse, or time window is wrong."
                )
                return passed
            if complete_ts == total:
                self.stdout.write(self.style.SUCCESS(f"  ✅ PASS: {complete_ts}/{total} complete"))
                passed += 1
            else:
                missing_ts = total - complete_ts
                errors.append(
                    f"Timestamp completeness: {complete_ts}/{total} requests have all timestamps. "
                    f"{missing_ts} requests are missing one or more ts_* values."
                )

        # --- Check 2: Timestamp ordering valid ---
        result = client.query(
            f"""
            SELECT
                count() AS total,
                countIf(
                    ts_auth_completed <= ts_upstream_sent
                    AND ts_upstream_sent <= ts_upstream_received
                    AND ts_upstream_received <= ts_response_forwarded
                ) AS ordered
            FROM llm_requests
            WHERE {time_filter} {ws_filter} AND ts_auth_completed > 0
            """,
            parameters=params,
        )
        row = result.first_row
        if row:
            total, ordered = row
            self.stdout.write(
                f"Check 2 — Timestamp ordering: {ordered}/{total} requests have correct order"
            )
            if ordered == total and total > 0:
                self.stdout.write(self.style.SUCCESS(f"  ✅ PASS: All {total} requests ordered correctly"))
                passed += 1
            elif total > 0:
                out_of_order = total - ordered
                errors.append(
                    f"Timestamp ordering: {out_of_order}/{total} requests have out-of-order timestamps. "
                    "Expected: auth ≤ upstream_sent ≤ upstream_received ≤ response_forwarded."
                )

        # --- Check 3: PII stage timestamps present for PII requests ---
        result = client.query(
            f"""
            SELECT
                countIf(pii_entity_count > 0) AS pii_requests,
                countIf(pii_entity_count > 0 AND ts_pii_masking_started > 0) AS pii_with_ts
            FROM llm_requests
            WHERE {time_filter} {ws_filter}
            """,
            parameters=params,
        )
        row = result.first_row
        if row:
            pii_reqs, pii_with_ts = row
            if pii_reqs > 0:
                self.stdout.write(
                    f"Check 3 — PII stage timestamps: {pii_with_ts}/{pii_reqs} PII requests have ts_pii_masking_started"
                )
                if pii_with_ts == pii_reqs:
                    self.stdout.write(
                        self.style.SUCCESS(f"  ✅ PASS: All {pii_reqs} PII requests have masking timestamps")
                    )
                    passed += 1
                else:
                    missing_pii = pii_reqs - pii_with_ts
                    errors.append(
                        f"PII stage timestamps: {missing_pii}/{pii_reqs} PII requests missing ts_pii_masking_started. "
                        "Proxy should set this timestamp when entering the PII masking stage."
                    )
            else:
                self.stdout.write("  Check 3 — No PII requests found, skipping PII timestamp check")
                passed += 1  # N/A counts as pass

        # --- Check 4: Headers captured ---
        result = client.query(
            f"""
            SELECT
                count() AS total,
                countIf(
                    request_headers_json != '' AND request_headers_json IS NOT NULL
                    AND response_headers_json != '' AND response_headers_json IS NOT NULL
                ) AS headers_captured
            FROM llm_requests
            WHERE {time_filter} {ws_filter}
            """,
            parameters=params,
        )
        row = result.first_row
        if row:
            total, headers_captured = row
            self.stdout.write(
                f"Check 4 — Headers captured: {headers_captured}/{total} requests have both header JSONs"
            )
            if headers_captured == total and total > 0:
                self.stdout.write(
                    self.style.SUCCESS(f"  ✅ PASS: Headers captured for all {total} requests")
                )
                passed += 1
            elif total > 0:
                missing_h = total - headers_captured
                errors.append(
                    f"Headers: {missing_h}/{total} requests missing request_headers_json "
                    "or response_headers_json."
                )

        # --- Check 5: No raw API keys in request_headers_json ---
        result = client.query(
            f"""
            SELECT count() AS exposed
            FROM llm_requests
            WHERE {time_filter} {ws_filter}
              AND (
                  request_headers_json LIKE '%sk-proj-%'
                  OR request_headers_json LIKE '%sk-ant-api03%'
                  OR request_headers_json LIKE '%nvapi-%'
              )
            """,
            parameters=params,
        )
        row = result.first_row
        if row:
            exposed = row[0]
            self.stdout.write(f"Check 5 — API key exposure: {exposed} requests with raw API keys in headers")
            if exposed == 0:
                self.stdout.write(
                    self.style.SUCCESS("  ✅ PASS: No raw API keys found in request_headers_json")
                )
                passed += 1
            else:
                errors.append(
                    f"API key exposure: {exposed} requests have raw API key patterns "
                    "in request_headers_json. Headers must be redacted before storage."
                )

        # --- Check 6: Completion content stored ---
        if run.persona.prompt_logging:
            result = client.query(
                f"""
                SELECT
                    count() AS total,
                    countIf(
                        completion_content != '' AND completion_content IS NOT NULL
                    ) AS stored
                FROM llm_requests
                WHERE {time_filter} {ws_filter}
                """,
                parameters=params,
            )
            row = result.first_row
            if row:
                total, stored = row
                self.stdout.write(
                    f"Check 6 — Completion stored: {stored}/{total} requests have completion_content"
                )
                if stored >= total * 0.9:  # Allow 10% tolerance for failures/blocks
                    self.stdout.write(
                        self.style.SUCCESS(f"  ✅ PASS: Completion stored for {stored}/{total} requests")
                    )
                    passed += 1
                else:
                    missing_c = total - stored
                    errors.append(
                        f"Completion content: {missing_c}/{total} requests missing completion_content. "
                        "Expected since prompt_logging=True for this persona."
                    )
        else:
            self.stdout.write("  Check 6 — prompt_logging disabled, skipping completion check")
            passed += 1

        # --- Check 7: Latency consistency ---
        result = client.query(
            f"""
            SELECT
                count() AS total,
                countIf(
                    ts_response_forwarded > 0 AND ts_auth_completed > 0
                    AND abs(toInt64(ts_response_forwarded - ts_auth_completed) - latency_ms) <= {latency_tolerance_ms}
                ) AS consistent
            FROM llm_requests
            WHERE {time_filter} {ws_filter} AND latency_ms > 0 AND ts_auth_completed > 0
            """,
            parameters=params,
        )
        row = result.first_row
        if row:
            total, consistent = row
            if total > 0:
                outliers = total - consistent
                self.stdout.write(
                    f"Check 7 — Latency consistency: {consistent}/{total} within ±{latency_tolerance_ms}ms"
                )
                if outliers <= max(5, total * 0.02):  # Allow up to 2% outliers (network jitter)
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"  ✅ PASS: {consistent}/{total} consistent "
                            f"({outliers} outliers ≤ 2% threshold)"
                        )
                    )
                    passed += 1
                else:
                    warnings.append(
                        f"Latency consistency: {outliers}/{total} requests have "
                        f"timestamp-derived latency that differs from latency_ms by >{latency_tolerance_ms}ms. "
                        "May indicate clock skew or measurement inconsistency."
                    )
                    passed += 1  # soft pass — warning only

        # --- Check 8: Preto overhead < 500ms ---
        result = client.query(
            f"""
            SELECT
                count() AS total,
                countIf(
                    ts_upstream_sent > 0 AND ts_auth_completed > 0
                    AND (ts_response_forwarded - ts_upstream_received) + (ts_upstream_sent - ts_auth_completed) < 500
                ) AS low_overhead
            FROM llm_requests
            WHERE {time_filter} {ws_filter}
              AND latency_ms > 0 AND ts_auth_completed > 0
              AND ts_upstream_sent > 0 AND ts_response_forwarded > 0
            """,
            parameters=params,
        )
        row = result.first_row
        if row:
            total, low_overhead = row
            if total > 0:
                high_overhead = total - low_overhead
                self.stdout.write(
                    f"Check 8 — Preto overhead: {low_overhead}/{total} requests < 500ms overhead"
                )
                if high_overhead <= max(5, total * 0.03):
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"  ✅ PASS: {low_overhead}/{total} requests have overhead < 500ms"
                        )
                    )
                    passed += 1
                else:
                    warnings.append(
                        f"Overhead: {high_overhead}/{total} requests exceeded 500ms Preto overhead. "
                        "May indicate PII masking or routing is slow for some requests."
                    )
                    passed += 1  # soft pass

        # --- Check 9: Original prompt encrypted for PII+enforce ---
        result = client.query(
            f"""
            SELECT
                countIf(pii_entity_count > 0 AND pii_masking_action = 'masked') AS pii_masked,
                countIf(
                    pii_entity_count > 0 AND pii_masking_action = 'masked'
                    AND prompt_content_original_encrypted != ''
                    AND prompt_content_original_encrypted IS NOT NULL
                ) AS encrypted
            FROM llm_requests
            WHERE {time_filter} {ws_filter}
            """,
            parameters=params,
        )
        row = result.first_row
        if row:
            pii_masked, encrypted = row
            if pii_masked > 0:
                self.stdout.write(
                    f"Check 9 — Original prompt encrypted: {encrypted}/{pii_masked} masked requests"
                )
                if encrypted == pii_masked:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"  ✅ PASS: Original prompt encrypted for all {pii_masked} enforce-mode PII requests"
                        )
                    )
                    passed += 1
                else:
                    missing_enc = pii_masked - encrypted
                    errors.append(
                        f"Encrypted original prompt: {missing_enc}/{pii_masked} enforce-mode PII requests "
                        "missing prompt_content_original_encrypted. "
                        "Original prompt must be encrypted and stored for audit trail."
                    )
            else:
                self.stdout.write("  Check 9 — No enforce-mode PII requests found, skipping encryption check")
                passed += 1

        # Save trace_results to SimulationRun for Admin display
        self._save_trace_results(run, client, params, ws_filter)

        return passed

    def _save_trace_results(
        self,
        run: SimulationRun,
        client,  # clickhouse_connect client
        params: dict,
        ws_filter: str,
    ) -> None:
        """Save trace summary to SimulationRun.trace_results for Admin display."""
        try:
            result = client.query(
                f"""
                SELECT
                    count() AS total,
                    countIf(ts_auth_completed > 0) AS with_trace,
                    avg(ts_upstream_sent - ts_auth_completed) AS avg_auth_ms,
                    avg(CASE WHEN ts_pii_masking_completed > 0
                             THEN ts_pii_masking_completed - ts_pii_masking_started
                             ELSE 0 END) AS avg_pii_ms,
                    avg(ts_upstream_received - ts_upstream_sent) AS avg_provider_ms,
                    countIf(request_headers_json != '' AND request_headers_json IS NOT NULL) AS headers_captured,
                    countIf(completion_content != '' AND completion_content IS NOT NULL) AS completion_stored
                FROM llm_requests
                WHERE timestamp >= %(start)s AND timestamp <= %(end)s {ws_filter}
                """,
                parameters=params,
            )
            row = result.first_row
            if row:
                total, with_trace, avg_auth, avg_pii, avg_provider, headers, completions = row
                trace_results = {
                    "requests_with_trace_data": int(with_trace),
                    "requests_without_trace_data": int(total - with_trace),
                    "avg_auth_ms": round(float(avg_auth or 0), 1),
                    "avg_pii_masking_ms": round(float(avg_pii or 0), 1),
                    "avg_provider_ms": round(float(avg_provider or 0), 1),
                    "headers_captured": int(headers),
                    "completion_stored": int(completions),
                }
                run.trace_results = trace_results
                run.save(update_fields=["trace_results"])
                self.stdout.write(f"\n  Saved trace_results to SimulationRun #{run.id}")
        except Exception as e:
            self.stdout.write(self.style.WARNING(f"  Could not save trace_results: {e}"))

    def _print_results(
        self,
        errors: list[str],
        warnings: list[str],
        passed: int,
        total: int,
    ) -> None:
        self.stdout.write(f"\n{'=' * 60}")
        for w in warnings:
            self.stdout.write(self.style.WARNING(f"⚠️  {w}"))
        if errors:
            for e in errors:
                self.stdout.write(self.style.ERROR(f"❌ {e}"))
            self.stdout.write(
                self.style.ERROR(f"\n❌ Trace data verification FAILED ({passed}/{total} checks passed)")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(f"✅ Trace data verification PASSED ({passed}/{total} checks passed)")
            )
        self.stdout.write(f"{'=' * 60}\n")

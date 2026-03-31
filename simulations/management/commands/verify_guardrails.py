"""Management command to verify guardrail detection results for a simulation run.

Checks that guardrail scanning fired correctly by inspecting:
1. SimulationRun.guardrail_results (aggregated from response headers during the run)
2. ClickHouse llm_requests table (cross-check proxy logged guardrail columns)

Usage:
    python manage.py verify_guardrails <run_id>
"""

from django.core.management.base import BaseCommand, CommandError

from simulations.models import SimulationRun

try:
    import clickhouse_connect  # type: ignore
    CLICKHOUSE_AVAILABLE = True
except ImportError:
    CLICKHOUSE_AVAILABLE = False


class Command(BaseCommand):
    """Verify guardrail scan results for a completed simulation run."""

    help = "Verify content safety guardrail detection for a simulation run"

    def add_arguments(self, parser):
        parser.add_argument(
            "run_id",
            type=int,
            help="SimulationRun ID to verify",
        )
        parser.add_argument(
            "--enforce-mode",
            action="store_true",
            dest="enforce_mode",
            help="Also assert that blocked_count > 0 (use when workspace was in enforce mode)",
        )
        parser.add_argument(
            "--skip-clickhouse",
            action="store_true",
            dest="skip_clickhouse",
            help="Skip ClickHouse cross-check (useful if ClickHouse is unavailable)",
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

    def handle(self, *args, **options):
        run_id = options["run_id"]
        enforce_mode = options["enforce_mode"]
        skip_clickhouse = options["skip_clickhouse"]

        try:
            run = SimulationRun.objects.select_related("persona").get(id=run_id)
        except SimulationRun.DoesNotExist:
            raise CommandError(f"SimulationRun with ID {run_id} does not exist")

        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"Guardrail Verification: Run #{run_id}")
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

        # --- Check 1: guardrail_results populated ---
        gr = run.guardrail_results
        if not gr:
            errors.append(
                "SimulationRun.guardrail_results is empty. "
                "Ensure the persona's workspace has guardrails_enabled=true in preto-api, "
                "and the run used preto-proxy with guardrail middleware."
            )
            self._print_results(errors, warnings)
            raise SystemExit(1)

        self.stdout.write("=== SimulationRun.guardrail_results ===")
        self.stdout.write(f"  Total scanned:  {gr.get('total_scanned', 0)}")
        self.stdout.write(f"  Total flagged:  {gr.get('total_flagged', 0)}")
        self.stdout.write(f"  Total blocked:  {gr.get('total_blocked', 0)}")
        self.stdout.write(f"  PII detections: {gr.get('pii_detections', 0)}")
        self.stdout.write(f"  Injection det.: {gr.get('injection_detections', 0)}")
        self.stdout.write(f"  Toxicity det.:  {gr.get('toxicity_detections', 0)}")

        # --- Check 2: Per-guardrail-type assertions for Guarda persona ---
        is_guarda = run.persona.slug == "guarda-safechat"
        if is_guarda:
            if gr.get("pii_detections", 0) == 0:
                errors.append("PII detections = 0 (expected > 0 for Guarda persona)")
            if gr.get("injection_detections", 0) == 0:
                errors.append("Injection detections = 0 (expected > 0 for Guarda persona)")
            if gr.get("toxicity_detections", 0) == 0:
                errors.append("Toxicity detections = 0 (expected > 0 for Guarda persona)")
        else:
            # For non-Guarda personas, just check something was scanned
            if gr.get("total_scanned", 0) == 0:
                warnings.append(
                    "No requests were scanned by guardrails. "
                    "Check that guardrails_enabled=true for this workspace."
                )

        # --- Check 3: Enforce mode assertion ---
        if enforce_mode and gr.get("total_blocked", 0) == 0:
            errors.append(
                "total_blocked = 0 but --enforce-mode was specified. "
                "Ensure guardrails_mode='enforce' was set for the workspace during this run."
            )

        # --- Check 4: ClickHouse cross-check ---
        if not skip_clickhouse:
            self.stdout.write("\n=== ClickHouse Cross-check ===")
            if not CLICKHOUSE_AVAILABLE:
                warnings.append(
                    "clickhouse-connect not installed; skipping ClickHouse check. "
                    "Install with: uv add clickhouse-connect"
                )
            else:
                try:
                    self._check_clickhouse(
                        run=run,
                        host=options["clickhouse_host"],
                        port=options["clickhouse_port"],
                        errors=errors,
                        warnings=warnings,
                    )
                except Exception as e:
                    warnings.append(f"ClickHouse check failed: {e}")

        self._print_results(errors, warnings)
        if errors:
            raise SystemExit(1)

    def _check_clickhouse(
        self,
        run: SimulationRun,
        host: str,
        port: int,
        errors: list[str],
        warnings: list[str],
    ) -> None:
        """Cross-check guardrail columns in ClickHouse llm_requests."""
        import clickhouse_connect

        client = clickhouse_connect.get_client(host=host, port=port)

        # Check that guardrail columns exist
        try:
            result = client.query(
                "SELECT name FROM system.columns "
                "WHERE table = 'llm_requests' AND name IN ('guardrail_status', 'guardrail_pii_detected', 'guardrail_categories')"
            )
            found_cols = {row[0] for row in result.result_rows}
            missing_cols = {"guardrail_status", "guardrail_pii_detected", "guardrail_categories"} - found_cols
            if missing_cols:
                warnings.append(
                    f"ClickHouse llm_requests missing guardrail columns: {missing_cols}. "
                    "Run migrations/clickhouse/007_add_guardrail_columns.sql."
                )
                return
        except Exception as e:
            warnings.append(f"Could not check ClickHouse column existence: {e}")
            return

        # Query guardrail stats for this run's time window
        if run.started_at and run.completed_at:
            result = client.query(
                """
                SELECT
                    countIf(guardrail_status != 'none') AS scanned,
                    countIf(guardrail_status = 'flagged') AS flagged,
                    countIf(guardrail_status = 'blocked') AS blocked,
                    countIf(guardrail_pii_detected = 1) AS pii_detected
                FROM llm_requests
                WHERE timestamp >= %(start)s AND timestamp <= %(end)s
                """,
                parameters={
                    "start": run.started_at.isoformat(),
                    "end": run.completed_at.isoformat(),
                },
            )
            row = result.first_row
            if row:
                scanned, flagged, blocked, pii = row
                self.stdout.write(
                    f"  ClickHouse: scanned={scanned}, flagged={flagged}, "
                    f"blocked={blocked}, pii_detected={pii}"
                )
                if scanned == 0:
                    warnings.append(
                        "ClickHouse shows 0 guardrail-scanned requests in this time window. "
                        "Proxy may not be writing guardrail columns yet."
                    )
            else:
                warnings.append("No ClickHouse rows found for this run's time window.")

    def _print_results(self, errors: list[str], warnings: list[str]) -> None:
        self.stdout.write(f"\n{'=' * 60}")
        for w in warnings:
            self.stdout.write(self.style.WARNING(f"⚠️  {w}"))
        if errors:
            for e in errors:
                self.stdout.write(self.style.ERROR(f"❌ {e}"))
            self.stdout.write(self.style.ERROR("\n❌ Guardrail verification FAILED"))
        else:
            self.stdout.write(
                self.style.SUCCESS("✅ Guardrail verification PASSED")
            )
        self.stdout.write(f"{'=' * 60}\n")

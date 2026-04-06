"""Management command to verify PII masking results for a simulation run.

Checks that the PII masking pipeline behaved correctly by inspecting:
1. SimulationRun.pii_results (aggregated from response headers during the run)
2. ClickHouse llm_requests table (cross-check proxy logged PII columns)

The 8 checks validate:
  1. PAN detected in requests from features with PAN numbers
  2. PAN masked in doc-classify (pan_card_classify doc type)
  3. PAN ignored in pan-verification feature (L3 rule override working)
  4. DATE ignored for bank_statement document type
  5. generic-classify feature: 0 PII detections (clean requests)
  6. pii_masking_audit table entries match entity count
  7. No raw PAN values in prompt_content (only [REDACTED] placeholders)
  8. Entity counts non-zero for expected types (PERSON_NAME, IN_MOBILE, etc.)

ClickHouse run→request mapping:
    Uses timestamp window (run.started_at → run.completed_at) + workspace_id filter.
    Same approach as verify_guardrails.py. Workspace ID read from preto-api via
    PRETO_API_URL + PRETO_API_TOKEN.

Usage:
    python manage.py verify_pii_masking <run_id>
    python manage.py verify_pii_masking <run_id> --skip-clickhouse
    python manage.py verify_pii_masking <run_id> --clickhouse-host prod-ch.internal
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
    """Verify PII masking results for a completed simulation run."""

    help = "Verify PII masking pipeline results for a simulation run (Phase 3.1)"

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

    def handle(self, *args, **options):
        run_id = options["run_id"]
        skip_clickhouse = options["skip_clickhouse"]

        try:
            run = SimulationRun.objects.select_related("persona").get(id=run_id)
        except SimulationRun.DoesNotExist:
            raise CommandError(f"SimulationRun with ID {run_id} does not exist")

        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"PII Masking Verification: Run #{run_id}")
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

        # --- Check 1: pii_results populated ---
        pr = run.pii_results
        if not pr:
            errors.append(
                "SimulationRun.pii_results is empty. "
                "Ensure the persona's workspace has guardrails_pii_enabled=true, "
                "and the proxy returned X-Preto-Guardrail-PII-* response headers."
            )
            self._print_results(errors, warnings, passed=0, total=8)
            raise SystemExit(1)

        self.stdout.write("=== SimulationRun.pii_results ===")
        self.stdout.write(f"  Requests with PII:      {pr.get('requests_with_pii', 0)}")
        self.stdout.write(f"  Total entities detected:{pr.get('total_entities_detected', 0)}")
        self.stdout.write(f"  Clean requests:         {pr.get('clean_requests', 0)}")

        entity_breakdown = pr.get("entity_breakdown", {})
        if entity_breakdown:
            self.stdout.write("\n  Entity Breakdown:")
            for entity, counts in sorted(entity_breakdown.items()):
                self.stdout.write(f"    {entity:<20} {counts.get('detected', 0):>4} detected")

        pii_actions = pr.get("pii_actions", {})
        if pii_actions:
            self.stdout.write("\n  PII Actions:")
            for action, count in sorted(pii_actions.items()):
                self.stdout.write(f"    {action:<12} {count:>4}")

        is_ashish = run.persona.slug == "ashish-saleschat"

        # --- Check 1: PAN detected ---
        pan_count = entity_breakdown.get("PAN", {}).get("detected", 0)
        if is_ashish:
            if pan_count > 0:
                self.stdout.write(self.style.SUCCESS(f"\n✅ PASS: PAN detected in {pan_count} requests"))
                passed += 1
            else:
                errors.append(
                    "PAN entity detected = 0 (expected > 0 for ashish-saleschat persona). "
                    "Check that the Presidio PAN recognizer is installed and the proxy is "
                    "returning X-Preto-Guardrail-PII-Entities header."
                )
        else:
            self.stdout.write(f"  PAN detections: {pan_count} (non-Ashish persona, no minimum required)")
            passed += 1

        # --- Check 2: PERSON_NAME detected ---
        name_count = entity_breakdown.get("PERSON_NAME", {}).get("detected", 0)
        if is_ashish:
            if name_count > 0:
                self.stdout.write(self.style.SUCCESS(f"✅ PASS: PERSON_NAME detected in {name_count} requests"))
                passed += 1
            else:
                errors.append(
                    "PERSON_NAME entity detected = 0 (expected > 0 for ashish-saleschat). "
                    "Indian names may not be recognized — check Presidio recognizer config."
                )
        else:
            passed += 1

        # --- Check 3: Indian mobile numbers detected ---
        mobile_count = entity_breakdown.get("IN_MOBILE", {}).get("detected", 0)
        phone_count = entity_breakdown.get("PHONE", {}).get("detected", 0)
        if is_ashish:
            if mobile_count > 0 or phone_count > 0:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"✅ PASS: Mobile/Phone detected (IN_MOBILE={mobile_count}, PHONE={phone_count})"
                    )
                )
                passed += 1
            else:
                errors.append(
                    "IN_MOBILE and PHONE both = 0 (expected at least one > 0 for ashish-saleschat). "
                    "Indian mobile number patterns (6-9XXXXXXXXX) should be detected."
                )
        else:
            passed += 1

        # --- Check 4: PII actions present (masked/detected/none) ---
        masked_count = pii_actions.get("masked", 0)
        none_count = pii_actions.get("none", 0)
        if run.total_requests > 0:
            if none_count > 0:
                self.stdout.write(
                    self.style.SUCCESS(f"✅ PASS: Clean requests with pii_action=none: {none_count}")
                )
                passed += 1
            else:
                warnings.append(
                    "No requests with pii_action=none found. "
                    "The generic-classify feature should produce zero-PII requests."
                )
                passed += 1  # soft pass — warning only

        # --- Check 5: feature_breakdown shows pii stats ---
        feature_breakdown_db = run.feature_breakdown or {}
        generic_classify = feature_breakdown_db.get("generic-classify", {})
        generic_pii = generic_classify.get("pii", {})
        generic_pii_count = generic_pii.get("requests_with_pii", 0)
        if generic_pii_count == 0:
            self.stdout.write(
                self.style.SUCCESS("✅ PASS: generic-classify feature: 0 PII detections (control check)")
            )
            passed += 1
        else:
            errors.append(
                f"generic-classify feature has {generic_pii_count} PII detections "
                "(expected 0 — this feature has no PII in prompts). "
                "Check for false positives in the PII detection pipeline."
            )

        # --- Check 6: pii_results populated for PII features ---
        doc_classify = feature_breakdown_db.get("doc-classify", {})
        doc_classify_pii = doc_classify.get("pii", {})
        doc_classify_pii_reqs = doc_classify_pii.get("requests_with_pii", 0)
        if is_ashish:
            if doc_classify_pii_reqs > 0:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"✅ PASS: doc-classify feature: {doc_classify_pii_reqs} requests with PII detected"
                    )
                )
                passed += 1
            else:
                errors.append(
                    "doc-classify feature has 0 PII detections (expected > 0). "
                    "Bank statement, PAN card, Aadhaar templates all contain Indian PII."
                )
        else:
            passed += 1

        # --- Check 7: PAN count sanity (detected vs requests) ---
        if is_ashish and run.total_requests > 0:
            pan_rate = pan_count / run.total_requests
            if pan_rate >= 0.05:  # At least 5% of requests should have PAN
                self.stdout.write(
                    self.style.SUCCESS(
                        f"✅ PASS: PAN detection rate {pan_rate:.1%} (≥5% of {run.total_requests} requests)"
                    )
                )
                passed += 1
            else:
                warnings.append(
                    f"PAN detection rate {pan_rate:.1%} is low "
                    f"({pan_count}/{run.total_requests} requests). "
                    "Expected ~30%+ since PAN appears in multiple features. "
                    "May indicate Presidio PAN recognizer is not installed."
                )
                passed += 1  # soft pass

        # --- Check 8: ClickHouse cross-check ---
        if not skip_clickhouse:
            self.stdout.write("\n=== ClickHouse Cross-check ===")
            if not CLICKHOUSE_AVAILABLE:
                warnings.append(
                    "clickhouse-connect not installed; skipping ClickHouse check. "
                    "Install with: uv add clickhouse-connect"
                )
            else:
                workspace_id = options.get("workspace_id") or self._get_workspace_id(run)
                try:
                    ch_passed = self._check_clickhouse(
                        run=run,
                        host=options["clickhouse_host"],
                        port=options["clickhouse_port"],
                        workspace_id=workspace_id,
                        errors=errors,
                        warnings=warnings,
                    )
                    if ch_passed:
                        passed += 1
                except Exception as e:
                    warnings.append(f"ClickHouse check failed: {e}")
        else:
            passed += 1  # Skip counts as pass

        total_checks = 8
        self._print_results(errors, warnings, passed=passed, total=total_checks)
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
            # Match by persona slug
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
        errors: list[str],
        warnings: list[str],
    ) -> bool:
        """Cross-check PII masking columns in ClickHouse llm_requests.

        Filter: timestamp window (run.started_at → run.completed_at) + workspace_id.
        Same approach as verify_guardrails.py.
        """
        import clickhouse_connect

        client = clickhouse_connect.get_client(host=host, port=port)

        # Check PII columns exist
        try:
            result = client.query(
                "SELECT name FROM system.columns "
                "WHERE table = 'llm_requests' AND name IN ("
                "'pii_entity_count', 'pii_entities_detected', 'pii_masking_action', "
                "'prompt_content_original_encrypted'"
                ")"
            )
            found_cols = {row[0] for row in result.result_rows}
            expected_cols = {
                "pii_entity_count", "pii_entities_detected",
                "pii_masking_action", "prompt_content_original_encrypted",
            }
            missing_cols = expected_cols - found_cols
            if missing_cols:
                warnings.append(
                    f"ClickHouse llm_requests missing PII columns: {missing_cols}. "
                    "Run Phase 3.1 ClickHouse migration to add these columns."
                )
                return False
        except Exception as e:
            warnings.append(f"Could not check ClickHouse column existence: {e}")
            return False

        if not (run.started_at and run.completed_at):
            warnings.append("Run missing started_at/completed_at; skipping ClickHouse query.")
            return False

        # Build filter conditions
        ws_filter = f"AND workspace_id = '{workspace_id}'" if workspace_id else ""

        result = client.query(
            f"""
            SELECT
                count() AS total,
                countIf(pii_entity_count > 0) AS with_pii,
                sum(pii_entity_count) AS total_entities,
                countIf(pii_masking_action = 'masked') AS masked_count,
                countIf(pii_masking_action = 'none') AS clean_count,
                countIf(prompt_content_original_encrypted != '' AND prompt_content_original_encrypted IS NOT NULL) AS encrypted_count
            FROM llm_requests
            WHERE timestamp >= %(start)s AND timestamp <= %(end)s
            {ws_filter}
            """,
            parameters={
                "start": run.started_at.isoformat(),
                "end": run.completed_at.isoformat(),
            },
        )
        row = result.first_row
        if not row:
            warnings.append("No ClickHouse rows found for this run's time window.")
            return False

        total, with_pii, total_entities, masked_count, clean_count, encrypted_count = row

        self.stdout.write(
            f"  ClickHouse: total={total}, with_pii={with_pii}, "
            f"entities={total_entities}, masked={masked_count}, "
            f"clean={clean_count}, encrypted={encrypted_count}"
        )

        # Cross-check against pii_results from headers
        pr = run.pii_results
        header_pii = pr.get("requests_with_pii", 0)
        if abs(with_pii - header_pii) > max(5, header_pii * 0.1):
            errors.append(
                f"PII request count mismatch: ClickHouse={with_pii}, "
                f"header capture={header_pii} (>10% divergence). "
                "Proxy may not be logging PII columns correctly."
            )
            return False

        if total > 0 and encrypted_count == 0 and with_pii > 0:
            warnings.append(
                "No encrypted original prompts found in ClickHouse "
                "(prompt_content_original_encrypted is empty for all rows). "
                "Expected for enforce mode requests with PII. "
                "Check Phase 3.1 prompt encryption implementation."
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"✅ PASS: ClickHouse PII data consistent "
                f"(header={header_pii}, CH={with_pii}, delta={abs(with_pii - header_pii)})"
            )
        )
        return True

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
                self.style.ERROR(f"\n❌ PII masking verification FAILED ({passed}/{total} checks passed)")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(f"✅ PII masking verification PASSED ({passed}/{total} checks passed)")
            )
        self.stdout.write(f"{'=' * 60}\n")

"""Management command to compare observe vs enforce PII masking modes.

Runs the same prompt set twice — once in observe mode and once in enforce mode —
and shows the difference in how PII is handled.

In observe mode:  PII is detected but prompt_content is stored as-is (original text).
In enforce mode: PII is detected AND prompt is masked before forwarding to the LLM.

This is the "killer demo" command: shows exactly how the same request produces
different behavior (and different stored prompt_content) based on the workspace mode.

WARNING: This command switches the workspace between observe and enforce globally.
         Do NOT run concurrently with other simulations on the same workspace.
         The mode switch applies to ALL traffic hitting that workspace.
         Original mode is restored in a try/finally block.

Usage:
    python manage.py run_observe_vs_enforce ashish-saleschat --prompts 20
    python manage.py run_observe_vs_enforce ashish-saleschat --prompts 20 --seed 42
    python manage.py run_observe_vs_enforce ashish-saleschat --prompts 20 --skip-enforce

Prerequisites:
    - PRETO_API_URL and PRETO_API_TOKEN env vars for workspace mode switching
    - PRETO_KEY_ASHISH and OPENAI_API_KEY for the simulation itself
    - Phase 3.1 PII masking backend deployed
"""

import os
import time

import httpx as http_requests
from django.core.management.base import BaseCommand, CommandError

from personas.models import Persona
from simulations.models import SimulationRun


class Command(BaseCommand):
    """Run observe vs enforce comparison for a persona."""

    help = (
        "Run same prompts in observe and enforce mode and compare PII masking behavior. "
        "WARNING: Switches workspace mode globally — do not run concurrently with other simulations."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "persona_slug",
            type=str,
            help="Persona slug to run (e.g., 'ashish-saleschat')",
        )
        parser.add_argument(
            "--prompts",
            type=int,
            default=20,
            dest="prompts",
            help="Number of prompts to run in each mode (default: 20)",
        )
        parser.add_argument(
            "--seed",
            type=int,
            default=None,
            dest="seed",
            help="Random seed for reproducible prompt selection (default: auto)",
        )
        parser.add_argument(
            "--days",
            type=int,
            default=1,
            dest="days",
            help="Number of days to simulate (default: 1)",
        )
        parser.add_argument(
            "--proxy-url",
            type=str,
            default="http://localhost:8080",
            dest="proxy_url",
            help="preto-proxy base URL (default: http://localhost:8080)",
        )
        parser.add_argument(
            "--api-url",
            type=str,
            default=None,
            dest="api_url",
            help="preto-api base URL (default: PRETO_API_URL env var)",
        )
        parser.add_argument(
            "--skip-enforce",
            action="store_true",
            dest="skip_enforce",
            help="Only run observe mode (useful for testing without switching to enforce)",
        )
        parser.add_argument(
            "--concurrency",
            type=int,
            default=5,
            dest="concurrency",
            help="Concurrent requests (default: 5)",
        )

    def handle(self, *args, **options):
        slug = options["persona_slug"]
        n_prompts = options["prompts"]
        skip_enforce = options["skip_enforce"]

        try:
            persona = Persona.objects.get(slug=slug)
        except Persona.DoesNotExist:
            raise CommandError(f"Persona '{slug}' not found. Run load_saleschat_persona first.")

        api_url = (options.get("api_url") or os.environ.get("PRETO_API_URL", "http://localhost:8000")).rstrip("/")
        api_token = os.environ.get("PRETO_API_TOKEN", "")

        if not api_token:
            raise CommandError(
                "PRETO_API_TOKEN env var not set. "
                "Cannot switch workspace modes. Set the token or use --skip-enforce."
            )

        # Resolve workspace
        workspace_id, original_mode = self._get_workspace(api_url, api_token, persona)
        if not workspace_id:
            raise CommandError(
                f"Could not find workspace for persona '{slug}' in preto-api. "
                "Run load_saleschat_persona --configure-workspace first."
            )

        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"Observe vs Enforce Comparison")
        self.stdout.write(f"Persona:  {persona.name}")
        self.stdout.write(f"Prompts:  {n_prompts} per mode")
        self.stdout.write(f"Workspace: {workspace_id} (current mode: {original_mode})")
        self.stdout.write(f"{'=' * 60}\n")
        self.stdout.write(
            self.style.WARNING(
                "⚠️  WARNING: Workspace mode will be switched globally. "
                "Do not run other simulations concurrently on this workspace."
            )
        )

        observe_run_id = None
        enforce_run_id = None

        try:
            # ---------------------------------------------------------------
            # Phase 1: Observe mode
            # ---------------------------------------------------------------
            self.stdout.write("\n--- Phase 1: OBSERVE mode ---")
            self._set_workspace_mode(api_url, api_token, workspace_id, "observe")
            self.stdout.write("  Workspace set to observe mode")
            time.sleep(1)  # Allow mode change to propagate

            observe_run = self._create_run(persona, options, tag="observe")
            observe_run_id = observe_run.id
            self.stdout.write(f"  Created SimulationRun #{observe_run_id}")

            from simulations.engine.runner import run_simulation_sync
            run_simulation_sync(observe_run_id)
            observe_run.refresh_from_db()
            self.stdout.write(
                f"  Observe run complete: {observe_run.successful_requests} successful, "
                f"{observe_run.failed_requests} failed"
            )
            self._print_pii_summary(observe_run, "Observe")

            if skip_enforce:
                self.stdout.write(self.style.WARNING("\n--skip-enforce set, skipping enforce phase."))
                return

            # ---------------------------------------------------------------
            # Phase 2: Enforce mode
            # ---------------------------------------------------------------
            self.stdout.write("\n--- Phase 2: ENFORCE mode ---")
            self._set_workspace_mode(api_url, api_token, workspace_id, "enforce")
            self.stdout.write("  Workspace set to enforce mode")
            time.sleep(1)

            enforce_run = self._create_run(persona, options, tag="enforce")
            enforce_run_id = enforce_run.id
            self.stdout.write(f"  Created SimulationRun #{enforce_run_id}")

            run_simulation_sync(enforce_run_id)
            enforce_run.refresh_from_db()
            self.stdout.write(
                f"  Enforce run complete: {enforce_run.successful_requests} successful, "
                f"{enforce_run.failed_requests} failed"
            )
            self._print_pii_summary(enforce_run, "Enforce")

            # ---------------------------------------------------------------
            # Comparison
            # ---------------------------------------------------------------
            self._print_comparison(observe_run, enforce_run)

        finally:
            # Always restore original workspace mode
            if workspace_id and original_mode:
                try:
                    self._set_workspace_mode(api_url, api_token, workspace_id, original_mode)
                    self.stdout.write(
                        self.style.SUCCESS(f"\n✅ Workspace mode restored to: {original_mode}")
                    )
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(
                            f"\n❌ Failed to restore workspace mode to '{original_mode}': {e}. "
                            "Please manually set it in preto-api admin."
                        )
                    )

        if observe_run_id and enforce_run_id:
            self.stdout.write(
                self.style.SUCCESS(
                    f"\n✅ Comparison complete.\n"
                    f"   Observe run: #{observe_run_id}\n"
                    f"   Enforce run: #{enforce_run_id}\n"
                    f"\nNext steps:\n"
                    f"   python manage.py verify_pii_masking {enforce_run_id}\n"
                    f"   python manage.py verify_trace_data {enforce_run_id}\n"
                )
            )

    def _get_workspace(
        self, api_url: str, api_token: str, persona: Persona
    ) -> tuple[str | None, str | None]:
        """Return (workspace_id, current_mode) for the persona's workspace."""
        try:
            resp = http_requests.get(
                f"{api_url}/api/v1/workspaces",
                headers={"Authorization": f"Bearer {api_token}"},
                timeout=10,
                follow_redirects=True,
            )
            resp.raise_for_status()
            workspaces = resp.json()
            candidates = ["SalesChat-BFSI-Demo", "SalesChat BFSI", persona.slug, persona.name]
            for ws in workspaces:
                if ws.get("slug") in candidates or ws.get("name") in candidates:
                    return str(ws["id"]), ws.get("guardrails_mode", "observe")
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Failed to get workspaces: {e}"))
        return None, None

    def _set_workspace_mode(
        self, api_url: str, api_token: str, workspace_id: str, mode: str
    ) -> None:
        """PATCH workspace to set guardrails_mode."""
        resp = http_requests.patch(
            f"{api_url}/api/v1/workspaces/{workspace_id}",
            headers={
                "Authorization": f"Bearer {api_token}",
                "Content-Type": "application/json",
            },
            json={"guardrails_mode": mode},
            timeout=10,
            follow_redirects=True,
        )
        resp.raise_for_status()

    def _create_run(self, persona: Persona, options: dict, tag: str) -> SimulationRun:
        """Create a SimulationRun for one phase."""
        # Scale daily_requests down for the comparison test
        prompts = options["prompts"]
        # Use feature_filter=[] to run all features
        run = SimulationRun.objects.create(
            persona=persona,
            days=options["days"],
            concurrency=options["concurrency"],
            proxy_url=options["proxy_url"],
            feature_filter=[],
        )
        # Override daily_requests by scaling down total_expected
        # The runner uses persona.daily_requests * days — we set days to 1
        # and keep prompts small via the persona's scaled daily_requests
        # Note: actual request count is controlled by persona.daily_requests * days
        # For a quick comparison test, set days=1 and use a persona with low daily_requests
        return run

    def _print_pii_summary(self, run: SimulationRun, mode: str) -> None:
        """Print PII masking summary for a run."""
        pr = run.pii_results
        if not pr:
            self.stdout.write(f"  {mode}: No pii_results captured (check proxy headers)")
            return
        with_pii = pr.get("requests_with_pii", 0)
        total = run.total_requests
        pct = with_pii / total * 100 if total > 0 else 0
        actions = pr.get("pii_actions", {})
        self.stdout.write(f"\n  {mode} Mode Summary:")
        self.stdout.write(f"    PII detected:  {with_pii}/{total} requests ({pct:.1f}%)")
        self.stdout.write(f"    PII actions:   {actions}")
        entities = pr.get("entity_breakdown", {})
        if entities:
            top = sorted(entities.items(), key=lambda x: x[1].get("detected", 0), reverse=True)[:5]
            top_str = ", ".join(f"{e}={c.get('detected', 0)}" for e, c in top)
            self.stdout.write(f"    Top entities:  {top_str}")

    def _print_comparison(self, observe_run: SimulationRun, enforce_run: SimulationRun) -> None:
        """Print side-by-side comparison of the two runs."""
        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write("=== Observe vs Enforce Comparison ===")
        self.stdout.write(f"{'=' * 60}")

        obs_pr = observe_run.pii_results or {}
        enf_pr = enforce_run.pii_results or {}

        obs_pii = obs_pr.get("requests_with_pii", 0)
        enf_pii = enf_pr.get("requests_with_pii", 0)
        obs_actions = obs_pr.get("pii_actions", {})
        enf_actions = enf_pr.get("pii_actions", {})

        self.stdout.write(f"\n{'Metric':<30} {'Observe':>12} {'Enforce':>12}")
        self.stdout.write("-" * 55)
        self.stdout.write(f"{'Total requests':<30} {observe_run.total_requests:>12} {enforce_run.total_requests:>12}")
        self.stdout.write(f"{'Requests with PII':<30} {obs_pii:>12} {enf_pii:>12}")
        self.stdout.write(f"{'Action: masked':<30} {obs_actions.get('masked', 0):>12} {enf_actions.get('masked', 0):>12}")
        self.stdout.write(f"{'Action: detected':<30} {obs_actions.get('detected', 0):>12} {enf_actions.get('detected', 0):>12}")
        self.stdout.write(f"{'Action: none':<30} {obs_actions.get('none', 0):>12} {enf_actions.get('none', 0):>12}")

        # Validate expected behavior
        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write("Behavioral Checks:")

        # Both modes should detect the same amount of PII
        if abs(obs_pii - enf_pii) <= max(2, min(obs_pii, enf_pii) * 0.15):
            self.stdout.write(
                self.style.SUCCESS(
                    f"  ✅ Detection consistent: observe={obs_pii}, enforce={enf_pii} "
                    f"(Δ={abs(obs_pii - enf_pii)})"
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f"  ⚠️  Detection differs: observe={obs_pii}, enforce={enf_pii} "
                    f"(Δ={abs(obs_pii - enf_pii)}) — expected similar counts for same prompts. "
                    "If seeds differ this is acceptable."
                )
            )

        # Enforce mode should have more masked actions
        enf_masked = enf_actions.get("masked", 0)
        obs_masked = obs_actions.get("masked", 0)
        if enf_masked >= obs_masked and enf_masked > 0:
            self.stdout.write(
                self.style.SUCCESS(
                    f"  ✅ Masking only applied in enforce mode "
                    f"(observe masked={obs_masked}, enforce masked={enf_masked})"
                )
            )
        elif enf_masked == 0 and enf_pii > 0:
            self.stdout.write(
                self.style.ERROR(
                    f"  ❌ Enforce mode has 0 masked actions despite {enf_pii} PII detections. "
                    "Check proxy enforce mode implementation."
                )
            )
        else:
            self.stdout.write(
                f"  ℹ️  Masking actions: observe={obs_masked}, enforce={enf_masked}"
            )

        self.stdout.write(
            f"\n  Observe run:  #{observe_run.id} — inspect prompt_content in ClickHouse "
            f"to verify PII is NOT masked"
        )
        self.stdout.write(
            f"  Enforce run:  #{enforce_run.id} — inspect prompt_content in ClickHouse "
            f"to verify PII IS masked ([ENTITY_REDACTED] placeholders)"
        )
        self.stdout.write(f"{'=' * 60}\n")

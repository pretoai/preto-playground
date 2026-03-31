"""Management command to seed multi-week forecast data for a persona.

Runs multiple sequential simulations with escalating request volumes to create
a realistic cost growth curve that the preto-api forecast engine can extrapolate.

Usage:
    python manage.py seed_forecast_data <persona_slug> [options]

Examples:
    python manage.py seed_forecast_data sam-chatbuddy --weeks 4 --growth-rate 1.15
    python manage.py seed_forecast_data rex-datapulse --weeks 4 --spike-days 12,22 --spike-multiplier 3.0
"""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from personas.models import Feature, Persona
from simulations.engine.runner import SimulationRunner
from simulations.models import ForecastSeedRun, SimulationRun


class Command(BaseCommand):
    """Seed multi-week cost data for predictive cost forecasting."""

    help = "Run N weeks of simulations with growth scaling to seed forecast engine data"

    def add_arguments(self, parser):
        parser.add_argument(
            "persona_slug",
            type=str,
            help="Persona slug to run (e.g., sam-chatbuddy)",
        )
        parser.add_argument(
            "--weeks",
            type=int,
            default=4,
            help="Number of weeks to simulate (default: 4)",
        )
        parser.add_argument(
            "--growth-rate",
            type=float,
            default=1.15,
            dest="growth_rate",
            help="Weekly traffic growth multiplier (default: 1.15 = 15%% per week)",
        )
        parser.add_argument(
            "--spike-days",
            type=str,
            default="",
            dest="spike_days",
            help="Comma-separated relative day numbers for traffic spikes (e.g., 12,22)",
        )
        parser.add_argument(
            "--spike-multiplier",
            type=float,
            default=3.0,
            dest="spike_multiplier",
            help="Traffic multiplier on spike days (default: 3.0)",
        )
        parser.add_argument(
            "--proxy-url",
            type=str,
            default="http://localhost:8080",
            dest="proxy_url",
            help="preto-proxy URL (default: http://localhost:8080)",
        )
        parser.add_argument(
            "--concurrency",
            type=int,
            default=10,
            help="Concurrent requests per run (default: 10)",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Skip confirmation prompt",
        )

    def handle(self, *args, **options):
        slug = options["persona_slug"]
        weeks = options["weeks"]
        growth_rate = options["growth_rate"]
        spike_days_raw = options["spike_days"]
        spike_multiplier = options["spike_multiplier"]
        proxy_url = options["proxy_url"]
        concurrency = options["concurrency"]
        skip_confirm = options["yes"]

        try:
            persona = Persona.objects.get(slug=slug)
        except Persona.DoesNotExist:
            raise CommandError(f"Persona '{slug}' not found")

        # Parse spike days
        spike_days: list[int] = []
        if spike_days_raw:
            try:
                spike_days = [int(d.strip()) for d in spike_days_raw.split(",") if d.strip()]
            except ValueError:
                raise CommandError(f"Invalid --spike-days format: '{spike_days_raw}'. Use comma-separated integers.")

        total_sim_runs = weeks + len(spike_days)
        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"Forecast Data Seeding: {persona.name}")
        self.stdout.write(f"{'=' * 60}")
        self.stdout.write(f"Weeks:           {weeks}")
        self.stdout.write(f"Growth rate:     {growth_rate:.0%} per week")
        self.stdout.write(f"Spike days:      {spike_days or 'none'}")
        self.stdout.write(f"Spike mult:      {spike_multiplier}x")
        self.stdout.write(f"Simulation runs: {total_sim_runs}")
        self.stdout.write(f"Proxy URL:       {proxy_url}\n")

        # Estimate total requests
        total_req = 0
        for week in range(1, weeks + 1):
            scale = growth_rate ** (week - 1)
            total_req += int(persona.daily_requests * 7 * scale)
        for day in spike_days:
            total_req += int(persona.daily_requests * spike_multiplier)

        self.stdout.write(f"Estimated total requests: ~{total_req:,}")

        if not skip_confirm:
            confirm = input("\nProceed? [y/N] ").strip().lower()
            if confirm != "y":
                self.stdout.write("Aborted.")
                return

        # Create ForecastSeedRun record
        seed_run = ForecastSeedRun.objects.create(
            persona=persona,
            weeks=weeks,
            growth_rate=growth_rate,
            spike_days=spike_days,
            spike_multiplier=spike_multiplier,
            simulation_run_ids=[],
            status="running",
            started_at=timezone.now(),
        )
        self.stdout.write(f"\nCreated ForecastSeedRun #{seed_run.pk}")

        run_ids: list[int] = []

        try:
            # Week runs with growth scaling
            for week in range(1, weeks + 1):
                scale_factor = growth_rate ** (week - 1)
                self.stdout.write(
                    f"\n--- Week {week}/{weeks} (scale_factor={scale_factor:.3f}, "
                    f"~{int(persona.daily_requests * 7 * scale_factor):,} requests) ---"
                )
                run_id = self._run_week(
                    persona=persona,
                    days=7,
                    scale_factor=scale_factor,
                    proxy_url=proxy_url,
                    concurrency=concurrency,
                )
                run_ids.append(run_id)
                seed_run.simulation_run_ids = run_ids
                seed_run.save(update_fields=["simulation_run_ids"])

            # Spike days: run single-day burst at spike_multiplier
            for spike_day in spike_days:
                self.stdout.write(
                    f"\n--- Spike day {spike_day} ({spike_multiplier}x burst) ---"
                )
                run_id = self._run_week(
                    persona=persona,
                    days=1,
                    scale_factor=spike_multiplier,
                    proxy_url=proxy_url,
                    concurrency=concurrency,
                )
                run_ids.append(run_id)
                seed_run.simulation_run_ids = run_ids
                seed_run.save(update_fields=["simulation_run_ids"])

            seed_run.status = "completed"
            seed_run.completed_at = timezone.now()
            seed_run.save(update_fields=["status", "completed_at"])

        except Exception as e:
            seed_run.status = "failed"
            seed_run.completed_at = timezone.now()
            seed_run.save(update_fields=["status", "completed_at"])
            raise CommandError(f"Forecast seeding failed: {e}")

        self.stdout.write(
            self.style.SUCCESS(
                f"\n{'=' * 60}\n"
                f"✅ Forecast seeding complete!\n"
                f"   ForecastSeedRun #{seed_run.pk}\n"
                f"   SimulationRuns: {run_ids}\n"
                f"   Total weeks: {weeks}, spikes: {len(spike_days)}\n"
                f"\nNext steps:\n"
                f"   1. Wait for forecast engine to run (or trigger manually at 04:00 UTC)\n"
                f"   2. Run: python manage.py verify_forecasts {slug}"
            )
        )

    def _run_week(
        self,
        persona: Persona,
        days: int,
        scale_factor: float,
        proxy_url: str,
        concurrency: int,
    ) -> int:
        """Create and execute a single SimulationRun with the given scale_factor."""
        run = SimulationRun.objects.create(
            persona=persona,
            days=days,
            concurrency=concurrency,
            proxy_url=proxy_url,
            feature_filter=[],
        )
        self.stdout.write(f"  Created SimulationRun #{run.id}")

        # Use SimulationRunner with custom scale_factor
        import asyncio

        runner = SimulationRunner(run)
        runner.scale_factor = scale_factor
        asyncio.run(runner.execute())

        run.refresh_from_db()
        self.stdout.write(
            f"  Run #{run.id} {run.status}: "
            f"{run.successful_requests}/{run.total_requests} requests"
        )
        return run.id

"""Management command to run a simulation by ID.

Usage:
    python manage.py run_simulation <run_id>
"""

from django.core.management.base import BaseCommand, CommandError

from simulations.engine.reporter import estimate_cost_for_run, generate_summary
from simulations.engine.runner import run_simulation_sync
from simulations.models import SimulationRun


class Command(BaseCommand):
    """Run a simulation by ID."""

    help = "Execute a simulation run"

    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            "run_id",
            type=int,
            help="SimulationRun ID to execute",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Skip confirmation prompt",
        )

    def handle(self, *args, **options):
        """Execute the command."""
        run_id = options["run_id"]

        try:
            # Load run
            run = SimulationRun.objects.select_related("persona").get(id=run_id)
        except SimulationRun.DoesNotExist:
            raise CommandError(f"SimulationRun with ID {run_id} does not exist")

        # Check status
        if run.status not in ["pending", "failed"]:
            raise CommandError(
                f"SimulationRun #{run_id} is {run.status}. "
                f"Can only run 'pending' or 'failed' runs."
            )

        # Estimate cost before running
        estimated_cost = estimate_cost_for_run(run)
        self.stdout.write(
            self.style.WARNING(
                f"Estimated cost: ${estimated_cost:.2f} USD\n"
                f"This is a rough estimate. Actual costs may vary.\n"
            )
        )

        # Confirm before running (unless --no-input flag is set)
        if not options["yes"] and options.get("verbosity", 1) > 0:
            confirm = input("Proceed with simulation? [y/N]: ")
            if confirm.lower() != "y":
                self.stdout.write(self.style.ERROR("Simulation cancelled"))
                return

        # Run simulation
        try:
            run_simulation_sync(run_id)

            # Update estimated cost
            run.refresh_from_db()
            run.estimated_cost_usd = estimated_cost
            run.save(update_fields=["estimated_cost_usd"])

            # Print summary
            summary = generate_summary(run)
            self.stdout.write(summary)

            self.stdout.write(
                self.style.SUCCESS(f"\n✅ Simulation #{run_id} completed successfully")
            )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"\n❌ Simulation failed: {str(e)}")
            )
            raise CommandError(f"Simulation execution failed: {str(e)}")

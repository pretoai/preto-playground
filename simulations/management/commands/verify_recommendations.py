"""Management command to verify recommendations for a simulation run.

Reads recommendations directly from preto-api's PostgreSQL database
(using the PretoRecommendation unmanaged model and preto_api database connection).

This avoids JWT authentication complexity and is faster than HTTP calls.

Usage:
    python manage.py verify_recommendations <run_id>
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from simulations.models import SimulationRun
from simulations.models_external import PretoRecommendation


class Command(BaseCommand):
    """Verify that expected recommendations were generated for a simulation run."""

    help = "Verify recommendations against expected list"

    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            "run_id",
            type=int,
            help="SimulationRun ID to verify recommendations for",
        )

    def handle(self, *args, **options):
        """Execute the command."""
        run_id = options["run_id"]

        try:
            run = SimulationRun.objects.select_related("persona").get(id=run_id)
        except SimulationRun.DoesNotExist:
            raise CommandError(f"SimulationRun with ID {run_id} does not exist")

        if run.status != "completed":
            self.stdout.write(
                self.style.WARNING(
                    f"⚠️  SimulationRun #{run_id} is {run.status}, not completed. "
                    f"Recommendation verification may not be accurate."
                )
            )

        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"Recommendation Verification: Run #{run_id}")
        self.stdout.write(f"{'=' * 60}\n")

        # Get expected recommendations from persona
        expected_recommendations = run.persona.expected_recommendations
        if not expected_recommendations:
            self.stdout.write(
                self.style.WARNING(
                    "No expected recommendations configured for this persona"
                )
            )
            return

        self.stdout.write(f"Expected recommendations: {', '.join(expected_recommendations)}\n")

        # Get workspace_id from preto_api_key
        # We need to query preto-api's workspaces table to get workspace_id
        # For now, we'll use a simplified approach: check if we can connect to preto_api DB
        try:
            # Test preto_api database connection
            with connections["preto_api"].cursor() as cursor:
                cursor.execute("SELECT 1")
                self.stdout.write(
                    self.style.SUCCESS("✅ Connected to preto_api database")
                )
        except Exception as e:
            raise CommandError(
                f"Failed to connect to preto_api database: {str(e)}\n"
                f"Make sure PRETO_API_DB_* environment variables are set correctly."
            )

        # For now, we'll fetch all active recommendations and let the user
        # manually verify based on workspace. In a full implementation, we would:
        # 1. Query workspaces table to get workspace_id from API key
        # 2. Filter recommendations by workspace_id

        self.stdout.write(
            self.style.WARNING(
                "\nNote: Full workspace_id resolution not implemented yet.\n"
                "Listing all active recommendations from preto_api database:\n"
            )
        )

        # Query recommendations from preto_api database
        try:
            recommendations = PretoRecommendation.objects.using("preto_api").filter(
                status="active"
            )

            if not recommendations.exists():
                self.stdout.write(
                    self.style.WARNING("No active recommendations found in preto_api database")
                )
            else:
                self.stdout.write(f"Found {recommendations.count()} active recommendations:\n")

                # Group by type
                rec_by_type: dict[str, list[PretoRecommendation]] = {}
                for rec in recommendations:
                    if rec.type not in rec_by_type:
                        rec_by_type[rec.type] = []
                    rec_by_type[rec.type].append(rec)

                # Display recommendations
                for rec_type, recs in rec_by_type.items():
                    self.stdout.write(f"\n  {rec_type} ({len(recs)}):")
                    for rec in recs[:3]:  # Show first 3 of each type
                        self.stdout.write(
                            f"    - {rec.title} (${rec.monthly_savings}/mo) "
                            f"[workspace: {rec.workspace_id}]"
                        )
                    if len(recs) > 3:
                        self.stdout.write(f"    ... and {len(recs) - 3} more")

                # Compare with expected
                found_types = set(rec_by_type.keys())
                expected_set = set(expected_recommendations)
                missing = expected_set - found_types
                extra = found_types - expected_set

                self.stdout.write(f"\n{'=' * 60}")
                if missing:
                    self.stdout.write(
                        self.style.ERROR(f"❌ Missing: {', '.join(missing)}")
                    )
                if extra:
                    self.stdout.write(
                        self.style.WARNING(f"⚠️  Extra: {', '.join(extra)}")
                    )
                if not missing and not extra:
                    self.stdout.write(
                        self.style.SUCCESS("✅ All expected recommendations found!")
                    )

                # Update run with results
                run.recommendation_results = {
                    "expected": list(expected_set),
                    "found": list(found_types),
                    "missing": list(missing),
                    "extra": list(extra),
                }
                run.save(update_fields=["recommendation_results"])
                self.stdout.write(
                    f"\nResults saved to SimulationRun #{run_id}.recommendation_results"
                )

        except Exception as e:
            raise CommandError(f"Failed to query recommendations: {str(e)}")

        self.stdout.write(f"{'=' * 60}\n")

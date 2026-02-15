"""Management command to estimate cost before running a simulation.

Usage:
    python manage.py estimate_cost <persona_slug> [--days 7]
"""

from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from personas.models import Feature, Persona
from simulations.engine.pricing import estimate_request_cost, estimate_token_count


class Command(BaseCommand):
    """Estimate cost for a persona simulation."""

    help = "Estimate cost for running a simulation"

    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            "persona_slug",
            type=str,
            help="Persona slug to estimate cost for",
        )
        parser.add_argument(
            "--days",
            type=int,
            default=7,
            help="Number of days to simulate (default: 7)",
        )

    def handle(self, *args, **options):
        """Execute the command."""
        persona_slug = options["persona_slug"]
        days = options["days"]

        try:
            persona = Persona.objects.get(slug=persona_slug)
        except Persona.DoesNotExist:
            raise CommandError(f"Persona with slug '{persona_slug}' does not exist")

        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"Cost Estimate: {persona.name}")
        self.stdout.write(f"{'=' * 60}\n")

        self.stdout.write(f"Duration: {days} days")
        self.stdout.write(f"Daily requests: {persona.daily_requests}")
        total_requests = persona.daily_requests * days
        self.stdout.write(f"Total requests: {total_requests}\n")

        # Load features
        features = Feature.objects.filter(
            persona=persona,
            is_active=True,
        ).prefetch_related("prompts")

        if not features.exists():
            raise CommandError("No active features found for this persona")

        # Calculate cost per feature
        total_cost = Decimal("0.00")
        self.stdout.write("Per-Feature Breakdown:\n")

        for feature in features:
            # Calculate request count for this feature
            feature_requests = int(total_requests * (feature.weight / 100))

            # Estimate average tokens
            system_tokens = 0
            if feature.system_prompt:
                system_tokens = estimate_token_count(feature.system_prompt)

            # Average user message tokens across all prompts
            prompts = list(feature.prompts.filter(is_active=True))
            if prompts:
                avg_prompt_tokens = sum(
                    estimate_token_count(p.content) for p in prompts
                ) // len(prompts)
            else:
                avg_prompt_tokens = 100  # Default estimate

            avg_input_tokens = system_tokens + avg_prompt_tokens

            # Output tokens estimate
            if "/embeddings" in feature.endpoint:
                avg_output_tokens = 0  # Embeddings have no output
            else:
                avg_output_tokens = min(feature.max_tokens or 500, 200)

            # Calculate cost per request
            cost_per_request = estimate_request_cost(
                provider=feature.provider,
                model=feature.model,
                avg_input_tokens=avg_input_tokens,
                avg_output_tokens=avg_output_tokens,
            )

            # Total cost for this feature
            feature_cost = Decimal(str(cost_per_request * feature_requests))
            total_cost += feature_cost

            # Print feature details
            self.stdout.write(f"  {feature.tag}:")
            self.stdout.write(f"    Model: {feature.model}")
            self.stdout.write(f"    Weight: {feature.weight}%")
            self.stdout.write(f"    Requests: {feature_requests}")
            self.stdout.write(f"    Avg input tokens: ~{avg_input_tokens}")
            self.stdout.write(f"    Avg output tokens: ~{avg_output_tokens}")
            self.stdout.write(f"    Cost per request: ${cost_per_request:.6f}")
            self.stdout.write(f"    Total cost: ${feature_cost:.2f}\n")

        # Print total
        self.stdout.write(f"{'=' * 60}")
        self.stdout.write(self.style.SUCCESS(f"Total Estimated Cost: ${total_cost:.2f} USD"))
        self.stdout.write(f"{'=' * 60}\n")

        self.stdout.write(
            self.style.WARNING(
                "Note: This is a rough estimate based on average prompt lengths.\n"
                "Actual costs may vary based on OpenAI/Anthropic response lengths.\n"
            )
        )

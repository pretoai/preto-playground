"""Models for simulations app - SimulationRun."""

from django.db import models
from django.utils import timezone


class SimulationRun(models.Model):
    """A simulation run executes a persona's traffic pattern for N days."""

    # Relationship
    persona = models.ForeignKey(
        "personas.Persona",
        on_delete=models.CASCADE,
        related_name="simulation_runs",
        help_text="Persona to simulate",
    )

    # Configuration
    days = models.IntegerField(help_text="Number of days to simulate")
    concurrency = models.IntegerField(
        default=10, help_text="Number of concurrent requests (default: 10)"
    )
    proxy_url = models.URLField(
        default="http://localhost:8080", help_text="preto-proxy base URL"
    )
    feature_filter = models.JSONField(
        default=list,
        blank=True,
        help_text='Optional: Only run specific features by tag (e.g., ["customer-chat", "order-lookup"])',
    )

    # Status
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("running", "Running"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    # Results (populated after run completes)
    total_requests = models.IntegerField(
        default=0, help_text="Total requests attempted"
    )
    successful_requests = models.IntegerField(
        default=0, help_text="Requests that returned 2xx status"
    )
    failed_requests = models.IntegerField(
        default=0, help_text="Requests that failed (network errors or 4xx/5xx)"
    )
    estimated_cost_usd = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Estimated cost in USD",
    )

    # Breakdown (JSON fields for detailed results)
    feature_breakdown = models.JSONField(
        default=dict,
        blank=True,
        help_text='Per-feature results: {feature_tag: {requests: N, cost: X, errors: [...]}}',
    )
    recommendation_results = models.JSONField(
        default=dict,
        blank=True,
        help_text='Recommendation verification results: {expected: [...], found: [...], missing: [...]}',
    )
    error_log = models.JSONField(
        default=list,
        blank=True,
        help_text='List of errors encountered during the run',
    )

    # Timing
    started_at = models.DateTimeField(
        null=True, blank=True, help_text="When the run started"
    )
    completed_at = models.DateTimeField(
        null=True, blank=True, help_text="When the run completed or failed"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Simulation Run"
        verbose_name_plural = "Simulation Runs"

    def __str__(self) -> str:
        return f"Run #{self.id}: {self.persona.slug} ({self.days}d, {self.status})"

    @property
    def duration_seconds(self) -> int | None:
        """Calculate run duration in seconds."""
        if self.started_at and self.completed_at:
            delta = self.completed_at - self.started_at
            return int(delta.total_seconds())
        elif self.started_at:
            # Still running
            delta = timezone.now() - self.started_at
            return int(delta.total_seconds())
        return None

    @property
    def total_expected_requests(self) -> int:
        """Calculate expected total requests based on persona's daily_requests and days."""
        return self.persona.daily_requests * self.days

    def mark_running(self) -> None:
        """Mark the run as running and set started_at."""
        self.status = "running"
        self.started_at = timezone.now()
        self.save(update_fields=["status", "started_at"])

    def mark_completed(self) -> None:
        """Mark the run as completed and set completed_at."""
        self.status = "completed"
        self.completed_at = timezone.now()
        self.save(update_fields=["status", "completed_at"])

    def mark_failed(self, error_message: str) -> None:
        """Mark the run as failed and log the error."""
        self.status = "failed"
        self.completed_at = timezone.now()
        self.error_log.append(
            {
                "timestamp": timezone.now().isoformat(),
                "error": error_message,
            }
        )
        self.save(update_fields=["status", "completed_at", "error_log"])

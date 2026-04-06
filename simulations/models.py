"""Models for simulations app - SimulationRun and SimulationRequestLog."""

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
    guardrail_results = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            'Guardrail scan aggregates: {"total_scanned": N, "total_flagged": N, '
            '"total_blocked": N, "pii_detections": N, "injection_detections": N, '
            '"toxicity_detections": N, "category_breakdown": {...}}'
        ),
    )
    pii_results = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            'PII masking aggregates (Phase 3.1): {"requests_with_pii": N, '
            '"total_entities_detected": N, '
            '"entity_breakdown": {"PAN": {"detected": N}, ...}, '
            '"clean_requests": N, "pii_actions": {"masked": N, "none": N}}'
        ),
    )
    trace_results = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            'Request trace verification results (Phase 3.1): '
            '{"requests_with_trace_data": N, "avg_auth_ms": F, '
            '"avg_pii_masking_ms": F, "avg_provider_ms": F, '
            '"headers_captured": N, "completion_stored": N}'
        ),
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


class SimulationRequestLog(models.Model):
    """Logs each individual HTTP request made during a simulation run."""

    run = models.ForeignKey(
        SimulationRun,
        on_delete=models.CASCADE,
        related_name="request_logs",
        db_index=True,
    )
    feature_tag = models.CharField(max_length=100, db_index=True)
    provider = models.CharField(max_length=50, blank=True)

    # Request
    url = models.TextField()
    request_body = models.JSONField(default=dict, blank=True)

    # Response
    http_status = models.IntegerField(null=True, blank=True)
    response_body = models.TextField(blank=True, default="")
    error = models.TextField(blank=True, default="")

    # Timing
    latency_ms = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Request Log"
        verbose_name_plural = "Request Logs"

    def __str__(self) -> str:
        status = self.http_status or "ERR"
        return f"Run#{self.run_id} [{self.feature_tag}] {status} — {self.url}"


class ForecastSeedRun(models.Model):
    """Tracks a multi-week forecast seeding run across multiple SimulationRuns."""

    persona = models.ForeignKey(
        "personas.Persona",
        on_delete=models.CASCADE,
        related_name="forecast_seed_runs",
        help_text="Persona being seeded",
    )
    weeks = models.IntegerField(help_text="Number of weeks to simulate")
    growth_rate = models.FloatField(
        default=1.15,
        help_text="Weekly growth multiplier (e.g., 1.15 = 15% growth per week)",
    )
    spike_days = models.JSONField(
        default=list,
        blank=True,
        help_text="Relative day numbers for traffic spikes (e.g., [12, 22])",
    )
    spike_multiplier = models.FloatField(
        default=3.0,
        help_text="Traffic multiplier on spike days",
    )
    simulation_run_ids = models.JSONField(
        default=list,
        help_text="List of SimulationRun PKs created during this seed run",
    )
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("running", "Running"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Forecast Seed Run"
        verbose_name_plural = "Forecast Seed Runs"

    def __str__(self) -> str:
        return f"ForecastSeed #{self.pk} — {self.persona.name} ({self.status})"

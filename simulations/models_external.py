"""External models - Read-only access to preto-api database tables.

These models are unmanaged (managed = False) and use the 'preto_api' database
connection via the PretoApiRouter.
"""

from django.db import models


class PretoRecommendation(models.Model):
    """Read-only model mapping to preto-api's recommendations table.

    Used by verify_recommendations command to check if expected recommendations
    were generated without making HTTP calls to preto-api (avoids JWT auth complexity).
    """

    # UUID primary key (matching preto-api schema)
    id = models.UUIDField(primary_key=True)

    # Fields from preto-api recommendations table
    workspace_id = models.UUIDField()
    type = models.CharField(max_length=100)  # e.g., 'model_downgrade', 'duplicate_caching'
    title = models.CharField(max_length=500)
    severity = models.CharField(max_length=50)  # e.g., 'high', 'medium', 'low'
    monthly_savings = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=50)  # e.g., 'active', 'dismissed', 'implemented'

    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False  # Django will not create/modify this table
        db_table = "recommendations"  # Exact table name in preto-api database
        ordering = ["-created_at"]
        verbose_name = "Preto Recommendation"
        verbose_name_plural = "Preto Recommendations"

    def __str__(self) -> str:
        return f"{self.type} (${self.monthly_savings}/mo) - {self.status}"


class PretoForecast(models.Model):
    """Read-only model mapping to preto-api's cost_forecasts table.

    Used by verify_forecasts command to check cost projections without HTTP calls.
    """

    workspace_id = models.UUIDField()
    forecast_date = models.DateField()
    projected_cost = models.FloatField()
    confidence_lower = models.FloatField()
    confidence_upper = models.FloatField()
    trend_pct = models.FloatField()
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "cost_forecasts"
        app_label = "simulations"
        ordering = ["-forecast_date"]
        verbose_name = "Preto Forecast"
        verbose_name_plural = "Preto Forecasts"

    def __str__(self) -> str:
        return f"Forecast {self.forecast_date}: ${self.projected_cost:.2f} (workspace {self.workspace_id})"

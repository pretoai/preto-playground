"""Utility functions for Unfold admin customization."""

from django.db.models import Sum
from django.templatetags.static import static
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _


def environment_callback(request):
    """Return environment badge for admin header."""
    return ["Development", "info"]  # Can be: success, info, warning, danger


def dashboard_callback(request, context):
    """Add custom statistics to dashboard context."""
    from personas.models import Feature, Persona
    from simulations.models import SimulationRun

    # Calculate statistics
    total_personas = Persona.objects.filter(is_active=True).count()
    total_features = Feature.objects.filter(is_active=True).count()
    total_simulations = SimulationRun.objects.count()
    completed_simulations = SimulationRun.objects.filter(status="completed").count()
    running_simulations = SimulationRun.objects.filter(status="running").count()

    total_requests = (
        SimulationRun.objects.aggregate(total=Sum("total_requests"))["total"] or 0
    )
    total_cost = (
        SimulationRun.objects.aggregate(total=Sum("estimated_cost_usd"))["total"] or 0
    )

    # Calculate average success rate
    avg_success_rate = 0
    completed_runs = SimulationRun.objects.filter(status="completed", total_requests__gt=0)
    if completed_runs.exists():
        total_success = sum(run.successful_requests for run in completed_runs)
        total_reqs = sum(run.total_requests for run in completed_runs)
        avg_success_rate = (total_success / total_reqs) * 100 if total_reqs > 0 else 0

    # Get recent simulations
    recent_simulations = SimulationRun.objects.select_related("persona").order_by(
        "-created_at"
    )[:5]

    # Add to context
    context.update({
        "playground_stats": {
            "total_personas": total_personas,
            "total_features": total_features,
            "total_simulations": total_simulations,
            "completed_simulations": completed_simulations,
            "running_simulations": running_simulations,
            "total_requests": total_requests,
            "total_cost": total_cost,
            "avg_success_rate": avg_success_rate,
        },
        "recent_simulations": recent_simulations,
    })

    return context

"""Custom admin site with dashboard statistics."""

from django.contrib.admin import AdminSite
from django.db.models import Count, Sum, Avg
from django.utils.html import format_html


class PlaygroundAdminSite(AdminSite):
    """Custom admin site with enhanced dashboard."""

    site_header = "Preto Playground Admin"
    site_title = "Preto Playground"
    index_title = "Traffic Simulation Management"

    def index(self, request, extra_context=None):
        """Custom index page with statistics."""
        from personas.models import Persona, Feature
        from simulations.models import SimulationRun

        # Calculate statistics
        stats = {
            "total_personas": Persona.objects.filter(is_active=True).count(),
            "total_features": Feature.objects.filter(is_active=True).count(),
            "total_simulations": SimulationRun.objects.count(),
            "completed_simulations": SimulationRun.objects.filter(status="completed").count(),
            "running_simulations": SimulationRun.objects.filter(status="running").count(),
            "total_requests": SimulationRun.objects.aggregate(
                total=Sum("total_requests")
            )["total"] or 0,
            "total_cost": SimulationRun.objects.aggregate(
                total=Sum("estimated_cost_usd")
            )["total"] or 0,
            "avg_success_rate": 0,
        }

        # Calculate average success rate
        completed_runs = SimulationRun.objects.filter(
            status="completed", total_requests__gt=0
        )
        if completed_runs.exists():
            total_success = 0
            total_requests = 0
            for run in completed_runs:
                total_success += run.successful_requests
                total_requests += run.total_requests
            if total_requests > 0:
                stats["avg_success_rate"] = (total_success / total_requests) * 100

        # Recent activity
        recent_simulations = SimulationRun.objects.select_related("persona").order_by(
            "-created_at"
        )[:5]

        extra_context = extra_context or {}
        extra_context["stats"] = stats
        extra_context["recent_simulations"] = recent_simulations

        return super().index(request, extra_context)


# Create custom admin site instance
admin_site = PlaygroundAdminSite(name="playground_admin")

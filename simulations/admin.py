"""Django Admin configuration for simulations app."""

from django.contrib import admin
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from simulations.models import SimulationRun


@admin.register(SimulationRun)
class SimulationRunAdmin(ModelAdmin):
    """Admin interface for SimulationRun model."""

    list_display = [
        "id",
        "persona",
        "days",
        "status_badge",
        "progress_display",
        "total_requests",
        "estimated_cost_display",
        "duration_display",
        "started_at",
        "completed_at",
    ]
    list_filter = ["status", "persona", "created_at", "completed_at"]
    search_fields = ["persona__name", "persona__slug", "id"]
    date_hierarchy = "created_at"
    list_per_page = 25
    ordering = ["-created_at"]

    fieldsets = [
        (
            "Configuration",
            {
                "fields": [
                    "persona",
                    "days",
                    "concurrency",
                    "proxy_url",
                    "feature_filter",
                ],
            },
        ),
        (
            "Status",
            {
                "fields": ["status"],
            },
        ),
        (
            "Results (Read-Only)",
            {
                "fields": [
                    "total_requests",
                    "successful_requests",
                    "failed_requests",
                    "estimated_cost_usd",
                    "feature_breakdown",
                    "recommendation_results",
                    "error_log",
                ],
                "classes": ["collapse"],
            },
        ),
        (
            "Timing (Read-Only)",
            {
                "fields": [
                    "started_at",
                    "completed_at",
                    "created_at",
                ],
                "classes": ["collapse"],
            },
        ),
    ]

    readonly_fields = [
        "total_requests",
        "successful_requests",
        "failed_requests",
        "estimated_cost_usd",
        "feature_breakdown",
        "recommendation_results",
        "error_log",
        "started_at",
        "completed_at",
        "created_at",
    ]

    def status_badge(self, obj):
        """Display status with colored badge."""
        colors = {
            "pending": "#6B7280",      # gray
            "running": "#3B82F6",      # blue
            "completed": "#10B981",    # green
            "failed": "#EF4444",       # red
            "cancelled": "#F59E0B",    # amber
        }
        color = colors.get(obj.status, "#6B7280")
        return format_html(
            '<span style="background: {}; color: white; padding: 3px 10px; '
            'border-radius: 12px; font-size: 11px; font-weight: 600;">{}</span>',
            color,
            obj.status.upper()
        )
    status_badge.short_description = "Status"

    def progress_display(self, obj):
        """Show request progress."""
        if obj.total_requests == 0:
            return "-"

        success_rate = (obj.successful_requests / obj.total_requests * 100) if obj.total_requests > 0 else 0
        color = "#10B981" if success_rate >= 95 else "#F59E0B" if success_rate >= 80 else "#EF4444"

        return format_html(
            '<div style="display: flex; align-items: center; gap: 8px;">'
            '<div style="flex: 1; background: #E5E7EB; border-radius: 4px; height: 6px; max-width: 100px;">'
            '<div style="background: {}; height: 100%; border-radius: 4px; width: {}%;"></div>'
            '</div>'
            '<span style="font-size: 11px; color: #6B7280;">{}/{}</span>'
            '</div>',
            color,
            success_rate,
            obj.successful_requests,
            obj.total_requests
        )
    progress_display.short_description = "Progress"

    def estimated_cost_display(self, obj):
        """Format cost as USD currency."""
        if obj.estimated_cost_usd > 0:
            return f"${obj.estimated_cost_usd:.2f}"
        return "-"

    estimated_cost_display.short_description = "Cost"

    def duration_display(self, obj):
        """Format duration in human-readable format."""
        seconds = obj.duration_seconds
        if seconds is None:
            return "-"

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60

        if hours > 0:
            return f"{hours}h {minutes}m {secs}s"
        elif minutes > 0:
            return f"{minutes}m {secs}s"
        else:
            return f"{secs}s"

    duration_display.short_description = "Duration"

    def get_readonly_fields(self, request, obj=None):
        """Make status read-only after run starts."""
        readonly = list(self.readonly_fields)
        if obj and obj.status in ["running", "completed", "failed"]:
            readonly.append("status")
        return readonly

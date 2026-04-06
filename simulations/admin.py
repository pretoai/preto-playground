"""Django Admin configuration for simulations app."""

import os
import subprocess
import sys
import threading

from django.contrib import admin, messages
from django.http import HttpResponseRedirect
from django.urls import path, reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from simulations.models import SimulationRun, SimulationRequestLog, ForecastSeedRun


@admin.register(SimulationRun)
class SimulationRunAdmin(ModelAdmin):
    """Admin interface for SimulationRun model."""

    change_form_template = "admin/simulations/simulationrun/change_form.html"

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
            "Guardrail Results (Read-Only)",
            {
                "fields": ["guardrail_results"],
                "classes": ["collapse"],
            },
        ),
        (
            "PII Masking Results (Read-Only)",
            {
                "fields": ["pii_results"],
                "classes": ["collapse"],
            },
        ),
        (
            "Trace Results (Read-Only)",
            {
                "fields": ["trace_results"],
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
        "guardrail_results",
        "pii_results",
        "trace_results",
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

    def get_urls(self):
        """Add custom URL for running simulation."""
        urls = super().get_urls()
        custom_urls = [
            path(
                '<int:simulation_id>/run/',
                self.admin_site.admin_view(self.run_simulation_view),
                name='simulations_simulationrun_run',
            ),
        ]
        return custom_urls + urls

    def run_simulation_view(self, request, simulation_id):
        """Handle the run simulation action."""
        simulation = self.get_object(request, simulation_id)

        if simulation is None:
            self.message_user(
                request,
                f"Simulation with ID {simulation_id} not found.",
                level=messages.ERROR
            )
            return HttpResponseRedirect(reverse('admin:simulations_simulationrun_changelist'))

        # Check if simulation is already running or completed
        if simulation.status == "running":
            self.message_user(
                request,
                f"Simulation #{simulation.id} is already running.",
                level=messages.WARNING
            )
        elif simulation.status == "completed":
            self.message_user(
                request,
                f"Simulation #{simulation.id} has already been completed. Create a new simulation to run again.",
                level=messages.WARNING
            )
        else:
            # Run simulation in background subprocess
            def run_in_background():
                try:
                    process = subprocess.Popen(
                        [sys.executable, "manage.py", "run_simulation", str(simulation.id), "--yes"],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                        cwd=os.getcwd(),
                    )
                except Exception as e:
                    print(f"Error starting simulation {simulation.id}: {e}")

            thread = threading.Thread(target=run_in_background, daemon=True)
            thread.start()

            self.message_user(
                request,
                f"Simulation #{simulation.id} ({simulation.persona.name}) started in background. "
                f"Refresh this page to see progress.",
                level=messages.SUCCESS
            )

        # Redirect back to the change page
        return HttpResponseRedirect(
            reverse('admin:simulations_simulationrun_change', args=[simulation.id])
        )

    def change_view(self, request, object_id, form_url='', extra_context=None):
        """Add custom context for run button."""
        extra_context = extra_context or {}

        # Get the simulation object
        obj = self.get_object(request, object_id)

        if obj:
            # Add run button URL
            extra_context['run_url'] = reverse(
                'admin:simulations_simulationrun_run',
                args=[object_id]
            )

            # Determine button state
            extra_context['can_run'] = obj.status in ["pending", "failed", "cancelled"]
            extra_context['is_running'] = obj.status == "running"
            extra_context['is_completed'] = obj.status == "completed"

        return super().change_view(request, object_id, form_url, extra_context)

    def delete_queryset(self, request, queryset):
        """Delete runs and their request logs (FK cascade not handled by bulk delete)."""
        run_ids = list(queryset.values_list("id", flat=True))
        SimulationRequestLog.objects.filter(run_id__in=run_ids).delete()
        queryset.delete()

    def delete_model(self, request, obj):
        """Delete a single run and its request logs."""
        obj.request_logs.all().delete()
        obj.delete()

    # Bulk actions
    actions = ['run_selected_simulations']

    @admin.action(description='Run selected simulations')
    def run_selected_simulations(self, request, queryset):
        """Run multiple simulations at once."""
        pending_runs = queryset.filter(status__in=["pending", "failed", "cancelled"])

        if pending_runs.count() == 0:
            self.message_user(
                request,
                "No pending simulations selected. Only pending, failed, or cancelled simulations can be run.",
                level=messages.WARNING
            )
            return

        # Start each simulation in background subprocess
        for simulation in pending_runs:
            def run_in_background(sim_id):
                try:
                    process = subprocess.Popen(
                        [sys.executable, "manage.py", "run_simulation", str(sim_id), "--yes"],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                        cwd=os.getcwd(),
                    )
                except Exception as e:
                    print(f"Error starting simulation {sim_id}: {e}")

            thread = threading.Thread(target=run_in_background, args=(simulation.id,), daemon=True)
            thread.start()

        self.message_user(
            request,
            f"Started {pending_runs.count()} simulation(s) in background. "
            f"Refresh the page to see progress.",
            level=messages.SUCCESS
        )


@admin.register(SimulationRequestLog)
class SimulationRequestLogAdmin(ModelAdmin):
    """Read-only admin for per-request debug logs."""

    list_display = [
        "id",
        "run",
        "feature_tag",
        "provider",
        "short_url",
        "http_status",
        "latency_ms",
        "has_error",
        "created_at",
    ]
    list_filter = ["run", "feature_tag", "provider", "http_status", "created_at"]
    search_fields = ["feature_tag", "url", "error", "response_body"]
    ordering = ["-created_at"]
    list_per_page = 50

    readonly_fields = [
        "run", "feature_tag", "provider", "url",
        "request_body", "http_status", "response_body",
        "error", "latency_ms", "created_at",
    ]

    fieldsets = [
        ("Request", {"fields": ["run", "feature_tag", "provider", "url", "request_body"]}),
        ("Response", {"fields": ["http_status", "response_body", "error", "latency_ms"]}),
        ("Timing", {"fields": ["created_at"]}),
    ]

    def short_url(self, obj):
        return obj.url[-60:] if len(obj.url) > 60 else obj.url
    short_url.short_description = "URL"

    def has_error(self, obj):
        if obj.error:
            return format_html('<span style="color:#EF4444;">✗ {}</span>', obj.error[:60])
        return format_html('<span style="color:#10B981;">✓</span>')
    has_error.short_description = "Error"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ForecastSeedRun)
class ForecastSeedRunAdmin(ModelAdmin):
    """Read-only admin for forecast seeding runs."""

    list_display = [
        "id",
        "persona",
        "weeks",
        "growth_rate",
        "status",
        "created_at",
        "completed_at",
    ]
    list_filter = ["status", "persona", "created_at"]
    search_fields = ["persona__name", "persona__slug"]
    ordering = ["-created_at"]
    list_per_page = 25

    readonly_fields = [
        "persona",
        "weeks",
        "growth_rate",
        "spike_days",
        "spike_multiplier",
        "simulation_run_ids",
        "status",
        "started_at",
        "completed_at",
        "created_at",
    ]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

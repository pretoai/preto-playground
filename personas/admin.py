"""Django Admin configuration for personas app."""

from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline, StackedInline

from personas.models import Feature, Persona, PromptTemplate, Variable


class VariableInline(TabularInline):
    """Inline admin for variables within a feature."""

    model = Variable
    extra = 1
    fields = ["name", "variable_type", "config"]


class PromptTemplateInline(StackedInline):
    """Inline admin for prompt templates within a feature."""

    model = PromptTemplate
    extra = 1
    fields = ["content", "is_duplicate_pool", "document_type", "feature_tag_override", "is_active"]


class FeatureInline(StackedInline):
    """Inline admin for features within a persona (summary view with link to full edit)."""

    model = Feature
    extra = 0
    fields = [
        "name",
        "tag",
        "provider",
        "model",
        "weight",
        "streaming",
        "duplicate_enabled",
        "duplicate_rate",
        "is_active",
    ]
    show_change_link = True  # Show link to full feature edit page


@admin.register(Persona)
class PersonaAdmin(ModelAdmin):
    """Admin interface for Persona model."""

    list_display = [
        "name",
        "slug",
        "plan",
        "daily_requests",
        "feature_count",
        "is_active",
        "updated_at",
    ]
    list_filter = ["plan", "is_active", "created_at", "updated_at"]
    search_fields = ["name", "slug", "role", "company", "industry"]
    prepopulated_fields = {"slug": ["name"]}
    inlines = [FeatureInline]
    date_hierarchy = "created_at"
    list_per_page = 25
    actions = ["activate_personas", "deactivate_personas"]

    def feature_count(self, obj):
        """Show number of active features."""
        return obj.features.filter(is_active=True).count()
    feature_count.short_description = "Active Features"

    @admin.action(description="Activate selected personas")
    def activate_personas(self, request, queryset):
        """Bulk activate personas."""
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} persona(s) activated.")

    @admin.action(description="Deactivate selected personas")
    def deactivate_personas(self, request, queryset):
        """Bulk deactivate personas."""
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} persona(s) deactivated.")

    fieldsets = [
        (
            "Identity",
            {
                "fields": ["name", "slug", "description"],
            },
        ),
        (
            "Persona Context",
            {
                "fields": [
                    "role",
                    "company",
                    "industry",
                    "monthly_ai_spend",
                    "pain_point",
                ],
            },
        ),
        (
            "Workspace Configuration",
            {
                "fields": ["plan", "prompt_logging"],
            },
        ),
        (
            "Traffic Profile",
            {
                "fields": ["daily_requests", "default_days"],
            },
        ),
        (
            "Authentication (supports ${ENV_VAR} references)",
            {
                "fields": ["preto_api_key", "openai_api_key", "anthropic_api_key", "nvidia_api_key"],
            },
        ),
        (
            "User Simulation",
            {
                "fields": ["user_id_pool", "environment_distribution"],
                "description": "user_id_pool: List of user IDs. "
                "environment_distribution: Dict with weights summing to 100.",
            },
        ),
        (
            "Error Injection",
            {
                "fields": ["error_injection"],
                "description": 'Example: {"invalid_model": {"rate": 0.05}}',
            },
        ),
        (
            "Expected Recommendations",
            {
                "fields": ["expected_recommendations"],
                "description": "List of expected recommendation types for verification.",
            },
        ),
        (
            "Metadata",
            {
                "fields": ["is_active", "created_at", "updated_at"],
                "classes": ["collapse"],
            },
        ),
    ]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(Feature)
class FeatureAdmin(ModelAdmin):
    """Admin interface for Feature model."""

    list_display = [
        "name",
        "persona",
        "tag",
        "provider",
        "model",
        "weight",
        "prompt_count",
        "variable_count",
        "streaming",
        "is_active",
        "updated_at",
    ]
    list_filter = ["provider", "is_active", "streaming", "duplicate_enabled", "persona"]
    search_fields = ["name", "tag", "model", "persona__name"]
    inlines = [PromptTemplateInline, VariableInline]
    date_hierarchy = "created_at"
    list_per_page = 25
    actions = ["activate_features", "deactivate_features"]

    def prompt_count(self, obj):
        """Show number of active prompts."""
        return obj.prompts.filter(is_active=True).count()
    prompt_count.short_description = "Prompts"

    def variable_count(self, obj):
        """Show number of variables."""
        return obj.variables.count()
    variable_count.short_description = "Variables"

    @admin.action(description="Activate selected features")
    def activate_features(self, request, queryset):
        """Bulk activate features."""
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} feature(s) activated.")

    @admin.action(description="Deactivate selected features")
    def deactivate_features(self, request, queryset):
        """Bulk deactivate features."""
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} feature(s) deactivated.")

    fieldsets = [
        (
            "Identity",
            {
                "fields": ["persona", "name", "tag"],
            },
        ),
        (
            "Provider Configuration",
            {
                "fields": ["provider", "endpoint", "model"],
            },
        ),
        (
            "Traffic Weight",
            {
                "fields": ["weight"],
                "description": "Percentage of persona's daily requests (should sum to 100 across all features).",
            },
        ),
        (
            "Request Configuration",
            {
                "fields": [
                    "streaming",
                    "temperature",
                    "max_tokens",
                    "system_prompt",
                    "request_config",
                    "extra_headers",
                ],
            },
        ),
        (
            "Duplicate Injection",
            {
                "fields": ["duplicate_enabled", "duplicate_rate"],
                "description": "Replace X% of requests with prompts from is_duplicate_pool.",
            },
        ),
        (
            "Anti-Patterns Documentation",
            {
                "fields": ["anti_patterns"],
                "description": "List of anti-patterns this feature demonstrates.",
            },
        ),
        (
            "Metadata",
            {
                "fields": ["is_active", "created_at", "updated_at"],
                "classes": ["collapse"],
            },
        ),
    ]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(PromptTemplate)
class PromptTemplateAdmin(ModelAdmin):
    """Admin interface for PromptTemplate model."""

    list_display = ["feature", "content_preview", "is_duplicate_pool", "is_active", "created_at"]
    list_filter = ["is_duplicate_pool", "is_active", "created_at"]
    search_fields = ["content", "feature__name", "feature__tag"]

    def content_preview(self, obj):
        """Show first 100 chars of content."""
        return obj.content[:100] + "..." if len(obj.content) > 100 else obj.content

    content_preview.short_description = "Content Preview"


@admin.register(Variable)
class VariableAdmin(ModelAdmin):
    """Admin interface for Variable model."""

    list_display = ["feature", "name", "variable_type", "config"]
    list_filter = ["variable_type"]
    search_fields = ["name", "feature__name", "feature__tag"]

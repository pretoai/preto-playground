"""Models for personas app - Persona, Feature, PromptTemplate, Variable."""

from django.core.exceptions import ValidationError
from django.db import models

from personas.validators import (
    validate_anti_patterns,
    validate_env_var_reference,
    validate_environment_distribution,
    validate_error_injection,
    validate_expected_recommendations,
    validate_feature_weights_sum,
    validate_user_id_pool,
    validate_variable_config,
)


class Persona(models.Model):
    """A persona represents a user archetype with specific usage patterns and anti-patterns."""

    # Identity
    name = models.CharField(max_length=200, help_text="Display name (e.g., 'Sam — ChatBuddy')")
    slug = models.SlugField(
        max_length=100, unique=True, help_text="URL-safe identifier (e.g., 'sam-chatbuddy')"
    )
    description = models.TextField(help_text="Detailed persona description")

    # Persona context
    role = models.CharField(
        max_length=200, help_text="User role (e.g., 'Indie hacker', 'Dev team lead')"
    )
    company = models.CharField(max_length=200, help_text="Company or project name")
    industry = models.CharField(max_length=200, help_text="Industry vertical")
    monthly_ai_spend = models.CharField(
        max_length=100, help_text="Monthly AI spend range (e.g., '$200-500')"
    )
    pain_point = models.TextField(help_text="Main problem this persona is trying to solve")

    # Workspace config
    PLAN_CHOICES = [
        ("free", "Free"),
        ("pro", "Pro"),
        ("business", "Business"),
    ]
    plan = models.CharField(max_length=20, choices=PLAN_CHOICES, default="free")
    prompt_logging = models.BooleanField(
        default=True, help_text="Whether prompt logging is enabled in preto-api"
    )

    # Traffic profile
    daily_requests = models.IntegerField(
        help_text="Target number of requests per day across all features"
    )
    default_days = models.IntegerField(
        default=7, help_text="Default simulation duration in days"
    )

    # Auth (supports ${ENV_VAR} references)
    preto_api_key = models.CharField(
        max_length=200,
        blank=True,
        validators=[validate_env_var_reference],
        help_text="Preto API key (e.g., 'pk_test_...' or '${PRETO_KEY_SAM}')",
    )
    openai_api_key = models.CharField(
        max_length=200,
        blank=True,
        validators=[validate_env_var_reference],
        help_text="OpenAI API key (e.g., 'sk-...' or '${OPENAI_API_KEY}')",
    )
    anthropic_api_key = models.CharField(
        max_length=200,
        blank=True,
        validators=[validate_env_var_reference],
        help_text="Anthropic API key (e.g., 'sk-ant-...' or '${ANTHROPIC_API_KEY}')",
    )
    nvidia_api_key = models.CharField(
        max_length=200,
        blank=True,
        validators=[validate_env_var_reference],
        help_text="NVIDIA NIM API key (e.g., 'nvapi-...' or '${NVIDIA_API_KEY}')",
    )

    # User simulation
    user_id_pool = models.JSONField(
        default=list,
        validators=[validate_user_id_pool],
        help_text='List of user IDs to cycle through (e.g., ["user-1", "user-2"])',
    )
    environment_distribution = models.JSONField(
        default=dict,
        validators=[validate_environment_distribution],
        help_text='Environment weights that sum to 100 (e.g., {"production": 70, "staging": 30})',
    )

    # Error injection
    error_injection = models.JSONField(
        default=dict,
        validators=[validate_error_injection],
        help_text='Error scenarios with rates (e.g., {"invalid_model": {"rate": 0.05}})',
    )

    # Off-peak staging bias (for Rule 8 — time-of-day waste)
    staging_off_peak_bias = models.BooleanField(
        default=False,
        help_text="When True, staging/dev requests biased to 00:00–06:00 UTC window",
    )

    # Verification
    expected_recommendations = models.JSONField(
        default=list,
        validators=[validate_expected_recommendations],
        help_text='Expected recommendation types (e.g., ["model_downgrade", "duplicate_caching"])',
    )

    # Metadata
    is_active = models.BooleanField(
        default=True, help_text="Whether this persona is available for simulations"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Persona"
        verbose_name_plural = "Personas"

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        """Validate persona data before saving."""
        super().clean()
        # Note: Feature weights validation happens in admin after features are created
        # We can't validate weights here because features may not exist yet


class Feature(models.Model):
    """A feature represents a specific use case within a persona (e.g., 'Customer Chat')."""

    # Relationship
    persona = models.ForeignKey(
        Persona, on_delete=models.CASCADE, related_name="features", help_text="Parent persona"
    )

    # Identity
    name = models.CharField(max_length=200, help_text="Feature name (e.g., 'Customer Chat')")
    tag = models.SlugField(
        max_length=100, help_text="Feature tag for X-Preto-Feature header (e.g., 'customer-chat')"
    )

    # Provider config
    PROVIDER_CHOICES = [
        ("openai", "OpenAI"),
        ("anthropic", "Anthropic"),
        ("nvidia", "NVIDIA NIM"),
        ("gemini", "Google Gemini"),
        ("elevenlabs", "ElevenLabs"),
        ("deepgram", "Deepgram"),
    ]
    provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default="openai")

    # Endpoint choices depend on provider
    endpoint = models.CharField(
        max_length=100,
        default="/chat/completions",
        help_text="API endpoint (e.g., '/chat/completions', '/embeddings', '/messages')",
    )

    model = models.CharField(
        max_length=100,
        help_text="Model name (e.g., 'gpt-4', 'gpt-4o-mini', 'text-embedding-3-large', 'claude-sonnet-4-5')",
    )

    # Traffic weight
    weight = models.IntegerField(
        help_text="Percentage of persona's daily requests (0-100, all features should sum to 100)"
    )

    # Request config
    streaming = models.BooleanField(default=False, help_text="Whether to use streaming responses")
    temperature = models.FloatField(
        null=True, blank=True, help_text="Temperature (0.0-2.0), null = use API default"
    )
    max_tokens = models.IntegerField(
        null=True, blank=True, help_text="Max output tokens, null = use API default"
    )
    system_prompt = models.TextField(
        blank=True, help_text="System prompt for chat models (can be bloated for testing)"
    )
    request_config = models.JSONField(
        default=dict,
        blank=True,
        help_text="Provider-specific request config (e.g., voice, response_format, voice_id, query params)",
    )
    extra_headers = models.JSONField(
        default=dict,
        blank=True,
        help_text="Additional request headers to send after template resolution",
    )

    # Feature-level error injection (overrides persona-level for this feature)
    error_injection = models.JSONField(
        default=dict,
        blank=True,
        help_text='Feature-level error injection config, overrides persona-level (e.g., {"rate_limit_429": {"rate": 0.07}})',
    )

    # Duplicate injection
    duplicate_enabled = models.BooleanField(
        default=False, help_text="Whether to inject duplicate prompts"
    )
    duplicate_rate = models.FloatField(
        default=0.0,
        help_text="Percentage of requests to replace with duplicates (0.0-1.0, e.g., 0.3 = 30%)",
    )

    # Documentation
    anti_patterns = models.JSONField(
        default=list,
        validators=[validate_anti_patterns],
        help_text='List of anti-patterns this feature demonstrates (e.g., ["Using gpt-4 for simple Q&A"])',
    )

    # Metadata
    is_active = models.BooleanField(
        default=True, help_text="Whether this feature is included in simulations"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["persona", "-weight", "name"]
        verbose_name = "Feature"
        verbose_name_plural = "Features"
        unique_together = [["persona", "tag"]]

    def __str__(self) -> str:
        return f"{self.persona.slug}:{self.tag} ({self.weight}%)"

    def clean(self) -> None:
        """Validate feature data before saving."""
        super().clean()

        # Validate weight is between 0 and 100
        if not 0 <= self.weight <= 100:
            raise ValidationError(f"Weight must be between 0 and 100, got {self.weight}")

        # Validate temperature if set
        if self.temperature is not None and not 0.0 <= self.temperature <= 2.0:
            raise ValidationError(
                f"Temperature must be between 0.0 and 2.0, got {self.temperature}"
            )

        # Validate duplicate_rate
        if not 0.0 <= self.duplicate_rate <= 1.0:
            raise ValidationError(
                f"Duplicate rate must be between 0.0 and 1.0, got {self.duplicate_rate}"
            )

        # If duplicate_enabled, duplicate_rate should be > 0
        if self.duplicate_enabled and self.duplicate_rate == 0.0:
            raise ValidationError("Duplicate rate must be > 0 when duplicate_enabled is True")


class PromptTemplate(models.Model):
    """A prompt template with {{variable}} placeholders."""

    # Relationship
    feature = models.ForeignKey(
        Feature,
        on_delete=models.CASCADE,
        related_name="prompts",
        help_text="Parent feature",
    )

    # Content
    content = models.TextField(
        help_text="Prompt content with {{variable}} placeholders (e.g., 'Where is order #{{order_id}}?')"
    )

    # Duplicate pool
    is_duplicate_pool = models.BooleanField(
        default=False,
        help_text="Whether this prompt is part of the duplicate injection pool",
    )

    # PII masking context (Phase 3.1)
    document_type = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text=(
            "Value for X-Preto-Document-Type header. "
            "e.g., 'bank_statement', 'passport', 'pan_card_verify'"
        ),
    )
    feature_tag_override = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text=(
            "Override the feature's default tag for X-Preto-Feature header. "
            "Used for Level 3 rule testing (e.g., 'pan-verification')."
        ),
    )

    # Metadata
    is_active = models.BooleanField(
        default=True, help_text="Whether this prompt is used in simulations"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["feature", "created_at"]
        verbose_name = "Prompt Template"
        verbose_name_plural = "Prompt Templates"

    def __str__(self) -> str:
        preview = self.content[:50] + "..." if len(self.content) > 50 else self.content
        return f"{self.feature.tag}: {preview}"


class Variable(models.Model):
    """A variable definition for template substitution."""

    # Relationship
    feature = models.ForeignKey(
        Feature,
        on_delete=models.CASCADE,
        related_name="variables",
        help_text="Parent feature",
    )

    # Identity
    name = models.CharField(
        max_length=100,
        help_text="Variable name to match {{name}} in prompt templates (e.g., 'order_id')",
    )

    # Type and config
    VARIABLE_TYPE_CHOICES = [
        ("random_choice", "Random Choice"),
        ("random_int", "Random Integer"),
        ("random_float", "Random Float"),
        ("sequential", "Sequential"),
        ("uuid", "UUID"),
        ("timestamp", "Timestamp"),
        ("faker", "Faker"),
        ("pattern", "Pattern (regex-based)"),
        ("fake_indian_name", "Fake Indian Name"),
    ]
    variable_type = models.CharField(max_length=20, choices=VARIABLE_TYPE_CHOICES)

    config = models.JSONField(
        default=dict,
        help_text='Type-specific config (e.g., {"values": ["A", "B"], "min": 10, "max": 99, "method": "name"})',
    )

    class Meta:
        ordering = ["feature", "name"]
        verbose_name = "Variable"
        verbose_name_plural = "Variables"
        unique_together = [["feature", "name"]]

    def __str__(self) -> str:
        return f"{self.feature.tag}.{self.name} ({self.variable_type})"

    def clean(self) -> None:
        """Validate variable data before saving."""
        super().clean()
        # Validate config schema based on variable_type
        validate_variable_config(self.variable_type, self.config)

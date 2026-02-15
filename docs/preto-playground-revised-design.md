# Technical Design Document (Revised)

**Product:** Preto.ai
**Repository:** preto-playground
**Language:** Python 3.12+
**Framework:** Django 5.x + Django Admin
**Type:** Private, internal tool
**Date:** February 15, 2026
**Author:** Preto Engineering
**Supersedes:** Original preto-playground design (Streamlit + YAML-driven)

**Related repos:** preto-proxy (Go), preto-api (Python/FastAPI), preto-web (React/TypeScript)

---

## Table of Contents

1. Purpose & Scope
2. Key Design Changes from Original Plan
3. Architecture Overview
4. Project Structure
5. Django Models (Database Schema)
6. Django Admin Configuration
7. Simulation Engine
8. Integration with Preto Proxy
9. Recommendation Engine Verification
10. Dependency Stack
11. Configuration
12. Development Workflow
13. Testing
14. Phased Implementation Plan
15. Future Extensions

---

## 1. Purpose & Scope

### 1.1 What preto-playground Does

preto-playground is an internal tool for Preto.ai that:

- **Generates real API traffic** through the preto-proxy, exercising the full pipeline (proxy → OpenAI → ClickHouse → preto-api recommendations)
- **Populates dashboards** with realistic data for screenshots, investor decks, sales demos, and documentation
- **Tests the recommendation engine** by deliberately creating traffic patterns (anti-patterns) that should trigger each of the 5 recommendation rules
- **Provides a UI** (Django Admin) for creating, editing, and managing personas, features, and prompts — no YAML files, no code changes needed

### 1.2 What It Is NOT

- Not a mock/simulation tool — it hits real LLM APIs through the real proxy
- Not customer-facing — purely internal, tightly coupled to Preto's infrastructure
- Not a prompt engineering tool — it generates traffic patterns, not optimized prompts
- Not a load testing tool — use k6 for raw throughput benchmarks (load testing may be added later)

### 1.3 Key Design Principles

- **Everything in Django Admin** — personas, features, prompts, variables, simulation configs are all managed through the admin UI. No YAML files, no code changes to add or edit content.
- **Database-persistent** — all data stored in PostgreSQL. Personas and prompts evolve over time. Run history preserved for comparison.
- **Real APIs only (v1)** — all traffic goes through preto-proxy to real OpenAI APIs. No mock server in v1. This validates the full end-to-end pipeline.
- **Aware of Preto features** — generates traffic that exercises custom tags (X-Preto-Feature, X-Preto-User-Id, X-Preto-Environment), streaming, prompt logging, and every recommendation rule.
- **Simple first, complex later** — v1 is flat burst mode (send requests as fast as possible). Traffic shaping, scheduling, and peak-hour simulation added in v2.

---

## 2. Key Design Changes from Original Plan

| Aspect | Original Plan | Revised Plan |
|---|---|---|
| Persona/prompt management | YAML files in `personas/` directory | Django Admin UI — database models |
| Storage | Filesystem (YAML) | PostgreSQL (Django ORM) |
| UI | Streamlit dashboard | Django Admin (built-in) |
| Mock server | Built-in FastAPI mock (port 9999) | Removed — real APIs only |
| Traffic shaping | Scheduler with peak hours, bell curves | v1: flat burst. v2: add scheduling |
| CLI | Typer CLI with 7 commands | Django management commands (simpler) |
| Speed modes | Compressed vs realtime | v1: burst only. v2: add realtime |
| YAML schema validation | JSON Schema + `_schema.yaml` | Django model validation (forms, constraints) |

**What carries over unchanged:**
- Request builder logic (building HTTP requests from templates)
- Variable resolution ({{variables}} in prompt templates)
- Duplicate injection (configurable duplicate rates per feature)
- Error injection (rate limit simulation, invalid models)
- Reporter (run summary with request counts, costs, recommendation verification)
- Integration pattern (playground → preto-proxy → OpenAI → ClickHouse)

---

## 3. Architecture Overview

### 3.1 How It Connects to the Preto Stack

```
┌──────────────────┐    ┌────────────┐    ┌──────────────┐
│  preto-playground │    │  preto-    │    │  OpenAI      │
│  (Django Admin    │───►│  proxy     │───►│  API         │
│   + engine)       │    │  (:8080)   │    │  (real)      │
│  (:8001)          │    └─────┬──────┘    └──────────────┘
└──────┬───────────┘          │
       │                (async log)
       │                      │
       │               ┌──────▼──────┐
       │               │  ClickHouse │
       │               └──────┬──────┘
       │                      │
       │               ┌──────▼──────┐
       └──────────────►│  preto-api  │◄── Recommendation engine
                       │  (:8000)    │    (nightly Celery task)
                       └─────────────┘
```

### 3.2 Data Flow for a Simulation Run

1. User creates a Persona in Django Admin (or selects an existing one)
2. User creates a SimulationRun (selects persona, number of days, concurrency)
3. Django management command `run_simulation` picks up the run
4. Engine loads the persona's features and prompts from PostgreSQL
5. For each scheduled request:
   - Picks a feature (weighted random based on feature traffic weight)
   - Picks a prompt template from that feature's prompt pool
   - Resolves `{{variables}}` using the feature's variable definitions
   - Applies duplicate injection (if configured)
   - Builds the HTTP request with correct headers (X-Preto-Key, X-Preto-Feature, etc.)
   - Sends through preto-proxy (which forwards to real OpenAI)
6. Engine records the result (success/error, status code, latency)
7. After all requests complete, engine generates a summary report
8. User can verify recommendations via Django Admin or management command

### 3.3 Database Choice

**Separate PostgreSQL database** (`preto_playground`) on the same PostgreSQL instance as preto-api.

Rationale: The playground is a dev/internal tool with a different lifecycle than preto-api. Separate DB prevents migration conflicts. Same Postgres server keeps it simple operationally.

---

## 4. Project Structure

```
preto-playground/
│
├── manage.py
│
├── playground/                        # Django project settings
│   ├── __init__.py
│   ├── settings.py                    # Django settings
│   ├── urls.py                        # URL configuration
│   ├── wsgi.py
│   └── asgi.py
│
├── personas/                          # Django app: personas, features, prompts
│   ├── __init__.py
│   ├── models.py                      # Persona, Feature, PromptTemplate, Variable, etc.
│   ├── admin.py                       # Django Admin configuration (the UI)
│   ├── migrations/
│   ├── validators.py                  # Custom model validators
│   └── tests/
│       ├── test_models.py
│       └── test_admin.py
│
├── simulations/                       # Django app: simulation runs + engine
│   ├── __init__.py
│   ├── models.py                      # SimulationRun, RunResult
│   ├── admin.py                       # Admin for runs + results
│   ├── migrations/
│   ├── management/
│   │   └── commands/
│   │       ├── run_simulation.py      # `python manage.py run_simulation <run_id>`
│   │       ├── estimate_cost.py       # `python manage.py estimate_cost <persona_slug>`
│   │       └── verify_recommendations.py  # `python manage.py verify_recommendations <run_id>`
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── runner.py                  # Main orchestrator
│   │   ├── request_builder.py         # Build HTTP requests from DB models
│   │   ├── variable_resolver.py       # Resolve {{variables}} in prompt templates
│   │   ├── duplicate_injector.py      # Inject duplicate prompts per feature config
│   │   ├── error_injector.py          # Inject error scenarios
│   │   ├── traffic_shaper.py          # v1: simple. v2: peak hours, bell curves
│   │   └── reporter.py               # Run summary generation
│   └── tests/
│       ├── test_runner.py
│       ├── test_request_builder.py
│       ├── test_variable_resolver.py
│       └── test_duplicate_injector.py
│
├── config/
│   └── playground.yaml                # Global settings (proxy URL, timeouts, etc.)
│
├── scripts/
│   └── setup.sh                       # First-time setup
│
├── Makefile
├── pyproject.toml
├── uv.lock
├── .env.example
├── .gitignore
├── README.md
└── CHANGELOG.md
```

### 4.1 Structure Rationale

| Directory | Why |
|---|---|
| `personas/` app | Contains all data models (Persona, Feature, Prompt, Variable). The "content" layer. Django Admin provides the UI for CRUD. |
| `simulations/` app | Contains run management and the engine. Separated from personas because runs are ephemeral operations on top of persistent persona data. |
| `simulations/engine/` | Pure logic — takes DB models, produces HTTP requests. Same separation as original plan's `engine/` directory. Testable in isolation. |
| `simulations/management/commands/` | Django management commands replace the Typer CLI. Run via `python manage.py <command>`. |

---

## 5. Django Models (Database Schema)

### 5.1 Persona Model

```python
class Persona(models.Model):
    """
    Represents a simulated customer persona.
    Example: "Sam — ChatBuddy" (indie hacker with e-commerce chatbot)
    """
    name = models.CharField(max_length=100)
    # Example: "Sam — ChatBuddy"

    slug = models.SlugField(unique=True)
    # Example: "sam-chatbuddy". Used in CLI commands.

    description = models.TextField(blank=True)
    # Example: "Indie hacker running an AI customer support chatbot..."

    # Persona context (for reports and dashboard display)
    role = models.CharField(max_length=100, blank=True)
    # Example: "Indie Hacker / Solo Developer"

    company = models.CharField(max_length=100, blank=True)
    # Example: "ChatBuddy"

    industry = models.CharField(max_length=100, blank=True)
    # Example: "E-commerce SaaS"

    monthly_ai_spend = models.CharField(max_length=50, blank=True)
    # Example: "$200-500"

    pain_point = models.TextField(blank=True)
    # Example: "OpenAI bill jumped from $80 to $340 with no visibility."

    # Preto workspace config
    plan = models.CharField(
        max_length=20,
        choices=[("free", "Free"), ("pro", "Pro"), ("business", "Business")],
        default="free"
    )
    prompt_logging = models.BooleanField(default=True)

    # Traffic profile
    daily_requests = models.PositiveIntegerField(default=350)
    # Target requests per simulated day

    default_days = models.PositiveIntegerField(default=7)
    # Default simulation duration in days

    # Auth
    preto_api_key = models.CharField(max_length=255)
    # The X-Preto-Key to use. Can reference env var: "${PRETO_KEY_SAM}"

    openai_api_key = models.CharField(max_length=255, blank=True)
    # Pass-through OpenAI key. Blank = use stored key in workspace.

    anthropic_api_key = models.CharField(max_length=255, blank=True)
    # For future Anthropic support.

    # User ID pool (JSON list of strings)
    user_id_pool = models.JSONField(default=list)
    # Example: ["store_101", "store_102", "store_103"]

    # Environment distribution (JSON: {"production": 90, "development": 10})
    environment_distribution = models.JSONField(
        default=dict,
        help_text='Example: {"production": 90, "development": 10}'
    )

    # Error injection config (JSON)
    error_injection = models.JSONField(
        default=dict,
        blank=True,
        help_text='Example: {"rate_limit_429": {"per_day": 5}, "server_error_500": {"per_day": 2}}'
    )

    # Expected recommendations (JSON list for verification)
    expected_recommendations = models.JSONField(
        default=list,
        blank=True,
        help_text='List of expected recommendation types after simulation.'
    )
    # Example: [
    #   {"type": "model_downgrade", "trigger": "gpt-4 requests with total_tokens < 500"},
    #   {"type": "duplicate_caching", "trigger": "30% duplicate prompts"}
    # ]

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def total_feature_weight(self):
        """Sum of all feature weights. Should equal 100."""
        return self.features.aggregate(total=models.Sum("weight"))["total"] or 0
```

### 5.2 Feature Model

```python
class Feature(models.Model):
    """
    A feature/use-case within a persona.
    Example: "Customer Chat" for Sam's chatbot, using gpt-4 on /chat/completions.
    """
    persona = models.ForeignKey(Persona, on_delete=models.CASCADE, related_name="features")

    name = models.CharField(max_length=100)
    # Example: "Customer Chat"

    tag = models.CharField(max_length=100)
    # Sent as X-Preto-Feature header. Example: "customer-chat"

    # Provider + endpoint
    PROVIDER_CHOICES = [("openai", "OpenAI"), ("anthropic", "Anthropic")]
    provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default="openai")

    ENDPOINT_CHOICES = [
        ("/chat/completions", "Chat Completions"),
        ("/completions", "Completions (legacy)"),
        ("/embeddings", "Embeddings"),
        ("/audio/transcriptions", "Audio Transcription"),
        ("/audio/translations", "Audio Translation"),
        ("/images/generations", "Image Generation"),
        ("/moderations", "Moderations"),
        ("/messages", "Anthropic Messages"),
    ]
    endpoint = models.CharField(max_length=100, choices=ENDPOINT_CHOICES)

    model = models.CharField(max_length=100)
    # Example: "gpt-4", "gpt-4o-mini", "text-embedding-3-large"

    # Traffic weight (percentage of persona's daily requests)
    weight = models.PositiveIntegerField(
        default=100,
        help_text="Percentage of daily traffic. All features in a persona should sum to 100."
    )

    # Request configuration
    streaming = models.BooleanField(default=False)
    temperature = models.FloatField(null=True, blank=True)
    max_tokens = models.PositiveIntegerField(null=True, blank=True)

    # System prompt (for chat completions / Anthropic messages)
    system_prompt = models.TextField(
        blank=True,
        help_text="System prompt template. Use {{variable_name}} for dynamic values."
    )

    # Duplicate injection
    duplicate_enabled = models.BooleanField(default=False)
    duplicate_rate = models.PositiveIntegerField(
        default=0,
        help_text="Percentage of requests that are duplicates (0-100)."
    )

    # Anti-patterns (documentation — what's intentionally wrong for recommendations to catch)
    anti_patterns = models.JSONField(
        default=list,
        blank=True,
        help_text='Example: ["Using gpt-4 for simple Q&A (should be gpt-4o-mini)"]'
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["persona", "name"]
        unique_together = ["persona", "tag"]

    def __str__(self):
        return f"{self.persona.name} → {self.name}"
```

### 5.3 PromptTemplate Model

```python
class PromptTemplate(models.Model):
    """
    A user message template for a feature.
    Multiple templates per feature — one picked randomly per request.

    For chat completions: these are the user messages.
    For embeddings: these are the input strings.
    """
    feature = models.ForeignKey(Feature, on_delete=models.CASCADE, related_name="prompts")

    content = models.TextField(
        help_text="The prompt text. Use {{variable_name}} for dynamic values. "
                  "Example: 'Where is my order #{{order_id}}?'"
    )

    is_duplicate_pool = models.BooleanField(
        default=False,
        help_text="If True, this prompt is in the duplicate pool — "
                  "it will be repeated at the feature's duplicate_rate."
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["feature", "id"]

    def __str__(self):
        preview = self.content[:80] + "..." if len(self.content) > 80 else self.content
        return f"{self.feature.tag}: {preview}"
```

### 5.4 Variable Model

```python
class Variable(models.Model):
    """
    A template variable used in a feature's prompts.
    Resolved at request time by the variable_resolver.
    """
    feature = models.ForeignKey(Feature, on_delete=models.CASCADE, related_name="variables")

    name = models.CharField(max_length=100)
    # Must match {{name}} in prompt templates. Example: "order_id"

    VARIABLE_TYPES = [
        ("random_choice", "Random Choice — pick from a list"),
        ("random_int", "Random Integer — min/max range"),
        ("random_float", "Random Float — min/max range"),
        ("sequential", "Sequential — cycle through list in order"),
        ("uuid", "UUID — generate UUID v4"),
        ("timestamp", "Timestamp — current time"),
        ("faker", "Faker — use Python Faker library"),
    ]
    variable_type = models.CharField(max_length=20, choices=VARIABLE_TYPES)

    # Configuration (JSON — schema depends on variable_type)
    config = models.JSONField(
        default=dict,
        help_text=(
            'For random_choice: {"values": ["a", "b", "c"]}\n'
            'For random_int: {"min": 10000, "max": 99999}\n'
            'For random_float: {"min": 0.0, "max": 1.0, "decimals": 2}\n'
            'For sequential: {"values": ["a", "b", "c"]}\n'
            'For faker: {"method": "name"}\n'
            'For timestamp: {"format": "%Y-%m-%d"}\n'
            'For uuid: {}'
        )
    )

    class Meta:
        ordering = ["feature", "name"]
        unique_together = ["feature", "name"]

    def __str__(self):
        return f"{self.feature.tag}.{self.name} ({self.variable_type})"
```

### 5.5 SimulationRun Model

```python
class SimulationRun(models.Model):
    """
    A single execution of a simulation against a persona.
    Created via Django Admin, executed via management command.
    """
    persona = models.ForeignKey(Persona, on_delete=models.CASCADE, related_name="runs")

    # Run configuration
    days = models.PositiveIntegerField(default=7)
    concurrency = models.PositiveIntegerField(
        default=10,
        help_text="Max concurrent HTTP requests."
    )
    proxy_url = models.URLField(default="http://localhost:8080")

    # Feature overrides (optional — run specific features only)
    feature_filter = models.JSONField(
        default=list,
        blank=True,
        help_text="List of feature tags to run. Empty = all features."
    )
    # Example: ["customer-chat", "order-lookup"]

    # Run status
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("running", "Running"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")

    # Results (populated after run completes)
    total_requests = models.PositiveIntegerField(default=0)
    successful_requests = models.PositiveIntegerField(default=0)
    failed_requests = models.PositiveIntegerField(default=0)
    estimated_cost_usd = models.DecimalField(max_digits=10, decimal_places=4, default=0)

    # Per-feature breakdown (JSON)
    feature_breakdown = models.JSONField(
        default=dict,
        blank=True,
        help_text="Per-feature request counts and costs after completion."
    )
    # Example: {
    #   "customer-chat": {"requests": 1715, "cost": 54.25, "errors": 12},
    #   "order-lookup": {"requests": 368, "cost": 9.80, "errors": 3}
    # }

    # Recommendation verification results (JSON)
    recommendation_results = models.JSONField(default=dict, blank=True)
    # Example: {
    #   "model_downgrade": {"expected": true, "found": true, "savings": 126.00},
    #   "duplicate_caching": {"expected": true, "found": false, "note": "not enough data yet"}
    # }

    # Error log (last N errors for debugging)
    error_log = models.JSONField(default=list, blank=True)

    # Timing
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Run #{self.pk} — {self.persona.name} ({self.status})"

    @property
    def duration_seconds(self):
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
```

### 5.6 Entity Relationship Diagram

```
┌──────────┐       ┌──────────┐       ┌────────────────┐
│  Persona │──1:N──│  Feature  │──1:N──│ PromptTemplate │
│          │       │          │       │                │
│ name     │       │ name     │       │ content        │
│ slug     │       │ tag      │       │ is_duplicate   │
│ plan     │       │ provider │       └────────────────┘
│ daily_   │       │ endpoint │
│  requests│       │ model    │       ┌──────────┐
│ preto_   │       │ weight   │──1:N──│ Variable │
│  api_key │       │ streaming│       │          │
│ user_id_ │       │ system_  │       │ name     │
│  pool    │       │  prompt  │       │ type     │
│ ...      │       │ duplicate│       │ config   │
└──────────┘       │  _rate   │       └──────────┘
     │             └──────────┘
     │
     │1:N
     │
┌────▼─────────┐
│SimulationRun │
│              │
│ days         │
│ concurrency  │
│ status       │
│ total_       │
│  requests    │
│ feature_     │
│  breakdown   │
│ ...          │
└──────────────┘
```

---

## 6. Django Admin Configuration

### 6.1 Design Goals

- **Persona as the entry point** — the persona list view is the "home screen." Click into a persona to see/edit its features, prompts, and variables inline.
- **Inline editing** — features are edited inline within the persona form. Prompts and variables are edited inline within each feature.
- **Run management** — simulation runs have their own admin section. Create a run by selecting a persona, configure parameters, save, then execute via management command.
- **Read-only results** — run results (feature breakdown, recommendation verification) displayed as read-only in the admin detail view.

### 6.2 Admin Classes

```python
# personas/admin.py

class VariableInline(admin.TabularInline):
    model = Variable
    extra = 1
    fields = ["name", "variable_type", "config"]


class PromptTemplateInline(admin.StackedInline):
    model = PromptTemplate
    extra = 1
    fields = ["content", "is_duplicate_pool", "is_active"]


class FeatureInline(admin.StackedInline):
    model = Feature
    extra = 0
    show_change_link = True  # Link to full Feature edit page (for prompts/variables)
    fields = [
        "name", "tag", "provider", "endpoint", "model",
        "weight", "streaming", "temperature", "max_tokens",
        "system_prompt", "duplicate_enabled", "duplicate_rate",
        "anti_patterns", "is_active"
    ]


@admin.register(Persona)
class PersonaAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "plan", "daily_requests", "feature_count", "is_active"]
    list_filter = ["plan", "is_active"]
    search_fields = ["name", "slug", "company"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [FeatureInline]

    fieldsets = (
        ("Identity", {
            "fields": ("name", "slug", "description")
        }),
        ("Persona Context", {
            "fields": ("role", "company", "industry", "monthly_ai_spend", "pain_point"),
            "classes": ("collapse",),
        }),
        ("Workspace Config", {
            "fields": ("plan", "prompt_logging")
        }),
        ("Traffic Profile", {
            "fields": ("daily_requests", "default_days")
        }),
        ("Authentication", {
            "fields": ("preto_api_key", "openai_api_key", "anthropic_api_key"),
            "description": "Use ${ENV_VAR_NAME} syntax to reference environment variables."
        }),
        ("User Simulation", {
            "fields": ("user_id_pool", "environment_distribution")
        }),
        ("Error Injection", {
            "fields": ("error_injection",),
            "classes": ("collapse",),
        }),
        ("Recommendation Verification", {
            "fields": ("expected_recommendations",),
            "classes": ("collapse",),
        }),
        ("Status", {
            "fields": ("is_active",)
        }),
    )

    def feature_count(self, obj):
        return obj.features.count()
    feature_count.short_description = "Features"


@admin.register(Feature)
class FeatureAdmin(admin.ModelAdmin):
    """
    Full Feature edit page — used when editing prompts and variables.
    Accessed via the "change link" on the FeatureInline in PersonaAdmin.
    """
    list_display = ["name", "persona", "tag", "provider", "model", "weight", "prompt_count"]
    list_filter = ["provider", "model", "persona"]
    search_fields = ["name", "tag"]
    inlines = [PromptTemplateInline, VariableInline]

    def prompt_count(self, obj):
        return obj.prompts.count()
    prompt_count.short_description = "Prompts"
```

```python
# simulations/admin.py

@admin.register(SimulationRun)
class SimulationRunAdmin(admin.ModelAdmin):
    list_display = [
        "id", "persona", "status", "days", "total_requests",
        "successful_requests", "failed_requests", "estimated_cost_usd",
        "duration_display", "created_at"
    ]
    list_filter = ["status", "persona"]
    readonly_fields = [
        "status", "total_requests", "successful_requests", "failed_requests",
        "estimated_cost_usd", "feature_breakdown", "recommendation_results",
        "error_log", "started_at", "completed_at"
    ]

    fieldsets = (
        ("Configuration", {
            "fields": ("persona", "days", "concurrency", "proxy_url", "feature_filter")
        }),
        ("Results", {
            "fields": (
                "status", "total_requests", "successful_requests", "failed_requests",
                "estimated_cost_usd", "started_at", "completed_at"
            ),
        }),
        ("Breakdown", {
            "fields": ("feature_breakdown",),
            "classes": ("collapse",),
        }),
        ("Recommendations", {
            "fields": ("recommendation_results",),
            "classes": ("collapse",),
        }),
        ("Error Log", {
            "fields": ("error_log",),
            "classes": ("collapse",),
        }),
    )

    def duration_display(self, obj):
        d = obj.duration_seconds
        if d is None:
            return "—"
        if d < 60:
            return f"{d:.0f}s"
        return f"{d / 60:.1f}m"
    duration_display.short_description = "Duration"
```

### 6.3 Admin Workflow

**Creating a new persona:**

1. Go to Admin → Personas → Add Persona
2. Fill in identity, workspace config, traffic profile, auth keys
3. Save the persona
4. Click into the persona → "Add Feature" inline
5. For each feature: set name, tag, provider, endpoint, model, weight, system prompt
6. Save the persona (saves features too)
7. Click the feature's "change" link → add Prompt Templates (inline) and Variables (inline)
8. Repeat for each feature
9. Verify: feature weights should sum to 100 (the admin can display a validation warning)

**Running a simulation:**

1. Go to Admin → Simulation Runs → Add Run
2. Select persona, set days, concurrency, proxy URL
3. Save (status = "pending")
4. Run from command line: `python manage.py run_simulation <run_id>`
5. Refresh the admin page to see results (status changes to "running" → "completed")

**Verifying recommendations:**

1. After a run completes and the nightly recommendation engine runs (or trigger it manually)
2. Run: `python manage.py verify_recommendations <run_id>`
3. Results appear in the run's `recommendation_results` field in Admin

---

## 7. Simulation Engine

### 7.1 Runner (simulations/engine/runner.py)

The main orchestrator. Loads persona data from the database and executes the simulation.

**Responsibilities:**

1. Load persona + features + prompts + variables from PostgreSQL
2. Calculate per-feature request counts based on weights and daily target
3. Build the full request list (total = daily_requests × days)
4. Apply duplicate injection per feature
5. Apply error injection across all features
6. Execute requests with concurrency control (asyncio + httpx)
7. Track results per feature (success count, error count, response codes)
8. Update SimulationRun model with results
9. Generate summary report (log output)

**v1 Execution Model — Flat Burst:**

All requests sent as fast as possible, limited only by the concurrency setting. No time distribution, no peak hours, no scheduling. A simulation of 350 requests/day × 7 days = 2,450 requests completes in minutes depending on OpenAI latency.

This is sufficient for populating the dashboard and testing the recommendation engine. The data lands in ClickHouse with real timestamps (from proxy), which is good enough for validating cost calculations and recommendation rules.

### 7.2 Request Builder (simulations/engine/request_builder.py)

Takes a Feature model instance + resolved variables and produces a complete HTTP request dictionary.

**For OpenAI chat completions:**

```python
{
    "method": "POST",
    "url": f"{proxy_base}/v1/openai/chat/completions",
    "headers": {
        "X-Preto-Key": resolved_preto_key,
        "Authorization": f"Bearer {resolved_openai_key}",
        "X-Preto-Feature": feature.tag,
        "X-Preto-User-Id": random.choice(persona.user_id_pool),
        "X-Preto-Environment": weighted_choice(persona.environment_distribution),
        "Content-Type": "application/json"
    },
    "body": {
        "model": feature.model,
        "stream": feature.streaming,
        "messages": [
            {"role": "system", "content": resolved_system_prompt},
            {"role": "user", "content": resolved_user_message}
        ],
        # Optional fields included only if set
        "temperature": feature.temperature,  # if not None
        "max_tokens": feature.max_tokens,    # if not None
    }
}
```

**For OpenAI embeddings:**

```python
{
    "method": "POST",
    "url": f"{proxy_base}/v1/openai/embeddings",
    "headers": { ... },
    "body": {
        "model": feature.model,
        "input": resolved_input_message
    }
}
```

**For Anthropic messages (future):**

```python
{
    "method": "POST",
    "url": f"{proxy_base}/v1/anthropic/messages",
    "headers": {
        "X-Preto-Key": resolved_preto_key,
        "x-api-key": resolved_anthropic_key,
        "X-Preto-Feature": feature.tag,
        ...
    },
    "body": {
        "model": feature.model,
        "max_tokens": feature.max_tokens,
        "stream": feature.streaming,
        "system": resolved_system_prompt,
        "messages": [{"role": "user", "content": resolved_user_message}]
    }
}
```

### 7.3 Variable Resolver (simulations/engine/variable_resolver.py)

Resolves `{{variable_name}}` placeholders in prompt templates and system prompts.

Reads Variable model instances for the feature and applies the resolution logic:

| Type | Resolution |
|---|---|
| `random_choice` | `random.choice(config["values"])` |
| `random_int` | `random.randint(config["min"], config["max"])` |
| `random_float` | `round(random.uniform(config["min"], config["max"]), config.get("decimals", 2))` |
| `sequential` | Cycle through `config["values"]` using a counter |
| `uuid` | `str(uuid.uuid4())` |
| `timestamp` | `datetime.now().strftime(config.get("format", "%Y-%m-%d"))` |
| `faker` | `getattr(fake, config["method"])()` |

Also resolves environment variable references in auth keys: `${ENV_VAR}` → `os.environ["ENV_VAR"]`.

### 7.4 Duplicate Injector (simulations/engine/duplicate_injector.py)

Before execution, modifies the request list per feature:

1. For each feature with `duplicate_enabled = True`:
2. Take `duplicate_rate`% of that feature's allocated requests
3. Replace their prompts with randomly picked items from prompts where `is_duplicate_pool = True`
4. Keep the system prompt identical (realistic pattern — duplicates happen because users ask the same questions)
5. This produces requests with identical `prompt_hash` values in ClickHouse, triggering the duplicate caching recommendation (Rule 2)

### 7.5 Error Injector (simulations/engine/error_injector.py)

Injects error scenarios based on persona's `error_injection` config:

- `rate_limit_429`: Since we're hitting real APIs, error injection for rate limits involves sending bursts of rapid requests that may naturally trigger rate limits. Alternatively, send requests with intentionally low `max_tokens` to trigger specific error patterns.
- `invalid_model`: Send requests with a non-existent model name (e.g., `"gpt-5"`) — OpenAI returns 404/400. The proxy logs this as `status: "error"`, triggering the rate limit waste recommendation (Rule 5) if there are enough 429s.
- `timeout`: Send requests with very large `max_tokens` or very long prompts to increase latency.

Note: In real-API mode, error injection is limited to what can naturally cause errors. The primary mechanism for testing recommendation Rule 5 (rate limit waste) is to check whether the real-world rate limit errors that naturally occur during burst sending are logged correctly.

### 7.6 Reporter (simulations/engine/reporter.py)

After a run completes, generates a summary that is:
- Logged to stdout (for management command output)
- Stored in the SimulationRun model fields (`feature_breakdown`, `recommendation_results`)
- Visible in Django Admin

Report includes: total requests sent/succeeded/failed, per-feature breakdown, estimated cost (using preto-proxy's pricing table), streaming request count, and recommendation verification status.

---

## 8. Integration with Preto Proxy

### 8.1 Prerequisites

Before running a simulation, the following must be set up:

1. **preto-proxy running** on the configured URL (default: `http://localhost:8080`)
2. **PostgreSQL** (shared instance) with preto-api tables + preto_playground DB
3. **ClickHouse** running (proxy logs data here)
4. **Redis** running (proxy uses for rate limiting and caching)
5. **A valid Preto API key** (`pk_test_*` or `pk_live_*`) created via preto-api for each persona's workspace
6. **A valid OpenAI API key** — either stored in the workspace (stored key mode) or passed per-persona (pass-through mode)

### 8.2 Proxy Configuration

The playground sends requests to the proxy exactly as a real customer would. The proxy:

- Validates the X-Preto-Key header
- Forwards the request to OpenAI
- Logs metadata to ClickHouse (including custom tags from X-Preto-Feature, X-Preto-User-Id, X-Preto-Environment)
- Returns OpenAI's response (which the playground can inspect for cost tracking)

No special proxy configuration is needed for the playground. It's just another client.

### 8.3 Workspace Setup per Persona

Each persona should map to a separate Preto workspace (created via preto-api):

| Persona | Workspace | Plan | Preto Key |
|---|---|---|---|
| Sam — ChatBuddy | ws_sam_playground | Free | pk_test_sam_... |
| Alex — CodeReview | ws_alex_playground | Pro | pk_test_alex_... |
| Jordan — InsureBot | ws_jordan_playground | Business | pk_test_jordan_... |

This separation ensures each persona's data appears in its own dashboard, and plan limits are tested correctly (e.g., Sam on Free plan with 10K request limit).

### 8.4 Cost Implications

Since the playground hits real OpenAI APIs, every run costs real money. Cost estimates per persona (7-day run):

| Persona | Daily Requests | 7-Day Total | Estimated Cost |
|---|---|---|---|
| Sam — ChatBuddy | 350 | 2,450 | ~$78 |
| Alex — CodeReview | 4,000 | 28,000 | ~$450 |
| Jordan — InsureBot | 20,000 | 140,000 | ~$3,200 |

The `estimate_cost` management command calculates this before running. Always estimate before a real run, especially for Jordan.

**Cost-saving tip for development:** Use Sam's persona (cheapest) for iterating on the engine. Only run Alex and Jordan when testing specific recommendation rules or doing final demo data generation.

---

## 9. Recommendation Engine Verification

### 9.1 The 5 Recommendation Rules and How to Trigger Them

The preto-api recommendation engine runs nightly and analyzes a 7-day rolling window. The playground must generate traffic patterns that trigger each rule.

| # | Rule | How the Playground Triggers It |
|---|---|---|
| 1 | **Model Downgrade** | Feature uses `gpt-4` with prompts that produce `total_tokens < 500`. Sam's "customer-chat" and "order-lookup" features do this. |
| 2 | **Duplicate Caching** | Feature has `duplicate_enabled = True` with `duplicate_rate = 30`. Prompts in the `is_duplicate_pool` repeat identically, producing the same `prompt_hash` ≥3 times. |
| 3 | **Cheaper Embeddings** | Feature uses `text-embedding-3-large` with short input texts (< 500 tokens). Sam's "product-search" feature does this. |
| 4 | **Prompt Optimization** | Feature uses `gpt-4` with bloated system prompts (`input_tokens > 2000`) and short responses (`output_tokens < 500`). Sam's "customer-chat" system prompt with full store policies triggers this. |
| 5 | **Rate Limit Waste** | Enough `429` errors logged (≥10 in 7 days). Can occur naturally during burst sending, or via error injection sending requests that trigger OpenAI rate limits. |

### 9.2 Verification Flow

1. Run simulation: `python manage.py run_simulation <run_id>`
2. Wait for preto-api recommendation engine to run (nightly at 03:00 UTC, or trigger manually)
3. Verify: `python manage.py verify_recommendations <run_id>`
4. The command queries preto-api's `GET /api/v1/recommendations?status=active` endpoint
5. Compares found recommendations against the persona's `expected_recommendations`
6. Updates the SimulationRun's `recommendation_results` field

### 9.3 Minimum Data Requirements

The recommendation engine requires:
- **≥100 requests** in the 7-day window to generate any recommendations (BR-14)
- **≥10 flagged requests** for model downgrade (Rule 1)
- **≥3 occurrences** of the same prompt_hash for duplicate caching (Rule 2)
- **≥10 flagged requests** for cheaper embeddings (Rule 3)
- **≥5 same prompt_hash** with bloated prompts for prompt optimization (Rule 4)
- **≥10 rate limit errors** for rate limit waste (Rule 5)

Sam's persona at 350 requests/day × 7 days = 2,450 requests easily exceeds the 100-request minimum. Feature weights ensure enough requests per feature to trigger individual rules.

---

## 10. Dependency Stack

### 10.1 Core Dependencies

| Package | Purpose |
|---|---|
| Django 5.x | Web framework + Admin UI |
| psycopg[binary] | PostgreSQL driver |
| httpx | Async HTTP client for sending requests through proxy |
| pyyaml | Config file parsing |
| faker | Fake data generation for variable resolution |

### 10.2 Development Dependencies

| Package | Purpose |
|---|---|
| pytest + pytest-django | Testing |
| ruff | Linting + formatting |
| mypy + django-stubs | Type checking |

### 10.3 What We Do NOT Use

| Not Using | Why |
|---|---|
| Streamlit | Replaced by Django Admin |
| Typer/Click | Replaced by Django management commands |
| Rich | Management command output is sufficient |
| FastAPI | No mock server needed |
| sse-starlette | No mock server needed |
| jsonschema | Django model validation replaces JSON Schema |
| Jinja2 | Simple `str.replace()` for `{{variable}}` resolution is sufficient |

---

## 11. Configuration

### 11.1 Django Settings (playground/settings.py)

Standard Django settings with:

```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("PLAYGROUND_DB_NAME", "preto_playground"),
        "USER": os.environ.get("PLAYGROUND_DB_USER", "preto"),
        "PASSWORD": os.environ.get("PLAYGROUND_DB_PASSWORD", "password"),
        "HOST": os.environ.get("PLAYGROUND_DB_HOST", "localhost"),
        "PORT": os.environ.get("PLAYGROUND_DB_PORT", "5432"),
    }
}

# Playground-specific settings
PROXY_BASE_URL = os.environ.get("PROXY_BASE_URL", "http://localhost:8080")
PRETO_API_URL = os.environ.get("PRETO_API_URL", "http://localhost:8000")
DEFAULT_CONCURRENCY = int(os.environ.get("DEFAULT_CONCURRENCY", "10"))
REQUEST_TIMEOUT = int(os.environ.get("REQUEST_TIMEOUT", "120"))
```

### 11.2 Environment Variables

```bash
# .env.example

# Database
PLAYGROUND_DB_NAME=preto_playground
PLAYGROUND_DB_USER=preto
PLAYGROUND_DB_PASSWORD=password
PLAYGROUND_DB_HOST=localhost
PLAYGROUND_DB_PORT=5432

# Preto Stack
PROXY_BASE_URL=http://localhost:8080
PRETO_API_URL=http://localhost:8000

# Persona API Keys
PRETO_KEY_SAM=pk_test_sam_playground_key_here
PRETO_KEY_ALEX=pk_test_alex_playground_key_here
PRETO_KEY_JORDAN=pk_test_jordan_playground_key_here

# Provider API Keys (real mode)
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...

# Django
DJANGO_SECRET_KEY=your-secret-key-here
DEBUG=True
```

---

## 12. Development Workflow

### 12.1 First-Time Setup

```bash
git clone git@github.com:preto-ai/preto-playground.git
cd preto-playground
make setup                             # Creates venv via uv, installs deps
cp .env.example .env                   # Fill in keys
python manage.py migrate               # Create tables in preto_playground DB
python manage.py createsuperuser       # Create admin user
python manage.py runserver 8001        # Start on port 8001 (8000 is preto-api)
```

### 12.2 Makefile

```makefile
setup:          # Install dependencies via uv
migrate:        # Run Django migrations
admin:          # Create superuser
serve:          # Run Django dev server on port 8001
run:            # Alias: python manage.py run_simulation
estimate:       # Alias: python manage.py estimate_cost
verify:         # Alias: python manage.py verify_recommendations
test:           # Run pytest
lint:           # Run ruff check + mypy
format:         # Run ruff format
clean:          # Remove __pycache__, logs
```

### 12.3 Daily Workflow

1. Ensure preto-proxy, ClickHouse, PostgreSQL, Redis are running (via docker-compose in preto-proxy repo)
2. `make serve` — start Django on port 8001
3. Open `http://localhost:8001/admin/` — create/edit personas, features, prompts
4. Create a SimulationRun in admin (select persona, set days/concurrency)
5. `python manage.py run_simulation <run_id>` — execute the run
6. Check preto-web dashboard at `http://localhost:3000` — verify data appears
7. After recommendation engine runs: `python manage.py verify_recommendations <run_id>`

---

## 13. Testing

### 13.1 What to Test

| Test | What It Verifies |
|---|---|
| `test_models.py` | Model validation (feature weights sum, variable config schema, slug uniqueness) |
| `test_variable_resolver.py` | All variable types resolve correctly |
| `test_request_builder.py` | Correct HTTP requests built for OpenAI chat, embeddings, Anthropic messages |
| `test_duplicate_injector.py` | Duplicate rate matches config, duplicate pool used correctly |
| `test_runner.py` | Runner loads persona from DB, builds correct request count, handles errors |
| `test_admin.py` | Admin list/detail views render without errors |

### 13.2 Test Strategy

- **Unit tests** cover the engine (variable resolver, request builder, duplicate injector) with mocked database queries
- **No integration tests with real APIs in CI** — too expensive and flaky. Integration is validated manually.
- **Model tests** use Django's test framework with an in-memory SQLite database (or test PostgreSQL)

### 13.3 CI Pipeline

```yaml
# .github/workflows/ci.yaml
- Install Python 3.12 + uv
- make lint
- make test
```

---

## 14. Phased Implementation Plan

### Phase 1: Foundation (3-4 days)

**Goal:** Django project scaffolding, models, admin, basic engine.

- Django project setup (`playground/settings.py`, `personas/`, `simulations/` apps)
- All 5 models (Persona, Feature, PromptTemplate, Variable, SimulationRun)
- Django Admin configuration (PersonaAdmin with FeatureInline, FeatureAdmin with PromptInline + VariableInline, SimulationRunAdmin)
- Django migrations
- Variable resolver (all 7 variable types)
- Request builder (OpenAI chat completions + embeddings)
- Environment variable resolution for API keys (`${ENV_VAR}` syntax)

**Definition of done:** Can create a persona with features, prompts, and variables in Django Admin. Request builder produces correct HTTP request dicts from DB models.

### Phase 2: Engine + Execution (3-4 days)

**Goal:** Run simulations that send real requests through the proxy.

- Runner (loads persona from DB, calculates request counts, executes with concurrency)
- `run_simulation` management command
- `estimate_cost` management command
- Duplicate injector
- Error injector (basic — invalid model names)
- httpx async client with concurrency control
- SimulationRun status updates (pending → running → completed/failed)
- Feature breakdown and cost tracking in run results
- Reporter (stdout summary + DB storage)

**Definition of done:** `python manage.py run_simulation <run_id>` sends requests through the proxy, data appears in ClickHouse, run results visible in Django Admin.

### Phase 3: Starter Personas + Verification (2-3 days)

**Goal:** Populate the three starter personas and verify recommendation triggers.

- Create Sam — ChatBuddy persona with 4 features and all prompts via Django Admin
- Create Alex — CodeReview persona with 5 features (OpenAI features only in Phase 1)
- Create Jordan — InsureBot persona with 6 features
- `verify_recommendations` management command
- Run Sam's persona end-to-end, verify all 4 expected recommendations trigger
- Document the persona creation process in README

**Definition of done:** All 3 personas exist in DB. Sam's simulation triggers 4/5 recommendation rules. Verification command confirms results.

### Phase 4: Polish + Testing (2-3 days)

**Goal:** Tests, documentation, reliability improvements.

- Unit tests for engine components (variable resolver, request builder, duplicate injector)
- Model validation tests
- Admin rendering tests
- Error handling improvements (retry logic, graceful failure on API errors)
- Makefile with all commands
- README with setup guide, workflow documentation
- `.env.example` with all required variables

**Definition of done:** `make test` passes. `make lint` passes. README sufficient for another developer to set up and run.

**Total estimated timeline: 10-14 days**

---

## 15. Future Extensions

| Extension | Effort | When |
|---|---|---|
| **Traffic shaping** — peak hours, bell curves, time distribution | 2-3 days | When realistic time-series charts needed for demos |
| **Realtime mode** — spread requests across actual hours | 1-2 days | When doing long-running demo data generation |
| **Anthropic support** — request builder for `/messages` endpoint | 1 day | When preto-proxy adds Anthropic provider |
| **Streamlit dashboard** — live monitoring during runs | 3-4 days | If Django Admin proves insufficient for monitoring |
| **Screenshot automation** — Playwright captures dashboard after each run | 2-3 days | Before marketing launch |
| **Custom admin widgets** — syntax-highlighted prompt editor, cost estimation widget | 2-3 days | When the default Django Admin text areas feel limiting |
| **Bulk import/export** — export personas as JSON, import into another environment | 1-2 days | When sharing personas between team members |
| **A/B scenario comparison** — run same persona with different models, compare costs | 2 days | For recommendation engine validation |
| **Run from Admin button** — trigger simulation from admin UI (Celery task) instead of CLI | 1-2 days | Quality of life improvement |

---

*End of revised preto-playground technical design document.*

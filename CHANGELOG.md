# Changelog

All notable changes to preto-playground will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2025-01-XX

### Added

#### Phase 1: Foundation
- Django 5.x project structure with two-database configuration (preto_playground and preto_api)
- Database router for read-only access to preto-api's recommendations table (GAP 1)
- Four core models in personas app:
  - **Persona**: User archetypes with traffic patterns and anti-patterns
  - **Feature**: Specific use cases within personas (e.g., "Customer Chat")
  - **PromptTemplate**: Prompts with {{variable}} placeholders
  - **Variable**: Seven variable types (random_choice, random_int, random_float, sequential, uuid, timestamp, faker)
- SimulationRun model for tracking simulation execution
- PretoRecommendation unmanaged model for verifying recommendations (GAP 1)
- Django Admin UI with inline editing for all models
- Custom validators for JSON field schemas
- Core engine components:
  - `variable_resolver.py`: Resolves 7 variable types + ${ENV_VAR} references
  - `request_builder.py`: Builds HTTP requests for OpenAI and Anthropic APIs
  - `traffic_shaper.py`: Traffic scheduling (v1 flat burst mode, ready for v2 extension) (GAP 6)

#### Phase 2: Engine + Execution
- **SimulationRunner**: Main orchestrator for executing persona traffic patterns
  - Async request execution with configurable concurrency
  - Streaming request support with 300s timeout (GAP 4)
  - Per-feature result tracking
  - Progress logging during runs
- **Duplicate injector**: Replaces prompts based on duplicate_rate to trigger duplicate caching recommendation
- **Error injector**: Injects invalid_model, rate_limit_429, and timeout scenarios
- **Pricing module**: Model pricing table for cost estimation (GAP 3)
  - OpenAI models: gpt-4, gpt-4-turbo, gpt-4o, gpt-4o-mini, gpt-3.5-turbo
  - OpenAI embeddings: text-embedding-3-small, text-embedding-3-large
  - Anthropic models: claude-sonnet-4-5, claude-haiku-4-5, claude-opus-4
- **Reporter**: Generates comprehensive run summaries (stdout + database)
- Management commands:
  - `run_simulation`: Execute simulation by ID with cost confirmation
  - `estimate_cost`: Calculate estimated cost before running (GAP 3)
  - `verify_recommendations`: Verify expected recommendations via direct DB read (GAP 1)

#### Phase 3: Starter Personas + Verification
- **Workspace setup script** (`scripts/setup_workspaces.py`): Creates test workspaces in preto-api via REST API (GAP 5)
- Documentation for three starter personas in README:
  - **Sam — ChatBuddy**: Budget-conscious indie hacker (~$78 for 7 days)
    - Corrected feature weights: 70/15/10/5 (GAP 2)
    - Triggers: model_downgrade, duplicate_caching, cheaper_embeddings, prompt_optimization
  - **Alex — CodeReview**: Growing dev team (~$450 for 7 days)
    - Phase 1: All OpenAI models (GAP 7)
    - Phase 1B migration plan for Anthropic support
  - **Jordan — InsureBot**: Enterprise insurance company (~$3,200 for 7 days)
- Makefile with commands: setup, migrate, admin, serve, setup-workspaces, run, estimate, verify, test, lint, format, clean
- .env.example with all required variables including PRETO_API_DB_* for read-only access (GAP 1)

#### Phase 4: Polish + Testing
- Comprehensive unit tests:
  - `test_models.py`: Persona, Feature, Variable model tests with validation
  - `test_variable_resolver.py`: All 7 variable types + ${ENV_VAR} resolution
  - `test_request_builder.py`: OpenAI chat/embeddings request building
  - `test_duplicate_injector.py`: Duplicate injection logic
  - `test_admin.py`: Django Admin configuration
- README with complete setup guide, architecture diagrams, troubleshooting
- CHANGELOG.md documenting all features and gap fixes

### Gap Fixes Applied

1. **GAP 1** (verify_recommendations Authentication): Direct PostgreSQL read via unmanaged PretoRecommendation model and preto_api database connection
2. **GAP 2** (Sam's Feature Weights): Restored 70/15/10/5 distribution in documentation
3. **GAP 3** (Pricing Data Source): Created pricing.py with MODEL_PRICING table
4. **GAP 4** (Streaming Response Handling): Added _send_streaming_request() with 300s timeout
5. **GAP 5** (Workspace Setup): Created scripts/setup_workspaces.py with make setup-workspaces command
6. **GAP 6** (traffic_shaper.py Stub): Created stub in Phase 1 (flat burst mode, ready for v2)
7. **GAP 7** (Alex's Anthropic Features): All features use OpenAI in Phase 1, documented Phase 1B migration
8. **GAP 8** (uv.lock in .gitignore): Removed uv.lock from .gitignore (lock file is committed)

### Configuration

- **Project**: Django 5.x, Python 3.11+, PostgreSQL, uv for dependency management
- **Dependencies**: psycopg[binary], httpx, pyyaml, faker, pytest, ruff, mypy
- **Databases**: preto_playground (default), preto_api (read-only)
- **Development**: Makefile commands, pytest, ruff, mypy

### Infrastructure

- preto-proxy (Go) on localhost:8080 - Forwards requests to LLM APIs
- preto-api (FastAPI) on localhost:8000 - Backend with recommendation engine
- preto-web (React) on localhost:3000 - Dashboard frontend
- PostgreSQL, ClickHouse, Redis (all running locally)

[0.1.0]: https://github.com/preto-ai/preto-playground/releases/tag/v0.1.0

# preto-playground

Internal Django tool for generating realistic API traffic to test the Preto.ai recommendation engine and populate dashboards with demo data.

## Overview

preto-playground creates realistic personas (e.g., "Sam the indie hacker", "Alex the dev team lead") with deliberately crafted anti-patterns to trigger all 5 recommendation rules:

1. **Model Downgrade** - Using expensive models for simple tasks
2. **Duplicate Caching** - Sending identical prompts repeatedly
3. **Cheaper Embeddings** - Using expensive embeddings for short inputs
4. **Prompt Optimization** - Bloated system prompts
5. **Rate Limit Waste** - High-volume traffic patterns

## Prerequisites

Before using preto-playground, ensure these services are running:

- **preto-proxy** (Go) on `http://localhost:8080` - Forwards requests to LLM APIs, logs to ClickHouse
- **preto-api** (FastAPI) on `http://localhost:8000` - Backend with recommendation engine
- **preto-web** (React) on `http://localhost:3000` - Dashboard frontend
- **PostgreSQL** - Database for preto-playground and preto-api
- **ClickHouse** - Stores request logs from preto-proxy
- **Redis** - Used by preto-api

## Quick Start

### 1. Initial Setup

```bash
# Clone or navigate to the repository
cd preto-playground

# Install dependencies using uv
make setup

# Copy environment template and configure
cp .env.example .env
# Edit .env with your database credentials and API keys

# Run migrations to create preto_playground database tables
make migrate

# Create Django admin superuser
make admin
```

### 2. Workspace Setup

Before running simulations, create test workspaces in preto-api for each persona:

```bash
# Ensure preto-api is running on http://localhost:8000
make setup-workspaces
```

This script will:
- Create user accounts for Sam, Alex, and Jordan
- Generate API keys for each workspace
- Output the keys to stdout

Copy the output API keys to your `.env` file:
```bash
PRETO_KEY_SAM=pk_test_...
PRETO_KEY_ALEX=pk_test_...
PRETO_KEY_JORDAN=pk_test_...
```

### 3. Add Provider API Keys

You have two options for storing OpenAI/Anthropic API keys:

**Option A: Store in preto-web (Recommended)**
1. Open preto-web: `http://localhost:3000`
2. Log in as each persona user:
   - sam-playground@example.com / PlaygroundTest123!
   - alex-playground@example.com / PlaygroundTest123!
   - jordan-playground@example.com / PlaygroundTest123!
3. Go to Settings → Provider Keys → Add OpenAI key

**Option B: Use pass-through mode**
1. Set `OPENAI_API_KEY` in your `.env` file
2. Leave the `openai_api_key` field blank in persona configuration
3. preto-proxy will use the key from environment variables

### 4. Create Personas

**Option A: Automatic Loading (Recommended - 2 minutes)**

Load all 3 starter personas automatically from the data reference file:

```bash
# Load all personas
make load-personas

# Or with full command:
python manage.py load_personas

# Dry run (validate without creating):
make load-personas DRY_RUN=1

# Load only one persona:
make load-personas PERSONA=sam-chatbuddy

# Reset existing personas and reload:
make load-personas RESET=1
```

This creates all personas, features, prompts, and variables from [docs/preto-playground-persona-data-reference.md](docs/preto-playground-persona-data-reference.md).

**Option B: Manual Entry (2-3 hours)**

Start the Django dev server:
```bash
make serve
```

Open Django Admin: `http://localhost:8001/admin/`

Log in with your superuser credentials, then create personas manually following [docs/PERSONA_SETUP_GUIDE.md](docs/PERSONA_SETUP_GUIDE.md).

### 5. Run Simulations

Create a SimulationRun in Django Admin:
1. Navigate to Simulations → Simulation runs → Add simulation run
2. Select a persona
3. Set days (e.g., 7 for a week of traffic)
4. Set concurrency (default: 10)
5. Save the simulation run (note the ID)

Execute the simulation:
```bash
make run RUN_ID=<simulation_id>
```

Monitor progress in the terminal. Once complete, refresh the SimulationRun in Django Admin to see results.

### 6. Verify Recommendations

After the recommendation engine runs (nightly at 03:00 UTC), verify that expected recommendations were generated:

```bash
make verify RUN_ID=<simulation_id>
```

This compares the persona's `expected_recommendations` against recommendations found in the preto_api database.

## Documentation

For detailed guides and complete persona specifications, see the `/docs` directory:

- **[docs/README_DOCS.md](docs/README_DOCS.md)** - Documentation index and overview
- **[docs/PERSONA_DATA_USAGE_PLAN.md](docs/PERSONA_DATA_USAGE_PLAN.md)** - High-level implementation plan for populating personas (read this first)
- **[docs/PERSONA_SETUP_GUIDE.md](docs/PERSONA_SETUP_GUIDE.md)** - Step-by-step checklist for creating personas in Django Admin (2-3 hours)
- **[docs/preto-playground-persona-data-reference.md](docs/preto-playground-persona-data-reference.md)** - Complete specifications for all 3 starter personas adapted for Anthropic API
- **[docs/ADMIN_FEATURES.md](docs/ADMIN_FEATURES.md)** - Django Admin UI enhancements and features

**Quick workflow for first-time setup:**
1. Read `PERSONA_DATA_USAGE_PLAN.md` (15 min) to understand the approach
2. Follow `PERSONA_SETUP_GUIDE.md` step-by-step to create all 3 personas (2-3 hours)
3. Reference `preto-playground-persona-data-reference.md` for copy-paste JSON configs
4. Run cost estimates, simulations, and verify recommendations

## Starter Personas

**Note**: All personas have been adapted to use **Anthropic Claude models** (10x cheaper than OpenAI GPT-4). Complete specifications with all prompts, variables, and JSON configs are available in [docs/preto-playground-persona-data-reference.md](docs/preto-playground-persona-data-reference.md).

### Sam — ChatBuddy (Budget-Conscious Indie Hacker)

**Profile:**
- Role: Indie hacker building an e-commerce chatbot
- Monthly AI spend: $200-500
- Plan: Free
- Daily requests: 350
- **Expected cost (7 days): ~$12-25** (Anthropic pricing)

**Features** (4 total, weights sum to 100%):

1. **Customer Chat** (70% weight)
   - Provider: Anthropic
   - Model: `claude-sonnet-4-5-20250929` (expensive for simple Q&A - should be haiku)
   - System prompt: Full store policies (bloated, triggers prompt optimization)
   - Duplicate enabled: 30% (triggers duplicate caching recommendation)

2. **Order Lookup** (15% weight)
   - Model: `claude-sonnet-4-5` (overkill for < 300 token extraction - triggers model downgrade)

3. **Product Description** (10% weight)
   - Model: `claude-sonnet-4-5` (overkill for < 500 tokens - triggers model downgrade)

4. **Product Search** (5% weight)
   - Provider: OpenAI (Anthropic has no embeddings API)
   - Model: `text-embedding-3-large` (triggers cheaper embeddings recommendation)

**Expected Recommendations:** model_downgrade, duplicate_caching, cheaper_embeddings, prompt_optimization (4 of 5)

**See [docs/preto-playground-persona-data-reference.md](docs/preto-playground-persona-data-reference.md)** for complete feature specs, prompts, and variables.

---

### Alex — CodeReview AI (Growing Dev Team)

**Profile:**
- Role: CTO at Series A startup, AI-powered code review platform
- Monthly AI spend: $10K-20K
- Plan: Pro
- Daily requests: 4,000
- **Expected cost (7 days): ~$100-200** (Anthropic pricing)

**Features** (5 total):

1. **PR Code Review** (40% weight) - `claude-sonnet-4-5`, bloated system prompt (full style guide)
2. **PR Summary** (25% weight) - `claude-sonnet-4-5` (overkill for < 250 token summaries)
3. **Documentation Generation** (15% weight) - `claude-sonnet-4-5`
4. **Commit Classification** (15% weight) - `claude-sonnet-4-5` (overkill for 50 token classification), 25% duplicate rate
5. **Code Search** (5% weight) - OpenAI `text-embedding-3-large` (triggers cheaper embeddings)

**Expected Recommendations:** model_downgrade, duplicate_caching, cheaper_embeddings, prompt_optimization, rate_limit_waste (5 of 5)

**See [docs/preto-playground-persona-data-reference.md](docs/preto-playground-persona-data-reference.md)** for complete feature specs, prompts, and variables.

---

### Jordan — InsureBot (Enterprise Insurance Company)

**Profile:**
- Role: FinOps Manager at mid-size insurance company
- Monthly AI spend: $100K-200K
- Plan: Business
- Daily requests: 20,000
- **Expected cost (7 days): ~$600-1,200** (Anthropic pricing)

**Features** (6 total):

1. **Claims Triage** (30% weight) - `claude-sonnet-4-5`, bloated system prompt (full claims manual)
2. **Policy Q&A** (25% weight) - `claude-sonnet-4-5`, 35% duplicate rate
3. **Document Extraction** (15% weight) - `claude-sonnet-4-5` (overkill for structured extraction)
4. **Email Draft** (10% weight) - `claude-sonnet-4-5` (overkill for template emails)
5. **Fraud Detection** (10% weight) - `claude-sonnet-4-5` (appropriate - complex task)
6. **Claims Classification** (10% weight) - `claude-sonnet-4-5` (overkill for 50 token classification), 30% duplicate rate

**Expected Recommendations:** model_downgrade, duplicate_caching, prompt_optimization, rate_limit_waste (4 of 5, no embeddings)

**See [docs/preto-playground-persona-data-reference.md](docs/preto-playground-persona-data-reference.md)** for complete feature specs, prompts, and variables.

---

**To create these personas**: Follow the step-by-step guide in [docs/PERSONA_SETUP_GUIDE.md](docs/PERSONA_SETUP_GUIDE.md) (2-3 hours total).

## Quick Reference

### Complete Setup (First Time)

```bash
# 1. Install dependencies
make setup

# 2. Configure environment
cp .env.example .env
# Edit .env with your API keys

# 3. Run migrations
make migrate

# 4. Create admin user
make admin

# 5. Setup workspaces
make setup-workspaces
# Copy API keys to .env

# 6. Load personas (automatic - 2 minutes)
make load-personas

# 7. Verify in Django Admin
make serve
# Open http://localhost:8001/admin/

# 8. Estimate costs
make estimate PERSONA_SLUG=sam-chatbuddy DAYS=7

# 9. Create simulation run in Admin, then execute
make run RUN_ID=<id>

# 10. Verify recommendations
make verify RUN_ID=<id>
```

## Development Workflow

### Estimate Costs Before Running

```bash
make estimate PERSONA_SLUG=sam-chatbuddy
make estimate PERSONA_SLUG=alex-codereview DAYS=3
```

### Run Tests

```bash
make test
```

### Lint and Format Code

```bash
make lint
make format
```

### Clean Up

```bash
make clean
```

## Architecture

### Database Configuration

preto-playground uses **two PostgreSQL databases**:

1. **preto_playground** (default) - Stores personas, features, prompts, variables, simulation runs
2. **preto_api** (read-only) - Used by `verify_recommendations` command to directly query preto-api's recommendations table

This dual-database approach avoids JWT authentication complexity for tool-to-tool integration.

### Data Flow

```
[preto-playground] → [preto-proxy] → [OpenAI/Anthropic APIs]
                            ↓
                      [ClickHouse logs]
                            ↓
                    [preto-api recommendation engine]
                            ↓
                  [PostgreSQL recommendations table] ← [verify_recommendations reads directly]
                            ↓
                       [preto-web dashboard]
```

### Traffic Shaping (v1)

Phase 1 uses **flat burst mode** - all requests sent as fast as possible within concurrency limit. No time distribution or peak hours. Sufficient for recommendation testing and dashboard population.

Future versions may add:
- Peak hours (business hours traffic patterns)
- Bell curve distribution
- Jitter and variance

## Troubleshooting

### "Connection refused" when running simulations

**Problem:** preto-proxy not running
**Solution:** Start preto-proxy: `cd ../preto-proxy && go run .`

### "Database does not exist: preto_playground"

**Problem:** Migrations not run
**Solution:** `make migrate`

### "No recommendations found" after verification

**Problem:** Recommendation engine hasn't run yet, or insufficient data
**Solution:**
- Wait for nightly engine run (03:00 UTC)
- Or trigger manually via preto-api
- Ensure at least 100 requests in 7-day window for recommendations

### Streaming requests timeout

**Problem:** Default timeout too short
**Solution:** Streaming requests use 300s timeout (configured in runner.py). If still timing out, check model and max_tokens settings.

## Contributing

This is an internal tool. For bugs or feature requests, contact the Preto.ai team.

## License

Internal use only - Preto.ai
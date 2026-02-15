# Persona Data Usage Plan

**Created**: February 16, 2026
**Purpose**: Implementation plan for using the persona data reference to populate preto-playground

---

## Overview

The `/docs/preto-playground-persona-data-reference.md` file contains complete specifications for 3 starter personas adapted for Anthropic API. This plan outlines how to use that data to populate the Django admin and run simulations.

---

## 1. Data Source Analysis

### What We Have

**Persona Data Reference** (`/docs/preto-playground-persona-data-reference.md`):
- Complete specifications for 3 personas:
  - **Sam — ChatBuddy**: Indie hacker, 4 features, 350 req/day
  - **Alex — CodeReview AI**: CTO, 5 features, 4000 req/day
  - **Jordan — InsureBot**: FinOps Manager, 6 features, 20,000 req/day

- Each persona includes:
  - Identity and context metadata
  - Workspace configuration (plan, logging)
  - Traffic profile (daily requests, days)
  - Authentication (API keys via env vars)
  - User simulation (user ID pool, environment distribution)
  - Error injection config
  - Expected recommendations

- Each feature includes:
  - Provider config (anthropic or openai)
  - Model, endpoint, streaming, temperature, max_tokens
  - System prompt
  - Traffic weight (%)
  - Duplicate injection config
  - Anti-patterns (for recommendation validation)
  - Complete prompt templates
  - Complete variable definitions

### What We Need to Do

1. **Manual data entry** into Django Admin (currently the only input method)
2. **Validate** that all data meets schema requirements
3. **Run simulations** to generate traffic
4. **Verify recommendations** are triggered as expected

---

## 2. Implementation Approach

### Option A: Management Command (Recommended)

**Pros**:
- Reproducible (can reset and re-populate)
- Fast (< 2 minutes total)
- No human error
- Validates data before creating
- Can load one persona or all at once
- Dry-run mode for validation

**Cons**:
- Less customization during loading
- Requires markdown file to be maintained

**Implementation**:
```bash
# Load all personas
make load-personas

# Or with options:
python manage.py load_personas \
  --source docs/preto-playground-persona-data-reference.md \
  --reset \
  --dry-run \
  --persona sam-chatbuddy
```

**Timeline**: < 2 minutes to load all 3 personas

**Status**: ✅ **IMPLEMENTED** - Use this approach for fastest setup

### Option B: Manual Data Entry (Alternative)

**Pros**:
- Uses existing Django Admin UI
- Allows customization during entry
- Good for learning the data model
- No command-line knowledge needed

**Cons**:
- Time-consuming (2-3 hours total)
- Prone to typos/errors
- Hard to reproduce if database is reset

**Implementation**:
1. Use **PERSONA_SETUP_GUIDE.md** as step-by-step reference
2. Open persona data reference in split screen
3. Copy-paste JSON configs directly into admin forms
4. Verify each persona after creation

**Timeline**: 2-3 hours total (30-45 min per persona)

**Status**: Available if you prefer manual control

### Option C: Fixtures (Django Native)

**Pros**:
- Django's built-in solution for seed data
- Can be version-controlled
- Easy to load/reload

**Cons**:
- Requires exporting from manual entry first
- JSON format is verbose
- Hard to read/edit

**Implementation**:
```bash
# After manual entry:
python manage.py dumpdata personas simulations \
  --indent 2 \
  --output fixtures/starter_personas.json

# To load:
python manage.py loaddata fixtures/starter_personas.json
```

**Timeline**: 1-2 hours to export after manual entry

---

## 3. Recommended Workflow

### Phase 1: Initial Population (Automatic Loading - Recommended)

**Estimated Time**: < 2 minutes
**Tools**: Management command

1. **Prerequisites**:
   - [ ] Run `make setup-workspaces` to create test workspaces
   - [ ] Store API keys in `.env` file
   - [ ] Database migrations applied (`make migrate`)

2. **Load All Personas**:
   ```bash
   # Option 1: Load all at once (fastest)
   make load-personas

   # Option 2: Dry run first to validate
   make load-personas DRY_RUN=1
   # Review output, then load for real:
   make load-personas

   # Option 3: Load one at a time
   make load-personas PERSONA=sam-chatbuddy
   make load-personas PERSONA=alex-codereview
   make load-personas PERSONA=jordan-insurebot
   ```

3. **Verify in Django Admin**:
   - [ ] Open `http://localhost:8001/admin/personas/persona/`
   - [ ] Check that all 3 personas exist
   - [ ] Open each persona detail page
   - [ ] Verify features, prompts, and variables are populated
   - [ ] Check that feature weights sum to 100

4. **Run Cost Estimates**:
   ```bash
   make estimate PERSONA_SLUG=sam-chatbuddy DAYS=7
   make estimate PERSONA_SLUG=alex-codereview DAYS=7
   make estimate PERSONA_SLUG=jordan-insurebot DAYS=7
   ```

### Alternative: Phase 1 Manual Entry (If Preferred)

**Estimated Time**: 2-3 hours
**Tools**: Django Admin + PERSONA_SETUP_GUIDE.md

If you prefer manual control or want to customize personas during creation:

1. **Persona 1: Sam — ChatBuddy** (45 min):
   - [ ] Follow `/docs/PERSONA_SETUP_GUIDE.md` step-by-step
   - [ ] Create persona metadata
   - [ ] Add 4 features with prompts and variables
   - [ ] Verify weights sum to 100

2. **Persona 2: Alex — CodeReview AI** (60 min):
   - [ ] Follow `/docs/PERSONA_SETUP_GUIDE.md` step-by-step
   - [ ] Create persona metadata
   - [ ] Add 5 features with prompts and variables
   - [ ] Verify weights sum to 100

3. **Persona 3: Jordan — InsureBot** (75 min):
   - [ ] Follow `/docs/PERSONA_SETUP_GUIDE.md` step-by-step
   - [ ] Create persona metadata
   - [ ] Add 6 features with prompts and variables
   - [ ] Verify weights sum to 100

### Phase 2: Export for Reproducibility (Optional)

**Estimated Time**: 30 min
**Tools**: Django fixtures

1. Export all personas and features:
   ```bash
   python manage.py dumpdata personas.persona personas.feature \
     personas.prompttemplate personas.variable \
     --indent 2 \
     --output fixtures/starter_personas.json
   ```

2. Commit fixtures to git:
   ```bash
   git add fixtures/starter_personas.json
   git commit -m "Add starter persona fixtures"
   ```

3. Document how to reload in README:
   ```bash
   # To reset and reload:
   python manage.py flush --no-input
   python manage.py loaddata fixtures/starter_personas.json
   ```

### Phase 3: Validation

**Estimated Time**: 30 min
**Tools**: Django Admin + management commands

1. **Cost Estimation**:
   ```bash
   python manage.py estimate_cost sam-chatbuddy --days 7
   python manage.py estimate_cost alex-codereview --days 7
   python manage.py estimate_cost jordan-insurebot --days 7
   ```

   Expected costs (7 days, Anthropic pricing):
   - Sam: ~$12-25
   - Alex: ~$100-200
   - Jordan: ~$600-1,200

2. **Visual Inspection** in Django Admin:
   - Browse each persona's detail page
   - Verify feature inline displays correctly
   - Check prompt and variable counts match expectations
   - Verify `updated_at` timestamps update correctly

3. **Database Query Validation**:
   ```python
   # Django shell
   from personas.models import Persona, Feature, PromptTemplate, Variable

   # Sam should have 4 features
   sam = Persona.objects.get(slug='sam-chatbuddy')
   assert sam.features.count() == 4

   # Customer Chat should have 10 prompts
   customer_chat = sam.features.get(tag='customer-chat')
   assert customer_chat.prompts.count() == 10
   assert customer_chat.prompts.filter(is_duplicate_pool=True).count() == 3

   # Alex should have 5 features
   alex = Persona.objects.get(slug='alex-codereview')
   assert alex.features.count() == 5

   # Jordan should have 6 features
   jordan = Persona.objects.get(slug='jordan-insurebot')
   assert jordan.features.count() == 6
   ```

### Phase 4: Simulation Execution

**Estimated Time**: Variable (depends on concurrency and request volume)
**Tools**: Django Admin + management commands

1. **Create Simulation Runs** in Django Admin:
   - Navigate to **Simulation Runs > Add Simulation Run**
   - For each persona, create a run with:
     - Persona: Select from dropdown
     - Days: 7
     - Concurrency: 10
     - Proxy URL: `http://localhost:8080`

2. **Execute Simulations**:
   ```bash
   # Start with Sam (cheapest, fastest)
   python manage.py run_simulation <sam_run_id>

   # Then Alex (medium cost)
   python manage.py run_simulation <alex_run_id>

   # Finally Jordan (most expensive)
   python manage.py run_simulation <jordan_run_id>
   ```

3. **Monitor Progress**:
   - Check stdout for progress logs
   - Refresh Django Admin to see results populate
   - Check preto-web dashboard for traffic appearing

### Phase 5: Recommendation Verification

**Estimated Time**: 15 min
**Tools**: Management command + Django Admin

1. **Wait for Recommendation Engine** (runs nightly at 03:00 UTC) OR trigger manually

2. **Verify Recommendations**:
   ```bash
   python manage.py verify_recommendations <sam_run_id>
   python manage.py verify_recommendations <alex_run_id>
   python manage.py verify_recommendations <jordan_run_id>
   ```

3. **Check Results** in Django Admin:
   - Open each SimulationRun
   - Review `recommendation_results` JSON field
   - Expected results:
     - Sam: 4 of 5 rules (model_downgrade, duplicate_caching, cheaper_embeddings, prompt_optimization)
     - Alex: 5 of 5 rules (all rules including rate_limit_waste)
     - Jordan: 5 of 5 rules (all rules including rate_limit_waste)

---

## 4. Data Quality Checks

### Before Running Simulations

- [ ] All personas have `is_active = True`
- [ ] All features have `is_active = True`
- [ ] Feature weights sum to 100 for each persona
- [ ] All JSON fields have valid syntax (no trailing commas)
- [ ] All `{{variable}}` references have matching Variable objects
- [ ] Environment variables resolve correctly (check `.env` file)
- [ ] API keys are valid (test with manual API call)

### After Running Simulations

- [ ] Total requests match expected: `daily_requests × days`
- [ ] Feature breakdown matches weights (±2% tolerance)
- [ ] Duplicate injection rate matches config (±3% tolerance)
- [ ] Error injection matches config (rate_limit_429 count)
- [ ] Data appears in ClickHouse (check via preto-api or ClickHouse client)
- [ ] Recommendations are generated (after engine runs)
- [ ] Expected recommendations match actual recommendations (4-5 of 5 for each persona)

---

## 5. Next Steps After Population

### Immediate (Phase 3 of implementation plan)

1. **Document the workflow** in README.md:
   - Link to PERSONA_SETUP_GUIDE.md
   - Add screenshots of Django Admin UI
   - Document expected costs

2. **Add validation tests**:
   - Test that weights sum to 100
   - Test that variables resolve correctly
   - Test that API keys can be read from env

3. **Create sample simulation runs**:
   - One run per persona
   - Keep run history for comparison

### Future Enhancements (Phase 4+)

1. **Management command for bulk import**:
   - Parse markdown or JSON source file
   - Create all personas/features/prompts/variables
   - Add `--dry-run` flag for validation

2. **Django Admin improvements**:
   - Add "Clone persona" action
   - Add "Export to JSON" action
   - Add weight validation in inline formsets
   - Add variable preview (show resolved values)

3. **Persona templates**:
   - Extract common patterns (e.g., "SaaS chatbot" template)
   - Allow creating new personas from templates
   - Include industry-specific variable sets

4. **Data validation dashboard**:
   - Show persona completeness score
   - Highlight missing prompts/variables
   - Show cost estimates at a glance

---

## 6. Key Insights from Persona Data Reference

### Anthropic API Migration

- **All 3 personas now use Anthropic models** for chat/completion features
- **Embeddings remain on OpenAI** (Anthropic has no embeddings API)
- **Cost reduction**: Claude Sonnet is 10x cheaper than GPT-4 ($0.003 vs $0.030 per 1K input tokens)
- **Expected recommendations still valid** but savings will be lower due to cheaper base model

### Feature Distribution Patterns

- **Sam (4 features)**: Weighted heavily toward one primary feature (Customer Chat 70%)
- **Alex (5 features)**: More balanced distribution (40/25/15/15/5)
- **Jordan (6 features)**: Enterprise complexity with many specialized features

### Anti-Pattern Coverage

All 5 recommendation rules are triggered:
1. **Model downgrade**: All personas use claude-sonnet for tasks that produce < 500 tokens
2. **Duplicate caching**: Sam 30%, Alex 25%, Jordan 35%+30%
3. **Cheaper embeddings**: Sam and Alex use text-embedding-3-large for short queries
4. **Prompt optimization**: All personas have bloated system prompts (500-3000+ tokens)
5. **Rate limit waste**: Alex (4K/day) and Jordan (20K/day) will naturally hit rate limits

### Variable Usage Patterns

- **Faker** for realistic names: `{"method": "name"}`
- **Random choice** for constrained options: model names, categories, status values
- **Random int/float** for numeric data: order IDs, claim amounts, prices
- **No sequential or uuid** in starter personas (but supported by engine)

---

## 7. Success Criteria

### Population Complete

- [ ] All 3 personas created in Django Admin
- [ ] Sam has 4 features, Alex has 5, Jordan has 6
- [ ] Total prompts: Sam ~29, Alex ~18, Jordan ~21
- [ ] Total variables: Sam ~8, Alex ~15, Jordan ~32
- [ ] All feature weights sum to 100
- [ ] Cost estimates match expected ranges

### Simulations Complete

- [ ] All 3 simulations run to completion without errors
- [ ] Data appears in preto-web dashboard
- [ ] Feature breakdowns match configured weights
- [ ] Duplicate injection rates match configuration
- [ ] Error injection matches configuration

### Recommendations Verified

- [ ] Sam triggers 4 of 5 recommendation rules
- [ ] Alex triggers 5 of 5 recommendation rules
- [ ] Jordan triggers 5 of 5 recommendation rules
- [ ] Recommendations visible in preto-web UI
- [ ] Estimated savings make sense given Anthropic pricing

---

## 8. Timeline Summary

| Phase | Tasks | Estimated Time |
|---|---|---|
| **Prerequisites** | Workspace setup, API keys | 15 min (already done via `make setup-workspaces`) |
| **Phase 1: Population** | Manual data entry for 3 personas | 2-3 hours |
| **Phase 2: Export** | Create fixtures for reproducibility | 30 min (optional) |
| **Phase 3: Validation** | Cost estimates, visual checks, queries | 30 min |
| **Phase 4: Simulations** | Run simulations, monitor progress | Variable (1-4 hours depending on request volume) |
| **Phase 5: Verification** | Verify recommendations | 15 min |
| **Total** | End-to-end persona setup and validation | **4-8 hours** |

**Note**: Start with Sam to learn the workflow, then do Alex, then Jordan. Take breaks between personas.

---

## 9. References

- **Persona Data Reference**: `/docs/preto-playground-persona-data-reference.md` (complete specifications)
- **Setup Guide**: `/docs/PERSONA_SETUP_GUIDE.md` (step-by-step checklist)
- **Admin Features**: `/docs/ADMIN_FEATURES.md` (Django Admin UI guide)
- **Implementation Plan**: `/.claude/plans/optimized-coalescing-squid.md` (full project plan)
- **Pricing Module**: `/simulations/engine/pricing.py` (cost estimation reference)

---

## 10. Appendix: Quick Reference Tables

### Persona Summary

| Persona | Slug | Features | Daily Requests | 7-Day Cost (Anthropic) | Recommendations |
|---|---|---|---|---|---|
| Sam — ChatBuddy | `sam-chatbuddy` | 4 | 350 | ~$12-25 | 4 of 5 |
| Alex — CodeReview AI | `alex-codereview` | 5 | 4,000 | ~$100-200 | 5 of 5 |
| Jordan — InsureBot | `jordan-insurebot` | 6 | 20,000 | ~$600-1,200 | 5 of 5 |

### Feature Count by Persona

| Persona | Anthropic Features | OpenAI Features | Total Features |
|---|---|---|---|
| Sam | 3 (chat) | 1 (embeddings) | 4 |
| Alex | 4 (chat) | 1 (embeddings) | 5 |
| Jordan | 6 (chat) | 0 (no embeddings) | 6 |

### Prompt/Variable Count by Persona

| Persona | Total Prompts | Duplicate Pool Prompts | Total Variables |
|---|---|---|---|
| Sam | ~29 | 5 (17%) | ~8 |
| Alex | ~18 | 5 (28%) | ~15 |
| Jordan | ~21 | 9 (43%) | ~32 |

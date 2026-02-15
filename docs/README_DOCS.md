# Documentation Index — preto-playground

**Purpose**: Guide to all documentation files in `/docs` directory

---

## Quick Start

**If you're setting up personas for the first time**:
1. Read: **PERSONA_DATA_USAGE_PLAN.md** (overview of approach)
2. Follow: **PERSONA_SETUP_GUIDE.md** (step-by-step checklist)
3. Reference: **preto-playground-persona-data-reference.md** (complete specifications)

---

## Document Descriptions

### 1. `preto-playground-persona-data-reference.md`

**Purpose**: Complete data specifications for 3 starter personas adapted for Anthropic API

**Contents**:
- API mapping notes (OpenAI → Anthropic)
- Anthropic pricing table
- Complete specifications for:
  - **Persona 1: Sam — ChatBuddy** (4 features, 350 req/day, ~$12-25 for 7 days)
  - **Persona 2: Alex — CodeReview AI** (5 features, 4000 req/day, ~$100-200 for 7 days)
  - **Persona 3: Jordan — InsureBot** (6 features, 20,000 req/day, ~$600-1,200 for 7 days)
- Cross-persona summary tables
- Variable types quick reference
- Workspace setup info
- Recommendation rule coverage matrix

**When to use**:
- As reference during manual data entry in Django Admin
- To understand persona design and anti-patterns
- To look up specific prompt templates or variables
- To verify expected recommendations

**Format**: Markdown with tables and JSON code blocks

**Created**: February 16, 2026

---

### 2. `PERSONA_SETUP_GUIDE.md`

**Purpose**: Step-by-step checklist for creating the 3 starter personas in Django Admin

**Contents**:
- Prerequisites checklist
- Quick start overview
- Detailed walkthrough for each persona:
  - Sam — ChatBuddy (45 min)
  - Alex — CodeReview AI (60 min)
  - Jordan — InsureBot (75 min)
- Data entry instructions for:
  - Persona metadata (identity, context, workspace config, traffic profile, auth, user simulation, error injection, recommendations)
  - Features (provider, model, weight, streaming, temperature, system prompt, duplicate config, anti-patterns)
  - Prompt templates (content, is_duplicate_pool)
  - Variables (name, type, config)
- Verification checklist for each persona
- Tips for faster data entry
- Troubleshooting guide
- Variable types quick reference table

**When to use**:
- During manual data entry into Django Admin
- As a checklist to track progress (2-3 hours total)
- To copy-paste JSON configs directly into admin forms
- When troubleshooting validation errors

**Format**: Markdown with step-by-step sections, checklists, and tables

**Created**: February 16, 2026

---

### 3. `PERSONA_DATA_USAGE_PLAN.md`

**Purpose**: High-level implementation plan for using persona data reference to populate preto-playground

**Contents**:
- Data source analysis (what we have, what we need to do)
- Three implementation approaches:
  - **Option A**: Manual data entry (current plan, 2-3 hours)
  - **Option B**: Management command (future enhancement, 4-6 hours)
  - **Option C**: Django fixtures (1-2 hours after manual entry)
- Recommended 5-phase workflow:
  - Phase 1: Initial population (manual entry, 2-3 hours)
  - Phase 2: Export for reproducibility (fixtures, 30 min, optional)
  - Phase 3: Validation (cost estimates, queries, 30 min)
  - Phase 4: Simulation execution (variable time, 1-4 hours)
  - Phase 5: Recommendation verification (15 min)
- Data quality checks (before and after simulations)
- Next steps (immediate and future enhancements)
- Key insights from persona data reference:
  - Anthropic API migration notes
  - Feature distribution patterns
  - Anti-pattern coverage (all 5 rules)
  - Variable usage patterns
- Success criteria (population, simulations, recommendations)
- Timeline summary (4-8 hours end-to-end)
- Quick reference tables (persona summary, feature counts, prompt/variable counts)

**When to use**:
- Before starting data entry (to understand the overall approach)
- To decide between manual entry, management command, or fixtures
- To plan timeline and milestones
- To understand data quality checks and validation steps
- When considering future enhancements

**Format**: Markdown with structured sections, tables, and code examples

**Created**: February 16, 2026

---

### 4. `ADMIN_FEATURES.md`

**Purpose**: Documentation of Django Admin UI enhancements (Unfold integration, enhanced list displays, bulk actions)

**Contents**:
- Overview of Unfold Admin integration
- New features added:
  - Enhanced dashboard with statistics cards and recent activity
  - Personas admin improvements (updated_at, feature_count, date hierarchy, bulk actions)
  - Features admin improvements (updated_at, prompt_count, variable_count, filters)
  - Simulation runs admin improvements (status badges, progress bars, timing)
- How to use the admin interface
- Benefits of enhancements
- Performance features

**When to use**:
- To understand the Django Admin UI capabilities
- When learning how to navigate the admin interface
- To see what data is displayed in list views
- When using bulk actions (activate/deactivate)

**Format**: Markdown with feature descriptions and usage instructions

**Created**: During Unfold integration (earlier in project)

---

## Workflow Diagram

```
START
  |
  ├─> Read PERSONA_DATA_USAGE_PLAN.md
  |     (Understand approach, timeline, success criteria)
  |
  ├─> Follow PERSONA_SETUP_GUIDE.md
  |     (Step-by-step data entry into Django Admin)
  |     |
  |     └─> Reference preto-playground-persona-data-reference.md
  |           (Copy-paste JSON configs, verify specifications)
  |
  ├─> Validation
  |     (Cost estimates, database queries, visual inspection)
  |
  ├─> Run Simulations
  |     (Execute management commands, monitor progress)
  |
  └─> Verify Recommendations
        (Check that expected rules triggered)
```

---

## File Relationships

```
preto-playground-persona-data-reference.md
    ↓ (provides specifications)
PERSONA_SETUP_GUIDE.md
    ↓ (step-by-step implementation)
Django Admin
    ↓ (populated personas/features)
PERSONA_DATA_USAGE_PLAN.md
    ↓ (validation & next steps)
Simulations & Recommendations
```

---

## Estimated Time Investment

| Task | Document | Time |
|---|---|---|
| **Planning** | PERSONA_DATA_USAGE_PLAN.md | 15 min (read) |
| **Data Entry** | PERSONA_SETUP_GUIDE.md + reference | 2-3 hours |
| **Validation** | PERSONA_DATA_USAGE_PLAN.md (Phase 3) | 30 min |
| **Simulations** | PERSONA_DATA_USAGE_PLAN.md (Phase 4) | 1-4 hours |
| **Verification** | PERSONA_DATA_USAGE_PLAN.md (Phase 5) | 15 min |
| **Total** | | **4-8 hours** |

---

## Key Takeaways

1. **preto-playground-persona-data-reference.md is the source of truth** for all persona specifications (adapted for Anthropic API)

2. **PERSONA_SETUP_GUIDE.md is your checklist** for manual data entry (copy-paste JSON directly from reference)

3. **PERSONA_DATA_USAGE_PLAN.md is your roadmap** for the complete workflow (population → validation → simulation → verification)

4. **ADMIN_FEATURES.md helps you navigate** the Django Admin UI (Unfold enhancements, bulk actions, status badges)

5. **Start with Sam** (smallest persona, 4 features, 45 min) to learn the workflow before attempting Alex or Jordan

6. **All personas now use Anthropic models** for chat/completion (10x cheaper than OpenAI GPT-4), but embeddings remain on OpenAI

7. **All 5 recommendation rules are covered** across the 3 personas (model downgrade, duplicate caching, cheaper embeddings, prompt optimization, rate limit waste)

---

## Next Steps

1. **Prerequisites**:
   - [ ] Run `make setup-workspaces` to create test workspaces
   - [ ] Store API keys in `.env` file
   - [ ] Ensure Django admin running at `http://localhost:8001/admin/`

2. **Start Data Entry**:
   - [ ] Open PERSONA_SETUP_GUIDE.md as checklist
   - [ ] Open preto-playground-persona-data-reference.md in split screen
   - [ ] Create Sam — ChatBuddy (45 min)
   - [ ] Create Alex — CodeReview AI (60 min)
   - [ ] Create Jordan — InsureBot (75 min)

3. **Validation & Execution**:
   - [ ] Run cost estimates for all 3 personas
   - [ ] Create simulation runs in Django Admin
   - [ ] Execute simulations
   - [ ] Verify recommendations

4. **Future Enhancements** (optional):
   - [ ] Export to fixtures for reproducibility
   - [ ] Build management command for bulk import
   - [ ] Add Django Admin improvements (clone persona, export to JSON)

---

## Troubleshooting

**Q: Where do I start?**
A: Read PERSONA_DATA_USAGE_PLAN.md first (15 min) to understand the approach, then follow PERSONA_SETUP_GUIDE.md step-by-step.

**Q: Can I skip manual data entry and use a script instead?**
A: Not in Phase 3 (current plan). Manual entry is the only option now. Management command for bulk import is a future enhancement (Option B in usage plan).

**Q: How do I know if I entered the data correctly?**
A: Run validation checks in PERSONA_DATA_USAGE_PLAN.md Phase 3:
- Cost estimates should match expected ranges
- Feature weights should sum to 100
- Database queries should return expected counts

**Q: What if I make a mistake during data entry?**
A: Django Admin allows editing. Just re-open the persona/feature and fix the error. If you want to start over, delete the persona and re-create it.

**Q: Can I export the data after manual entry?**
A: Yes, use Django fixtures (see PERSONA_DATA_USAGE_PLAN.md Phase 2):
```bash
python manage.py dumpdata personas \
  --indent 2 \
  --output fixtures/starter_personas.json
```

**Q: How long do the simulations take to run?**
A: Variable, depends on request volume and concurrency:
- Sam (350 req/day × 7 = 2,450 requests): ~10-15 min
- Alex (4,000 req/day × 7 = 28,000 requests): ~1-2 hours
- Jordan (20,000 req/day × 7 = 140,000 requests): ~3-4 hours

---

## Document Maintenance

- **Owner**: Preto.ai engineering team
- **Last Updated**: February 16, 2026
- **Review Frequency**: After each major persona update or Anthropic API change
- **Version Control**: All docs in `/docs` directory are tracked in git

---

## Contributing

When adding new personas or updating existing ones:

1. **Update persona data reference** first (source of truth)
2. **Update setup guide** with new steps
3. **Update usage plan** if workflow changes
4. **Test the workflow** end-to-end before committing
5. **Update this index** if adding new documentation files

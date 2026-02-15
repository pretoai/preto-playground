# Testing the load_personas Management Command

**Purpose**: Verify that the `load_personas` command correctly parses and loads persona data.

---

## Quick Test

```bash
# 1. Dry run to validate parsing
make load-personas DRY_RUN=1

# Expected output:
# Parsing markdown...
# Parsing: Sam — ChatBuddy (sam-chatbuddy)
# Parsing: Alex — CodeReview AI (alex-codereview)
# Parsing: Jordan — InsureBot (jordan-insurebot)
#
# === Parsed Data Summary ===
# Sam — ChatBuddy (sam-chatbuddy)
#   Daily requests: 350
#   Features: 4
#   Total prompts: 29
#   Total variables: 8
#   Total weight: 100% ✓
# ...

# 2. Load for real
make load-personas

# Expected output:
# Creating persona: Sam — ChatBuddy
#   ✓ Created persona: sam-chatbuddy
#     ✓ Created feature: customer-chat (weight: 70%)
#       ✓ Created 10 prompts
#       ✓ Created 3 variables
#     ✓ Created feature: order-lookup (weight: 15%)
#       ✓ Created 6 prompts
#       ✓ Created 2 variables
#     ...
# === Load Complete ===
# Created:
#   3 personas
#   15 features
#   ~68 prompt templates
#   ~55 variables
```

---

## Detailed Verification

### 1. Check Database Counts

```bash
python manage.py shell
```

```python
from personas.models import Persona, Feature, PromptTemplate, Variable

# Should have 3 personas
Persona.objects.count()  # Expected: 3

# Sam should have 4 features
sam = Persona.objects.get(slug='sam-chatbuddy')
sam.features.count()  # Expected: 4

# Verify feature weights sum to 100
sum(f.weight for f in sam.features.all())  # Expected: 100

# Check prompt count for customer-chat feature
customer_chat = sam.features.get(tag='customer-chat')
customer_chat.prompts.count()  # Expected: 10
customer_chat.prompts.filter(is_duplicate_pool=True).count()  # Expected: 3

# Check variable count
customer_chat.variables.count()  # Expected: 3

# Alex should have 5 features
alex = Persona.objects.get(slug='alex-codereview')
alex.features.count()  # Expected: 5

# Jordan should have 6 features
jordan = Persona.objects.get(slug='jordan-insurebot')
jordan.features.count()  # Expected: 6
```

### 2. Verify JSON Fields

```python
# Check user_id_pool
sam.user_id_pool  # Expected: ["store_101", "store_102", ...]

# Check environment_distribution
sam.environment_distribution  # Expected: {"production": 90, "development": 10}

# Check error_injection
sam.error_injection  # Expected: {"rate_limit_429": {"per_day": 5, ...}, ...}

# Check expected_recommendations
len(sam.expected_recommendations)  # Expected: 4 (array of dicts)

# Check feature anti_patterns
customer_chat.anti_patterns  # Expected: ["Using claude-sonnet...", ...]
```

### 3. Verify Provider Configuration

```python
# Sam should have 3 Anthropic + 1 OpenAI
anthropic_features = sam.features.filter(provider='anthropic').count()  # Expected: 3
openai_features = sam.features.filter(provider='openai').count()  # Expected: 1

# Alex should have 4 Anthropic + 1 OpenAI
alex.features.filter(provider='anthropic').count()  # Expected: 4
alex.features.filter(provider='openai').count()  # Expected: 1

# Jordan should have 6 Anthropic (no embeddings)
jordan.features.filter(provider='anthropic').count()  # Expected: 6
jordan.features.filter(provider='openai').count()  # Expected: 0
```

### 4. Verify Variable Configurations

```python
# Check variable types and configs
for var in customer_chat.variables.all():
    print(f"{var.name}: {var.variable_type} -> {var.config}")

# Expected output:
# store_name: random_choice -> {"values": ["TechGear Pro", ...]}
# store_policies: random_choice -> {"values": ["Returns accepted...", ...]}
# order_id: random_int -> {"min": 10000, "max": 99999}
```

### 5. Check Django Admin UI

1. Open `http://localhost:8001/admin/personas/persona/`
2. Verify all 3 personas appear in list view
3. Check `updated_at`, `feature_count`, `is_active` columns
4. Open Sam's detail page:
   - [ ] All metadata fields populated
   - [ ] 4 features visible in inline section
   - [ ] Each feature has prompts and variables
5. Open Customer Chat feature detail:
   - [ ] System prompt populated
   - [ ] 10 prompts visible
   - [ ] 3 variables visible
   - [ ] `duplicate_enabled = True`
   - [ ] `duplicate_rate = 30`

---

## Testing Individual Personas

### Load Only Sam

```bash
make load-personas PERSONA=sam-chatbuddy
```

Expected:
- Only Sam is created
- 4 features created
- ~29 prompts created
- ~8 variables created

### Load Only Alex

```bash
make load-personas PERSONA=alex-codereview
```

Expected:
- Only Alex is created
- 5 features created
- ~18 prompts created
- ~15 variables created

### Load Only Jordan

```bash
make load-personas PERSONA=jordan-insurebot
```

Expected:
- Only Jordan is created
- 6 features created
- ~21 prompts created
- ~32 variables created

---

## Testing Reset Functionality

### Reset and Reload

```bash
# Load personas
make load-personas

# Verify they exist
python manage.py shell -c "from personas.models import Persona; print(Persona.objects.count())"
# Expected: 3

# Reset and reload
make load-personas RESET=1

# Verify still exist (replaced, not duplicated)
python manage.py shell -c "from personas.models import Persona; print(Persona.objects.count())"
# Expected: 3 (not 6)
```

### Idempotency Check

```bash
# Load twice without reset - should fail with IntegrityError (duplicate slug)
make load-personas
make load-personas  # Expected: IntegrityError

# Reset flag allows reload
make load-personas RESET=1  # Expected: Success
```

---

## Testing Error Handling

### Invalid Source File

```bash
python manage.py load_personas --source invalid.md
# Expected: CommandError: Source file not found: invalid.md
```

### Invalid Persona Slug

```bash
make load-personas PERSONA=invalid-slug
# Expected: No personas found (exits gracefully)
```

### Malformed Markdown

Test with a minimal markdown file to ensure parser is robust:

```bash
echo "# PERSONA 1: Test\n\n| **Slug** | \`test\` |" > /tmp/test.md
python manage.py load_personas --source /tmp/test.md --dry-run
# Expected: Parses but warns about missing fields
```

---

## Expected Counts (Full Load)

| Metric | Sam | Alex | Jordan | Total |
|---|---|---|---|---|
| Features | 4 | 5 | 6 | 15 |
| Prompts | ~29 | ~18 | ~21 | ~68 |
| Variables | ~8 | ~15 | ~32 | ~55 |
| Duplicate Pool Prompts | 5 | 5 | 9 | 19 |

**Note**: Exact counts may vary slightly if the markdown reference is updated.

---

## Troubleshooting

### "Invalid JSON for X"

**Problem**: JSON parsing failed for a field
**Debug**:
1. Check the markdown file for the specific field
2. Ensure JSON is valid (no trailing commas, proper quotes)
3. Run dry-run to see which field is failing

### "Feature weights must sum to 100"

**Problem**: Django model validation failed
**Debug**:
1. Check feature weights in markdown
2. Verify parser extracted all features correctly
3. Check dry-run output for weight summary

### "No personas found in markdown file"

**Problem**: Parser couldn't find persona sections
**Debug**:
1. Ensure markdown starts with `# PERSONA 1:`
2. Check that slug is in table format: `| **Slug** | \`slug-name\` |`
3. Try dry-run to see what's being parsed

### Prompts/Variables Not Created

**Problem**: Features created but prompts/variables missing
**Debug**:
1. Check markdown table format (must have header, separator, data rows)
2. Ensure tables come after the correct headers (`**Prompt Templates:**`, `**Variables:**`)
3. Check for "None" in variables section (correctly skips creation)

---

## Success Criteria

✅ All tests pass
✅ Dry-run shows correct counts
✅ Full load creates 3 personas, 15 features, ~68 prompts, ~55 variables
✅ Django Admin shows all data correctly
✅ Feature weights sum to 100 for each persona
✅ Cost estimates work: `make estimate PERSONA_SLUG=sam-chatbuddy DAYS=7`
✅ Can create simulation runs in Admin
✅ Can execute simulations: `make run RUN_ID=<id>`

---

## Next Steps After Successful Load

1. **Verify in Admin**: `make serve` → `http://localhost:8001/admin/`
2. **Estimate Costs**:
   ```bash
   make estimate PERSONA_SLUG=sam-chatbuddy DAYS=7
   make estimate PERSONA_SLUG=alex-codereview DAYS=7
   make estimate PERSONA_SLUG=jordan-insurebot DAYS=7
   ```
3. **Create Simulation Runs**: Django Admin → Simulations → Add simulation run
4. **Execute Simulations**:
   ```bash
   make run RUN_ID=1  # Sam
   make run RUN_ID=2  # Alex (more expensive)
   make run RUN_ID=3  # Jordan (most expensive)
   ```
5. **Verify Recommendations** (after engine runs):
   ```bash
   make verify RUN_ID=1
   make verify RUN_ID=2
   make verify RUN_ID=3
   ```

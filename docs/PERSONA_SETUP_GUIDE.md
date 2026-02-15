# Persona Setup Guide — Data Entry Workflow

**Purpose**: Step-by-step guide to creating the 3 starter personas (Sam, Alex, Jordan) in Django Admin using the data from `preto-playground-persona-data-reference.md`.

**Prerequisites**:
- Django admin running at `http://localhost:8001/admin/`
- Workspaces created via `make setup-workspaces`
- API keys stored in `.env` file

---

## Quick Start

Each persona requires:
1. Create Persona object (metadata, config, API keys)
2. Add Features (1 at a time, using inline editor)
3. Add Prompt Templates to each Feature (using inline editor)
4. Add Variables to each Feature (using inline editor)

**Time estimate**: 30-45 minutes per persona (total: 2-3 hours)

---

## Data Entry Checklist

### Before You Start

- [ ] Ensure `.env` has all required keys:
  - `PRETO_KEY_SAM`
  - `PRETO_KEY_ALEX`
  - `PRETO_KEY_JORDAN`
  - `ANTHROPIC_API_KEY`
  - `OPENAI_API_KEY`
- [ ] Open persona data reference: `/docs/preto-playground-persona-data-reference.md`
- [ ] Open Django admin: `http://localhost:8001/admin/`
- [ ] Log in as superuser

---

## PERSONA 1: SAM — ChatBuddy

### Step 1: Create Persona

Navigate to **Personas > Add Persona**

#### Identity Section
- **Name**: `Sam — ChatBuddy`
- **Slug**: `sam-chatbuddy` (auto-filled from name)
- **Description**: `Indie hacker running an AI customer support chatbot for e-commerce stores.`

#### Persona Context
- **Role**: `Indie Hacker / Solo Developer`
- **Company**: `ChatBuddy`
- **Industry**: `E-commerce SaaS`
- **Monthly AI Spend**: `$200–500`
- **Pain Point**: `LLM bill jumped from $80 to $340 with no visibility into why.`

#### Workspace Configuration
- **Plan**: `Free`
- **Prompt Logging**: ✅ Enabled

#### Traffic Profile
- **Daily Requests**: `350`
- **Default Days**: `7`

#### Authentication
- **Preto API Key**: `${PRETO_KEY_SAM}`
- **Anthropic API Key**: `${ANTHROPIC_API_KEY}`
- **OpenAI API Key**: `${OPENAI_API_KEY}`

#### User Simulation
- **User ID Pool** (JSON):
```json
["store_101", "store_102", "store_103", "store_104", "store_105"]
```

- **Environment Distribution** (JSON):
```json
{"production": 90, "development": 10}
```

#### Error Injection
- **Error Injection** (JSON):
```json
{
  "rate_limit_429": {"per_day": 5, "peak_hours_bias": true},
  "server_error_500": {"per_day": 2}
}
```

#### Expected Recommendations
- **Expected Recommendations** (JSON):
```json
[
  {"type": "model_downgrade", "trigger": "claude-sonnet requests with total_tokens < 500", "min_savings_monthly": 100},
  {"type": "duplicate_caching", "trigger": "repeated return policy and order status prompts", "min_savings_monthly": 30},
  {"type": "cheaper_embeddings", "trigger": "text-embedding-3-large for short queries", "min_savings_monthly": 10},
  {"type": "prompt_optimization", "trigger": "system prompts > 500 tokens with store policies", "min_savings_monthly": 20}
]
```

- **Is Active**: ✅ Enabled

**Click "Save and continue editing"** to add features inline.

---

### Step 2: Add Features (Sam)

#### Feature 1: Customer Chat

In the **Features** inline section, click **Add another Feature**:

- **Name**: `Customer Chat`
- **Tag**: `customer-chat`
- **Provider**: `anthropic`
- **Endpoint**: `/messages`
- **Model**: `claude-sonnet-4-5-20250929`
- **Weight**: `70`
- **Streaming**: ✅ Yes
- **Temperature**: `0.7`
- **Max Tokens**: `500`
- **System Prompt**:
```
You are a helpful customer support agent for an e-commerce store.
Answer questions about products, orders, and returns.
Be concise and friendly.

Store name: {{store_name}}

Store policies:
{{store_policies}}
```
- **Duplicate Enabled**: ✅ Yes
- **Duplicate Rate**: `30`
- **Anti-Patterns** (JSON):
```json
[
  "Using claude-sonnet for simple Q&A (should be claude-haiku)",
  "System prompt includes full store policies every time (bloated)",
  "30% duplicate messages that could be cached"
]
```
- **Is Active**: ✅ Enabled

**Save this feature, then add prompts and variables inline.**

##### Prompts for Customer Chat

Add 10 prompt templates (3 with `is_duplicate_pool=True`):

| Content | Is Duplicate Pool |
|---|---|
| `Where is my order #{{order_id}}?` | ❌ No |
| `What's your return policy?` | ✅ Yes |
| `Do you have this in blue?` | ❌ No |
| `How long does shipping take?` | ❌ No |
| `I want to cancel my order` | ❌ No |
| `Can I get a refund?` | ❌ No |
| `What are your business hours?` | ✅ Yes |
| `Is this item in stock?` | ❌ No |
| `What payment methods do you accept?` | ✅ Yes |
| `Can I change my shipping address?` | ❌ No |

##### Variables for Customer Chat

Add 3 variables:

| Name | Type | Config (JSON) |
|---|---|---|
| `store_name` | `random_choice` | `{"values": ["TechGear Pro", "FashionHub", "HomeStyle", "PetPals", "BookNest"]}` |
| `store_policies` | `random_choice` | `{"values": ["Returns accepted within 30 days. Free shipping on orders over $50. No refunds on sale items. Customer support available 9-5 EST Monday-Friday. Gift wrapping available for $5. International shipping to US, Canada, UK only. Standard shipping 5-7 business days. Express shipping 2-3 business days at additional cost.", "14-day return window. All sales final on clearance. Shipping calculated at checkout. Contact support@store.com for assistance."]}` |
| `order_id` | `random_int` | `{"min": 10000, "max": 99999}` |

---

#### Feature 2: Order Lookup

- **Name**: `Order Lookup`
- **Tag**: `order-lookup`
- **Provider**: `anthropic`
- **Endpoint**: `/messages`
- **Model**: `claude-sonnet-4-5-20250929`
- **Weight**: `15`
- **Streaming**: ❌ No
- **Temperature**: `0.0`
- **Max Tokens**: `100`
- **System Prompt**:
```
Extract the order number from the customer message. Return ONLY the order number, nothing else. If no order number is found, return "NOT_FOUND".
```
- **Duplicate Enabled**: ❌ No
- **Duplicate Rate**: `0`
- **Anti-Patterns** (JSON):
```json
["Using claude-sonnet for simple order number extraction (should be claude-haiku)", "Total tokens < 300 on most requests"]
```
- **Is Active**: ✅ Enabled

##### Prompts for Order Lookup

| Content | Is Duplicate Pool |
|---|---|
| `I need help with order {{order_id}}, it hasn't arrived yet` | ❌ No |
| `My order number is {{order_id}} and I want to return it` | ❌ No |
| `Can you check on #{{order_id}}? I placed it {{days_ago}} days ago` | ❌ No |
| `I got the wrong item in order {{order_id}}` | ❌ No |
| `Where's my package? Order {{order_id}}` | ❌ No |
| `I need to modify order #{{order_id}} please` | ❌ No |

##### Variables for Order Lookup

| Name | Type | Config (JSON) |
|---|---|---|
| `order_id` | `random_int` | `{"min": 10000, "max": 99999}` |
| `days_ago` | `random_int` | `{"min": 1, "max": 14}` |

---

#### Feature 3: Product Description

- **Name**: `Product Description`
- **Tag**: `product-desc`
- **Provider**: `anthropic`
- **Endpoint**: `/messages`
- **Model**: `claude-sonnet-4-5-20250929`
- **Weight**: `10`
- **Streaming**: ❌ No
- **Temperature**: `0.8`
- **Max Tokens**: `200`
- **System Prompt**:
```
Write a short, engaging product description for an e-commerce store. Keep it under 3 sentences. Be persuasive but honest.
```
- **Duplicate Enabled**: ❌ No
- **Duplicate Rate**: `0`
- **Anti-Patterns** (JSON):
```json
["Using claude-sonnet for short product descriptions (should be claude-haiku)", "Total tokens < 500 on most requests"]
```
- **Is Active**: ✅ Enabled

##### Prompts for Product Description

| Content | Is Duplicate Pool |
|---|---|
| `Product: {{product_name}}. Category: {{category}}. Price: ${{price}}` | ❌ No |
| `Write a description for: {{product_name}} ({{category}}, ${{price}})` | ❌ No |
| `Create a listing description for {{product_name}} in the {{category}} category` | ❌ No |

##### Variables for Product Description

| Name | Type | Config (JSON) |
|---|---|---|
| `product_name` | `random_choice` | `{"values": ["Wireless Bluetooth Earbuds", "Organic Cotton T-Shirt", "Stainless Steel Water Bottle", "LED Desk Lamp", "Yoga Mat Premium", "Portable Phone Charger", "Bamboo Cutting Board", "Noise-Cancelling Headphones"]}` |
| `category` | `random_choice` | `{"values": ["Electronics", "Clothing", "Home & Kitchen", "Sports", "Accessories"]}` |
| `price` | `random_float` | `{"min": 9.99, "max": 149.99, "decimals": 2}` |

---

#### Feature 4: Product Search (OpenAI Embeddings)

- **Name**: `Product Search`
- **Tag**: `product-search`
- **Provider**: `openai`
- **Endpoint**: `/embeddings`
- **Model**: `text-embedding-3-large`
- **Weight**: `5`
- **Streaming**: ❌ No
- **Duplicate Enabled**: ✅ Yes
- **Duplicate Rate**: `40`
- **Anti-Patterns** (JSON):
```json
["Using text-embedding-3-large for short product queries (should be text-embedding-3-small)"]
```
- **Is Active**: ✅ Enabled

##### Prompts for Product Search (Embedding Input Strings)

| Content | Is Duplicate Pool |
|---|---|
| `blue wireless headphones noise cancelling` | ✅ Yes |
| `men's running shoes size 10` | ✅ Yes |
| `organic dog food grain free` | ❌ No |
| `laptop stand adjustable height` | ❌ No |
| `wireless mouse ergonomic` | ❌ No |
| `USB-C hub multiport adapter` | ❌ No |
| `yoga mat non-slip thick` | ❌ No |
| `portable phone charger 20000mah` | ❌ No |
| `stainless steel water bottle insulated` | ❌ No |
| `LED desk lamp dimmable` | ❌ No |

##### Variables for Product Search

**None** (embeddings use static strings, no variables needed)

---

### Sam — Verification

After adding all 4 features:

- [ ] Verify feature weights sum to 100: 70 + 15 + 10 + 5 = ✅ 100
- [ ] Verify 3 features use `anthropic` provider
- [ ] Verify 1 feature uses `openai` provider (product-search)
- [ ] Save persona

---

## PERSONA 2: ALEX — CodeReview AI

### Step 1: Create Persona

Navigate to **Personas > Add Persona**

#### Identity Section
- **Name**: `Alex — CodeReview AI`
- **Slug**: `alex-codereview`
- **Description**: `CTO at a Series A startup building an AI-powered code review platform. 50 engineers, $15K/month LLM spend growing fast.`

#### Persona Context
- **Role**: `CTO`
- **Company**: `CodeReview AI`
- **Industry**: `Developer Tools SaaS`
- **Monthly AI Spend**: `$10,000–20,000`
- **Pain Point**: `LLM costs growing 40% month-over-month. Board wants cost controls.`

#### Workspace Configuration
- **Plan**: `Pro`
- **Prompt Logging**: ✅ Enabled

#### Traffic Profile
- **Daily Requests**: `4000`
- **Default Days**: `7`

#### Authentication
- **Preto API Key**: `${PRETO_KEY_ALEX}`
- **Anthropic API Key**: `${ANTHROPIC_API_KEY}`
- **OpenAI API Key**: `${OPENAI_API_KEY}`

#### User Simulation
- **User ID Pool** (JSON):
```json
["dev_001", "dev_002", "dev_003", "dev_004", "dev_005", "dev_006", "dev_007", "dev_008", "dev_009", "dev_010", "dev_011", "dev_012", "dev_013", "dev_014", "dev_015"]
```

- **Environment Distribution** (JSON):
```json
{"production": 80, "staging": 15, "development": 5}
```

#### Error Injection
- **Error Injection** (JSON):
```json
{
  "rate_limit_429": {"per_day": 15, "peak_hours_bias": true},
  "server_error_500": {"per_day": 5}
}
```

#### Expected Recommendations
- **Expected Recommendations** (JSON):
```json
[
  {"type": "model_downgrade", "trigger": "claude-sonnet requests for simple summaries with total_tokens < 500", "min_savings_monthly": 500},
  {"type": "duplicate_caching", "trigger": "repeated commit classification prompts", "min_savings_monthly": 100},
  {"type": "cheaper_embeddings", "trigger": "text-embedding-3-large for short code snippets", "min_savings_monthly": 50},
  {"type": "prompt_optimization", "trigger": "code-review system prompt is bloated with full style guide", "min_savings_monthly": 200},
  {"type": "rate_limit_waste", "trigger": "429 errors from burst sending during peak hours", "min_savings_monthly": 75}
]
```

- **Is Active**: ✅ Enabled

**Click "Save and continue editing"**

---

### Step 2: Add Features (Alex)

**Note**: Alex has 5 features. Add them one at a time with prompts and variables inline.

#### Feature 1: PR Code Review

- **Name**: `PR Code Review`
- **Tag**: `pr-review`
- **Provider**: `anthropic`
- **Endpoint**: `/messages`
- **Model**: `claude-sonnet-4-5-20250929`
- **Weight**: `40`
- **Streaming**: ✅ Yes
- **Temperature**: `0.3`
- **Max Tokens**: `1000`
- **System Prompt**:
```
You are a senior code reviewer for a tech startup. Review the following pull request diff.

Company coding standards:
- All functions must have docstrings
- No magic numbers — use named constants
- Error handling required for all external calls
- Type hints required for all function signatures
- Maximum function length: 50 lines
- Maximum file length: 500 lines
- Use descriptive variable names (no single letters except loop counters)
- All API endpoints must have input validation
- Database queries must use parameterized statements
- Logging required for all error paths
- Unit test coverage minimum: 80%
- No commented-out code in production
- Import ordering: stdlib, third-party, local
- Maximum cyclomatic complexity: 10
- All public methods must have type annotations

Provide specific, actionable feedback. Reference line numbers. Be constructive.
```
- **Duplicate Enabled**: ❌ No
- **Duplicate Rate**: `0`
- **Anti-Patterns** (JSON):
```json
[
  "System prompt includes full company style guide (bloated — 2000+ input tokens)",
  "Using claude-sonnet for straightforward reviews that produce < 500 total tokens"
]
```
- **Is Active**: ✅ Enabled

##### Prompts for PR Code Review

| Content | Is Duplicate Pool |
|---|---|
| `Review this diff:\n\nFile: {{filename}}\nLanguage: {{language}}\n\n\`\`\`\n{{diff_content}}\n\`\`\`\n\nPR Title: {{pr_title}}\nAuthor: {{author}}` | ❌ No |
| `Code review needed for {{pr_title}}:\n\nChanged files: {{filename}}\nLines added: {{lines_added}}\nLines removed: {{lines_removed}}\n\nDiff:\n\`\`\`{{language}}\n{{diff_content}}\n\`\`\`` | ❌ No |

##### Variables for PR Code Review

| Name | Type | Config (JSON) |
|---|---|---|
| `filename` | `random_choice` | `{"values": ["src/auth/login.py", "api/routes/users.ts", "lib/database/pool.go", "services/payment/stripe.js", "core/cache/redis.py", "handlers/webhook.ts"]}` |
| `language` | `random_choice` | `{"values": ["python", "typescript", "go", "javascript"]}` |
| `diff_content` | `random_choice` | `{"values": ["def login(username, password):\n    user = db.query(f'SELECT * FROM users WHERE name={username}')\n    if user and user.password == password:\n        return create_token(user)\n    return None", "async function getUser(id) {\n  const result = await fetch('/api/users/' + id)\n  const data = await result.json()\n  return data\n}", "func (s *Server) HandleRequest(w http.ResponseWriter, r *http.Request) {\n    body, _ := ioutil.ReadAll(r.Body)\n    var req Request\n    json.Unmarshal(body, &req)\n    result := s.process(req)\n    json.NewEncoder(w).Encode(result)\n}"]}` |
| `pr_title` | `random_choice` | `{"values": ["Fix login timeout bug", "Add user preferences API", "Refactor database connection pool", "Update dependencies to latest versions", "Fix null pointer in auth flow", "Add rate limiting to public endpoints", "Migrate from REST to GraphQL", "Implement caching layer for search"]}` |
| `author` | `faker` | `{"method": "name"}` |
| `lines_added` | `random_int` | `{"min": 3, "max": 250}` |
| `lines_removed` | `random_int` | `{"min": 0, "max": 80}` |

---

#### Feature 2: PR Summary

- **Name**: `PR Summary`
- **Tag**: `pr-summary`
- **Provider**: `anthropic`
- **Endpoint**: `/messages`
- **Model**: `claude-sonnet-4-5-20250929`
- **Weight**: `25`
- **Streaming**: ❌ No
- **Temperature**: `0.3`
- **Max Tokens**: `200`
- **System Prompt**:
```
Summarize this pull request in one concise paragraph. Include: what changed, why, and any notable risks.
```
- **Duplicate Enabled**: ❌ No
- **Duplicate Rate**: `0`
- **Anti-Patterns** (JSON):
```json
["Using claude-sonnet for simple summaries (should be claude-haiku)", "Total tokens < 250 on most requests"]
```
- **Is Active**: ✅ Enabled

##### Prompts for PR Summary

| Content | Is Duplicate Pool |
|---|---|
| `Title: {{pr_title}}. Files changed: {{files_changed}}. Lines added: {{lines_added}}. Lines removed: {{lines_removed}}.` | ❌ No |
| `Summarize PR "{{pr_title}}": {{files_changed}} modified, +{{lines_added}}/-{{lines_removed}} lines.` | ❌ No |

##### Variables for PR Summary

| Name | Type | Config (JSON) |
|---|---|---|
| `pr_title` | `random_choice` | `{"values": ["Fix login timeout bug", "Add user preferences API", "Refactor database connection pool", "Update dependencies to latest versions", "Fix null pointer in auth flow", "Add rate limiting to public endpoints", "Migrate from REST to GraphQL", "Implement caching layer for search"]}` |
| `files_changed` | `random_choice` | `{"values": ["auth.js, session.js", "api/routes.py, api/models.py", "db/pool.go, db/config.go", "payment/stripe.ts, payment/types.ts", "cache/redis.py, cache/config.py"]}` |
| `lines_added` | `random_int` | `{"min": 3, "max": 250}` |
| `lines_removed` | `random_int` | `{"min": 0, "max": 80}` |

---

#### Feature 3: Documentation Generation

- **Name**: `Documentation Generation`
- **Tag**: `doc-gen`
- **Provider**: `anthropic`
- **Endpoint**: `/messages`
- **Model**: `claude-sonnet-4-5-20250929`
- **Weight**: `15`
- **Streaming**: ✅ Yes
- **Temperature**: `0.5`
- **Max Tokens**: `800`
- **System Prompt**:
```
Generate clear, concise API documentation for the following code. Include: function signature, parameters, return value, exceptions, and a usage example.
```
- **Duplicate Enabled**: ❌ No
- **Duplicate Rate**: `0`
- **Anti-Patterns** (JSON):
```json
["Using claude-sonnet for API documentation that could use claude-haiku"]
```
- **Is Active**: ✅ Enabled

##### Prompts for Documentation Generation

| Content | Is Duplicate Pool |
|---|---|
| `Document this function:\n\n\`\`\`{{language}}\n{{code_snippet}}\n\`\`\`` | ❌ No |
| `Generate API docs for:\n\nModule: {{module_name}}\nLanguage: {{language}}\n\n\`\`\`\n{{code_snippet}}\n\`\`\`` | ❌ No |

##### Variables for Documentation Generation

| Name | Type | Config (JSON) |
|---|---|---|
| `language` | `random_choice` | `{"values": ["python", "typescript", "go"]}` |
| `module_name` | `random_choice` | `{"values": ["auth", "payments", "users", "notifications", "search", "analytics"]}` |
| `code_snippet` | `random_choice` | `{"values": ["def authenticate(username: str, password: str, mfa_code: Optional[str] = None) -> AuthResult:\n    user = UserRepository.find_by_username(username)\n    if not user or not verify_password(password, user.hashed_password):\n        raise AuthenticationError('Invalid credentials')\n    if user.mfa_enabled and not verify_mfa(mfa_code, user.mfa_secret):\n        raise MFARequiredError()\n    return AuthResult(token=generate_jwt(user), expires_in=3600)", "async function processPayment(amount: number, currency: string, customerId: string): Promise<PaymentResult> {\n  const customer = await getCustomer(customerId)\n  const charge = await stripe.charges.create({ amount, currency, customer: customer.stripeId })\n  await saveTransaction(charge)\n  return { success: true, transactionId: charge.id }\n}", "func (s *SearchService) Query(ctx context.Context, query string, limit int) ([]Result, error) {\n    embedding, err := s.embedder.Encode(query)\n    if err != nil { return nil, fmt.Errorf('encode: %w', err) }\n    results, err := s.vectorDB.Search(ctx, embedding, limit)\n    if err != nil { return nil, fmt.Errorf('search: %w', err) }\n    return results, nil\n}"]}` |

---

#### Feature 4: Commit Classification

- **Name**: `Commit Classification`
- **Tag**: `commit-classify`
- **Provider**: `anthropic`
- **Endpoint**: `/messages`
- **Model**: `claude-sonnet-4-5-20250929`
- **Weight**: `15`
- **Streaming**: ❌ No
- **Temperature**: `0.0`
- **Max Tokens**: `50`
- **System Prompt**:
```
Classify this git commit message into exactly ONE category. Return ONLY the category name, nothing else.

Categories: bugfix, feature, refactor, docs, test, chore, performance, security
```
- **Duplicate Enabled**: ✅ Yes
- **Duplicate Rate**: `25`
- **Anti-Patterns** (JSON):
```json
["Using claude-sonnet for simple classification (should be claude-haiku)", "Max tokens 50 — trivially simple task on expensive model"]
```
- **Is Active**: ✅ Enabled

##### Prompts for Commit Classification

| Content | Is Duplicate Pool |
|---|---|
| `{{commit_message}}` | ❌ No |
| `fix: resolve race condition in session handler` | ✅ Yes |
| `chore: update npm dependencies` | ✅ Yes |
| `docs: update README with new API endpoints` | ✅ Yes |

##### Variables for Commit Classification

| Name | Type | Config (JSON) |
|---|---|---|
| `commit_message` | `random_choice` | `{"values": ["feat: add OAuth2 login flow", "fix: handle null user in profile page", "refactor: extract validation logic to middleware", "perf: add Redis caching for user sessions", "test: add integration tests for payment flow", "chore: upgrade TypeScript to 5.3", "security: patch XSS vulnerability in comments", "docs: add JSDoc to all public functions", "fix: prevent double-submit on checkout", "feat: implement webhook retry with exponential backoff"]}` |

---

#### Feature 5: Code Search (OpenAI Embeddings)

- **Name**: `Code Search`
- **Tag**: `code-search`
- **Provider**: `openai`
- **Endpoint**: `/embeddings`
- **Model**: `text-embedding-3-large`
- **Weight**: `5`
- **Streaming**: ❌ No
- **Duplicate Enabled**: ✅ Yes
- **Duplicate Rate**: `20`
- **Anti-Patterns** (JSON):
```json
["Using text-embedding-3-large for short code search queries (should be text-embedding-3-small)"]
```
- **Is Active**: ✅ Enabled

##### Prompts for Code Search

| Content | Is Duplicate Pool |
|---|---|
| `authentication middleware express` | ✅ Yes |
| `database connection pooling golang` | ✅ Yes |
| `rate limiting implementation` | ❌ No |
| `stripe payment webhook handler` | ❌ No |
| `JWT token validation and refresh` | ❌ No |
| `error handling middleware pattern` | ❌ No |
| `Redis caching layer implementation` | ❌ No |
| `GraphQL resolver pagination` | ❌ No |

##### Variables for Code Search

**None**

---

### Alex — Verification

After adding all 5 features:

- [ ] Verify feature weights sum to 100: 40 + 25 + 15 + 15 + 5 = ✅ 100
- [ ] Verify 4 features use `anthropic` provider
- [ ] Verify 1 feature uses `openai` provider (code-search)
- [ ] Save persona

---

## PERSONA 3: JORDAN — InsureBot

### Step 1: Create Persona

Navigate to **Personas > Add Persona**

#### Identity Section
- **Name**: `Jordan — InsureBot`
- **Slug**: `jordan-insurebot`
- **Description**: `FinOps Manager at a mid-size insurance company. 6 AI-powered features across claims processing, policy Q&A, and fraud detection. $150K+/month LLM spend across 8 teams.`

#### Persona Context
- **Role**: `FinOps Manager`
- **Company**: `InsureBot`
- **Industry**: `Insurance / InsurTech`
- **Monthly AI Spend**: `$100,000–200,000`
- **Pain Point**: `LLM costs growing 50% QoQ with no visibility. CFO wants cost attribution by team.`

#### Workspace Configuration
- **Plan**: `Business`
- **Prompt Logging**: ✅ Enabled

#### Traffic Profile
- **Daily Requests**: `20000`
- **Default Days**: `7`

#### Authentication
- **Preto API Key**: `${PRETO_KEY_JORDAN}`
- **Anthropic API Key**: `${ANTHROPIC_API_KEY}`
- **OpenAI API Key**: `${OPENAI_API_KEY}`

#### User Simulation
- **User ID Pool** (JSON):
```json
["agent_001", "agent_002", "agent_003", "agent_004", "agent_005", "agent_006", "agent_007", "agent_008", "agent_009", "agent_010", "agent_011", "agent_012", "agent_013", "agent_014", "agent_015", "agent_016", "agent_017", "agent_018", "agent_019", "agent_020", "agent_021", "agent_022", "agent_023", "agent_024", "agent_025"]
```

- **Environment Distribution** (JSON):
```json
{"production": 85, "staging": 10, "development": 5}
```

#### Error Injection
- **Error Injection** (JSON):
```json
{
  "rate_limit_429": {"per_day": 50, "peak_hours_bias": true},
  "server_error_500": {"per_day": 10}
}
```

#### Expected Recommendations
- **Expected Recommendations** (JSON):
```json
[
  {"type": "model_downgrade", "trigger": "claude-sonnet for claims classification with < 500 tokens", "min_savings_monthly": 2000},
  {"type": "duplicate_caching", "trigger": "repeated policy Q&A questions", "min_savings_monthly": 500},
  {"type": "cheaper_embeddings", "trigger": "text-embedding-3-large for short claim descriptions", "min_savings_monthly": 200},
  {"type": "prompt_optimization", "trigger": "claims-triage system prompt includes full policy manual", "min_savings_monthly": 1000},
  {"type": "rate_limit_waste", "trigger": "50+ rate limit errors per day from burst traffic", "min_savings_monthly": 300}
]
```

- **Is Active**: ✅ Enabled

**Click "Save and continue editing"**

---

### Step 2: Add Features (Jordan)

**Note**: Jordan has 6 features — the most complex persona.

#### Feature 1: Claims Triage

- **Name**: `Claims Triage`
- **Tag**: `claims-triage`
- **Provider**: `anthropic`
- **Endpoint**: `/messages`
- **Model**: `claude-sonnet-4-5-20250929`
- **Weight**: `30`
- **Streaming**: ✅ Yes
- **Temperature**: `0.2`
- **Max Tokens**: `500`
- **System Prompt**:
```
You are an insurance claims triage agent. Analyze the following claim and provide:
1. Severity (Low/Medium/High/Critical)
2. Category (Auto/Home/Health/Life/Business)
3. Recommended action (Auto-approve/Manual review/Investigation/Deny)
4. Brief reasoning (1-2 sentences)

Claims Processing Guidelines:
- Auto claims under $5,000 with clear liability: Auto-approve
- Home claims require adjuster visit if over $10,000
- Health claims must be cross-referenced with policy coverage
- Life claims always require manual review
- Business claims over $50,000 require senior adjuster
- Fraud indicators: multiple claims in 30 days, inconsistent descriptions, claims filed immediately after policy change
- Weather-related claims in declared disaster areas: expedite processing
- Third-party liability claims: require police report
- Rental car coverage: verify policy endorsement exists
- Diminished value claims: only valid in certain states
- Subrogation potential: flag for recovery team
- Total loss threshold: repair cost > 75% of vehicle value
```
- **Duplicate Enabled**: ❌ No
- **Duplicate Rate**: `0`
- **Anti-Patterns** (JSON):
```json
[
  "System prompt includes full claims processing manual (bloated — 3000+ input tokens)",
  "Using claude-sonnet for triage that could use claude-haiku",
  "Most responses are < 200 tokens"
]
```
- **Is Active**: ✅ Enabled

##### Prompts for Claims Triage

| Content | Is Duplicate Pool |
|---|---|
| `Claim #{{claim_id}}: {{claimant_name}} filed a {{claim_type}} claim for ${{claim_amount}}. Description: {{claim_description}}. Policy: {{policy_number}}, active since {{policy_start}}.` | ❌ No |
| `New claim submission:\nID: {{claim_id}}\nType: {{claim_type}}\nAmount: ${{claim_amount}}\nDescription: {{claim_description}}\nPolicy holder: {{claimant_name}}\nPolicy: {{policy_number}}` | ❌ No |

##### Variables for Claims Triage

| Name | Type | Config (JSON) |
|---|---|---|
| `claim_id` | `random_int` | `{"min": 100000, "max": 999999}` |
| `claimant_name` | `faker` | `{"method": "name"}` |
| `claim_type` | `random_choice` | `{"values": ["auto collision", "auto theft", "home fire", "home water damage", "home burglary", "health emergency", "health prescription", "business liability", "business property"]}` |
| `claim_amount` | `random_float` | `{"min": 500.00, "max": 150000.00, "decimals": 2}` |
| `claim_description` | `random_choice` | `{"values": ["Rear-ended at intersection, bumper and trunk damage. Other driver admitted fault. Police report filed.", "Kitchen fire from unattended stove. Smoke damage to entire first floor. Fire department responded.", "Water heater burst, flooding basement. Carpeting, drywall, and stored items destroyed.", "Vehicle stolen from parking garage overnight. Security footage requested.", "Slip and fall at business premises. Customer claims back injury. Medical bills submitted.", "Windshield cracked by road debris on highway. No other damage.", "Roof damage from hailstorm on March 15. Multiple shingles missing. Neighbor also filing claim.", "Fender bender in parking lot. Minor scratches, no injuries. Other party disputing fault."]}` |
| `policy_number` | `random_choice` | `{"values": ["POL-2024-001234", "POL-2024-005678", "POL-2023-009012", "POL-2024-003456", "POL-2023-007890"]}` |
| `policy_start` | `random_choice` | `{"values": ["2023-01-15", "2023-06-01", "2024-01-01", "2024-03-15", "2022-09-01"]}` |

---

**Continue with Features 2-6 for Jordan...**

**Due to space constraints, see `/docs/preto-playground-persona-data-reference.md` for complete specifications of:**
- Feature 2: Policy Q&A (weight 25%)
- Feature 3: Document Extraction (weight 15%)
- Feature 4: Email Draft (weight 10%)
- Feature 5: Fraud Detection (weight 10%)
- Feature 6: Claims Classification (weight 10%)

**Verification**: Weights sum to 100: 30 + 25 + 15 + 10 + 10 + 10 = ✅ 100

---

## Final Verification Checklist

After all 3 personas are created:

### Sam — ChatBuddy
- [ ] 4 features created
- [ ] Feature weights: 70 + 15 + 10 + 5 = 100
- [ ] 3 features use Anthropic, 1 uses OpenAI (product-search embeddings)
- [ ] Customer Chat has 10 prompts (3 marked as duplicate pool)
- [ ] Customer Chat has 30% duplicate rate
- [ ] All variables have valid JSON config
- [ ] Is Active = True

### Alex — CodeReview AI
- [ ] 5 features created
- [ ] Feature weights: 40 + 25 + 15 + 15 + 5 = 100
- [ ] 4 features use Anthropic, 1 uses OpenAI (code-search embeddings)
- [ ] Commit Classification has 25% duplicate rate
- [ ] PR Review has bloated system prompt (triggers prompt optimization)
- [ ] All variables have valid JSON config
- [ ] Is Active = True

### Jordan — InsureBot
- [ ] 6 features created
- [ ] Feature weights: 30 + 25 + 15 + 10 + 10 + 10 = 100
- [ ] All 6 features use Anthropic (no embeddings)
- [ ] Claims Triage has bloated system prompt (triggers prompt optimization)
- [ ] Policy Q&A has 35% duplicate rate
- [ ] Claims Classify has 30% duplicate rate
- [ ] All variables have valid JSON config
- [ ] Is Active = True

---

## Next Steps After Data Entry

1. **Estimate Costs**:
   ```bash
   python manage.py estimate_cost sam-chatbuddy --days 7
   python manage.py estimate_cost alex-codereview --days 7
   python manage.py estimate_cost jordan-insurebot --days 7
   ```

2. **Create Simulation Runs**:
   - Navigate to **Simulation Runs > Add Simulation Run**
   - Select persona
   - Set days = 7, concurrency = 10
   - Save

3. **Execute Simulations**:
   ```bash
   python manage.py run_simulation <sam_run_id>
   python manage.py run_simulation <alex_run_id>
   python manage.py run_simulation <jordan_run_id>
   ```

4. **Verify Recommendations** (after recommendation engine runs):
   ```bash
   python manage.py verify_recommendations <sam_run_id>
   python manage.py verify_recommendations <alex_run_id>
   python manage.py verify_recommendations <jordan_run_id>
   ```

---

## Tips for Faster Data Entry

1. **Copy-paste JSON directly** from the persona data reference document into Django Admin fields
2. **Use browser autofill** for repeated values (model names, endpoints)
3. **Work in "Save and continue editing" mode** to avoid losing progress
4. **Start with Sam** (smallest persona, 4 features) to learn the workflow
5. **Take breaks** between personas — 30-45 min each is realistic
6. **Verify weights** before saving each persona (Django validators will catch errors)
7. **Keep the persona data reference open** in a split screen for easy reference

---

## Troubleshooting

**Error: "Feature weights must sum to 100"**
- Check each feature's weight field
- Sum should equal exactly 100 (not 99, not 101)

**Error: "Variable config is not valid JSON"**
- Use double quotes for JSON keys and string values
- Use `null` instead of `None`
- No trailing commas

**Error: "Duplicate template but is_duplicate_pool is False"**
- For features with `duplicate_enabled=True`, mark specific prompts with `is_duplicate_pool=True`

**Variable not resolving in prompts**
- Ensure variable `name` exactly matches `{{name}}` in prompt (case-sensitive)
- Ensure variable is attached to the correct feature

---

## Appendix: Variable Types Quick Reference

| Type | Description | Config Format | Example |
|---|---|---|---|
| `random_choice` | Pick randomly from list | `{"values": ["a", "b"]}` | `{"values": ["python", "go"]}` |
| `random_int` | Random integer | `{"min": 1, "max": 100}` | `{"min": 10000, "max": 99999}` |
| `random_float` | Random float | `{"min": 0.0, "max": 1.0, "decimals": 2}` | `{"min": 9.99, "max": 149.99, "decimals": 2}` |
| `sequential` | Cycle through list in order | `{"values": ["a", "b"]}` | `{"values": ["env1", "env2"]}` |
| `uuid` | Generate UUID v4 | `{}` | `{}` |
| `timestamp` | Current timestamp | `{"format": "%Y-%m-%d"}` | `{"format": "%Y-%m-%d %H:%M:%S"}` |
| `faker` | Use Faker library | `{"method": "name"}` | `{"method": "name"}` (also: `email`, `address`, `company`) |

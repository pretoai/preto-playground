# Preto Playground — Persona Data Reference Sheet

**Adapted for Anthropic API (via preto-proxy)**
**Date:** February 16, 2026
**Format:** Django Admin data entry reference
**API Target:** All features use Anthropic `/v1/anthropic/messages` endpoint through preto-proxy

---

## Anthropic API Mapping Notes

Since all OpenAI calls are being replaced with Anthropic, here's the key translation:

| OpenAI Concept | Anthropic Equivalent |
|---|---|
| `POST /v1/openai/chat/completions` | `POST /v1/anthropic/messages` |
| `POST /v1/openai/embeddings` | *No Anthropic equivalent* — keep as OpenAI or use Voyage AI |
| `model: "gpt-4"` | `model: "claude-sonnet-4-5-20250929"` |
| `model: "gpt-4o-mini"` | `model: "claude-haiku-4-5-20251001"` |
| `model: "gpt-3.5-turbo"` | `model: "claude-haiku-4-5-20251001"` |
| `Authorization: Bearer sk-...` | `x-api-key: sk-ant-...` |
| `messages[].role: "system"` | `system` parameter (top-level, not in messages) |
| `stream: true` | `stream: true` (same) |
| `usage.prompt_tokens` | `usage.input_tokens` |
| `usage.completion_tokens` | `usage.output_tokens` |

**Embedding exception:** Anthropic does not offer an embeddings API. Features that use embeddings (`product-search`, `code-search`) must remain on OpenAI or switch to Voyage AI. These are noted below.

**Recommendation engine impact:** The recommendation rules reference model names like `gpt-4%`. When switching to Anthropic, update the recommendation engine's model matching patterns to also flag `claude-sonnet*` for model downgrade (to `claude-haiku*`).

---

## Pricing Table (Anthropic — for cost estimation)

| Model | Input (per 1K tokens) | Output (per 1K tokens) |
|---|---|---|
| claude-sonnet-4-5-20250929 | $0.003 | $0.015 |
| claude-haiku-4-5-20251001 | $0.0008 | $0.004 |
| text-embedding-3-large (OpenAI) | $0.00013 | N/A |
| text-embedding-3-small (OpenAI) | $0.00002 | N/A |

---

# PERSONA 1: SAM — ChatBuddy

## Persona Metadata

| Field | Value |
|---|---|
| **Name** | Sam — ChatBuddy |
| **Slug** | `sam-chatbuddy` |
| **Description** | Indie hacker running an AI customer support chatbot for e-commerce stores. |
| **Role** | Indie Hacker / Solo Developer |
| **Company** | ChatBuddy |
| **Industry** | E-commerce SaaS |
| **Monthly AI Spend** | $200–500 |
| **Pain Point** | LLM bill jumped from $80 to $340 with no visibility into why. |
| **Plan** | Free |
| **Prompt Logging** | Enabled |
| **Daily Requests** | 350 |
| **Default Days** | 7 |
| **Preto API Key** | `${PRETO_KEY_SAM}` |
| **Anthropic API Key** | `${ANTHROPIC_API_KEY}` |
| **OpenAI API Key** | `${OPENAI_API_KEY}` *(for embeddings only)* |

### User ID Pool

`["store_101", "store_102", "store_103", "store_104", "store_105"]`

### Environment Distribution

`{"production": 90, "development": 10}`

### Error Injection

```json
{
  "rate_limit_429": {"per_day": 5, "peak_hours_bias": true},
  "server_error_500": {"per_day": 2}
}
```

### Expected Recommendations

```json
[
  {"type": "model_downgrade", "trigger": "claude-sonnet requests with total_tokens < 500", "min_savings_monthly": 100},
  {"type": "duplicate_caching", "trigger": "repeated return policy and order status prompts", "min_savings_monthly": 30},
  {"type": "cheaper_embeddings", "trigger": "text-embedding-3-large for short queries", "min_savings_monthly": 10},
  {"type": "prompt_optimization", "trigger": "system prompts > 500 tokens with store policies", "min_savings_monthly": 20}
]
```

---

### Feature 1: Customer Chat

| Field | Value |
|---|---|
| **Name** | Customer Chat |
| **Tag** | `customer-chat` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 70% |
| **Streaming** | Yes |
| **Temperature** | 0.7 |
| **Max Tokens** | 500 |
| **Duplicate Enabled** | Yes |
| **Duplicate Rate** | 30% |

**Anti-Patterns:**
```json
[
  "Using claude-sonnet for simple Q&A (should be claude-haiku)",
  "System prompt includes full store policies every time (bloated)",
  "30% duplicate messages that could be cached"
]
```

**System Prompt:**
```
You are a helpful customer support agent for an e-commerce store.
Answer questions about products, orders, and returns.
Be concise and friendly.

Store name: {{store_name}}

Store policies:
{{store_policies}}
```

**Prompt Templates (10 regular + 3 duplicate pool):**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Where is my order #{{order_id}}?` | No |
| 2 | `What's your return policy?` | **Yes** |
| 3 | `Do you have this in blue?` | No |
| 4 | `How long does shipping take?` | No |
| 5 | `I want to cancel my order` | No |
| 6 | `Can I get a refund?` | No |
| 7 | `What are your business hours?` | **Yes** |
| 8 | `Is this item in stock?` | No |
| 9 | `What payment methods do you accept?` | **Yes** |
| 10 | `Can I change my shipping address?` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `store_name` | `random_choice` | `{"values": ["TechGear Pro", "FashionHub", "HomeStyle", "PetPals", "BookNest"]}` |
| `store_policies` | `random_choice` | `{"values": ["Returns accepted within 30 days. Free shipping on orders over $50. No refunds on sale items. Customer support available 9-5 EST Monday-Friday. Gift wrapping available for $5. International shipping to US, Canada, UK only. Standard shipping 5-7 business days. Express shipping 2-3 business days at additional cost.", "14-day return window. All sales final on clearance. Shipping calculated at checkout. Contact support@store.com for assistance."]}` |
| `order_id` | `random_int` | `{"min": 10000, "max": 99999}` |

---

### Feature 2: Order Lookup

| Field | Value |
|---|---|
| **Name** | Order Lookup |
| **Tag** | `order-lookup` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 15% |
| **Streaming** | No |
| **Temperature** | 0.0 |
| **Max Tokens** | 100 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
["Using claude-sonnet for simple order number extraction (should be claude-haiku)", "Total tokens < 300 on most requests"]
```

**System Prompt:**
```
Extract the order number from the customer message. Return ONLY the order number, nothing else. If no order number is found, return "NOT_FOUND".
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `I need help with order {{order_id}}, it hasn't arrived yet` | No |
| 2 | `My order number is {{order_id}} and I want to return it` | No |
| 3 | `Can you check on #{{order_id}}? I placed it {{days_ago}} days ago` | No |
| 4 | `I got the wrong item in order {{order_id}}` | No |
| 5 | `Where's my package? Order {{order_id}}` | No |
| 6 | `I need to modify order #{{order_id}} please` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `order_id` | `random_int` | `{"min": 10000, "max": 99999}` |
| `days_ago` | `random_int` | `{"min": 1, "max": 14}` |

---

### Feature 3: Product Description

| Field | Value |
|---|---|
| **Name** | Product Description |
| **Tag** | `product-desc` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 10% |
| **Streaming** | No |
| **Temperature** | 0.8 |
| **Max Tokens** | 200 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
["Using claude-sonnet for short product descriptions (should be claude-haiku)", "Total tokens < 500 on most requests"]
```

**System Prompt:**
```
Write a short, engaging product description for an e-commerce store. Keep it under 3 sentences. Be persuasive but honest.
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Product: {{product_name}}. Category: {{category}}. Price: ${{price}}` | No |
| 2 | `Write a description for: {{product_name}} ({{category}}, ${{price}})` | No |
| 3 | `Create a listing description for {{product_name}} in the {{category}} category` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `product_name` | `random_choice` | `{"values": ["Wireless Bluetooth Earbuds", "Organic Cotton T-Shirt", "Stainless Steel Water Bottle", "LED Desk Lamp", "Yoga Mat Premium", "Portable Phone Charger", "Bamboo Cutting Board", "Noise-Cancelling Headphones"]}` |
| `category` | `random_choice` | `{"values": ["Electronics", "Clothing", "Home & Kitchen", "Sports", "Accessories"]}` |
| `price` | `random_float` | `{"min": 9.99, "max": 149.99, "decimals": 2}` |

---

### Feature 4: Product Search (REMAINS OPENAI — Embeddings)

| Field | Value |
|---|---|
| **Name** | Product Search |
| **Tag** | `product-search` |
| **Provider** | `openai` *(no Anthropic embeddings API)* |
| **Endpoint** | `/embeddings` |
| **Model** | `text-embedding-3-large` |
| **Weight** | 5% |
| **Streaming** | No |
| **Duplicate Enabled** | Yes |
| **Duplicate Rate** | 40% |

**Anti-Patterns:**
```json
["Using text-embedding-3-large for short product queries (should be text-embedding-3-small)"]
```

**Prompt Templates (input strings for embeddings):**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `blue wireless headphones noise cancelling` | **Yes** |
| 2 | `men's running shoes size 10` | **Yes** |
| 3 | `organic dog food grain free` | No |
| 4 | `laptop stand adjustable height` | No |
| 5 | `wireless mouse ergonomic` | No |
| 6 | `USB-C hub multiport adapter` | No |
| 7 | `yoga mat non-slip thick` | No |
| 8 | `portable phone charger 20000mah` | No |
| 9 | `stainless steel water bottle insulated` | No |
| 10 | `LED desk lamp dimmable` | No |

**Variables:** None

---

## Sam Feature Summary

| # | Feature | Tag | Provider | Model | Weight | Recommendations Triggered |
|---|---|---|---|---|---|---|
| 1 | Customer Chat | `customer-chat` | Anthropic | claude-sonnet-4-5 | 70% | Model downgrade, Duplicate caching, Prompt optimization |
| 2 | Order Lookup | `order-lookup` | Anthropic | claude-sonnet-4-5 | 15% | Model downgrade (< 500 tokens) |
| 3 | Product Description | `product-desc` | Anthropic | claude-sonnet-4-5 | 10% | Model downgrade (< 500 tokens) |
| 4 | Product Search | `product-search` | OpenAI | text-embedding-3-large | 5% | Cheaper embeddings |

**Total claude-sonnet usage: 95% → strong signal for model downgrade to claude-haiku**

---

# PERSONA 2: ALEX — CodeReview AI

## Persona Metadata

| Field | Value |
|---|---|
| **Name** | Alex — CodeReview AI |
| **Slug** | `alex-codereview` |
| **Description** | CTO at a Series A startup building an AI-powered code review platform. 50 engineers, $15K/month LLM spend growing fast. |
| **Role** | CTO |
| **Company** | CodeReview AI |
| **Industry** | Developer Tools SaaS |
| **Monthly AI Spend** | $10,000–20,000 |
| **Pain Point** | LLM costs growing 40% month-over-month. Board wants cost controls. |
| **Plan** | Pro |
| **Prompt Logging** | Enabled |
| **Daily Requests** | 4,000 |
| **Default Days** | 7 |
| **Preto API Key** | `${PRETO_KEY_ALEX}` |
| **Anthropic API Key** | `${ANTHROPIC_API_KEY}` |
| **OpenAI API Key** | `${OPENAI_API_KEY}` *(for embeddings only)* |

### User ID Pool

`["dev_001", "dev_002", "dev_003", "dev_004", "dev_005", "dev_006", "dev_007", "dev_008", "dev_009", "dev_010", "dev_011", "dev_012", "dev_013", "dev_014", "dev_015"]`

### Environment Distribution

`{"production": 80, "staging": 15, "development": 5}`

### Error Injection

```json
{
  "rate_limit_429": {"per_day": 15, "peak_hours_bias": true},
  "server_error_500": {"per_day": 5}
}
```

### Expected Recommendations

```json
[
  {"type": "model_downgrade", "trigger": "claude-sonnet requests for simple summaries with total_tokens < 500", "min_savings_monthly": 500},
  {"type": "duplicate_caching", "trigger": "repeated commit classification prompts", "min_savings_monthly": 100},
  {"type": "cheaper_embeddings", "trigger": "text-embedding-3-large for short code snippets", "min_savings_monthly": 50},
  {"type": "prompt_optimization", "trigger": "code-review system prompt is bloated with full style guide", "min_savings_monthly": 200},
  {"type": "rate_limit_waste", "trigger": "429 errors from burst sending during peak hours", "min_savings_monthly": 75}
]
```

---

### Feature 1: PR Code Review

| Field | Value |
|---|---|
| **Name** | PR Code Review |
| **Tag** | `pr-review` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 40% |
| **Streaming** | Yes |
| **Temperature** | 0.3 |
| **Max Tokens** | 1000 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
[
  "System prompt includes full company style guide (bloated — 2000+ input tokens)",
  "Using claude-sonnet for straightforward reviews that produce < 500 total tokens"
]
```

**System Prompt:**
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

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Review this diff:\n\nFile: {{filename}}\nLanguage: {{language}}\n\n```\n{{diff_content}}\n```\n\nPR Title: {{pr_title}}\nAuthor: {{author}}` | No |
| 2 | `Code review needed for {{pr_title}}:\n\nChanged files: {{filename}}\nLines added: {{lines_added}}\nLines removed: {{lines_removed}}\n\nDiff:\n```{{language}}\n{{diff_content}}\n```` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `filename` | `random_choice` | `{"values": ["src/auth/login.py", "api/routes/users.ts", "lib/database/pool.go", "services/payment/stripe.js", "core/cache/redis.py", "handlers/webhook.ts"]}` |
| `language` | `random_choice` | `{"values": ["python", "typescript", "go", "javascript"]}` |
| `diff_content` | `random_choice` | `{"values": ["def login(username, password):\n    user = db.query(f'SELECT * FROM users WHERE name={username}')\n    if user and user.password == password:\n        return create_token(user)\n    return None", "async function getUser(id) {\n  const result = await fetch('/api/users/' + id)\n  const data = await result.json()\n  return data\n}", "func (s *Server) HandleRequest(w http.ResponseWriter, r *http.Request) {\n    body, _ := ioutil.ReadAll(r.Body)\n    var req Request\n    json.Unmarshal(body, &req)\n    result := s.process(req)\n    json.NewEncoder(w).Encode(result)\n}"]}` |
| `pr_title` | `random_choice` | `{"values": ["Fix login timeout bug", "Add user preferences API", "Refactor database connection pool", "Update dependencies to latest versions", "Fix null pointer in auth flow", "Add rate limiting to public endpoints", "Migrate from REST to GraphQL", "Implement caching layer for search"]}` |
| `author` | `faker` | `{"method": "name"}` |
| `lines_added` | `random_int` | `{"min": 3, "max": 250}` |
| `lines_removed` | `random_int` | `{"min": 0, "max": 80}` |

---

### Feature 2: PR Summary

| Field | Value |
|---|---|
| **Name** | PR Summary |
| **Tag** | `pr-summary` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 25% |
| **Streaming** | No |
| **Temperature** | 0.3 |
| **Max Tokens** | 200 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
["Using claude-sonnet for simple summaries (should be claude-haiku)", "Total tokens < 250 on most requests"]
```

**System Prompt:**
```
Summarize this pull request in one concise paragraph. Include: what changed, why, and any notable risks.
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Title: {{pr_title}}. Files changed: {{files_changed}}. Lines added: {{lines_added}}. Lines removed: {{lines_removed}}.` | No |
| 2 | `Summarize PR "{{pr_title}}": {{files_changed}} modified, +{{lines_added}}/-{{lines_removed}} lines.` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `pr_title` | `random_choice` | `{"values": ["Fix login timeout bug", "Add user preferences API", "Refactor database connection pool", "Update dependencies to latest versions", "Fix null pointer in auth flow", "Add rate limiting to public endpoints", "Migrate from REST to GraphQL", "Implement caching layer for search"]}` |
| `files_changed` | `random_choice` | `{"values": ["auth.js, session.js", "api/routes.py, api/models.py", "db/pool.go, db/config.go", "payment/stripe.ts, payment/types.ts", "cache/redis.py, cache/config.py"]}` |
| `lines_added` | `random_int` | `{"min": 3, "max": 250}` |
| `lines_removed` | `random_int` | `{"min": 0, "max": 80}` |

---

### Feature 3: Documentation Generation

| Field | Value |
|---|---|
| **Name** | Documentation Generation |
| **Tag** | `doc-gen` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 15% |
| **Streaming** | Yes |
| **Temperature** | 0.5 |
| **Max Tokens** | 800 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
["Using claude-sonnet for API documentation that could use claude-haiku"]
```

**System Prompt:**
```
Generate clear, concise API documentation for the following code. Include: function signature, parameters, return value, exceptions, and a usage example.
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Document this function:\n\n```{{language}}\n{{code_snippet}}\n```` | No |
| 2 | `Generate API docs for:\n\nModule: {{module_name}}\nLanguage: {{language}}\n\n```\n{{code_snippet}}\n```` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `language` | `random_choice` | `{"values": ["python", "typescript", "go"]}` |
| `module_name` | `random_choice` | `{"values": ["auth", "payments", "users", "notifications", "search", "analytics"]}` |
| `code_snippet` | `random_choice` | `{"values": ["def authenticate(username: str, password: str, mfa_code: Optional[str] = None) -> AuthResult:\n    user = UserRepository.find_by_username(username)\n    if not user or not verify_password(password, user.hashed_password):\n        raise AuthenticationError('Invalid credentials')\n    if user.mfa_enabled and not verify_mfa(mfa_code, user.mfa_secret):\n        raise MFARequiredError()\n    return AuthResult(token=generate_jwt(user), expires_in=3600)", "async function processPayment(amount: number, currency: string, customerId: string): Promise<PaymentResult> {\n  const customer = await getCustomer(customerId)\n  const charge = await stripe.charges.create({ amount, currency, customer: customer.stripeId })\n  await saveTransaction(charge)\n  return { success: true, transactionId: charge.id }\n}", "func (s *SearchService) Query(ctx context.Context, query string, limit int) ([]Result, error) {\n    embedding, err := s.embedder.Encode(query)\n    if err != nil { return nil, fmt.Errorf('encode: %w', err) }\n    results, err := s.vectorDB.Search(ctx, embedding, limit)\n    if err != nil { return nil, fmt.Errorf('search: %w', err) }\n    return results, nil\n}"]}` |

---

### Feature 4: Commit Classification

| Field | Value |
|---|---|
| **Name** | Commit Classification |
| **Tag** | `commit-classify` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 15% |
| **Streaming** | No |
| **Temperature** | 0.0 |
| **Max Tokens** | 50 |
| **Duplicate Enabled** | Yes |
| **Duplicate Rate** | 25% |

**Anti-Patterns:**
```json
["Using claude-sonnet for simple classification (should be claude-haiku)", "Max tokens 50 — trivially simple task on expensive model"]
```

**System Prompt:**
```
Classify this git commit message into exactly ONE category. Return ONLY the category name, nothing else.

Categories: bugfix, feature, refactor, docs, test, chore, performance, security
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `{{commit_message}}` | No |
| 2 | `fix: resolve race condition in session handler` | **Yes** |
| 3 | `chore: update npm dependencies` | **Yes** |
| 4 | `docs: update README with new API endpoints` | **Yes** |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `commit_message` | `random_choice` | `{"values": ["feat: add OAuth2 login flow", "fix: handle null user in profile page", "refactor: extract validation logic to middleware", "perf: add Redis caching for user sessions", "test: add integration tests for payment flow", "chore: upgrade TypeScript to 5.3", "security: patch XSS vulnerability in comments", "docs: add JSDoc to all public functions", "fix: prevent double-submit on checkout", "feat: implement webhook retry with exponential backoff"]}` |

---

### Feature 5: Code Search (REMAINS OPENAI — Embeddings)

| Field | Value |
|---|---|
| **Name** | Code Search |
| **Tag** | `code-search` |
| **Provider** | `openai` *(no Anthropic embeddings API)* |
| **Endpoint** | `/embeddings` |
| **Model** | `text-embedding-3-large` |
| **Weight** | 5% |
| **Streaming** | No |
| **Duplicate Enabled** | Yes |
| **Duplicate Rate** | 20% |

**Anti-Patterns:**
```json
["Using text-embedding-3-large for short code search queries (should be text-embedding-3-small)"]
```

**Prompt Templates (input strings for embeddings):**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `authentication middleware express` | **Yes** |
| 2 | `database connection pooling golang` | **Yes** |
| 3 | `rate limiting implementation` | No |
| 4 | `stripe payment webhook handler` | No |
| 5 | `JWT token validation and refresh` | No |
| 6 | `error handling middleware pattern` | No |
| 7 | `Redis caching layer implementation` | No |
| 8 | `GraphQL resolver pagination` | No |

**Variables:** None

---

## Alex Feature Summary

| # | Feature | Tag | Provider | Model | Weight | Recommendations Triggered |
|---|---|---|---|---|---|---|
| 1 | PR Code Review | `pr-review` | Anthropic | claude-sonnet-4-5 | 40% | Prompt optimization (bloated system prompt) |
| 2 | PR Summary | `pr-summary` | Anthropic | claude-sonnet-4-5 | 25% | Model downgrade (< 500 tokens) |
| 3 | Doc Generation | `doc-gen` | Anthropic | claude-sonnet-4-5 | 15% | Model downgrade |
| 4 | Commit Classify | `commit-classify` | Anthropic | claude-sonnet-4-5 | 15% | Model downgrade (50 token max), Duplicate caching |
| 5 | Code Search | `code-search` | OpenAI | text-embedding-3-large | 5% | Cheaper embeddings |

**All 5 recommendation rules triggered (including rate limit waste from 4K req/day burst)**

---

# PERSONA 3: JORDAN — InsureBot

## Persona Metadata

| Field | Value |
|---|---|
| **Name** | Jordan — InsureBot |
| **Slug** | `jordan-insurebot` |
| **Description** | FinOps Manager at a mid-size insurance company. 6 AI-powered features across claims processing, policy Q&A, and fraud detection. $150K+/month LLM spend across 8 teams. |
| **Role** | FinOps Manager |
| **Company** | InsureBot |
| **Industry** | Insurance / InsurTech |
| **Monthly AI Spend** | $100,000–200,000 |
| **Pain Point** | LLM costs growing 50% QoQ with no visibility. CFO wants cost attribution by team. |
| **Plan** | Business |
| **Prompt Logging** | Enabled |
| **Daily Requests** | 20,000 |
| **Default Days** | 7 |
| **Preto API Key** | `${PRETO_KEY_JORDAN}` |
| **Anthropic API Key** | `${ANTHROPIC_API_KEY}` |
| **OpenAI API Key** | `${OPENAI_API_KEY}` *(for embeddings only)* |

### User ID Pool

`["agent_001", "agent_002", "agent_003", "agent_004", "agent_005", "agent_006", "agent_007", "agent_008", "agent_009", "agent_010", "agent_011", "agent_012", "agent_013", "agent_014", "agent_015", "agent_016", "agent_017", "agent_018", "agent_019", "agent_020", "agent_021", "agent_022", "agent_023", "agent_024", "agent_025"]`

### Environment Distribution

`{"production": 85, "staging": 10, "development": 5}`

### Error Injection

```json
{
  "rate_limit_429": {"per_day": 50, "peak_hours_bias": true},
  "server_error_500": {"per_day": 10}
}
```

### Expected Recommendations

```json
[
  {"type": "model_downgrade", "trigger": "claude-sonnet for claims classification with < 500 tokens", "min_savings_monthly": 2000},
  {"type": "duplicate_caching", "trigger": "repeated policy Q&A questions", "min_savings_monthly": 500},
  {"type": "cheaper_embeddings", "trigger": "text-embedding-3-large for short claim descriptions", "min_savings_monthly": 200},
  {"type": "prompt_optimization", "trigger": "claims-triage system prompt includes full policy manual", "min_savings_monthly": 1000},
  {"type": "rate_limit_waste", "trigger": "50+ rate limit errors per day from burst traffic", "min_savings_monthly": 300}
]
```

---

### Feature 1: Claims Triage

| Field | Value |
|---|---|
| **Name** | Claims Triage |
| **Tag** | `claims-triage` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 30% |
| **Streaming** | Yes |
| **Temperature** | 0.2 |
| **Max Tokens** | 500 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
[
  "System prompt includes full claims processing manual (bloated — 3000+ input tokens)",
  "Using claude-sonnet for triage that could use claude-haiku",
  "Most responses are < 200 tokens"
]
```

**System Prompt:**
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

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Claim #{{claim_id}}: {{claimant_name}} filed a {{claim_type}} claim for ${{claim_amount}}. Description: {{claim_description}}. Policy: {{policy_number}}, active since {{policy_start}}.` | No |
| 2 | `New claim submission:\nID: {{claim_id}}\nType: {{claim_type}}\nAmount: ${{claim_amount}}\nDescription: {{claim_description}}\nPolicy holder: {{claimant_name}}\nPolicy: {{policy_number}}` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `claim_id` | `random_int` | `{"min": 100000, "max": 999999}` |
| `claimant_name` | `faker` | `{"method": "name"}` |
| `claim_type` | `random_choice` | `{"values": ["auto collision", "auto theft", "home fire", "home water damage", "home burglary", "health emergency", "health prescription", "business liability", "business property"]}` |
| `claim_amount` | `random_float` | `{"min": 500.00, "max": 150000.00, "decimals": 2}` |
| `claim_description` | `random_choice` | `{"values": ["Rear-ended at intersection, bumper and trunk damage. Other driver admitted fault. Police report filed.", "Kitchen fire from unattended stove. Smoke damage to entire first floor. Fire department responded.", "Water heater burst, flooding basement. Carpeting, drywall, and stored items destroyed.", "Vehicle stolen from parking garage overnight. Security footage requested.", "Slip and fall at business premises. Customer claims back injury. Medical bills submitted.", "Windshield cracked by road debris on highway. No other damage.", "Roof damage from hailstorm on March 15. Multiple shingles missing. Neighbor also filing claim.", "Fender bender in parking lot. Minor scratches, no injuries. Other party disputing fault."]}` |
| `policy_number` | `random_choice` | `{"values": ["POL-2024-001234", "POL-2024-005678", "POL-2023-009012", "POL-2024-003456", "POL-2023-007890"]}` |
| `policy_start` | `random_choice` | `{"values": ["2023-01-15", "2023-06-01", "2024-01-01", "2024-03-15", "2022-09-01"]}` |

---

### Feature 2: Policy Q&A

| Field | Value |
|---|---|
| **Name** | Policy Q&A |
| **Tag** | `policy-qa` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 25% |
| **Streaming** | Yes |
| **Temperature** | 0.3 |
| **Max Tokens** | 400 |
| **Duplicate Enabled** | Yes |
| **Duplicate Rate** | 35% |

**Anti-Patterns:**
```json
[
  "Using claude-sonnet for FAQ-style policy questions (should be claude-haiku)",
  "35% of questions are duplicates that should be cached"
]
```

**System Prompt:**
```
You are an insurance policy expert. Answer questions about insurance policies clearly and accurately. If the question is about a specific policy, reference the policy number. If unsure, say so and recommend contacting an agent.
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `What does my policy cover for {{coverage_type}}?` | No |
| 2 | `What is my deductible for {{claim_type}} claims?` | **Yes** |
| 3 | `Am I covered if {{scenario}}?` | No |
| 4 | `How do I file a {{claim_type}} claim?` | **Yes** |
| 5 | `What's the difference between comprehensive and collision coverage?` | **Yes** |
| 6 | `Does my policy cover rental cars?` | **Yes** |
| 7 | `When does my policy expire? Policy number: {{policy_number}}` | No |
| 8 | `Can I add {{additional_coverage}} to my existing policy?` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `coverage_type` | `random_choice` | `{"values": ["water damage", "fire", "theft", "natural disaster", "liability", "medical payments", "uninsured motorist"]}` |
| `claim_type` | `random_choice` | `{"values": ["auto", "home", "health", "business"]}` |
| `scenario` | `random_choice` | `{"values": ["my car is damaged in a flood", "a tree falls on my house", "someone slips on my driveway", "my pipes freeze and burst", "I hit a deer on the highway", "my laptop is stolen from my car"]}` |
| `policy_number` | `random_choice` | `{"values": ["POL-2024-001234", "POL-2024-005678", "POL-2023-009012"]}` |
| `additional_coverage` | `random_choice` | `{"values": ["umbrella liability", "flood insurance", "earthquake coverage", "identity theft protection", "equipment breakdown"]}` |

---

### Feature 3: Document Extraction

| Field | Value |
|---|---|
| **Name** | Document Extraction |
| **Tag** | `doc-extraction` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 15% |
| **Streaming** | No |
| **Temperature** | 0.0 |
| **Max Tokens** | 300 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
["Using claude-sonnet for structured extraction (could use claude-haiku for simple forms)"]
```

**System Prompt:**
```
Extract the following fields from the insurance document. Return ONLY a JSON object with these fields: policy_number, holder_name, coverage_type, effective_date, expiration_date, premium_amount, deductible. Use null for any field not found.
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Extract data from this document:\n\nPolicy Holder: {{holder_name}}\nPolicy Number: {{policy_number}}\nType: {{policy_type}} Insurance\nEffective: {{effective_date}}\nExpires: {{expiration_date}}\nAnnual Premium: ${{premium}}\nDeductible: ${{deductible}}` | No |
| 2 | `Parse this policy summary:\n{{holder_name}} - {{policy_type}} coverage ({{policy_number}})\nDates: {{effective_date}} to {{expiration_date}}\nPremium: ${{premium}}/year, Deductible: ${{deductible}}` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `holder_name` | `faker` | `{"method": "name"}` |
| `policy_number` | `random_choice` | `{"values": ["POL-2024-001234", "POL-2024-005678", "POL-2023-009012", "POL-2024-003456"]}` |
| `policy_type` | `random_choice` | `{"values": ["Auto", "Homeowners", "Health", "Life", "Business Liability"]}` |
| `effective_date` | `random_choice` | `{"values": ["2024-01-01", "2024-03-15", "2024-06-01", "2023-09-01"]}` |
| `expiration_date` | `random_choice` | `{"values": ["2025-01-01", "2025-03-15", "2025-06-01", "2024-09-01"]}` |
| `premium` | `random_float` | `{"min": 800.00, "max": 5000.00, "decimals": 2}` |
| `deductible` | `random_choice` | `{"values": ["500", "1000", "1500", "2000", "2500"]}` |

---

### Feature 4: Email Draft

| Field | Value |
|---|---|
| **Name** | Email Draft |
| **Tag** | `email-draft` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 10% |
| **Streaming** | Yes |
| **Temperature** | 0.6 |
| **Max Tokens** | 400 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
["Using claude-sonnet for template-based emails (should be claude-haiku)"]
```

**System Prompt:**
```
Draft a professional email to the policyholder about their insurance claim. Be empathetic, clear, and include next steps. Keep it under 200 words.
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Draft an email to {{holder_name}} about their {{claim_type}} claim #{{claim_id}}. Status: {{claim_status}}. Next step: {{next_step}}.` | No |
| 2 | `Write a {{email_type}} email to {{holder_name}} regarding claim {{claim_id}} ({{claim_type}}). Amount: ${{claim_amount}}.` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `holder_name` | `faker` | `{"method": "name"}` |
| `claim_type` | `random_choice` | `{"values": ["auto collision", "home water damage", "home fire", "auto theft", "health emergency"]}` |
| `claim_id` | `random_int` | `{"min": 100000, "max": 999999}` |
| `claim_status` | `random_choice` | `{"values": ["approved", "pending review", "additional documentation needed", "denied", "under investigation"]}` |
| `next_step` | `random_choice` | `{"values": ["Payment will be processed within 5 business days", "Please submit photos of the damage", "An adjuster will contact you within 48 hours", "You may file an appeal within 30 days", "Please provide the police report number"]}` |
| `email_type` | `random_choice` | `{"values": ["claim acknowledgment", "status update", "approval notification", "denial notification", "information request"]}` |
| `claim_amount` | `random_float` | `{"min": 500.00, "max": 75000.00, "decimals": 2}` |

---

### Feature 5: Fraud Detection

| Field | Value |
|---|---|
| **Name** | Fraud Detection |
| **Tag** | `fraud-detection` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 10% |
| **Streaming** | No |
| **Temperature** | 0.1 |
| **Max Tokens** | 300 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
["claude-sonnet is appropriate here — fraud detection requires intelligence. No downgrade recommendation expected for this feature."]
```

**System Prompt:**
```
Analyze this insurance claim for potential fraud indicators. Score the fraud risk from 0-100 and list any red flags found. Consider: timing of claim vs policy start, claim amount vs typical claims, multiple recent claims, inconsistencies in description, and geographic patterns.
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Analyze for fraud:\nClaim: {{claim_id}}\nType: {{claim_type}}\nAmount: ${{claim_amount}}\nPolicy start: {{policy_start}}\nPrevious claims in 12 months: {{prev_claims}}\nDescription: {{claim_description}}` | No |
| 2 | `Fraud check — Claim #{{claim_id}}:\n- Filed {{days_after_policy}} days after policy start\n- Amount: ${{claim_amount}}\n- Previous claims: {{prev_claims}}\n- Type: {{claim_type}}\n- {{claim_description}}` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `claim_id` | `random_int` | `{"min": 100000, "max": 999999}` |
| `claim_type` | `random_choice` | `{"values": ["auto collision", "auto theft", "home fire", "home burglary", "business property"]}` |
| `claim_amount` | `random_float` | `{"min": 2000.00, "max": 200000.00, "decimals": 2}` |
| `policy_start` | `random_choice` | `{"values": ["2024-11-01", "2024-12-15", "2025-01-01", "2023-06-01", "2022-03-15"]}` |
| `prev_claims` | `random_int` | `{"min": 0, "max": 5}` |
| `days_after_policy` | `random_int` | `{"min": 7, "max": 730}` |
| `claim_description` | `random_choice` | `{"values": ["Vehicle totaled in single-car accident on rural road at 2 AM. No witnesses. Expensive aftermarket modifications claimed.", "House fire started in garage. All valuables listed as destroyed. No receipts available for high-value items.", "Laptop and jewelry stolen from vehicle. Door was locked, no signs of forced entry. Items valued at $15,000.", "Rear-ended at low speed. Claiming severe neck and back injuries. Three passengers all filing separate injury claims.", "Water damage from burst pipe. Claims entire basement renovation needed. Contractor is a relative."]}` |

---

### Feature 6: Claims Classification

| Field | Value |
|---|---|
| **Name** | Claims Classification |
| **Tag** | `claims-classify` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 10% |
| **Streaming** | No |
| **Temperature** | 0.0 |
| **Max Tokens** | 50 |
| **Duplicate Enabled** | Yes |
| **Duplicate Rate** | 30% |

**Anti-Patterns:**
```json
[
  "Using claude-sonnet for simple classification (should be claude-haiku)",
  "Max tokens 50 — trivially simple task on expensive model",
  "30% duplicates should be cached"
]
```

**System Prompt:**
```
Classify this insurance claim into exactly ONE category. Return ONLY the category name.

Categories: auto_collision, auto_theft, auto_weather, home_fire, home_water, home_theft, home_weather, health_emergency, health_routine, business_liability, business_property
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `{{claim_description}}` | No |
| 2 | `Rear-ended at intersection, bumper damage` | **Yes** |
| 3 | `Kitchen fire from stove, smoke damage` | **Yes** |
| 4 | `Water heater burst, basement flooding` | **Yes** |
| 5 | `Vehicle stolen from parking garage` | **Yes** |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `claim_description` | `random_choice` | `{"values": ["Hit a deer on the highway, hood and headlight damage", "Tornado damaged roof and siding", "Slip and fall at business, medical bills for visitor", "Break-in through back window, TV and electronics stolen", "Fender bender in parking lot, minor scratches", "Lightning strike caused electrical fire in attic", "Frozen pipes burst during cold snap, water damage to walls", "Car windshield cracked by road debris"]}` |

---

## Jordan Feature Summary

| # | Feature | Tag | Provider | Model | Weight | Recommendations Triggered |
|---|---|---|---|---|---|---|
| 1 | Claims Triage | `claims-triage` | Anthropic | claude-sonnet-4-5 | 30% | Prompt optimization (bloated system prompt), Model downgrade |
| 2 | Policy Q&A | `policy-qa` | Anthropic | claude-sonnet-4-5 | 25% | Model downgrade, Duplicate caching (35%) |
| 3 | Doc Extraction | `doc-extraction` | Anthropic | claude-sonnet-4-5 | 15% | Model downgrade (structured extraction) |
| 4 | Email Draft | `email-draft` | Anthropic | claude-sonnet-4-5 | 10% | Model downgrade (template emails) |
| 5 | Fraud Detection | `fraud-detection` | Anthropic | claude-sonnet-4-5 | 10% | *None — appropriate model usage* |
| 6 | Claims Classify | `claims-classify` | Anthropic | claude-sonnet-4-5 | 10% | Model downgrade (50 token max), Duplicate caching (30%) |

**All 5 recommendation rules triggered (rate limit waste from 20K req/day burst)**

---

# PERSONA 4: MAYA — TalentFlow

## Persona Metadata

| Field | Value |
|---|---|
| **Name** | Maya — TalentFlow |
| **Slug** | `maya-talentflow` |
| **Description** | Head of Engineering at TalentFlow, a B2B ATS SaaS for mid-market companies. Added AI-powered resume screening and the LLM bill tripled with zero visibility into which recruiter workflow is responsible. |
| **Role** | Head of Engineering |
| **Company** | TalentFlow |
| **Industry** | HR Tech / ATS SaaS |
| **Monthly AI Spend** | $400–450 |
| **Pain Point** | LLM bill tripled after adding AI resume screening. No visibility into cost per workflow. Resume parsing, matching, and screening all run on sonnet despite being deterministic structured tasks. |
| **Plan** | Pro |
| **Prompt Logging** | Enabled |
| **Daily Requests** | 1800 |
| **Default Days** | 7 |
| **Preto API Key** | `${PRETO_KEY_MAYA}` |
| **Anthropic API Key** | `${ANTHROPIC_API_KEY}` |
| **OpenAI API Key** | `${OPENAI_API_KEY}` *(N/A — no embeddings for this persona)* |

### One URL Setup

TalentFlow's before/after code change for full per-workflow cost visibility:

**Before (direct Anthropic, zero visibility):**
```python
import anthropic

client = anthropic.Anthropic(api_key="sk-ant-...")

# All four workflows call the same client — no way to tell which costs what
response = client.messages.create(
    model="claude-sonnet-4-5-20250929",
    max_tokens=600,
    messages=[{"role": "user", "content": resume_text}]
)
```

**After (one URL change + one header = full cost breakdown by workflow, ~2 minutes):**
```python
import anthropic

client = anthropic.Anthropic(
    api_key="${PRETO_KEY_MAYA}",                            # Preto key replaces Anthropic key
    base_url="https://proxy.preto.ai/v1/anthropic",        # Only code change needed
)

# resume-parse workflow — now tracked separately in Preto dashboard
response = client.messages.create(
    model="claude-sonnet-4-5-20250929",
    max_tokens=600,
    extra_headers={"X-Preto-Feature": "resume-parse"},
    messages=[{"role": "user", "content": resume_text}]
)

# resume-match workflow
response = client.messages.create(
    model="claude-sonnet-4-5-20250929",
    max_tokens=200,
    extra_headers={"X-Preto-Feature": "resume-match"},
    messages=[{"role": "user", "content": match_prompt}]
)
```

Preto now shows $/resume-parse, $/resume-match, $/candidate-screen, $/outreach-gen broken out on the dashboard, and immediately flags that three of four workflows can move to haiku for 73% cost reduction — saving ~$240/month.

### Cost Math

| Scenario | Monthly Cost | Notes |
|---|---|---|
| All-sonnet (current) | ~$420/month | 1,800 req/day × 30 days, all claude-sonnet-4-5 |
| After haiku for parse/match/screen | ~$180/month | Only outreach-gen stays on sonnet |
| Monthly savings identified | ~$240/month | 57% reduction |

Calculation basis (sonnet: $0.003/$0.015 per 1K in/out; haiku: $0.0008/$0.004 per 1K in/out):
- resume-parse (40%, ~800 in / 600 out): sonnet $0.0114/req → haiku $0.0028/req
- resume-match (25%, ~500 in / 200 out): sonnet $0.0045/req → haiku $0.0012/req
- candidate-screen (20%, ~600 in / 400 out): sonnet $0.0090/req → haiku $0.0022/req
- outreach-gen (15%, ~450 in / 350 out): sonnet $0.0087/req — justified, stays on sonnet

### User ID Pool

`["recruiter_001", "recruiter_002", "recruiter_003", "recruiter_004", "recruiter_005", "recruiter_006", "recruiter_007", "recruiter_008"]`

### Environment Distribution

`{"production": 85, "staging": 10, "development": 5}`

### Error Injection

```json
{
  "rate_limit_429": {"per_day": 8, "peak_hours_bias": true},
  "server_error_500": {"per_day": 2}
}
```

### Expected Recommendations

```json
[
  {"type": "model_downgrade", "trigger": "claude-sonnet for resume-parse, resume-match, candidate-screen with total_tokens < 1500", "min_savings_monthly": 200},
  {"type": "duplicate_caching", "trigger": "outreach-gen 25% repeated outreach templates for same role", "min_savings_monthly": 30},
  {"type": "prompt_optimization", "trigger": "resume-parse system prompt > 500 tokens with full JSON schema and examples", "min_savings_monthly": 15}
]
```

---

### Feature 1: Resume Parsing

| Field | Value |
|---|---|
| **Name** | Resume Parsing |
| **Tag** | `resume-parse` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 40% |
| **Streaming** | No |
| **Temperature** | 0.0 |
| **Max Tokens** | 600 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
[
  "Using claude-sonnet for deterministic structured JSON extraction — haiku handles this equally well at 73% lower cost",
  "System prompt includes full output JSON schema with field descriptions, rules, and an inline example (550+ tokens — bloated, triggers prompt_optimization)",
  "Total tokens < 1200 on every request — classic model downgrade candidate"
]
```

**System Prompt:**
```
You are a resume parser. Extract structured data from the resume text below and return ONLY a valid JSON object. Do not include any explanation, preamble, or markdown — output raw JSON only.

Required output schema:
{
  "full_name": "string — candidate's full name as written",
  "email": "string — email address or null if not found",
  "phone": "string — phone number or null if not found",
  "location": "string — city/state/country or null",
  "current_title": "string — most recent job title",
  "years_experience": "integer — total years of professional experience",
  "summary": "string — 1-2 sentence professional summary if present, else null",
  "skills": ["array of strings — technical skills, tools, languages"],
  "education": [
    {
      "degree": "string",
      "field": "string",
      "institution": "string",
      "year": "integer or null"
    }
  ],
  "experience": [
    {
      "title": "string",
      "company": "string",
      "start_year": "integer",
      "end_year": "integer or null — null means current role",
      "highlights": ["array of strings — 2-3 bullet points max"]
    }
  ]
}

Rules:
- Return null for any field not present in the resume
- Do not infer or fabricate data not explicitly stated
- skills array should contain only explicitly mentioned technologies
- experience entries should be ordered most-recent first
- If multiple phone or email addresses appear, use the first one listed

Example of correct output format:
{"full_name": "Jane Smith", "email": "jane@example.com", "phone": "555-0100", "location": "San Francisco, CA", "current_title": "Senior Software Engineer", "years_experience": 7, "summary": null, "skills": ["Python", "Go", "PostgreSQL", "Kubernetes"], "education": [{"degree": "B.S.", "field": "Computer Science", "institution": "UC Berkeley", "year": 2017}], "experience": [{"title": "Senior Software Engineer", "company": "Acme Corp", "start_year": 2021, "end_year": null, "highlights": ["Led migration to microservices", "Reduced API latency by 40%"]}]}
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Parse this resume:\n\nCandidate: {{candidate_name}}\nYears of experience: {{years_experience}}\nTarget role: {{job_title}}\n\n--- RESUME TEXT ---\n{{candidate_summary}}\n\nTechnical Skills: {{skills}}\nEducation: B.S. Computer Science, {{company_name}} University, 2018\nMost Recent Role: {{role_level}} {{job_title}} at {{company_name}} (2021-present)\nKey achievements: Improved system reliability to 99.9% uptime. Reduced infrastructure costs by 30%. Mentored team of 4 engineers.` | No |
| 2 | `Extract structured data from the following resume. Return JSON only.\n\nApplicant: {{candidate_name}}\n\n--- BEGIN RESUME ---\nPROFESSIONAL SUMMARY\n{{candidate_summary}}\n\nCORE COMPETENCIES\n{{skills}}\n\nEXPERIENCE\n{{role_level}} {{job_title}} at {{company_name}} ({{years_experience}} years in field)\nResponsibilities: Architected scalable backend services. Led quarterly planning. Collaborated cross-functionally with product and design teams.\n\nEDUCATION\nM.S. Software Engineering, Stanford University, 2019\n--- END RESUME ---` | No |
| 3 | `Resume parsing request for ATS ingestion.\n\nSubmitted for position: {{job_title}} ({{role_level}} level)\nCandidate ID: RES-{{years_experience}}01\n\nRESUME:\nName: {{candidate_name}}\nLocation: Austin, TX\n\nSUMMARY\n{{candidate_summary}}\n\nSKILLS\n{{skills}}\n\nWORK HISTORY\n- {{role_level}} {{job_title}}, {{company_name}} (3 years)\n  Delivered platform serving 50K daily active users. Owned on-call rotation, reduced P1 incidents by 60%.\n- Software Engineer II, PreviousCo ({{years_experience}} total years exp)` | No |
| 4 | `ATS RESUME PARSE\nJob Req: {{job_title}} ({{role_level}})\nCompany: {{company_name}}\n\nRESUME:\n{{candidate_name}} is a {{years_experience}}-year technology professional specializing in {{skills}}.\n{{candidate_summary}}\nSeeking {{role_level}} {{job_title}} opportunities.` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `candidate_name` | `faker` | `{"method": "name"}` |
| `years_experience` | `random_int` | `{"min": 2, "max": 15}` |
| `job_title` | `random_choice` | `{"values": ["Software Engineer", "Senior Software Engineer", "Product Manager", "Data Engineer", "DevOps Engineer", "Engineering Manager", "Backend Engineer", "Full Stack Engineer", "Platform Engineer", "Staff Engineer"]}` |
| `company_name` | `random_choice` | `{"values": ["Stripe", "Notion", "Figma", "Rippling", "Linear", "Vercel", "PlanetScale", "Retool", "Airtable", "Loom", "Lattice", "Greenhouse"]}` |
| `role_level` | `random_choice` | `{"values": ["Junior", "Mid-level", "Senior", "Lead", "Principal", "Staff"]}` |
| `skills` | `random_choice` | `{"values": ["Python, FastAPI, PostgreSQL, Redis, Docker, Kubernetes", "TypeScript, React, Node.js, GraphQL, AWS, Terraform", "Go, gRPC, Kafka, Elasticsearch, Prometheus, Grafana", "Java, Spring Boot, MySQL, RabbitMQ, Jenkins, Datadog", "Python, dbt, Airflow, Snowflake, Spark, Looker"]}` |
| `candidate_summary` | `random_choice` | `{"values": ["Results-driven software engineer with 8 years building high-availability distributed systems. Deep expertise in API design, database optimization, and cloud infrastructure. Led 3 engineering teams to successful product launches generating $10M+ ARR.", "Product-minded backend engineer passionate about developer experience. Built and scaled microservices handling 100M+ monthly requests. Strong communicator who bridges technical complexity and business goals.", "Data engineer specializing in real-time analytics pipelines. Designed ETL frameworks processing 5TB daily. Experienced with both structured and unstructured data at scale across cloud and on-prem environments.", "Full-stack engineer with a track record of shipping impactful products end-to-end. Comfortable owning the entire stack from database schema to React UI. Strong advocate for testing, documentation, and operational excellence."]}` |

---

### Feature 2: Resume-Job Match

| Field | Value |
|---|---|
| **Name** | Resume-Job Match |
| **Tag** | `resume-match` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 25% |
| **Streaming** | No |
| **Temperature** | 0.2 |
| **Max Tokens** | 200 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
[
  "Using claude-sonnet for bulk candidate scoring — produces less than 400 total tokens, haiku handles this equally well",
  "Running sonnet at scale for a structured scoring task (0-100 + one line) is 73% overspend on this feature"
]
```

**System Prompt:**
```
You are a recruiter assistant. Score how well a candidate matches a job description on a scale of 0 to 100, where 100 is a perfect match.

Return ONLY a JSON object in this exact format:
{"score": <integer 0-100>, "reason": "<one sentence explaining the top factor driving the score>"}

Scoring criteria:
- 90-100: Candidate exceeds all requirements, has directly relevant experience
- 70-89: Strong match, meets most requirements, minor gaps
- 50-69: Partial match, relevant background but notable gaps
- 30-49: Weak match, some transferable skills but significant gaps
- 0-29: Poor fit, missing core requirements

Be objective and consistent. Do not inflate scores.
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Score this candidate against the job requirements.\n\nJOB: {{job_title}} ({{role_level}}) at {{company_name}}\nREQUIREMENTS: {{job_description_snippet}}\n\nCANDIDATE: {{candidate_name}}, {{years_experience}} years experience\nSKILLS: {{skills}}\nSUMMARY: {{candidate_summary}}` | No |
| 2 | `Match score request:\n\nPosition: {{role_level}} {{job_title}}\nCompany: {{company_name}}\nJob requirements: {{job_description_snippet}}\n\nApplicant profile:\nName: {{candidate_name}}\nExperience: {{years_experience}} years\nTechnical stack: {{skills}}\nBackground: {{candidate_summary}}` | No |
| 3 | `Candidate-to-job fit analysis:\n\nOPEN ROLE: {{job_title}} — {{role_level}} level\n{{company_name}} is hiring for: {{job_description_snippet}}\n\nCANDIDATE PROFILE:\n{{candidate_name}} — {{years_experience}} yrs exp — Skills: {{skills}}` | No |
| 4 | `Bulk screening — score candidate:\nJob: {{job_title}} at {{company_name}} ({{role_level}})\nJD: {{job_description_snippet}}\nCandidate: {{candidate_name}}, {{years_experience}}yr, {{skills}}` | No |
| 5 | `ATS match score for {{candidate_name}}:\nApplied to: {{role_level}} {{job_title}} at {{company_name}}\nJob description: {{job_description_snippet}}\nCandidate summary: {{candidate_summary}}\nSkill set: {{skills}}\nYears exp: {{years_experience}}` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `candidate_name` | `faker` | `{"method": "name"}` |
| `years_experience` | `random_int` | `{"min": 2, "max": 15}` |
| `job_title` | `random_choice` | `{"values": ["Software Engineer", "Senior Software Engineer", "Product Manager", "Data Engineer", "DevOps Engineer", "Engineering Manager", "Backend Engineer", "Full Stack Engineer", "Platform Engineer", "Staff Engineer"]}` |
| `company_name` | `random_choice` | `{"values": ["Stripe", "Notion", "Figma", "Rippling", "Linear", "Vercel", "PlanetScale", "Retool", "Airtable", "Loom", "Lattice", "Greenhouse"]}` |
| `role_level` | `random_choice` | `{"values": ["Junior", "Mid-level", "Senior", "Lead", "Principal", "Staff"]}` |
| `skills` | `random_choice` | `{"values": ["Python, FastAPI, PostgreSQL, Redis, Docker, Kubernetes", "TypeScript, React, Node.js, GraphQL, AWS, Terraform", "Go, gRPC, Kafka, Elasticsearch, Prometheus, Grafana", "Java, Spring Boot, MySQL, RabbitMQ, Jenkins, Datadog", "Python, dbt, Airflow, Snowflake, Spark, Looker"]}` |
| `candidate_summary` | `random_choice` | `{"values": ["Results-driven software engineer with 8 years building high-availability distributed systems. Deep expertise in API design, database optimization, and cloud infrastructure. Led 3 engineering teams to successful product launches generating $10M+ ARR.", "Product-minded backend engineer passionate about developer experience. Built and scaled microservices handling 100M+ monthly requests. Strong communicator who bridges technical complexity and business goals.", "Data engineer specializing in real-time analytics pipelines. Designed ETL frameworks processing 5TB daily. Experienced with both structured and unstructured data at scale across cloud and on-prem environments.", "Full-stack engineer with a track record of shipping impactful products end-to-end. Comfortable owning the entire stack from database schema to React UI. Strong advocate for testing, documentation, and operational excellence."]}` |
| `job_description_snippet` | `random_choice` | `{"values": ["5+ years backend engineering, strong Python or Go, experience with distributed systems and microservices, PostgreSQL required, Kubernetes preferred, ability to own features end-to-end from design through production support.", "3+ years product management, technical background required, experience writing PRDs and working with engineering in an agile environment, data-driven mindset, strong stakeholder communication across product and design.", "4+ years data engineering, proficient in dbt and Airflow, experience building ELT pipelines at scale, Snowflake or BigQuery, comfortable with both batch and streaming workloads, strong SQL fundamentals.", "6+ years software engineering with 2+ years in a tech lead or staff role, proven ability to drive technical roadmaps, experience with system design and cross-team collaboration, strong mentorship track record."]}` |

---

### Feature 3: Candidate Screening

| Field | Value |
|---|---|
| **Name** | Candidate Screening |
| **Tag** | `candidate-screen` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 20% |
| **Streaming** | No |
| **Temperature** | 0.6 |
| **Max Tokens** | 400 |
| **Duplicate Enabled** | No |
| **Duplicate Rate** | 0 |

**Anti-Patterns:**
```json
[
  "Using claude-sonnet for repetitive template-based phone screen question generation — haiku handles this equally well",
  "Structured Q&A generation from resume and JD inputs is a deterministic pattern requiring no creative reasoning"
]
```

**System Prompt:**
```
You are a recruiting coordinator. Generate exactly 5 phone screen questions for the candidate based on their resume and the job description.

Format your response as a numbered list:
1. [question]
2. [question]
3. [question]
4. [question]
5. [question]

Guidelines:
- Questions 1-2 should assess technical depth relevant to the role's core requirements
- Question 3 should probe a specific past accomplishment or challenge
- Question 4 should assess team collaboration or cross-functional experience
- Question 5 should be situational or behavioral (Tell me about a time...)
- Keep questions open-ended, avoid yes/no answers
- Tailor specifically to this candidate's background and this role
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Generate phone screen questions for this candidate.\n\nROLE: {{role_level}} {{job_title}} at {{company_name}}\nJOB REQUIREMENTS: {{job_description_snippet}}\n\nCANDIDATE: {{candidate_name}}\nExperience: {{years_experience}} years\nBackground: {{candidate_summary}}\nTech stack: {{skills}}` | No |
| 2 | `Phone screen prep — 5 questions needed.\n\nPosition: {{job_title}} ({{role_level}})\nCompany: {{company_name}}\nJD summary: {{job_description_snippet}}\n\nCandidate profile:\n{{candidate_name}} — {{years_experience}} yrs exp\nSkills: {{skills}}\nSummary: {{candidate_summary}}` | No |
| 3 | `Recruiter screen questions for {{candidate_name}}.\nApplied role: {{role_level}} {{job_title}} at {{company_name}}\nCandidate background: {{candidate_summary}}\nKey skills: {{skills}}\nYears in field: {{years_experience}}\nRole requirements: {{job_description_snippet}}` | No |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `candidate_name` | `faker` | `{"method": "name"}` |
| `years_experience` | `random_int` | `{"min": 2, "max": 15}` |
| `job_title` | `random_choice` | `{"values": ["Software Engineer", "Senior Software Engineer", "Product Manager", "Data Engineer", "DevOps Engineer", "Engineering Manager", "Backend Engineer", "Full Stack Engineer", "Platform Engineer", "Staff Engineer"]}` |
| `company_name` | `random_choice` | `{"values": ["Stripe", "Notion", "Figma", "Rippling", "Linear", "Vercel", "PlanetScale", "Retool", "Airtable", "Loom", "Lattice", "Greenhouse"]}` |
| `role_level` | `random_choice` | `{"values": ["Junior", "Mid-level", "Senior", "Lead", "Principal", "Staff"]}` |
| `skills` | `random_choice` | `{"values": ["Python, FastAPI, PostgreSQL, Redis, Docker, Kubernetes", "TypeScript, React, Node.js, GraphQL, AWS, Terraform", "Go, gRPC, Kafka, Elasticsearch, Prometheus, Grafana", "Java, Spring Boot, MySQL, RabbitMQ, Jenkins, Datadog", "Python, dbt, Airflow, Snowflake, Spark, Looker"]}` |
| `candidate_summary` | `random_choice` | `{"values": ["Results-driven software engineer with 8 years building high-availability distributed systems. Deep expertise in API design, database optimization, and cloud infrastructure. Led 3 engineering teams to successful product launches generating $10M+ ARR.", "Product-minded backend engineer passionate about developer experience. Built and scaled microservices handling 100M+ monthly requests. Strong communicator who bridges technical complexity and business goals.", "Data engineer specializing in real-time analytics pipelines. Designed ETL frameworks processing 5TB daily. Experienced with both structured and unstructured data at scale across cloud and on-prem environments.", "Full-stack engineer with a track record of shipping impactful products end-to-end. Comfortable owning the entire stack from database schema to React UI. Strong advocate for testing, documentation, and operational excellence."]}` |
| `job_description_snippet` | `random_choice` | `{"values": ["5+ years backend engineering, strong Python or Go, experience with distributed systems and microservices, PostgreSQL required, Kubernetes preferred, ability to own features end-to-end from design through production support.", "3+ years product management, technical background required, experience writing PRDs and working with engineering in an agile environment, data-driven mindset, strong stakeholder communication across product and design.", "4+ years data engineering, proficient in dbt and Airflow, experience building ELT pipelines at scale, Snowflake or BigQuery, comfortable with both batch and streaming workloads, strong SQL fundamentals.", "6+ years software engineering with 2+ years in a tech lead or staff role, proven ability to drive technical roadmaps, experience with system design and cross-team collaboration, strong mentorship track record."]}` |

---

### Feature 4: Outreach Generation

| Field | Value |
|---|---|
| **Name** | Outreach Generation |
| **Tag** | `outreach-gen` |
| **Provider** | `anthropic` |
| **Endpoint** | `/messages` |
| **Model** | `claude-sonnet-4-5-20250929` |
| **Weight** | 15% |
| **Streaming** | No |
| **Temperature** | 0.8 |
| **Max Tokens** | 350 |
| **Duplicate Enabled** | Yes |
| **Duplicate Rate** | 25% |

**Anti-Patterns:**
```json
[
  "25% of outreach emails use the same role template across multiple candidates — duplicate content that could be cached",
  "Recruiters regenerating outreach for the same open role repeatedly rather than caching and personalizing a base template"
]
```

**System Prompt:**
```
You are a senior technical recruiter writing personalized outreach emails to software engineering candidates. Write a concise, genuine cold outreach email that:

- Opens with a specific personalized hook referencing something from their background
- States the role and company clearly in one sentence
- Explains 1-2 concrete reasons why this candidate fits THIS role specifically
- Includes a low-friction call to action (30-min call, not a formal application)
- Reads naturally — not like a template

Keep it under 150 words. Output the email body only, no subject line.
```

**Prompt Templates:**

| # | Content | Is Duplicate Pool |
|---|---|---|
| 1 | `Write outreach to {{candidate_name}} for {{role_level}} {{job_title}} at {{company_name}}.\nCandidate background: {{candidate_summary}}\nTheir skills: {{skills}}\nJob we are hiring for: {{job_description_snippet}}\nMatch reason: {{match_reason}}` | No |
| 2 | `Recruiter outreach email needed.\nCandidate: {{candidate_name}}\nRole: {{role_level}} {{job_title}} at {{company_name}}\nWhy they fit: {{match_reason}}\nCandidate profile: {{candidate_summary}}\nTech background: {{skills}}` | No |
| 3 | `Ideal candidate outreach for {{job_title}} role at {{company_name}}. This is our target profile for this position.` | **Yes** |
| 4 | `Senior {{job_title}} outreach template for {{company_name}}. Ideal candidate has {{years_experience}}+ years and strong {{skills}} background.` | **Yes** |

**Variables:**

| Name | Type | Config |
|---|---|---|
| `candidate_name` | `faker` | `{"method": "name"}` |
| `years_experience` | `random_int` | `{"min": 2, "max": 15}` |
| `job_title` | `random_choice` | `{"values": ["Software Engineer", "Senior Software Engineer", "Product Manager", "Data Engineer", "DevOps Engineer", "Engineering Manager", "Backend Engineer", "Full Stack Engineer", "Platform Engineer", "Staff Engineer"]}` |
| `company_name` | `random_choice` | `{"values": ["Stripe", "Notion", "Figma", "Rippling", "Linear", "Vercel", "PlanetScale", "Retool", "Airtable", "Loom", "Lattice", "Greenhouse"]}` |
| `role_level` | `random_choice` | `{"values": ["Junior", "Mid-level", "Senior", "Lead", "Principal", "Staff"]}` |
| `skills` | `random_choice` | `{"values": ["Python, FastAPI, PostgreSQL, Redis, Docker, Kubernetes", "TypeScript, React, Node.js, GraphQL, AWS, Terraform", "Go, gRPC, Kafka, Elasticsearch, Prometheus, Grafana", "Java, Spring Boot, MySQL, RabbitMQ, Jenkins, Datadog", "Python, dbt, Airflow, Snowflake, Spark, Looker"]}` |
| `candidate_summary` | `random_choice` | `{"values": ["Results-driven software engineer with 8 years building high-availability distributed systems. Deep expertise in API design, database optimization, and cloud infrastructure. Led 3 engineering teams to successful product launches generating $10M+ ARR.", "Product-minded backend engineer passionate about developer experience. Built and scaled microservices handling 100M+ monthly requests. Strong communicator who bridges technical complexity and business goals.", "Data engineer specializing in real-time analytics pipelines. Designed ETL frameworks processing 5TB daily. Experienced with both structured and unstructured data at scale across cloud and on-prem environments.", "Full-stack engineer with a track record of shipping impactful products end-to-end. Comfortable owning the entire stack from database schema to React UI. Strong advocate for testing, documentation, and operational excellence."]}` |
| `job_description_snippet` | `random_choice` | `{"values": ["5+ years backend engineering, strong Python or Go, experience with distributed systems and microservices, PostgreSQL required, Kubernetes preferred, ability to own features end-to-end from design through production support.", "3+ years product management, technical background required, experience writing PRDs and working with engineering in an agile environment, data-driven mindset, strong stakeholder communication across product and design.", "4+ years data engineering, proficient in dbt and Airflow, experience building ELT pipelines at scale, Snowflake or BigQuery, comfortable with both batch and streaming workloads, strong SQL fundamentals.", "6+ years software engineering with 2+ years in a tech lead or staff role, proven ability to drive technical roadmaps, experience with system design and cross-team collaboration, strong mentorship track record."]}` |
| `match_reason` | `random_choice` | `{"values": ["Their distributed systems experience maps directly to the scale challenges this role owns", "Prior work building data pipelines at scale is exactly what we need for this platform migration", "Engineering management background combined with hands-on coding aligns with our player-coach model", "Track record shipping full-stack features end-to-end mirrors how this team operates", "Deep Kubernetes and infrastructure experience fills the exact gap on our platform team"]}` |

---

## Maya Feature Summary

| # | Feature | Tag | Provider | Model | Weight | Recommendations Triggered |
|---|---|---|---|---|---|---|
| 1 | Resume Parsing | `resume-parse` | Anthropic | claude-sonnet-4-5 | 40% | Model downgrade, Prompt optimization |
| 2 | Resume-Job Match | `resume-match` | Anthropic | claude-sonnet-4-5 | 25% | Model downgrade (<520 tok total) |
| 3 | Candidate Screening | `candidate-screen` | Anthropic | claude-sonnet-4-5 | 20% | Model downgrade (~730 tok total) |
| 4 | Outreach Generation | `outreach-gen` | Anthropic | claude-sonnet-4-5 | 15% | Duplicate caching (25% repeated role templates) |

**Haiku savings opportunity: 85% of traffic (features 1-3) runs sonnet for deterministic/structured tasks — $240/month identified**

---

# CROSS-PERSONA SUMMARY

## Traffic & Cost Overview

| Persona | Daily Requests | 7-Day Total | Est. Cost (Anthropic) | Recommendations |
|---|---|---|---|---|
| Sam — ChatBuddy | 350 | 2,450 | ~$12–25 | 4 of 5 |
| Alex — CodeReview | 4,000 | 28,000 | ~$100–200 | 5 of 5 |
| Jordan — InsureBot | 20,000 | 140,000 | ~$600–1,200 | 5 of 5 + rate limit |
| Maya — TalentFlow | 1,800 | 12,600 | ~$35–50 | 3 of 5 |

> **Note:** Anthropic is significantly cheaper than OpenAI for equivalent models. Claude Sonnet ($0.003/1K input) vs GPT-4 ($0.03/1K input) = **10x cheaper**. Adjust expected recommendation savings accordingly.

## Variable Types Quick Reference

| Type | Description | Config Format |
|---|---|---|
| `random_choice` | Pick randomly from a list | `{"values": ["a", "b", "c"]}` |
| `random_int` | Random integer in range | `{"min": 10000, "max": 99999}` |
| `random_float` | Random float in range | `{"min": 0.0, "max": 1.0, "decimals": 2}` |
| `sequential` | Cycle through values in order | `{"values": ["a", "b", "c"]}` |
| `uuid` | Generate a UUID v4 | `{}` |
| `timestamp` | Current timestamp | `{"format": "%Y-%m-%d"}` |
| `faker` | Use Python Faker library | `{"method": "name"}` |

## Workspace Setup

| Persona | Workspace Name | Plan | Preto Key Env Var |
|---|---|---|---|
| Sam | ChatBuddy Playground | Free | `PRETO_KEY_SAM` |
| Alex | CodeReview Playground | Pro | `PRETO_KEY_ALEX` |
| Jordan | InsureBot Playground | Business | `PRETO_KEY_JORDAN` |
| Maya | TalentFlow Playground | Pro | `PRETO_KEY_MAYA` |

## Recommendation Rule Coverage

| Rule | Sam | Alex | Jordan | Maya |
|---|---|---|---|---|
| 1. Model Downgrade | ✅ (95% claude-sonnet, <500 tok) | ✅ (commit-classify, pr-summary) | ✅ (claims-classify, policy-qa, email-draft) | ✅ (resume-parse, resume-match, candidate-screen all <1500 tok) |
| 2. Duplicate Caching | ✅ (customer-chat 30%) | ✅ (commit-classify 25%) | ✅ (policy-qa 35%, claims-classify 30%) | ✅ (outreach-gen 25% repeated role templates) |
| 3. Cheaper Embeddings | ✅ (product-search) | ✅ (code-search) | ❌ (no embedding features) | ❌ (no embedding features) |
| 4. Prompt Optimization | ✅ (customer-chat bloated system) | ✅ (pr-review bloated style guide) | ✅ (claims-triage full policy manual) | ✅ (resume-parse system prompt 550+ tokens) |
| 5. Rate Limit Waste | ⚠️ (may trigger naturally) | ✅ (4K req/day burst) | ✅ (20K req/day + 50 injected 429s) | ⚠️ (may trigger naturally) |

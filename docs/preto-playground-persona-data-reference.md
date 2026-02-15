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

# CROSS-PERSONA SUMMARY

## Traffic & Cost Overview

| Persona | Daily Requests | 7-Day Total | Est. Cost (Anthropic) | Recommendations |
|---|---|---|---|---|
| Sam — ChatBuddy | 350 | 2,450 | ~$12–25 | 4 of 5 |
| Alex — CodeReview | 4,000 | 28,000 | ~$100–200 | 5 of 5 |
| Jordan — InsureBot | 20,000 | 140,000 | ~$600–1,200 | 5 of 5 + rate limit |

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

## Recommendation Rule Coverage

| Rule | Sam | Alex | Jordan |
|---|---|---|---|
| 1. Model Downgrade | ✅ (95% claude-sonnet, <500 tok) | ✅ (commit-classify, pr-summary) | ✅ (claims-classify, policy-qa, email-draft) |
| 2. Duplicate Caching | ✅ (customer-chat 30%) | ✅ (commit-classify 25%) | ✅ (policy-qa 35%, claims-classify 30%) |
| 3. Cheaper Embeddings | ✅ (product-search) | ✅ (code-search) | ❌ (no embedding features) |
| 4. Prompt Optimization | ✅ (customer-chat bloated system) | ✅ (pr-review bloated style guide) | ✅ (claims-triage full policy manual) |
| 5. Rate Limit Waste | ⚠️ (may trigger naturally) | ✅ (4K req/day burst) | ✅ (20K req/day + 50 injected 429s) |

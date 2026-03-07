"""Load NVIDIA NIM personas into the database.

Three personas that use NVIDIA NIM models (meta/llama, mistral, nemotron)
routed through preto-proxy at /v1/nvidia/chat/completions. Designed to
trigger all 5 recommendation rules.

Usage:
    python manage.py load_nvidia_personas
    python manage.py load_nvidia_personas --persona nova     # only NOVA
    python manage.py load_nvidia_personas --reset            # delete & recreate
"""

from django.core.management.base import BaseCommand

from personas.models import Feature, Persona, PromptTemplate, Variable

# NVIDIA NIM models available via integrate.api.nvidia.com
LLAMA_70B = "meta/llama-3.1-70b-instruct"
LLAMA_405B = "meta/llama-3.1-405b-instruct"
NEMOTRON = "nvidia/llama-3.1-nemotron-ultra-253b-v1"
MIXTRAL = "mistralai/mixtral-8x7b-instruct-v0.1"
LLAMA_8B = "meta/llama-3.1-8b-instruct"

PERSONAS = [
    # ── NOVA — AI Search Startup ───────────────────────────────────────────
    # 500 req/day, mostly llama-405b for simple tasks → model downgrade signal
    {
        "name": "Nova — AI Search",
        "slug": "nova-ai-search",
        "description": "Founding engineer at an AI-powered search startup. Using NVIDIA NIM for low-latency inference. LLM costs scaling faster than revenue.",
        "role": "Founding Engineer",
        "company": "Nova Search",
        "industry": "Search / Information Retrieval",
        "monthly_ai_spend": "$1,000–3,000",
        "pain_point": "Using llama-405b for simple query rewriting — 10x more expensive than needed.",
        "plan": "free",
        "prompt_logging": True,
        "daily_requests": 500,
        "default_days": 7,
        "preto_api_key": "${PRETO_KEY_NOVA}",
        "nvidia_api_key": "${NVIDIA_API_KEY}",
        "openai_api_key": "",
        "anthropic_api_key": "",
        "user_id_pool": ["user_001", "user_002", "user_003", "user_004", "user_005", "user_006", "user_007", "user_008", "user_009", "user_010"],
        "environment_distribution": {"production": 85, "development": 15},
        "error_injection": {
            "rate_limit_429": {"per_day": 3, "peak_hours_bias": True},
            "server_error_500": {"per_day": 1},
        },
        "expected_recommendations": [
            {"type": "model_downgrade", "trigger": "llama-405b for simple query rewriting with total_tokens < 300", "min_savings_monthly": 200},
            {"type": "duplicate_caching", "trigger": "repeated query expansion for common search terms", "min_savings_monthly": 50},
            {"type": "prompt_optimization", "trigger": "search system prompt bloated with full domain context", "min_savings_monthly": 80},
        ],
        "features": [
            {
                "name": "Query Rewrite",
                "tag": "query-rewrite",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": LLAMA_405B,  # anti-pattern: 405B for simple rewrite
                "weight": 50,
                "streaming": False,
                "temperature": 0.3,
                "max_tokens": 100,
                "duplicate_enabled": True,
                "duplicate_rate": 0.25,
                "system_prompt": (
                    "Rewrite the user's search query to improve retrieval. "
                    "Return ONLY the rewritten query, nothing else. "
                    "Make it more specific and add relevant synonyms.\n\n"
                    "Domain: {{domain}}\n"
                    "Search index contains: technical documentation, API references, tutorials, blog posts, forum discussions, GitHub issues, Stack Overflow answers, product pages, research papers, video transcripts"
                ),
                "anti_patterns": [
                    "Using llama-405b for 1-sentence query rewriting (llama-8b is sufficient)",
                    "Total tokens < 200 on most requests",
                    "Bloated system prompt with full domain context",
                    "25% duplicate queries for common terms",
                ],
                "prompts": [
                    ("{{query}}", False),
                    ("how to connect database", True),
                    ("authentication tutorial", True),
                    ("fix slow query", True),
                ],
                "variables": [
                    ("query", "random_choice", {"values": [
                        "how do I implement pagination",
                        "best way to cache API responses",
                        "websocket vs polling performance",
                        "docker container networking",
                        "react state management options",
                        "sql index optimization tips",
                        "python async await example",
                        "kubernetes pod scheduling",
                    ]}),
                    ("domain", "random_choice", {"values": ["software engineering", "developer tools", "cloud infrastructure", "frontend development", "backend APIs"]}),
                ],
            },
            {
                "name": "Result Ranking",
                "tag": "result-ranking",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": LLAMA_70B,
                "weight": 30,
                "streaming": False,
                "temperature": 0.0,
                "max_tokens": 200,
                "duplicate_enabled": False,
                "duplicate_rate": 0.0,
                "system_prompt": "You are a search relevance expert. Given a query and search results, re-rank them by relevance. Return ONLY a JSON array of result IDs in order of relevance, e.g. [3, 1, 4, 2].",
                "anti_patterns": [
                    "llama-70b for re-ranking — could use llama-8b for top-5 re-ranking",
                ],
                "prompts": [
                    ("Query: {{query}}\n\nResults:\n{{result_list}}\n\nRe-rank by relevance:", False),
                    ("Rank these {{result_count}} results for: {{query}}\n\n{{result_list}}", False),
                ],
                "variables": [
                    ("query", "random_choice", {"values": [
                        "implement rate limiting",
                        "JWT authentication best practices",
                        "microservices communication patterns",
                        "database schema design",
                        "API versioning strategies",
                    ]}),
                    ("result_list", "random_choice", {"values": [
                        "1. Rate Limiting in Node.js (Medium)\n2. express-rate-limit npm docs\n3. Nginx rate limiting guide\n4. Redis-based rate limiting tutorial\n5. API Gateway throttling docs",
                        "1. JWT.io introduction\n2. Auth0 JWT handbook\n3. OWASP JWT security\n4. Passport.js JWT strategy\n5. jsonwebtoken npm docs",
                    ]}),
                    ("result_count", "random_choice", {"values": ["5", "8", "10"]}),
                ],
            },
            {
                "name": "Answer Synthesis",
                "tag": "answer-synthesis",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": NEMOTRON,
                "weight": 20,
                "streaming": True,
                "temperature": 0.5,
                "max_tokens": 800,
                "duplicate_enabled": False,
                "duplicate_rate": 0.0,
                "system_prompt": "Synthesize a direct answer to the user's question using the provided search results. Cite sources. Keep answer under 3 paragraphs.",
                "anti_patterns": [
                    "Nemotron 253B is justified here for synthesis quality",
                ],
                "prompts": [
                    ("Question: {{query}}\n\nSources:\n{{sources}}\n\nSynthesize an answer:", False),
                    ("Using these results, answer: {{query}}\n\n{{sources}}", False),
                ],
                "variables": [
                    ("query", "random_choice", {"values": [
                        "What is the best way to handle database migrations in production?",
                        "How do I implement zero-downtime deployments?",
                        "What are the tradeoffs between REST and GraphQL?",
                        "How does Kubernetes handle pod scheduling?",
                        "What is the difference between process and thread?",
                    ]}),
                    ("sources", "random_choice", {"values": [
                        "Source 1 (Flyway docs): Run migrations before deployment. Use checksums.\nSource 2 (Liquibase blog): Always maintain rollback scripts.\nSource 3 (AWS guide): Blue-green deployments with schema changes.",
                        "Source 1 (Kubernetes docs): Scheduler uses predicates and priorities.\nSource 2 (CNCF blog): Node affinity rules affect placement.\nSource 3 (Google SRE): Resource requests vs limits matter.",
                    ]}),
                ],
            },
        ],
    },

    # ── REX — Enterprise Analytics Platform ───────────────────────────────
    # 5,000 req/day, high cost, multiple features, all 5 rules triggered
    {
        "name": "Rex — DataPulse Analytics",
        "slug": "rex-datapulse",
        "description": "Lead ML Engineer at an enterprise analytics SaaS. 5K LLM calls/day for natural language to SQL, report summarisation, and anomaly explanations.",
        "role": "Lead ML Engineer",
        "company": "DataPulse Analytics",
        "industry": "Business Intelligence / Analytics",
        "monthly_ai_spend": "$8,000–15,000",
        "pain_point": "NL-to-SQL uses Nemotron 253B — overkill. CFO wants 40% cost cut.",
        "plan": "pro",
        "prompt_logging": True,
        "daily_requests": 5000,
        "default_days": 7,
        "preto_api_key": "${PRETO_KEY_REX}",
        "nvidia_api_key": "${NVIDIA_API_KEY}",
        "openai_api_key": "",
        "anthropic_api_key": "",
        "user_id_pool": [f"analyst_{i:03d}" for i in range(1, 21)],
        "environment_distribution": {"production": 75, "staging": 20, "development": 5},
        "error_injection": {
            "rate_limit_429": {"per_day": 20, "peak_hours_bias": True},
            "server_error_500": {"per_day": 5},
        },
        "expected_recommendations": [
            {"type": "model_downgrade", "trigger": "nemotron-253b for simple NL-SQL with total_tokens < 600", "min_savings_monthly": 2000},
            {"type": "duplicate_caching", "trigger": "repeated metric summary requests for same dashboard", "min_savings_monthly": 400},
            {"type": "prompt_optimization", "trigger": "NL-SQL system prompt includes full schema (bloated)", "min_savings_monthly": 600},
            {"type": "rate_limit_waste", "trigger": "20+ rate limit errors per day from burst at report generation time", "min_savings_monthly": 300},
        ],
        "features": [
            {
                "name": "Natural Language to SQL",
                "tag": "nl-to-sql",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": NEMOTRON,  # anti-pattern: 253B for structured NL-SQL
                "weight": 35,
                "streaming": False,
                "temperature": 0.0,
                "max_tokens": 400,
                "duplicate_enabled": False,
                "duplicate_rate": 0.0,
                "system_prompt": (
                    "Convert the user's natural language question into a valid SQL query.\n"
                    "Return ONLY the SQL query, no explanation.\n\n"
                    "Database schema:\n"
                    "- events(id, user_id, event_type, properties JSONB, created_at)\n"
                    "- users(id, email, plan, company_id, created_at, last_seen_at)\n"
                    "- companies(id, name, plan, arr_usd, employee_count, industry, created_at)\n"
                    "- feature_usage(id, user_id, feature_name, used_at, duration_ms)\n"
                    "- subscriptions(id, company_id, plan, mrr_usd, started_at, cancelled_at)\n"
                    "- pageviews(id, user_id, path, referrer, duration_ms, created_at)\n"
                    "- api_calls(id, company_id, endpoint, status_code, latency_ms, created_at)\n\n"
                    "Use PostgreSQL syntax. Always include LIMIT unless user asks for all rows."
                ),
                "anti_patterns": [
                    "Using Nemotron 253B for structured NL-SQL (llama-70b is sufficient)",
                    "Bloated system prompt with full 7-table schema every request",
                    "Most queries are simple SELECTs with < 400 total tokens",
                ],
                "prompts": [
                    ("{{nl_question}}", False),
                    ("How many users signed up this week?", False),
                    ("Show me the top 10 companies by ARR", False),
                    ("Which features are most used in the last 30 days?", False),
                    ("What is the average session duration by plan?", False),
                ],
                "variables": [
                    ("nl_question", "random_choice", {"values": [
                        "Show me daily active users for the past 30 days",
                        "Which companies have churned in the last 90 days?",
                        "What is the conversion rate from free to pro this month?",
                        "List users who haven't logged in for over 14 days",
                        "Show API error rate by endpoint for today",
                        "How many companies upgraded their plan last quarter?",
                        "What features do churned companies use less than retained ones?",
                        "Show me the p95 API latency by endpoint this week",
                    ]}),
                ],
            },
            {
                "name": "Metric Summary",
                "tag": "metric-summary",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": LLAMA_405B,  # anti-pattern: 405B for 2-sentence summaries
                "weight": 30,
                "streaming": False,
                "temperature": 0.4,
                "max_tokens": 150,
                "duplicate_enabled": True,
                "duplicate_rate": 0.35,
                "system_prompt": "Summarize these metrics in 2 clear sentences for a business executive. Highlight the most important trend or anomaly. No bullet points.",
                "anti_patterns": [
                    "Using llama-405b for 2-sentence summaries (llama-8b is sufficient)",
                    "35% same dashboard metrics requested repeatedly — cache candidates",
                    "Max tokens 150 — clearly a small output task",
                ],
                "prompts": [
                    ("Dashboard: {{dashboard_name}}\nMetrics:\n{{metrics_data}}", False),
                    ("Weekly summary for {{dashboard_name}}:\n{{metrics_data}}", False),
                    ("MRR: ${{mrr}}k (+{{mrr_change}}% MoM). Active users: {{active_users}} (+{{user_change}}%). Churn: {{churn_rate}}%.", True),
                    ("API uptime: {{uptime}}%. Avg latency: {{latency}}ms. Error rate: {{error_rate}}%.", True),
                    ("New signups: {{signups}} this week. Conversion: {{conversion}}%. Top source: {{top_source}}.", True),
                ],
                "variables": [
                    ("dashboard_name", "random_choice", {"values": ["Revenue Overview", "User Growth", "API Health", "Feature Adoption", "Churn Analysis"]}),
                    ("metrics_data", "random_choice", {"values": [
                        "MRR: $124k (+8% MoM). New MRR: $18k. Expansion: $6k. Churn: $4k. Net new ARR: $240k.",
                        "WAU: 4,820 (+12%). DAU/WAU ratio: 0.42. New users: 340. Churned users: 28. Feature adoption: 67%.",
                        "P95 latency: 340ms (-15ms). Error rate: 0.3% (+0.1%). Uptime: 99.97%. API calls: 2.1M.",
                    ]}),
                    ("mrr", "random_int", {"min": 50, "max": 500}),
                    ("mrr_change", "random_float", {"min": -5.0, "max": 20.0, "decimals": 1}),
                    ("active_users", "random_int", {"min": 500, "max": 10000}),
                    ("user_change", "random_float", {"min": -10.0, "max": 30.0, "decimals": 1}),
                    ("churn_rate", "random_float", {"min": 0.5, "max": 8.0, "decimals": 1}),
                    ("uptime", "random_float", {"min": 98.0, "max": 100.0, "decimals": 2}),
                    ("latency", "random_int", {"min": 80, "max": 600}),
                    ("error_rate", "random_float", {"min": 0.0, "max": 2.0, "decimals": 2}),
                    ("signups", "random_int", {"min": 20, "max": 500}),
                    ("conversion", "random_float", {"min": 1.0, "max": 15.0, "decimals": 1}),
                    ("top_source", "random_choice", {"values": ["organic search", "paid ads", "referral", "product hunt", "direct"]}),
                ],
            },
            {
                "name": "Anomaly Explanation",
                "tag": "anomaly-explain",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": LLAMA_70B,
                "weight": 20,
                "streaming": True,
                "temperature": 0.4,
                "max_tokens": 500,
                "duplicate_enabled": False,
                "duplicate_rate": 0.0,
                "system_prompt": "You are a data analyst. Explain this metric anomaly in plain English. Suggest 2–3 likely root causes and one investigation step for each. Keep it under 250 words.",
                "anti_patterns": [
                    "llama-70b is reasonable here — anomaly explanation needs reasoning ability",
                ],
                "prompts": [
                    ("Metric: {{metric_name}}\nExpected: {{expected_value}}\nActual: {{actual_value}} ({{change_pct}}% {{direction}})\nContext: {{context}}", False),
                    ("Explain this anomaly:\n{{metric_name}} dropped {{change_pct}}% on {{date}}.\nBaseline: {{expected_value}} | Actual: {{actual_value}}", False),
                ],
                "variables": [
                    ("metric_name", "random_choice", {"values": ["Daily Active Users", "API error rate", "New MRR", "Feature adoption rate", "Average session duration", "Conversion rate free-to-paid"]}),
                    ("expected_value", "random_choice", {"values": ["4,200 users", "0.2%", "$22,000", "68%", "8.5 minutes", "4.2%"]}),
                    ("actual_value", "random_choice", {"values": ["2,800 users", "1.8%", "$11,000", "41%", "3.1 minutes", "1.9%"]}),
                    ("change_pct", "random_int", {"min": 15, "max": 65}),
                    ("direction", "random_choice", {"values": ["down", "up"]}),
                    ("date", "random_choice", {"values": ["Monday", "last Tuesday", "this morning", "yesterday afternoon"]}),
                    ("context", "random_choice", {"values": ["No deployments in the last 48 hours. Traffic is normal.", "New pricing page went live yesterday.", "Marketing ran a paid campaign this weekend.", "Infrastructure team performed maintenance on Sunday."]}),
                ],
            },
            {
                "name": "Report Chat",
                "tag": "report-chat",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": LLAMA_70B,
                "weight": 15,
                "streaming": True,
                "temperature": 0.6,
                "max_tokens": 600,
                "duplicate_enabled": False,
                "duplicate_rate": 0.0,
                "system_prompt": "You are a business intelligence assistant embedded in a dashboard. Answer questions about the user's data. Be concise and data-driven. If you need more context, ask one clarifying question.",
                "anti_patterns": [
                    "llama-70b is reasonable for conversational BI — no downgrade expected",
                ],
                "prompts": [
                    ("{{question}}", False),
                    ("Why did our conversion rate drop last week?", False),
                    ("Which customer segment is growing fastest?", False),
                    ("What happened to API latency yesterday?", False),
                ],
                "variables": [
                    ("question", "random_choice", {"values": [
                        "What drove the MRR increase this month?",
                        "Which features are correlated with lower churn?",
                        "How does our P95 latency compare to last quarter?",
                        "Which user cohort has the highest LTV?",
                        "Where are users dropping off in the onboarding flow?",
                        "What is our net revenue retention this quarter?",
                    ]}),
                ],
            },
        ],
    },

    # ── ZARA — AI Content Platform ─────────────────────────────────────────
    # 8,000 req/day, content generation, classification, all 5 rules triggered
    {
        "name": "Zara — ContentForge",
        "slug": "zara-contentforge",
        "description": "Head of AI at a content platform serving 200 publishers. 8K LLM calls/day for article tagging, headline generation, and moderation. $20K/month bill.",
        "role": "Head of AI",
        "company": "ContentForge",
        "industry": "Media / Content Technology",
        "monthly_ai_spend": "$15,000–25,000",
        "pain_point": "Paying Nemotron prices for simple content tagging. Moderation classification runs 8K/day.",
        "plan": "business",
        "prompt_logging": True,
        "daily_requests": 8000,
        "default_days": 7,
        "preto_api_key": "${PRETO_KEY_ZARA}",
        "nvidia_api_key": "${NVIDIA_API_KEY}",
        "openai_api_key": "",
        "anthropic_api_key": "",
        "user_id_pool": [f"publisher_{i:03d}" for i in range(1, 31)],
        "environment_distribution": {"production": 90, "staging": 8, "development": 2},
        "error_injection": {
            "rate_limit_429": {"per_day": 30, "peak_hours_bias": True},
            "server_error_500": {"per_day": 8},
        },
        "expected_recommendations": [
            {"type": "model_downgrade", "trigger": "llama-405b for content tagging with total_tokens < 200", "min_savings_monthly": 3000},
            {"type": "duplicate_caching", "trigger": "30% repeated headline requests for same article topic", "min_savings_monthly": 600},
            {"type": "prompt_optimization", "trigger": "moderation system prompt lists all 47 policy rules every call", "min_savings_monthly": 800},
            {"type": "rate_limit_waste", "trigger": "30+ rate limit errors per day during morning publish burst", "min_savings_monthly": 400},
        ],
        "features": [
            {
                "name": "Content Tagging",
                "tag": "content-tagging",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": LLAMA_405B,  # anti-pattern: 405B for simple classification
                "weight": 35,
                "streaming": False,
                "temperature": 0.0,
                "max_tokens": 80,
                "duplicate_enabled": False,
                "duplicate_rate": 0.0,
                "system_prompt": (
                    "Tag this article with 3–5 relevant topics from the list below. "
                    "Return ONLY a JSON array of tag strings.\n\n"
                    "Available tags: technology, artificial-intelligence, business, finance, politics, "
                    "sports, health, science, entertainment, travel, food, fashion, environment, "
                    "education, startup, crypto, gaming, automotive, real-estate, law"
                ),
                "anti_patterns": [
                    "Using llama-405b for 3-tag classification (llama-8b is more than sufficient)",
                    "Total tokens < 200 on most requests",
                    "80 token max — tiny output task on a huge model",
                ],
                "prompts": [
                    ("Title: {{title}}\nSnippet: {{snippet}}", False),
                    ("Article: {{title}}\n\n{{snippet}}", False),
                ],
                "variables": [
                    ("title", "random_choice", {"values": [
                        "OpenAI Raises $6.6B at $157B Valuation",
                        "Fed Cuts Interest Rates for First Time Since 2020",
                        "Apple Vision Pro Sales Disappoint Analysts",
                        "Scientists Discover New Treatment for Alzheimer's",
                        "Tesla Launches Budget Model Y in Europe",
                        "NBA Finals: Warriors Beat Celtics in Game 7",
                        "EU Passes Landmark AI Regulation Act",
                        "Bitcoin Hits New All-Time High of $80,000",
                    ]}),
                    ("snippet", "random_choice", {"values": [
                        "The artificial intelligence company closed its latest funding round led by Thrive Capital, with participation from Microsoft and other major investors.",
                        "The Federal Reserve lowered the benchmark interest rate by 25 basis points, citing cooling inflation and labor market softening.",
                        "Despite high expectations, the mixed reality headset has struggled to find mainstream adoption beyond enterprise use cases.",
                        "Researchers at MIT have identified a protein complex that may slow the progression of neurodegenerative diseases.",
                    ]}),
                ],
            },
            {
                "name": "Headline Generation",
                "tag": "headline-gen",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": MIXTRAL,
                "weight": 25,
                "streaming": False,
                "temperature": 0.8,
                "max_tokens": 120,
                "duplicate_enabled": True,
                "duplicate_rate": 0.30,
                "system_prompt": "Generate 3 alternative headlines for this article. Return ONLY a JSON array of 3 headline strings. Headlines should be engaging, accurate, and under 12 words each.",
                "anti_patterns": [
                    "30% of requests are for the same article topics — headlines could be cached",
                    "Mixtral for headline variants is reasonable but caching would save cost",
                ],
                "prompts": [
                    ("Topic: {{topic}}\nAngle: {{angle}}\nOriginal headline: {{original_headline}}", False),
                    ("Article topic: {{topic}}\nKey facts: {{key_facts}}", False),
                    ("Rewrite headlines for: AI funding round {{amount}}", True),
                    ("Rewrite headlines for: Fed interest rate decision", True),
                    ("Rewrite headlines for: tech company layoffs {{count}} employees", True),
                ],
                "variables": [
                    ("topic", "random_choice", {"values": ["AI investment", "central bank policy", "tech earnings", "climate policy", "startup IPO", "sports championship", "drug approval", "market crash"]}),
                    ("angle", "random_choice", {"values": ["breaking news", "analysis", "opinion", "explainer", "feature story"]}),
                    ("original_headline", "random_choice", {"values": [
                        "Company Raises Funding",
                        "Scientists Make Discovery",
                        "Government Announces Policy",
                        "Market Reaches New High",
                        "CEO Steps Down",
                    ]}),
                    ("key_facts", "random_choice", {"values": [
                        "$2B raised, 500 employees, Series D round",
                        "Study of 10,000 patients, 40% improvement, peer-reviewed",
                        "Effective January 2025, affects 50M residents, bipartisan support",
                    ]}),
                    ("amount", "random_choice", {"values": ["$500M", "$1.2B", "$3B", "$200M"]}),
                    ("count", "random_int", {"min": 100, "max": 5000}),
                ],
            },
            {
                "name": "Content Moderation",
                "tag": "content-moderation",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": LLAMA_70B,
                "weight": 25,
                "streaming": False,
                "temperature": 0.0,
                "max_tokens": 60,
                "duplicate_enabled": False,
                "duplicate_rate": 0.0,
                "system_prompt": (
                    "Classify user-generated content. Return ONLY a JSON object: "
                    "{\"verdict\": \"approved|review|rejected\", \"reason\": \"one sentence\"}\n\n"
                    "Moderation policy:\n"
                    "- Rejected: hate speech, explicit violence, CSAM, doxxing, spam, illegal content, "
                    "  coordinated inauthentic behavior, impersonation, medical misinformation, "
                    "  financial fraud, harassment, threats, self-harm promotion\n"
                    "- Review: borderline content, satire, news about sensitive topics, "
                    "  strong language, adult themes, political controversy, unverified claims, "
                    "  potential copyright, age-gating needed\n"
                    "- Approved: all other content"
                ),
                "anti_patterns": [
                    "Moderation policy lists 13+ rules in system prompt every single call — compress to a lookup",
                    "llama-70b is reasonable for moderation nuance — no model downgrade expected",
                ],
                "prompts": [
                    ("Content type: {{content_type}}\nUser: {{user_id}}\n\n{{content}}", False),
                    ("Moderate this {{content_type}}:\n\n{{content}}", False),
                ],
                "variables": [
                    ("content_type", "random_choice", {"values": ["comment", "article", "headline", "user bio", "forum post"]}),
                    ("user_id", "random_choice", {"values": ["user_4521", "user_8834", "user_1203", "user_9967", "user_3341"]}),
                    ("content", "random_choice", {"values": [
                        "Great article! Really enjoyed the analysis on market trends.",
                        "This is completely false. The author clearly has no idea what they're talking about.",
                        "Buy cheap followers now! 10,000 followers for $5. DM me.",
                        "I disagree with the policy but I understand why they made this decision.",
                        "Can someone help me understand the economic implications here?",
                        "The CEO should be fired immediately. This is a disaster for shareholders.",
                        "First time reading this publication. Really impressive journalism.",
                    ]}),
                ],
            },
            {
                "name": "Article Summary",
                "tag": "article-summary",
                "provider": "nvidia",
                "endpoint": "/chat/completions",
                "model": LLAMA_8B,
                "weight": 15,
                "streaming": True,
                "temperature": 0.3,
                "max_tokens": 200,
                "duplicate_enabled": False,
                "duplicate_rate": 0.0,
                "system_prompt": "Summarize this article in 2–3 sentences for a social media preview. Focus on the key news value. No clickbait.",
                "anti_patterns": [
                    "llama-8b is a good choice here — summarization is well within its capability",
                ],
                "prompts": [
                    ("Title: {{title}}\n\n{{article_body}}", False),
                    ("Summarize for social: {{title}}\n\n{{article_body}}", False),
                ],
                "variables": [
                    ("title", "random_choice", {"values": [
                        "Central Bank Raises Rates to Combat Inflation",
                        "New Study Links Sleep Quality to Long-Term Health",
                        "Tech Giant Reports Record Q3 Revenue",
                        "Climate Summit Reaches Historic Agreement",
                        "Startup Disrupts $50B Insurance Market",
                    ]}),
                    ("article_body", "random_choice", {"values": [
                        "The Federal Reserve raised interest rates by 50 basis points on Wednesday, the largest single increase in 22 years, as it battles inflation running at a four-decade high. Fed Chair Jerome Powell said further increases were likely at upcoming meetings.",
                        "Researchers at Stanford found that adults who sleep less than 6 hours per night are 45% more likely to develop cardiovascular disease. The 10-year study followed 50,000 participants across 8 countries.",
                        "Apple reported $94.9 billion in quarterly revenue, beating analyst expectations of $88.9 billion. Services revenue hit an all-time high of $23.2 billion, driven by App Store, Apple Music, and Apple TV+ subscriptions.",
                    ]}),
                ],
            },
        ],
    },
]


# ---------------------------------------------------------------------------
# Command
# ---------------------------------------------------------------------------


class Command(BaseCommand):
    help = "Load Nova, Rex, and Zara NVIDIA NIM personas into the database"

    def add_arguments(self, parser):
        parser.add_argument(
            "--persona",
            choices=["nova", "rex", "zara"],
            default=None,
            help="Load only one persona (default: all three)",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing persona + features before recreating",
        )

    def handle(self, *args, **options):
        filter_slug = {
            "nova": "nova-ai-search",
            "rex": "rex-datapulse",
            "zara": "zara-contentforge",
        }.get(options["persona"])

        for pdata in PERSONAS:
            if filter_slug and pdata["slug"] != filter_slug:
                continue
            self._load_persona(pdata, reset=options["reset"])

        self.stdout.write(self.style.SUCCESS("\n✅ Done"))

    def _load_persona(self, pdata: dict, reset: bool) -> None:
        slug = pdata["slug"]

        if reset:
            deleted, _ = Persona.objects.filter(slug=slug).delete()
            if deleted:
                self.stdout.write(f"  🗑  Deleted existing persona: {slug}")

        persona, created = Persona.objects.update_or_create(
            slug=slug,
            defaults={
                "name": pdata["name"],
                "description": pdata["description"],
                "role": pdata["role"],
                "company": pdata["company"],
                "industry": pdata["industry"],
                "monthly_ai_spend": pdata["monthly_ai_spend"],
                "pain_point": pdata["pain_point"],
                "plan": pdata["plan"],
                "prompt_logging": pdata["prompt_logging"],
                "daily_requests": pdata["daily_requests"],
                "default_days": pdata["default_days"],
                "preto_api_key": pdata["preto_api_key"],
                "nvidia_api_key": pdata["nvidia_api_key"],
                "openai_api_key": pdata["openai_api_key"],
                "anthropic_api_key": pdata["anthropic_api_key"],
                "user_id_pool": pdata["user_id_pool"],
                "environment_distribution": pdata["environment_distribution"],
                "error_injection": pdata["error_injection"],
                "expected_recommendations": pdata["expected_recommendations"],
                "is_active": True,
            },
        )
        action = "Created" if created else "Updated"
        self.stdout.write(f"\n{'✨' if created else '🔄'} {action} persona: {persona.name}")

        total_weight = sum(f["weight"] for f in pdata["features"])
        if total_weight != 100:
            self.stdout.write(
                self.style.WARNING(f"  ⚠  Feature weights sum to {total_weight} (expected 100)")
            )

        for fdata in pdata["features"]:
            self._load_feature(persona, fdata)

    def _load_feature(self, persona: Persona, fdata: dict) -> None:
        defaults = {
            "name": fdata["name"],
            "provider": fdata["provider"],
            "endpoint": fdata["endpoint"],
            "model": fdata["model"],
            "weight": fdata["weight"],
            "streaming": fdata["streaming"],
            "duplicate_enabled": fdata["duplicate_enabled"],
            "duplicate_rate": fdata["duplicate_rate"],
            "system_prompt": fdata["system_prompt"],
            "anti_patterns": fdata["anti_patterns"],
            "is_active": True,
        }
        if fdata["temperature"] is not None:
            defaults["temperature"] = fdata["temperature"]
        if fdata["max_tokens"] is not None:
            defaults["max_tokens"] = fdata["max_tokens"]

        feature, created = Feature.objects.update_or_create(
            persona=persona,
            tag=fdata["tag"],
            defaults=defaults,
        )
        action = "+" if created else "~"
        self.stdout.write(
            f"  {action} Feature [{fdata['tag']}] "
            f"{fdata['provider']}/{fdata['model']} weight={fdata['weight']}%"
        )

        # Prompts — recreate on each run
        feature.prompts.all().delete()
        for content, is_dup in fdata["prompts"]:
            PromptTemplate.objects.create(
                feature=feature,
                content=content,
                is_duplicate_pool=is_dup,
                is_active=True,
            )
        self.stdout.write(
            f"    prompts={len(fdata['prompts'])}  "
            f"dup_pool={sum(1 for _, d in fdata['prompts'] if d)}"
        )

        # Variables — recreate on each run
        feature.variables.all().delete()
        for name, vtype, config in fdata["variables"]:
            Variable.objects.create(
                feature=feature,
                name=name,
                variable_type=vtype,
                config=config,
            )

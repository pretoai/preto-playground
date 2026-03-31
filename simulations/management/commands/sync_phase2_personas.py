"""Create or update Phase 2 ICP-gap personas from the playground upgrade spec."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from personas.models import Feature, Persona, PromptTemplate, Variable

DEFAULT_SOURCE = "../preto-docs/playground-upgrade.txt"


def _feature(
    *,
    name: str,
    tag: str,
    provider: str,
    endpoint: str,
    model: str,
    weight: int,
    prompts: list[tuple[str, bool]],
    variables: list[tuple[str, str, dict[str, Any]]],
    system_prompt: str = "",
    streaming: bool = False,
    temperature: float | None = None,
    max_tokens: int | None = None,
    duplicate_enabled: bool = False,
    duplicate_rate: float = 0.0,
    anti_patterns: list[str] | None = None,
    request_config: dict[str, Any] | None = None,
    extra_headers: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "name": name,
        "tag": tag,
        "provider": provider,
        "endpoint": endpoint,
        "model": model,
        "weight": weight,
        "streaming": streaming,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "system_prompt": system_prompt,
        "duplicate_enabled": duplicate_enabled,
        "duplicate_rate": duplicate_rate,
        "anti_patterns": anti_patterns or [],
        "request_config": request_config or {},
        "extra_headers": extra_headers or {},
        "prompts": prompts,
        "variables": variables,
    }


PHASE2_PERSONAS: list[dict[str, Any]] = [
    {
        "name": "Vera — VoiceFlow Assist",
        "slug": "vera-voiceflow",
        "description": "Voice AI team proxying LLM and TTS traffic through Preto. Optimized to exercise character-based audio billing, duplicate phrases, and provider-specific TTS routing.",
        "role": "Voice Platform Lead",
        "company": "VoiceFlow Assist",
        "industry": "Voice AI",
        "monthly_ai_spend": "$12,000-25,000",
        "pain_point": "TTS spend is larger than LLM spend, but the team lacks per-call visibility and repeated phrases are regenerated constantly.",
        "plan": "business",
        "prompt_logging": True,
        "daily_requests": 6000,
        "default_days": 7,
        "preto_api_key": "${PRETO_KEY_VERA}",
        "openai_api_key": "${OPENAI_API_KEY}",
        "anthropic_api_key": "${ANTHROPIC_API_KEY}",
        "nvidia_api_key": "",
        "user_id_pool": [f"caller_{i:03d}" for i in range(1, 21)],
        "environment_distribution": {"production": 85, "staging": 15},
        "error_injection": {"invalid_model": {"rate": 0.01}},
        "expected_recommendations": [
            "duplicate_caching",
            "prompt_optimization",
            "model_downgrade",
        ],
        "features": [
            _feature(
                name="Voice Assistant Chat",
                tag="voice-assistant-chat",
                provider="openai",
                endpoint="/chat/completions",
                model="gpt-4o",
                weight=35,
                max_tokens=200,
                temperature=0.3,
                system_prompt="You are the orchestration model behind a phone support assistant. Keep replies short and action oriented.",
                anti_patterns=["Large chat model used for narrow support triage before TTS playback"],
                prompts=[
                    ("Customer intent: {{intent}}\nAccount tier: {{tier}}\nRespond with the next spoken reply.", False),
                    ("Caller says: {{intent}}\nReturn one concise voice-ready sentence.", False),
                ],
                variables=[
                    ("intent", "random_choice", {"values": [
                        "I need to reset my password",
                        "Where is my order",
                        "I want to cancel my subscription",
                        "Connect me to billing",
                    ]}),
                    ("tier", "random_choice", {"values": ["free", "pro", "business"]}),
                ],
            ),
            _feature(
                name="ElevenLabs Reply Synthesis",
                tag="voice-reply-elevenlabs",
                provider="elevenlabs",
                endpoint="/text-to-speech/{{voice_id}}/stream",
                model="multilingual-v2",
                weight=30,
                streaming=True,
                duplicate_enabled=True,
                duplicate_rate=0.35,
                anti_patterns=[
                    "Multilingual TTS model used for English-only phrases",
                    "Same greetings and confirmations synthesized repeatedly",
                ],
                request_config={"api_key_env": "${ELEVENLABS_API_KEY}", "voice_settings": {"stability": 0.4, "similarity_boost": 0.8}},
                prompts=[
                    ("{{phrase}}", False),
                    ("Thanks for calling. One moment while I check that for you.", True),
                    ("Your request has been completed successfully.", True),
                    ("I can transfer you to a specialist now.", True),
                ],
                variables=[
                    ("phrase", "random_choice", {"values": [
                        "Your package will arrive tomorrow between 2 and 4 PM.",
                        "I found your account and sent a password reset link.",
                        "Billing has updated your card ending in 4242.",
                        "Your support ticket has been escalated.",
                    ]}),
                    ("voice_id", "random_choice", {"values": ["voice_en_support_01", "voice_en_support_02"]}),
                ],
            ),
            _feature(
                name="Deepgram Notification Synthesis",
                tag="voice-reply-deepgram",
                provider="deepgram",
                endpoint="/speak",
                model="aura-2",
                weight=20,
                streaming=False,
                duplicate_enabled=True,
                duplicate_rate=0.2,
                anti_patterns=["Common follow-up phrases regenerated instead of cached"],
                request_config={"api_key_env": "${DEEPGRAM_API_KEY}", "encoding": "mp3"},
                prompts=[
                    ("{{notification_text}}", False),
                    ("Your verification code expires in ten minutes.", True),
                    ("This call may be recorded for quality assurance.", True),
                ],
                variables=[
                    ("notification_text", "random_choice", {"values": [
                        "Your appointment is confirmed for tomorrow morning.",
                        "A technician will arrive in thirty minutes.",
                        "Your callback request has been received.",
                    ]}),
                ],
            ),
            _feature(
                name="OpenAI Backup TTS",
                tag="voice-reply-openai-tts",
                provider="openai",
                endpoint="/audio/speech",
                model="tts-1-hd",
                weight=15,
                streaming=False,
                duplicate_enabled=True,
                duplicate_rate=0.15,
                anti_patterns=["High-cost OpenAI TTS model used for short boilerplate confirmations"],
                request_config={"voice": "alloy", "response_format": "mp3"},
                prompts=[
                    ("{{backup_phrase}}", False),
                    ("Your identity has been verified.", True),
                ],
                variables=[
                    ("backup_phrase", "random_choice", {"values": [
                        "Your call summary has been emailed to you.",
                        "I have updated your shipping preferences.",
                        "Your request is now in progress.",
                    ]}),
                ],
            ),
        ],
    },
    {
        "name": "Dora — DocuPilot",
        "slug": "dora-docupilot",
        "description": "Document AI platform processing contracts and policy documents with highly repetitive prompts that should trigger semantic clustering recommendations.",
        "role": "Document AI Lead",
        "company": "DocuPilot",
        "industry": "Document AI",
        "monthly_ai_spend": "$18,000-40,000",
        "pain_point": "Prompts differ only by document names and IDs, so exact hashing misses most cacheable work.",
        "plan": "business",
        "prompt_logging": True,
        "daily_requests": 4500,
        "default_days": 7,
        "preto_api_key": "${PRETO_KEY_DORA}",
        "openai_api_key": "${OPENAI_API_KEY}",
        "anthropic_api_key": "${ANTHROPIC_API_KEY}",
        "nvidia_api_key": "",
        "user_id_pool": [f"doc_user_{i:03d}" for i in range(1, 16)],
        "environment_distribution": {"production": 80, "staging": 20},
        "error_injection": {},
        "expected_recommendations": [
            "semantic_caching",
            "duplicate_caching",
            "prompt_optimization",
        ],
        "features": [
            _feature(
                name="Contract Summary",
                tag="contract-summary",
                provider="anthropic",
                endpoint="/messages",
                model="claude-sonnet-4-5",
                weight=45,
                max_tokens=400,
                system_prompt="Summarize enterprise contracts for legal ops. Capture renewal terms, pricing, liabilities, and termination clauses in a fixed JSON shape.",
                anti_patterns=[
                    "Near-identical summarization prompts differ only by file name and contract party",
                    "Prompt logging produces enough text for semantic clustering",
                ],
                prompts=[
                    ("Summarize contract {{document_name}} for {{client_name}}. Focus on renewal terms, pricing, liabilities, and unusual clauses.\n\n{{document_excerpt}}", False),
                    ("Create a clause summary for {{document_name}} signed by {{client_name}}. Highlight pricing, obligations, and termination.\n\n{{document_excerpt}}", False),
                ],
                variables=[
                    ("document_name", "random_choice", {"values": ["msa_2026_alpha.pdf", "msa_2026_beta.pdf", "vendor_addendum_431.pdf", "renewal_packet_09.pdf"]}),
                    ("client_name", "random_choice", {"values": ["Northstar Health", "Summit Freight", "Cobalt Energy", "Pine Ridge Bank"]}),
                    ("document_excerpt", "random_choice", {"values": [
                        "Term renews automatically each year unless either party gives 45 days notice. Annual fee is $48,000 with a 7% uplift at renewal.",
                        "Customer may terminate for cause after a 30-day cure period. Liability is capped at fees paid in the prior 12 months.",
                        "Vendor must maintain SOC 2 and cyber insurance. Payment terms net 30. Price lock applies until March 2027.",
                    ]}),
                ],
            ),
            _feature(
                name="Policy Extraction",
                tag="policy-extraction",
                provider="openai",
                endpoint="/chat/completions",
                model="gpt-4o",
                weight=35,
                max_tokens=220,
                temperature=0.0,
                system_prompt="Extract policy metadata and deadlines from uploaded policy documents. Return compact JSON only.",
                anti_patterns=["Expensive model used for structured extraction across extremely similar docs"],
                prompts=[
                    ("Extract effective date, jurisdiction, renewal deadline, and approver from {{policy_name}}.\n\n{{policy_excerpt}}", False),
                    ("Read {{policy_name}} and return key compliance dates and approver.\n\n{{policy_excerpt}}", False),
                ],
                variables=[
                    ("policy_name", "random_choice", {"values": ["benefits_policy_2026.docx", "remote_work_standard.docx", "security_policy_q2.docx"]}),
                    ("policy_excerpt", "random_choice", {"values": [
                        "Effective April 1 2026. Policy owner: VP People. Mandatory review every six months. Applies to US employees.",
                        "Jurisdiction: California and New York. Annual review required. Approver: Chief Compliance Officer.",
                    ]}),
                ],
            ),
            _feature(
                name="Template Classification",
                tag="template-classify",
                provider="openai",
                endpoint="/embeddings",
                model="text-embedding-3-large",
                weight=20,
                anti_patterns=["Large embedding model used for short document template strings"],
                prompts=[
                    ("{{template_text}}", False),
                ],
                variables=[
                    ("template_text", "random_choice", {"values": [
                        "standard procurement agreement with indemnity addendum",
                        "employee confidentiality policy for contractors",
                        "renewal notice with annual pricing adjustment",
                    ]}),
                ],
            ),
        ],
    },
    {
        "name": "Sela — PipelineDraft",
        "slug": "sela-pipelinedraft",
        "description": "Sales AI company where drafting and research workloads should be split for auto-routing presets.",
        "role": "Revenue Systems Lead",
        "company": "PipelineDraft",
        "industry": "Sales AI",
        "monthly_ai_spend": "$10,000-22,000",
        "pain_point": "Short email drafting calls use the same expensive model as prospect research.",
        "plan": "pro",
        "prompt_logging": True,
        "daily_requests": 3200,
        "default_days": 7,
        "preto_api_key": "${PRETO_KEY_SELA}",
        "openai_api_key": "${OPENAI_API_KEY}",
        "anthropic_api_key": "",
        "nvidia_api_key": "",
        "user_id_pool": [f"sdr_{i:03d}" for i in range(1, 12)],
        "environment_distribution": {"production": 90, "staging": 10},
        "error_injection": {},
        "expected_recommendations": ["model_downgrade", "prompt_optimization"],
        "features": [
            _feature(
                name="Email Draft",
                tag="email-draft",
                provider="openai",
                endpoint="/chat/completions",
                model="gpt-4o",
                weight=55,
                max_tokens=180,
                temperature=0.6,
                system_prompt="Write outbound sales emails using the provided prospect context and CTA. Keep to 120 words.",
                anti_patterns=["Short drafting workload should be routed to a cheaper model"],
                prompts=[
                    ("Prospect: {{prospect_name}}\nRole: {{role}}\nCompany: {{company}}\nPain point: {{pain_point}}\nCTA: {{cta}}\nDraft the email.", False),
                ],
                variables=[
                    ("prospect_name", "faker", {"method": "name"}),
                    ("role", "random_choice", {"values": ["VP Sales", "Head of RevOps", "Director of Demand Gen"]}),
                    ("company", "faker", {"method": "company"}),
                    ("pain_point", "random_choice", {"values": ["poor lead routing", "manual CRM cleanup", "slow follow-up speed"]}),
                    ("cta", "random_choice", {"values": ["15-minute intro call", "demo next week", "quick async walkthrough"]}),
                ],
            ),
            _feature(
                name="Prospect Research",
                tag="prospect-research",
                provider="openai",
                endpoint="/chat/completions",
                model="gpt-4o",
                weight=45,
                max_tokens=500,
                temperature=0.3,
                system_prompt="Research a target account and produce a concise sales brief with triggers, initiatives, and likely objections.",
                anti_patterns=["Drafting and research share one expensive model despite very different complexity"],
                prompts=[
                    ("Company: {{target_company}}\nIndustry: {{industry}}\nRecent trigger: {{trigger}}\nCreate a research brief.", False),
                ],
                variables=[
                    ("target_company", "faker", {"method": "company"}),
                    ("industry", "random_choice", {"values": ["SaaS", "fintech", "healthcare IT", "logistics"]}),
                    ("trigger", "random_choice", {"values": ["new VP hired", "recent funding round", "expansion to Europe", "product launch"]}),
                ],
            ),
        ],
    },
    {
        "name": "Fina — LedgerSense",
        "slug": "fina-ledgersense",
        "description": "Fintech AI platform running repetitive template-based analysis suited to model routing and caching rules.",
        "role": "AI Product Manager",
        "company": "LedgerSense",
        "industry": "Fintech AI",
        "monthly_ai_spend": "$14,000-28,000",
        "pain_point": "Template financial analyses reuse the same prompt structure but still hit premium models every time.",
        "plan": "business",
        "prompt_logging": True,
        "daily_requests": 3800,
        "default_days": 7,
        "preto_api_key": "${PRETO_KEY_FINA}",
        "openai_api_key": "${OPENAI_API_KEY}",
        "anthropic_api_key": "",
        "nvidia_api_key": "",
        "user_id_pool": [f"analyst_{i:03d}" for i in range(1, 14)],
        "environment_distribution": {"production": 88, "staging": 12},
        "error_injection": {},
        "expected_recommendations": ["model_downgrade", "duplicate_caching"],
        "features": [
            _feature(
                name="Template Risk Analysis",
                tag="template-analysis",
                provider="openai",
                endpoint="/chat/completions",
                model="gpt-4o",
                weight=65,
                max_tokens=260,
                temperature=0.1,
                duplicate_enabled=True,
                duplicate_rate=0.25,
                system_prompt="Assess the supplied portfolio snapshot and return a concise risk summary with one risk score and three observations.",
                anti_patterns=["Repeated template analysis pattern is a strong routing candidate"],
                prompts=[
                    ("Portfolio template {{template_id}}\nSector: {{sector}}\nExposure: {{exposure}}\nVolatility: {{volatility}}\nProduce the analysis.", False),
                    ("Portfolio template {{template_id}}\nSector: {{sector}}\nExposure: {{exposure}}\nVolatility: {{volatility}}\nProduce the analysis.", True),
                ],
                variables=[
                    ("template_id", "random_choice", {"values": ["fin-rpt-001", "fin-rpt-002", "fin-rpt-003"]}),
                    ("sector", "random_choice", {"values": ["commercial lending", "payments", "consumer credit", "treasury"]}),
                    ("exposure", "random_choice", {"values": ["$2.4M", "$8.7M", "$14.2M"]}),
                    ("volatility", "random_choice", {"values": ["low", "medium", "high"]}),
                ],
            ),
            _feature(
                name="Analyst Explanation",
                tag="analyst-explanation",
                provider="openai",
                endpoint="/chat/completions",
                model="gpt-4o",
                weight=35,
                max_tokens=420,
                temperature=0.4,
                system_prompt="Explain a portfolio risk movement in plain English for an internal analyst team.",
                anti_patterns=["Lower complexity than the model choice implies for many requests"],
                prompts=[
                    ("Explain why {{portfolio_name}} moved from {{old_score}} to {{new_score}}. Supporting notes: {{notes}}", False),
                ],
                variables=[
                    ("portfolio_name", "random_choice", {"values": ["SMB Lending", "APAC Treasury", "Consumer Cards"]}),
                    ("old_score", "random_int", {"min": 20, "max": 60}),
                    ("new_score", "random_int", {"min": 40, "max": 90}),
                    ("notes", "random_choice", {"values": ["delinquencies increased", "sector concentration widened", "payment volume normalized"]}),
                ],
            ),
        ],
    },
    {
        "name": "Ari — AgentGrid",
        "slug": "ari-agentgrid",
        "description": "Agent infrastructure workload designed to emit grouped run IDs so Preto can aggregate cost per execution.",
        "role": "Agent Platform Engineer",
        "company": "AgentGrid",
        "industry": "Agent Infrastructure",
        "monthly_ai_spend": "$9,000-18,000",
        "pain_point": "Multi-step runs are expensive, but costs are only visible as loose feature-level traffic.",
        "plan": "pro",
        "prompt_logging": True,
        "daily_requests": 2800,
        "default_days": 7,
        "preto_api_key": "${PRETO_KEY_ARI}",
        "openai_api_key": "${OPENAI_API_KEY}",
        "anthropic_api_key": "${ANTHROPIC_API_KEY}",
        "nvidia_api_key": "",
        "user_id_pool": [f"agent_user_{i:03d}" for i in range(1, 10)],
        "environment_distribution": {"production": 85, "staging": 15},
        "error_injection": {},
        "expected_recommendations": ["prompt_optimization"],
        "features": [
            _feature(
                name="Customer Research Agent",
                tag="customer-research-agent",
                provider="anthropic",
                endpoint="/messages",
                model="claude-sonnet-4-5",
                weight=60,
                max_tokens=500,
                temperature=0.4,
                system_prompt="You are one step inside a multi-call research agent. Read the evidence and produce the next structured research artifact only.",
                request_config={},
                extra_headers={"X-Preto-Agent-Run-Id": "run_{{agent_run_id}}"},
                anti_patterns=["Agent runs fan out across many steps and should be grouped by run id"],
                prompts=[
                    ("Step {{step_name}} for account {{account_name}}. Evidence:\n{{evidence}}\nReturn the next artifact.", False),
                ],
                variables=[
                    ("agent_run_id", "sequential", {"values": ["1001", "1001", "1001", "1002", "1002", "1003", "1003", "1003"]}),
                    ("step_name", "random_choice", {"values": ["discovery", "summarization", "objection-mapping", "email-brief"]}),
                    ("account_name", "faker", {"method": "company"}),
                    ("evidence", "random_choice", {"values": [
                        "Recent hiring in sales ops, expansion to EMEA, and a new VP Revenue.",
                        "Mentions of manual lead assignment, low CRM hygiene, and missed follow-up SLAs.",
                        "Usage spike in onboarding workflows and support ticket volume.",
                    ]}),
                ],
            ),
            _feature(
                name="Tool Call Reflection",
                tag="tool-call-reflection",
                provider="openai",
                endpoint="/chat/completions",
                model="gpt-4o-mini",
                weight=40,
                max_tokens=180,
                temperature=0.2,
                extra_headers={"X-Preto-Agent-Run-Id": "run_{{agent_run_id}}"},
                anti_patterns=["Small reflective calls should still roll up under the same run id"],
                prompts=[
                    ("Reflect on tool output for run {{agent_run_id}}: {{tool_output}}", False),
                ],
                variables=[
                    ("agent_run_id", "sequential", {"values": ["1001", "1001", "1002", "1002", "1003", "1003"]}),
                    ("tool_output", "random_choice", {"values": [
                        "CRM query returned 18 active opportunities and 3 stale accounts.",
                        "Web enrichment found new funding round and 12 hiring roles.",
                        "Knowledge base search returned 4 onboarding friction documents.",
                    ]}),
                ],
            ),
        ],
    },
    {
        "name": "Coda — RepoPilot",
        "slug": "coda-repopilot",
        "description": "Code AI assistant tuned to create oversized context windows and surface context-utilization analysis.",
        "role": "Developer Tools Lead",
        "company": "RepoPilot",
        "industry": "Code AI",
        "monthly_ai_spend": "$20,000-45,000",
        "pain_point": "Every coding call ships massive repository context, but the team only sees token totals, not utilization percentage.",
        "plan": "business",
        "prompt_logging": True,
        "daily_requests": 5200,
        "default_days": 7,
        "preto_api_key": "${PRETO_KEY_CODA}",
        "openai_api_key": "${OPENAI_API_KEY}",
        "anthropic_api_key": "",
        "nvidia_api_key": "",
        "user_id_pool": [f"dev_{i:03d}" for i in range(1, 18)],
        "environment_distribution": {"production": 92, "staging": 8},
        "error_injection": {},
        "expected_recommendations": ["context_window_stuffing", "model_downgrade"],
        "features": [
            _feature(
                name="Repo Q&A",
                tag="repo-qa",
                provider="openai",
                endpoint="/chat/completions",
                model="gpt-4-turbo",
                weight=70,
                max_tokens=220,
                temperature=0.2,
                system_prompt="Answer codebase questions using the supplied repository snapshot. Be precise and cite files.",
                anti_patterns=["Huge context payload for small answers should trigger stuffing analysis"],
                prompts=[
                    ("Repository snapshot:\n{{repo_snapshot}}\n\nQuestion: {{question}}", False),
                ],
                variables=[
                    ("question", "random_choice", {"values": [
                        "Where is authentication enforced?",
                        "How does the billing webhook retry logic work?",
                        "Which service owns cache invalidation?",
                        "How are feature flags resolved at request time?",
                    ]}),
                    ("repo_snapshot", "random_choice", {"values": [
                        "src/api/auth.ts\n" * 150 + "src/api/billing.ts\n" * 150 + "src/lib/cache.ts\n" * 150,
                        "backend/routes.py\n" * 200 + "backend/services/payments.py\n" * 120 + "backend/flags.py\n" * 120,
                    ]}),
                ],
            ),
            _feature(
                name="Patch Explanation",
                tag="patch-explanation",
                provider="openai",
                endpoint="/chat/completions",
                model="gpt-4o",
                weight=30,
                max_tokens=260,
                temperature=0.3,
                system_prompt="Explain the code diff in plain language for a reviewer.",
                anti_patterns=["Large-context model used while the actual answer stays short"],
                prompts=[
                    ("Diff context:\n{{diff_context}}\n\nExplain the change to the reviewer.", False),
                ],
                variables=[
                    ("diff_context", "random_choice", {"values": [
                        "diff --git a/api/auth.ts b/api/auth.ts\n" + "+ validate session token\n" * 120,
                        "diff --git a/services/indexer.py b/services/indexer.py\n" + "+ chunk retrieval cleanup\n" * 140,
                    ]}),
                ],
            ),
        ],
    },
]


class Command(BaseCommand):
    help = "Create or update Phase 2 playground personas aligned to playground-upgrade.txt"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            type=str,
            default=DEFAULT_SOURCE,
            help="Path to playground-upgrade.txt",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate source and print the planned persona slugs without writing to the database",
        )
        parser.add_argument(
            "--persona",
            type=str,
            help="Sync only one persona slug",
        )

    def handle(self, *args, **options):
        source = Path(options["source"]).resolve()
        dry_run = options["dry_run"]
        persona_filter = options.get("persona")

        self._validate_source(source)
        personas = [
            persona for persona in PHASE2_PERSONAS
            if not persona_filter or persona["slug"] == persona_filter
        ]
        if not personas:
            raise CommandError("No matching Phase 2 personas found for the provided filter")

        if dry_run:
            self.stdout.write("Validated source and planned persona sync:")
            for persona in personas:
                self.stdout.write(f"  - {persona['slug']}")
            return

        with transaction.atomic():
            for persona_data in personas:
                self._upsert_persona(persona_data)

        self.stdout.write(self.style.SUCCESS(f"Synced {len(personas)} Phase 2 personas"))

    def _validate_source(self, source: Path) -> None:
        if not source.exists():
            raise CommandError(f"Upgrade source file not found: {source}")

        content = source.read_text()
        required_markers = [
            "Gap 1: Voice AI",
            "Gap 2: Document AI",
            "Gap 4: Agent Infrastructure",
            "Gap 5: Code AI",
        ]
        missing = [marker for marker in required_markers if marker not in content]
        if missing:
            raise CommandError(
                f"Source file does not look like the expected upgrade spec. Missing: {', '.join(missing)}"
            )

    def _upsert_persona(self, persona_data: dict[str, Any]) -> None:
        features_data = persona_data["features"]
        persona_fields = {k: v for k, v in persona_data.items() if k != "features"}

        persona, _ = Persona.objects.update_or_create(
            slug=persona_data["slug"],
            defaults=persona_fields,
        )

        existing_features = {
            feature.tag: feature
            for feature in Feature.objects.filter(persona=persona)
        }
        desired_tags = {feature_data["tag"] for feature_data in features_data}

        for stale_tag, stale_feature in existing_features.items():
            if stale_tag not in desired_tags:
                stale_feature.delete()

        for feature_data in features_data:
            prompts = feature_data["prompts"]
            variables = feature_data["variables"]
            feature_defaults = {k: v for k, v in feature_data.items() if k not in {"prompts", "variables"}}
            feature, _ = Feature.objects.update_or_create(
                persona=persona,
                tag=feature_data["tag"],
                defaults=feature_defaults,
            )

            feature.prompts.all().delete()
            feature.variables.all().delete()

            PromptTemplate.objects.bulk_create(
                [
                    PromptTemplate(
                        feature=feature,
                        content=content,
                        is_duplicate_pool=is_duplicate_pool,
                        is_active=True,
                    )
                    for content, is_duplicate_pool in prompts
                ]
            )
            Variable.objects.bulk_create(
                [
                    Variable(
                        feature=feature,
                        name=name,
                        variable_type=variable_type,
                        config=config,
                    )
                    for name, variable_type, config in variables
                ]
            )

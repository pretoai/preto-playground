"""Management command to load the Anuj — QuerySafe persona.

QuerySafe.ai is a privacy-first RAG chatbot platform based in Noida, India.
Businesses upload documents and get an AI chatbot trained on that content.
Designed to demonstrate cost savings from model downgrade (gpt-4o → gpt-4o-mini
for FAQ Q&A and lead summarization) and duplicate/semantic caching for FAQ
chatbots with high repeated-question rates.

Usage:
    python manage.py load_querysafe_persona [--reset]
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from personas.models import Feature, Persona, PromptTemplate, Variable


QUERYSAFE_DATA = {
    "name": "Anuj — QuerySafe",
    "slug": "anuj-querysafe",
    "description": (
        "Privacy-first RAG chatbot platform. Businesses upload docs, get AI chatbot. "
        "High embedding volume, moderate chat completions, lead capture summaries. "
        "Bootstrapped 2-person team in Noida, India. Pricing starts at Rs 799/mo ($9/mo). "
        "Main cost driver: gpt-4o for simple FAQ lookups that gpt-4o-mini handles identically."
    ),
    "role": "Founder",
    "company": "QuerySafe.ai",
    "industry": "AI Chatbot Platform (RAG)",
    "monthly_ai_spend": "$200-400",
    "pain_point": (
        "OpenAI costs eating into razor-thin margins on a Rs 799/mo product. "
        "Using gpt-4o for simple FAQ Q&A and lead summarization — "
        "tasks that gpt-4o-mini handles identically at 15x lower cost."
    ),
    "plan": "pro",
    "prompt_logging": True,
    "daily_requests": 2000,
    "default_days": 7,
    "preto_api_key": "${PRETO_KEY_QUERYSAFE}",
    "openai_api_key": "${OPENAI_API_KEY}",
    "anthropic_api_key": "",
    "nvidia_api_key": "",
    "user_id_pool": [f"qs-user-{i:03d}" for i in range(1, 9)],
    "environment_distribution": {"production": 85, "staging": 15},
    "error_injection": {"rate_limit_429": {"rate": 0.03}},
    "staging_off_peak_bias": False,
    "expected_recommendations": [
        {
            "type": "model_downgrade",
            "trigger": "gpt-4o for simple FAQ Q&A (doc-chat) — 60-70% are trivial lookups",
            "min_savings_monthly": 600,
        },
        {
            "type": "model_downgrade",
            "trigger": "gpt-4o for lead summarization (lead-summary) — structured extraction, not reasoning",
            "min_savings_monthly": 150,
        },
        {
            "type": "duplicate_caching",
            "trigger": "18% duplicate rate on FAQ chatbot — same questions asked repeatedly",
            "min_savings_monthly": 80,
        },
        {
            "type": "semantic_caching",
            "trigger": "Semantically equivalent pricing/leave questions with different phrasing",
            "min_savings_monthly": 60,
        },
        {
            "type": "prompt_optimization",
            "trigger": "doc-chat system prompt + retrieved context + question = 300-500 input tokens per request",
            "min_savings_monthly": 40,
        },
    ],
    "features": [
        # ── Feature 1: Document Embedding ──────────────────────────────────
        {
            "name": "Document Embedding",
            "tag": "doc-embedding",
            "provider": "openai",
            "endpoint": "/embeddings",
            "model": "text-embedding-3-small",
            "weight": 30,
            "streaming": False,
            "temperature": None,
            "max_tokens": None,
            "system_prompt": "",
            "duplicate_enabled": False,
            "duplicate_rate": 0.0,
            "anti_patterns": [
                "Could upgrade to text-embedding-3-large but 3-small is already optimal for FAQ content",
            ],
            "prompts": [
                {"content": "{{doc_chunk}}", "is_duplicate_pool": False},
            ],
            "variables": [
                {
                    "name": "doc_chunk",
                    "variable_type": "random_choice",
                    "config": {
                        "values": [
                            "Section 3.2: Leave Policy. All full-time employees are entitled to 24 days of paid leave per calendar year. Casual leave: 12 days. Sick leave: 12 days. Leaves cannot be carried forward beyond March 31 of the following year. For leave applications exceeding 3 consecutive days, prior approval from the reporting manager is required.",
                            "Returns and Refunds. Products can be returned within 30 days of delivery. Items must be unused and in original packaging. Refunds are processed within 5-7 business days after inspection. Shipping charges are non-refundable unless the product was defective or incorrectly shipped.",
                            "Pricing FAQ. Our Starter plan costs Rs 799 per month and includes up to 3 chatbots, 1000 messages per month, and email support. The Professional plan at Rs 4999 per month includes unlimited chatbots, 10000 messages, priority support, and custom branding.",
                            "Data Security Overview. All data is encrypted at rest using AES-256 and in transit using TLS 1.3. We maintain SOC 2 Type II compliance. Data is stored in AWS Mumbai region (ap-south-1). We perform quarterly penetration testing through a third-party vendor.",
                            "Employee Onboarding Checklist. Day 1: ID card, laptop setup, email access, Slack workspace invite. Day 2: HR orientation, benefits enrollment, team introduction. Day 3: Product walkthrough, development environment setup. Week 1: Shadow sessions with buddy, first task assignment.",
                            "API Integration Guide. Step 1: Generate API key from dashboard. Step 2: Install SDK via npm install querysafe-sdk. Step 3: Initialize with your workspace ID. Step 4: Call querysafe.ask(question, options) to query your knowledge base. Rate limit: 100 requests per minute per API key.",
                        ]
                    },
                },
            ],
        },
        # ── Feature 2: Chat Completion (Document Q&A) ──────────────────────
        {
            "name": "Chat Completion (Document Q&A)",
            "tag": "doc-chat",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o",
            "weight": 40,
            "streaming": False,
            "temperature": 0.3,
            "max_tokens": 500,
            "system_prompt": (
                "You are a helpful AI assistant for a business. Answer questions based ONLY on "
                "the provided context. If the context does not contain the answer, say 'I don't "
                "have information about that in my knowledge base.' Be concise and accurate. "
                "Do not make up information."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.18,
            "anti_patterns": [
                "Using gpt-4o for simple FAQ Q&A — 60-70% of queries are trivial lookups like office hours and password reset",
                "gpt-4o-mini handles FAQ retrieval-augmented Q&A identically at 15x lower cost",
            ],
            "prompts": [
                {
                    "content": "Context:\n{{retrieved_context}}\n\nQuestion: {{user_question}}",
                    "is_duplicate_pool": False,
                },
                # Duplicate pool: the most-repeated exact FAQ questions
                {
                    "content": "Context:\nPricing: Starter plan Rs 799/mo (3 chatbots, 1000 msgs). Professional Rs 4999/mo (unlimited chatbots, 10000 msgs). Enterprise: custom pricing, on-premise deployment.\n\nQuestion: What is the pricing for the professional plan?",
                    "is_duplicate_pool": True,
                },
                {
                    "content": "Context:\nLeave Policy: All full-time employees get 24 days paid leave per year. Casual leave: 12 days. Sick leave: 12 days. Carry forward not allowed beyond March 31.\n\nQuestion: How many sick leaves do I get?",
                    "is_duplicate_pool": True,
                },
                {
                    "content": "Context:\nWorking Hours: Office hours are 9:30 AM to 6:30 PM, Monday through Friday. Flexible timing allowed with manager approval. Core hours: 11 AM to 4 PM mandatory.\n\nQuestion: What are the office hours?",
                    "is_duplicate_pool": True,
                },
                {
                    "content": "Context:\nIT Support: For laptop issues, raise ticket on helpdesk.company.com. Password resets: use self-service portal. VPN access: request through IT admin with manager approval. SLA: P1 issues resolved within 4 hours.\n\nQuestion: How do I reset my password?",
                    "is_duplicate_pool": True,
                },
            ],
            "variables": [
                {
                    "name": "retrieved_context",
                    "variable_type": "random_choice",
                    "config": {
                        "values": [
                            "Leave Policy: All full-time employees get 24 days paid leave per year. Casual leave: 12 days. Sick leave: 12 days. Carry forward not allowed beyond March 31.",
                            "Pricing: Starter plan Rs 799/mo (3 chatbots, 1000 msgs). Professional Rs 4999/mo (unlimited chatbots, 10000 msgs). Enterprise: custom pricing, on-premise deployment.",
                            "Refund Policy: 30-day return window. Items must be unused, original packaging. Refund processed in 5-7 business days. Shipping charges non-refundable.",
                            "Working Hours: Office hours are 9:30 AM to 6:30 PM, Monday through Friday. Flexible timing allowed with manager approval. Core hours: 11 AM to 4 PM mandatory.",
                            "IT Support: For laptop issues, raise ticket on helpdesk.company.com. Password resets: use self-service portal. VPN access: request through IT admin with manager approval. SLA: P1 issues resolved within 4 hours.",
                        ]
                    },
                },
                {
                    "name": "user_question",
                    "variable_type": "random_choice",
                    "config": {
                        "values": [
                            "How many sick leaves do I get?",
                            "What is the pricing for the professional plan?",
                            "Can I return a product after 30 days?",
                            "What are the office hours?",
                            "How do I reset my password?",
                            "What is the refund timeline?",
                            "Do you offer on-premise deployment?",
                            "How do I raise an IT ticket?",
                            "Can I carry forward my leaves?",
                            "What encryption do you use for data?",
                        ]
                    },
                },
            ],
        },
        # ── Feature 3: Lead Capture Summary ────────────────────────────────
        {
            "name": "Lead Capture Summary",
            "tag": "lead-summary",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o",
            "weight": 10,
            "streaming": False,
            "temperature": 0.2,
            "max_tokens": 300,
            "system_prompt": (
                "Summarize this chatbot conversation. Extract: 1) Visitor intent "
                "(buying, researching, support). 2) Key questions asked. 3) Lead quality "
                "(hot, warm, cold). 4) Recommended follow-up action. Be concise, use "
                "3-4 sentences maximum."
            ),
            "duplicate_enabled": False,
            "duplicate_rate": 0.0,
            "anti_patterns": [
                "Using gpt-4o for templated structured extraction — gpt-4o-mini produces equivalent quality",
                "Structured summarization with fixed output schema does not need frontier model reasoning",
            ],
            "prompts": [
                {
                    "content": "Conversation transcript:\n{{chat_transcript}}",
                    "is_duplicate_pool": False,
                },
            ],
            "variables": [
                {
                    "name": "chat_transcript",
                    "variable_type": "random_choice",
                    "config": {
                        "values": [
                            "Visitor: What plans do you offer?\nBot: We have Starter at Rs 799/mo, Professional at Rs 4999/mo, and Enterprise with custom pricing.\nVisitor: Does the Professional plan include API access?\nBot: Yes, the Professional plan includes full API access with 10000 messages per month.\nVisitor: Can I get a demo?\nBot: Sure! Please share your email and we will schedule a demo.",
                            "Visitor: My order hasn't arrived yet.\nBot: I am sorry to hear that. Could you share your order number?\nVisitor: Order #84291\nBot: I can see your order was shipped on April 2. Estimated delivery is April 7.\nVisitor: That is too slow. I want to cancel.\nBot: I understand. I have initiated the cancellation. Refund will be processed in 5-7 days.",
                            "Visitor: How does your data security work?\nBot: We use AES-256 encryption at rest and TLS 1.3 in transit. All data stays in AWS Mumbai region.\nVisitor: Do you have SOC 2?\nBot: Yes, we maintain SOC 2 Type II compliance.\nVisitor: Great, I need this for my legal firm. Can we talk pricing?\nBot: Absolutely! Our Enterprise plan offers on-premise deployment. Let me connect you with our team.",
                            "Visitor: Hi\nBot: Hello! How can I help you today?\nVisitor: Just browsing\nBot: No problem! Feel free to ask if you have any questions about our products or services.\nVisitor: Ok bye\nBot: Thank you for visiting! Have a great day.",
                        ]
                    },
                },
            ],
        },
        # ── Feature 4: Email Report Generation ─────────────────────────────
        {
            "name": "Email Report Generation",
            "tag": "email-report",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o-mini",
            "weight": 5,
            "streaming": False,
            "temperature": 0.4,
            "max_tokens": 800,
            "system_prompt": (
                "Generate a concise email report summarizing chatbot usage statistics. "
                "Include: total conversations, top questions, busiest hours, lead captures, "
                "and one actionable recommendation. Keep it professional and brief."
            ),
            "duplicate_enabled": False,
            "duplicate_rate": 0.0,
            "anti_patterns": [
                "High token output (800 max_tokens) for repetitive report structure — caching could eliminate redundant calls",
            ],
            "prompts": [
                {
                    "content": (
                        "Chatbot: {{chatbot_name}}\n"
                        "Period: {{report_period}}\n"
                        "Total conversations: {{total_convos}}\n"
                        "Messages: {{total_messages}}\n"
                        "Unique visitors: {{unique_visitors}}\n"
                        "Leads captured: {{leads_captured}}\n"
                        "Top questions: {{top_questions}}"
                    ),
                    "is_duplicate_pool": False,
                },
            ],
            "variables": [
                {
                    "name": "chatbot_name",
                    "variable_type": "random_choice",
                    "config": {
                        "values": ["HR Assistant", "Sales Bot", "Support Agent", "Product FAQ", "Legal Advisor"]
                    },
                },
                {
                    "name": "report_period",
                    "variable_type": "random_choice",
                    "config": {
                        "values": ["April 1-7, 2026", "March 25-31, 2026", "March 18-24, 2026"]
                    },
                },
                {
                    "name": "total_convos",
                    "variable_type": "random_int",
                    "config": {"min": 50, "max": 500},
                },
                {
                    "name": "total_messages",
                    "variable_type": "random_int",
                    "config": {"min": 200, "max": 2000},
                },
                {
                    "name": "unique_visitors",
                    "variable_type": "random_int",
                    "config": {"min": 30, "max": 300},
                },
                {
                    "name": "leads_captured",
                    "variable_type": "random_int",
                    "config": {"min": 2, "max": 25},
                },
                {
                    "name": "top_questions",
                    "variable_type": "random_choice",
                    "config": {
                        "values": [
                            "1. Pricing plans 2. Refund policy 3. Contact support",
                            "1. Leave balance 2. WFH policy 3. Salary slip download",
                            "1. Delivery status 2. Return process 3. Payment options",
                            "1. API documentation 2. SDK installation 3. Rate limits",
                        ]
                    },
                },
            ],
        },
        # ── Feature 5: Knowledge Base Indexing (Chunking + Preprocessing) ──
        {
            "name": "Knowledge Base Indexing",
            "tag": "kb-preprocessing",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o-mini",
            "weight": 15,
            "streaming": False,
            "temperature": 0.1,
            "max_tokens": 200,
            "system_prompt": (
                "You are a document preprocessor. Given a text chunk, output a JSON object with: "
                "title (short descriptive title), category (one of: policy, pricing, technical, "
                "support, general), keywords (3-5 relevant keywords), and summary (one sentence summary)."
            ),
            "duplicate_enabled": True,
            "duplicate_rate": 0.25,
            "anti_patterns": [
                "Same documents re-indexed on every update — no change detection before re-embedding",
                "High duplicate rate (25%+) because unchanged docs trigger full re-index",
            ],
            "prompts": [
                {
                    "content": "Process this document chunk:\n\n{{raw_chunk}}",
                    "is_duplicate_pool": False,
                },
                # Duplicate pool: unchanged docs that get re-indexed repeatedly
                {
                    "content": "Process this document chunk:\n\nPRICING FAQ\nOur Starter plan costs Rs 799 per month and includes up to 3 chatbots, 1000 messages per month, and email support. The Professional plan at Rs 4999 per month includes unlimited chatbots, 10000 messages, priority support, and custom branding.",
                    "is_duplicate_pool": True,
                },
                {
                    "content": "Process this document chunk:\n\nDATA SECURITY OVERVIEW\nAll data is encrypted at rest using AES-256 and in transit using TLS 1.3. We maintain SOC 2 Type II compliance. Data is stored in AWS Mumbai region (ap-south-1). We perform quarterly penetration testing through a third-party vendor.",
                    "is_duplicate_pool": True,
                },
            ],
            "variables": [
                {
                    "name": "raw_chunk",
                    "variable_type": "random_choice",
                    "config": {
                        "values": [
                            "ATTENDANCE POLICY\nRevised: January 2026\n\nAll employees must mark attendance via the biometric system at entry and exit. Grace period: 15 minutes. More than 3 late arrivals per month will result in a half-day deduction. Work from home requires prior approval from reporting manager.",
                            "PRODUCT SPECIFICATIONS\nModel: QS-100 Smart Router\nFrequency: 2.4GHz and 5GHz dual band\nSpeed: Up to 1200 Mbps\nRange: 150 meters outdoor, 50 meters indoor\nPorts: 4x Gigabit LAN, 1x WAN\nSecurity: WPA3, built-in firewall\nWarranty: 2 years",
                            "TERMS OF SERVICE\nLast updated: March 2026\n\nBy using QuerySafe services, you agree to these terms. QuerySafe reserves the right to modify services with 30 days notice. Users are responsible for the accuracy of uploaded content. QuerySafe does not claim ownership of user data.",
                            "MEETING NOTES\nQ1 Review - March 28, 2026\nAttendees: Product, Engineering, Marketing\nKey decisions: Launch WhatsApp integration by April 15. Increase free trial from 7 to 14 days. Hire 2 support agents by May 1. Marketing budget: increase LinkedIn ads by 30%.",
                            "TROUBLESHOOTING GUIDE\nIssue: Chatbot not responding\nStep 1: Check if knowledge base has been trained (Status should show 'Active')\nStep 2: Verify embed code is correctly placed in website head section\nStep 3: Clear browser cache and try again\nStep 4: If issue persists, contact support@querysafe.ai",
                        ]
                    },
                },
            ],
        },
    ],
}


class Command(BaseCommand):
    """Load the Anuj — QuerySafe RAG chatbot persona."""

    help = "Load Anuj — QuerySafe persona for RAG chatbot cost optimization demo"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing QuerySafe persona before loading (DESTRUCTIVE)",
        )

    def handle(self, *args, **options):
        reset = options["reset"]

        if reset:
            deleted, _ = Persona.objects.filter(slug="anuj-querysafe").delete()
            if deleted:
                self.stdout.write(self.style.WARNING("Deleted existing QuerySafe persona"))

        with transaction.atomic():
            persona = self._create_persona()

        self.stdout.write(
            self.style.SUCCESS(
                f"\n✅ Loaded persona: {persona.name} (slug: {persona.slug})\n"
                f"   Features: {persona.features.count()}\n"
                f"   Daily requests: {persona.daily_requests}\n"
                f"\nNext steps:\n"
                f"   1. Add PRETO_KEY_QUERYSAFE to .env (run scripts/setup_workspaces.py)\n"
                f"   2. Estimate cost:  python manage.py estimate_cost anuj-querysafe --days 7\n"
                f"   3. Run simulation: python manage.py run_simulation anuj-querysafe --days 7\n"
                f"\nExpected savings angles:\n"
                f"   • Rule 1 (model downgrade): doc-chat + lead-summary using gpt-4o → gpt-4o-mini\n"
                f"   • Rule 2 (duplicate caching): 18% dup rate on doc-chat FAQ questions\n"
                f"   • Rule 6 (semantic caching): semantically identical pricing/leave queries\n"
                f"   • Rule 5 (prompt optimization): 300-500 input tokens per doc-chat request"
            )
        )

    def _create_persona(self) -> Persona:
        data = QUERYSAFE_DATA
        persona, created = Persona.objects.update_or_create(
            slug=data["slug"],
            defaults={
                "name": data["name"],
                "description": data["description"],
                "role": data["role"],
                "company": data["company"],
                "industry": data["industry"],
                "monthly_ai_spend": data["monthly_ai_spend"],
                "pain_point": data["pain_point"],
                "plan": data["plan"],
                "prompt_logging": data["prompt_logging"],
                "daily_requests": data["daily_requests"],
                "default_days": data["default_days"],
                "preto_api_key": data["preto_api_key"],
                "openai_api_key": data["openai_api_key"],
                "anthropic_api_key": data.get("anthropic_api_key", ""),
                "nvidia_api_key": data.get("nvidia_api_key", ""),
                "user_id_pool": data["user_id_pool"],
                "environment_distribution": data["environment_distribution"],
                "error_injection": data["error_injection"],
                "staging_off_peak_bias": data.get("staging_off_peak_bias", False),
                "expected_recommendations": data.get("expected_recommendations", []),
            },
        )
        action = "Created" if created else "Updated"
        self.stdout.write(f"{action} persona: {persona.name}")

        for feat_data in data["features"]:
            feature, feat_created = Feature.objects.update_or_create(
                persona=persona,
                tag=feat_data["tag"],
                defaults={
                    "name": feat_data["name"],
                    "provider": feat_data["provider"],
                    "endpoint": feat_data["endpoint"],
                    "model": feat_data["model"],
                    "weight": feat_data["weight"],
                    "streaming": feat_data.get("streaming", False),
                    "temperature": feat_data.get("temperature"),
                    "max_tokens": feat_data.get("max_tokens"),
                    "system_prompt": feat_data.get("system_prompt", ""),
                    "duplicate_enabled": feat_data.get("duplicate_enabled", False),
                    "duplicate_rate": feat_data.get("duplicate_rate", 0.0),
                    "anti_patterns": feat_data.get("anti_patterns", []),
                    "error_injection": feat_data.get("error_injection", {}),
                },
            )
            feat_action = "Created" if feat_created else "Updated"
            self.stdout.write(f"  {feat_action} feature: {feature.tag}")

            # Recreate prompts
            feature.prompts.all().delete()
            for prompt_data in feat_data.get("prompts", []):
                PromptTemplate.objects.create(
                    feature=feature,
                    content=prompt_data["content"],
                    is_duplicate_pool=prompt_data.get("is_duplicate_pool", False),
                )

            # Recreate variables
            feature.variables.all().delete()
            for var_data in feat_data.get("variables", []):
                Variable.objects.create(
                    feature=feature,
                    name=var_data["name"],
                    variable_type=var_data["variable_type"],
                    config=var_data["config"],
                )

        return persona

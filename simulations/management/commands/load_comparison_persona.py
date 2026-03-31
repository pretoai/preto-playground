"""Management command to load the Kai — ModelBench cross-provider comparison persona.

Creates the Kai persona with 3 identical features on OpenAI, Anthropic, and NVIDIA
using the same X-Preto-Feature tag ("summarize") so the comparison engine groups them
as the same task. Designed to trigger Rule 13 (cross-provider savings).

Usage:
    python manage.py load_comparison_persona [--reset]
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from personas.models import Feature, Persona, PromptTemplate, Variable


ARTICLE_TEXTS = [
    "OpenAI has unveiled its latest reasoning model, achieving state-of-the-art performance on mathematical benchmarks. The model uses chain-of-thought reasoning to break complex problems into steps. Early adopters report 40% improvement in code generation accuracy compared to previous releases.",
    "A new study from MIT researchers suggests that large language models can develop emergent capabilities not explicitly trained for. The research analyzed 50 models across different parameter counts and found capability jumps at specific training thresholds. These findings have implications for AI safety research.",
    "Cloud computing costs for AI workloads have dropped 35% year-over-year as hardware manufacturers scale production of specialized chips. Major cloud providers are passing savings to customers through updated pricing tiers. Analysts predict further reductions as competition intensifies in the AI infrastructure market.",
    "Researchers at Stanford have published a comprehensive evaluation framework for measuring LLM bias across 12 demographic dimensions. The framework has been open-sourced and already adopted by three major AI labs. Initial results show significant variation in bias levels across frontier models.",
    "The European Union's AI Act has entered enforcement phase, requiring high-risk AI systems to undergo third-party audits. Companies have until Q3 to comply with transparency requirements. Legal experts predict a wave of compliance consulting engagements across the tech industry.",
    "A breakthrough in protein folding prediction using transformer architectures has been published in Nature. The model achieves sub-angstrom accuracy on novel protein families not seen in training data. Pharmaceutical companies are already licensing the technology for drug discovery pipelines.",
    "Venture capital investment in AI startups reached $18 billion in Q1, a 22% increase from the same period last year. Generative AI infrastructure and enterprise AI tools attracted the majority of funding. Healthcare AI applications saw the fastest growth in deal count.",
    "Meta has released a new open-source multimodal model capable of processing text, images, and audio simultaneously. The model weights are available under a commercial-use license with usage restrictions above one billion monthly active users. Developers are already building applications integrating all three modalities.",
]


KAI_DATA = {
    "name": "Kai — ModelBench",
    "slug": "kai-modelbench",
    "description": (
        "An internal AI platform running identical summarization tasks across three providers "
        "(OpenAI, Anthropic, NVIDIA) to benchmark cross-provider cost and quality. "
        "Designed to trigger Rule 13 (cross-provider savings recommendations)."
    ),
    "role": "AI Platform Engineer",
    "company": "ModelBench AI",
    "industry": "AI Platform (Internal Benchmark)",
    "monthly_ai_spend": "$1000-3000",
    "pain_point": "Determining the most cost-effective provider for identical inference workloads",
    "plan": "business",
    "prompt_logging": True,
    "daily_requests": 900,
    "default_days": 7,
    "preto_api_key": "${PRETO_KEY_KAI}",
    "openai_api_key": "${OPENAI_API_KEY}",
    "anthropic_api_key": "${ANTHROPIC_API_KEY}",
    "nvidia_api_key": "${NVIDIA_API_KEY}",
    "user_id_pool": [f"kai-bench-{i}" for i in range(1, 11)],
    "environment_distribution": {"production": 100},
    "error_injection": {},
    "staging_off_peak_bias": False,
    "expected_recommendations": ["cross_provider_savings"],
    "features": [
        {
            "name": "Summarize (OpenAI)",
            "tag": "summarize-openai",
            "provider": "openai",
            "endpoint": "/chat/completions",
            "model": "gpt-4o",
            "weight": 34,
            "streaming": False,
            "temperature": 0.3,
            "max_tokens": 150,
            "system_prompt": "Summarize the following text in 2-3 sentences. Focus on the key takeaway and any data points.",
            # extra_headers overrides X-Preto-Feature so all 3 features group as "summarize"
            "extra_headers": {"X-Preto-Feature": "summarize"},
        },
        {
            "name": "Summarize (Anthropic)",
            "tag": "summarize-anthropic",
            "provider": "anthropic",
            "endpoint": "/messages",
            "model": "claude-haiku-4-5",
            "weight": 33,
            "streaming": False,
            "temperature": 0.3,
            "max_tokens": 150,
            "system_prompt": "Summarize the following text in 2-3 sentences. Focus on the key takeaway and any data points.",
            "extra_headers": {"X-Preto-Feature": "summarize"},
        },
        {
            "name": "Summarize (NVIDIA)",
            "tag": "summarize-nvidia",
            "provider": "nvidia",
            "endpoint": "/chat/completions",
            "model": "meta/llama-3.1-70b-instruct",
            "weight": 33,
            "streaming": False,
            "temperature": 0.3,
            "max_tokens": 150,
            "system_prompt": "Summarize the following text in 2-3 sentences. Focus on the key takeaway and any data points.",
            "extra_headers": {"X-Preto-Feature": "summarize"},
        },
    ],
}


class Command(BaseCommand):
    """Load the Kai — ModelBench cross-provider comparison persona."""

    help = "Load Kai — ModelBench persona for cross-provider comparison (Rule 13)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing Kai persona before loading (DESTRUCTIVE)",
        )

    def handle(self, *args, **options):
        reset = options["reset"]

        if reset:
            deleted, _ = Persona.objects.filter(slug="kai-modelbench").delete()
            if deleted:
                self.stdout.write(self.style.WARNING("Deleted existing Kai persona"))

        with transaction.atomic():
            persona = self._create_persona()

        self.stdout.write(
            self.style.SUCCESS(
                f"\n✅ Loaded persona: {persona.name} (slug: {persona.slug})\n"
                f"   Features: {persona.features.count()}\n"
                f"   Daily requests: {persona.daily_requests} (300/provider)\n"
                f"   All 3 features use X-Preto-Feature: summarize\n"
                f"   Expected to trigger: Rule 13 (cross-provider savings)"
            )
        )

    def _create_persona(self) -> Persona:
        data = KAI_DATA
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
                    "extra_headers": feat_data.get("extra_headers", {}),
                    "duplicate_enabled": False,
                    "duplicate_rate": 0.0,
                    "error_injection": {},
                },
            )
            feat_action = "Created" if feat_created else "Updated"
            self.stdout.write(f"  {feat_action} feature: {feature.tag}")

            # Recreate prompts — same article_text variable for all 3 features
            feature.prompts.all().delete()
            PromptTemplate.objects.create(
                feature=feature,
                content="{{article_text}}",
                is_duplicate_pool=False,
            )

            # Recreate variables
            feature.variables.all().delete()
            Variable.objects.create(
                feature=feature,
                name="article_text",
                variable_type="random_choice",
                config={"values": ARTICLE_TEXTS},
            )

        return persona

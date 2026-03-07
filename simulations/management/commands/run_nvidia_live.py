"""Management command to trigger live Nvidia NIM requests from the playground.

Sends real requests directly to integrate.api.nvidia.com (bypassing preto-proxy
since it's Phase 0). Switch to --via-proxy once proxy Phase 1 is live.

Usage:
    # Quick smoke test (3 requests, default model)
    python manage.py run_nvidia_live --nvidia-key nvapi-xxx

    # Use a persona's stored key + prompts
    python manage.py run_nvidia_live --persona nvidia-testbed

    # Choose model and request count
    python manage.py run_nvidia_live --nvidia-key nvapi-xxx \\
        --model nvidia/llama-3.1-nemotron-ultra-253b-v1 --requests 10

    # Route through production proxy (when proxy Phase 1 is live)
    python manage.py run_nvidia_live --nvidia-key nvapi-xxx --via-proxy

    # Use persona's feature prompts instead of a fixed prompt
    python manage.py run_nvidia_live --persona nvidia-testbed --use-persona-prompts
"""

import asyncio
import os
import random
import time

import httpx
from django.core.management.base import BaseCommand, CommandError

from simulations.engine.variable_resolver import resolve_env_var, resolve_template

NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
PROXY_BASE_URL = "https://proxy.preto.ai"
DEFAULT_MODEL = "meta/llama-3.1-70b-instruct"
DEFAULT_PROMPT = "What is 2 + 2? Answer in one sentence."


class Command(BaseCommand):
    """Send live Nvidia NIM requests directly or via preto-proxy."""

    help = "Trigger live Nvidia NIM API requests from the playground"

    def add_arguments(self, parser):
        parser.add_argument(
            "--nvidia-key",
            type=str,
            default=None,
            help="Nvidia API key (nvapi-...). Falls back to NVIDIA_API_KEY env var, then persona.",
        )
        parser.add_argument(
            "--preto-key",
            type=str,
            default=None,
            help="Preto API key for X-Preto-Key header. Falls back to PRETO_API_KEY env var.",
        )
        parser.add_argument(
            "--persona",
            type=str,
            default=None,
            help="Persona slug to pull API keys and prompts from.",
        )
        parser.add_argument(
            "--model",
            type=str,
            default=DEFAULT_MODEL,
            help=f"Nvidia model to call (default: {DEFAULT_MODEL}).",
        )
        parser.add_argument(
            "--prompt",
            type=str,
            default=DEFAULT_PROMPT,
            help="Fixed prompt to send. Ignored when --use-persona-prompts is set.",
        )
        parser.add_argument(
            "--requests",
            type=int,
            default=3,
            help="Number of requests to send (default: 3).",
        )
        parser.add_argument(
            "--max-tokens",
            type=int,
            default=128,
            help="Max output tokens per request (default: 128).",
        )
        parser.add_argument(
            "--concurrency",
            type=int,
            default=1,
            help="Concurrent requests (default: 1 — sequential).",
        )
        parser.add_argument(
            "--via-proxy",
            action="store_true",
            help="Route through proxy.preto.ai instead of calling Nvidia directly.",
        )
        parser.add_argument(
            "--use-persona-prompts",
            action="store_true",
            help="Pick random prompts from the persona's Nvidia features.",
        )
        parser.add_argument(
            "--feature",
            type=str,
            default=None,
            help="Limit --use-persona-prompts to a specific feature tag.",
        )

    def handle(self, *args, **options):
        asyncio.run(self._run(options))

    async def _run(self, options):
        # ── Resolve keys ─────────────────────────────────────────────────────
        nvidia_key = options["nvidia_key"] or os.environ.get("NVIDIA_API_KEY", "")
        preto_key = options["preto_key"] or os.environ.get("PRETO_API_KEY", "")

        persona = None
        if options["persona"]:
            from personas.models import Persona

            try:
                persona = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: Persona.objects.get(slug=options["persona"])
                )
            except Persona.DoesNotExist:
                raise CommandError(f"Persona '{options['persona']}' not found.")

            if not nvidia_key and persona.nvidia_api_key:
                nvidia_key = resolve_env_var(persona.nvidia_api_key)
            if not preto_key and persona.preto_api_key:
                preto_key = resolve_env_var(persona.preto_api_key)

        if not nvidia_key:
            raise CommandError(
                "No Nvidia API key. Use --nvidia-key, set NVIDIA_API_KEY env var, "
                "or provide a --persona with nvidia_api_key set."
            )

        # ── Resolve prompts ───────────────────────────────────────────────────
        prompts = [options["prompt"]]
        if options["use_persona_prompts"]:
            if not persona:
                raise CommandError("--use-persona-prompts requires --persona.")
            prompts = await self._load_persona_prompts(persona, options["feature"])
            if not prompts:
                raise CommandError("No active prompts found for this persona's Nvidia features.")

        # ── Routing ───────────────────────────────────────────────────────────
        if options["via_proxy"]:
            base_url = PROXY_BASE_URL
            endpoint = "/v1/nvidia/chat/completions"
        else:
            base_url = NVIDIA_BASE_URL
            endpoint = "/chat/completions"

        model = options["model"]
        n_requests = options["requests"]
        max_tokens = options["max_tokens"]
        concurrency = options["concurrency"]

        self.stdout.write(f"\n{'═' * 58}")
        self.stdout.write(f"  Nvidia Live Test")
        self.stdout.write(f"{'─' * 58}")
        self.stdout.write(f"  Target    : {base_url}{endpoint}")
        self.stdout.write(f"  Model     : {model}")
        self.stdout.write(f"  Requests  : {n_requests}  |  Concurrency: {concurrency}")
        self.stdout.write(f"  Prompts   : {len(prompts)} unique template(s)")
        self.stdout.write(f"{'═' * 58}\n")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {nvidia_key}",
        }
        if preto_key:
            headers["X-Preto-Key"] = preto_key

        semaphore = asyncio.Semaphore(concurrency)
        success = 0
        failures = 0
        total_latency = 0.0

        async with httpx.AsyncClient(base_url=base_url, timeout=90.0) as client:
            tasks = [
                self._send(
                    client, endpoint, headers, model,
                    random.choice(prompts), max_tokens,
                    i + 1, n_requests, semaphore,
                )
                for i in range(n_requests)
            ]
            results = await asyncio.gather(*tasks)

        for ok, latency in results:
            if ok:
                success += 1
                total_latency += latency
            else:
                failures += 1

        avg_ms = (total_latency / success * 1000) if success else 0
        self.stdout.write(f"\n{'═' * 58}")
        self.stdout.write(
            f"  Done: {success} ✓  {failures} ✗  |  avg latency {avg_ms:.0f}ms"
        )
        self.stdout.write(f"{'═' * 58}\n")

        if success > 0 and preto_key:
            self.stdout.write("  Check dashboard: https://app.preto.ai/dashboard\n")

    async def _send(
        self, client, endpoint, headers, model, prompt,
        max_tokens, index, total, semaphore,
    ):
        async with semaphore:
            body = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
            }
            start = time.time()
            try:
                resp = await client.post(endpoint, headers=headers, json=body)
                latency = time.time() - start
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"].strip()
                usage = data.get("usage", {})
                tokens_in = usage.get("prompt_tokens", "?")
                tokens_out = usage.get("completion_tokens", "?")
                preview = content[:72] + ("…" if len(content) > 72 else "")
                self.stdout.write(
                    self.style.SUCCESS(
                        f"  [{index:>2}/{total}] ✓ {latency*1000:>5.0f}ms  "
                        f"in={tokens_in} out={tokens_out}  {preview}"
                    )
                )
                return True, latency
            except httpx.HTTPStatusError as e:
                latency = time.time() - start
                self.stdout.write(
                    self.style.ERROR(
                        f"  [{index:>2}/{total}] ✗ {latency*1000:>5.0f}ms  "
                        f"HTTP {e.response.status_code}: {e.response.text[:120]}"
                    )
                )
                return False, latency
            except Exception as e:
                latency = time.time() - start
                self.stdout.write(
                    self.style.ERROR(
                        f"  [{index:>2}/{total}] ✗ {latency*1000:>5.0f}ms  "
                        f"{type(e).__name__}: {e}"
                    )
                )
                return False, latency

    async def _load_persona_prompts(self, persona, feature_tag=None):
        """Load and resolve prompt templates from persona's Nvidia features."""
        from personas.models import Feature

        filters = {"persona": persona, "provider": "nvidia", "is_active": True}
        if feature_tag:
            filters["tag"] = feature_tag

        features = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: list(Feature.objects.filter(**filters)),
        )

        if not features:
            return []

        prompts = []
        for feature in features:
            feat = feature
            templates = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: list(feat.prompts.filter(is_active=True, is_duplicate_pool=False)),
            )
            variables = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: {v.name: (v.variable_type, v.config) for v in feat.variables.all()},
            )
            for t in templates:
                try:
                    prompts.append(resolve_template(t.content, variables))
                except Exception:
                    prompts.append(t.content)

        return prompts

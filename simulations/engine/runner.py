"""Simulation runner - Main orchestrator for executing persona traffic patterns.

Responsibilities:
1. Load persona + features + prompts + variables from PostgreSQL
2. Calculate per-feature request counts based on weights and daily target
3. Build full request list (daily_requests × days)
4. Apply duplicate injection per feature
5. Apply error injection across all features
6. Execute requests with concurrency control (asyncio + httpx.AsyncClient)
7. Handle both standard and streaming requests (GAP 4)
8. Track results per feature
9. Update SimulationRun model with results
10. Generate summary report
"""

import asyncio
import json
import random
import time
from typing import Any

import httpx
from asgiref.sync import sync_to_async

from personas.models import Feature, Persona, PromptTemplate, Variable
from simulations.engine.duplicate_injector import inject_duplicates
from simulations.engine.error_injector import inject_errors
from simulations.engine.request_builder import (
    build_anthropic_messages_request,
    build_deepgram_tts_request,
    build_elevenlabs_tts_request,
    build_gemini_request,
    build_nvidia_request,
    build_openai_chat_request,
    build_openai_embeddings_request,
    build_openai_tts_request,
    select_random_environment,
    select_random_user_id,
)
from simulations.engine.traffic_shaper import shape_traffic
from simulations.engine.variable_resolver import (
    apply_resolved_values,
    apply_resolved_values_to_data,
    resolve_env_var,
    resolve_variable_values,
)
from simulations.models import SimulationRun, SimulationRequestLog


class SimulationRunner:
    """Executes a simulation run."""

    def __init__(self, run: SimulationRun):
        """Initialize runner with a SimulationRun instance.

        Args:
            run: SimulationRun model instance
        """
        self.run = run
        self.persona: Persona | None = None
        self.features: list[Feature] = []
        self.results: dict[str, dict[str, Any]] = {}
        self.error_count = 0
        self.success_count = 0
        self.blocked_count = 0
        self._feature_request_counts: dict[str, int] = {}
        self.scale_factor: float = 1.0  # Overridable for forecast seeding

    async def execute(self) -> None:
        """Main execution method - orchestrates the entire simulation."""
        print(f"\n=== Starting Simulation Run #{self.run.id} ===")
        print(f"Persona: {self.run.persona.name}")
        print(f"Duration: {self.run.days} days")
        print(f"Concurrency: {self.run.concurrency}")
        print(f"Proxy: {self.run.proxy_url}\n")

        # Mark run as running
        await sync_to_async(self.run.mark_running)()

        try:
            # 1. Load persona data
            await self._load_persona_data()

            # 2. Build request list
            requests = await self._build_request_list()
            print(f"Total requests to send: {len(requests)}\n")
            self.run.total_requests = len(requests)
            await sync_to_async(
                lambda: self.run.save(update_fields=["total_requests"])
            )()

            # 3. Execute requests with concurrency control
            await self._execute_requests(requests)

            # 4. Update run with results
            await self._save_results()

            # 5. Mark run as completed
            await sync_to_async(self.run.mark_completed)()

            print(f"\n=== Simulation Run #{self.run.id} Completed ===")
            print(f"Total requests: {self.run.total_requests}")
            print(f"Successful: {self.run.successful_requests}")
            print(f"Failed: {self.run.failed_requests}")
            print(f"Duration: {self.run.duration_seconds}s")

        except Exception as e:
            error_msg = f"Simulation failed: {str(e)}"
            print(f"\n❌ {error_msg}")
            await sync_to_async(self.run.mark_failed)(error_msg)
            raise

    async def _load_persona_data(self) -> None:
        """Load persona, features, prompts, and variables from database."""
        print("Loading persona data...")
        self.persona = await sync_to_async(
            lambda: Persona.objects.prefetch_related(
                "features__prompts", "features__variables"
            ).get(id=self.run.persona_id)
        )()

        # Load active features (apply feature_filter if set)
        features = await sync_to_async(
            lambda: list(
                Feature.objects.filter(persona=self.persona, is_active=True).prefetch_related(
                    "prompts", "variables"
                )
            )
        )()

        # Apply feature filter if specified
        if self.run.feature_filter:
            features = [f for f in features if f.tag in self.run.feature_filter]

        if not features:
            raise ValueError("No active features found for this persona")

        self.features = features

        # Validate feature weights sum to 100
        total_weight = sum(f.weight for f in features)
        if total_weight != 100:
            print(
                f"⚠️  Warning: Feature weights sum to {total_weight}, not 100. "
                f"Distribution may be skewed."
            )

        print(f"Loaded {len(features)} active features")
        for f in features:
            feat = f  # Capture in local var to avoid closure issues
            prompts_count = await sync_to_async(
                lambda: feat.prompts.filter(is_active=True).count()
            )()
            variables_count = await sync_to_async(lambda: feat.variables.count())()
            print(
                f"  - {f.tag}: {f.weight}% weight, {prompts_count} prompts, "
                f"{variables_count} variables"
            )

    async def _build_request_list(self) -> list[dict[str, Any]]:
        """Build list of requests to execute.

        Returns:
            List of request dicts with 'feature', 'prompt', 'variables'
        """
        print("\nBuilding request list...")

        # Calculate total requests (scale_factor > 1.0 for forecast seeding growth)
        total_requests = int(self.persona.daily_requests * self.run.days * self.scale_factor)

        # Calculate requests per feature based on active selected weights.
        feature_requests = self._calculate_feature_request_counts(total_requests)
        self._feature_request_counts = feature_requests

        # Use traffic shaper to schedule requests
        scheduled = shape_traffic(
            feature_requests,
            mode="burst",
            staging_off_peak_bias=self.persona.staging_off_peak_bias,
            environment_distribution=self.persona.environment_distribution,
        )

        # Build actual request objects
        requests = []
        for sched_req in scheduled:
            feature = next(f for f in self.features if f.tag == sched_req.feature_tag)

            # Select random prompt template (exclude duplicate pool for now)
            feat = feature  # Capture in local var
            prompts = await sync_to_async(
                lambda: list(
                    feat.prompts.filter(is_active=True, is_duplicate_pool=False)
                )
            )()
            if not prompts:
                print(f"⚠️  Warning: No prompts found for feature {feature.tag}, skipping")
                continue

            prompt_template = random.choice(prompts)

            # Load variables for this feature
            variables = await sync_to_async(lambda: list(feat.variables.all()))()
            variable_map = {
                v.name: (v.variable_type, v.config) for v in variables
            }

            requests.append(
                {
                    "index": sched_req.index,
                    "feature": feature,
                    "prompt_template": prompt_template,
                    "variables": variable_map,
                    "forced_environment": sched_req.forced_environment,
                }
            )

        # Apply duplicate injection
        requests = await self._apply_duplicate_injection(requests)

        # Apply error injection
        requests = await self._apply_error_injection(requests)

        return requests

    def _calculate_feature_request_counts(self, total_requests: int) -> dict[str, int]:
        """Allocate request counts proportionally across the selected feature set."""
        total_weight = sum(feature.weight for feature in self.features)
        if total_weight <= 0:
            raise ValueError("Selected features must have a total weight greater than 0")

        feature_requests: dict[str, int] = {}
        remaining = total_requests
        for i, feature in enumerate(self.features):
            if i == len(self.features) - 1:
                count = remaining
            else:
                count = int(total_requests * (feature.weight / total_weight))
                remaining -= count
            feature_requests[feature.tag] = count
        return feature_requests

    async def _apply_duplicate_injection(
        self, requests: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Apply duplicate injection to requests based on feature config."""
        # Group requests by feature
        requests_by_feature: dict[str, list[dict[str, Any]]] = {}
        for req in requests:
            feature_tag = req["feature"].tag
            if feature_tag not in requests_by_feature:
                requests_by_feature[feature_tag] = []
            requests_by_feature[feature_tag].append(req)

        # Apply duplicate injection per feature
        modified_requests = []
        for feature in self.features:
            feature_reqs = requests_by_feature.get(feature.tag, [])
            if not feature_reqs:
                continue

            if feature.duplicate_enabled and feature.duplicate_rate > 0:
                # Get duplicate pool prompts
                feat = feature  # Capture in local var
                duplicate_pool = await sync_to_async(
                    lambda: list(
                        feat.prompts.filter(is_active=True, is_duplicate_pool=True)
                    )
                )()

                if duplicate_pool:
                    # duplicate_rate is already stored as 0.0-1.0 (e.g. 0.3 = 30%)
                    modified = inject_duplicates(
                        feature_reqs,
                        feature.duplicate_rate,
                        duplicate_pool,
                    )
                    modified_requests.extend(modified)
                    print(
                        f"  Applied duplicate injection to {feature.tag}: "
                        f"{int(len(feature_reqs) * feature.duplicate_rate)} duplicates"
                    )
                else:
                    print(
                        f"  ⚠️  Duplicate injection enabled for {feature.tag} "
                        f"but no duplicate_pool prompts found"
                    )
                    modified_requests.extend(feature_reqs)
            else:
                modified_requests.extend(feature_reqs)

        return modified_requests

    async def _apply_error_injection(
        self, requests: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Apply error injection to requests.

        Feature-level error_injection overrides persona-level for that feature's requests.
        """
        # Group requests by feature
        requests_by_feature: dict[str, list[dict[str, Any]]] = {}
        for req in requests:
            tag = req["feature"].tag
            requests_by_feature.setdefault(tag, []).append(req)

        # Build feature lookup
        feature_map = {f.tag: f for f in self.features}

        modified_all: list[dict[str, Any]] = []
        for tag, feature_reqs in requests_by_feature.items():
            feature = feature_map.get(tag)
            # Feature-level config takes priority over persona-level
            error_config = (
                feature.error_injection if (feature and feature.error_injection)
                else self.persona.error_injection
            )
            if error_config:
                modified = inject_errors(feature_reqs, error_config)
                print(f"  Applied error injection to {tag}: {error_config}")
                modified_all.extend(modified)
            else:
                modified_all.extend(feature_reqs)

        return modified_all

    async def _execute_requests(self, requests: list[dict[str, Any]]) -> None:
        """Execute requests with concurrency control.

        Args:
            requests: List of request dicts to execute
        """
        print(f"\nExecuting {len(requests)} requests with concurrency {self.run.concurrency}...")

        # Initialize results tracking
        for feature in self.features:
            self.results[feature.tag] = {
                "requests": 0,
                "success": 0,
                "errors": 0,
                "blocked": 0,
                "status_codes": {},
                "latencies": [],
                "guardrail": {
                    "scanned": 0,
                    "flagged": 0,
                    "blocked": 0,
                    "pii": 0,
                    "injection": 0,
                    "toxicity": 0,
                },
                "pii": {
                    "requests_with_pii": 0,
                    "total_entities_detected": 0,
                    "entity_breakdown": {},
                    "pii_actions": {},
                },
            }

        # Create semaphore for concurrency control
        semaphore = asyncio.Semaphore(self.run.concurrency)

        # All providers (openai, anthropic, nvidia) route through the proxy.
        # The proxy resolves the target from the path prefix: /v1/{provider}/...
        tasks = []
        async with httpx.AsyncClient(base_url=self.run.proxy_url) as client:
            for i, req in enumerate(requests):
                task = asyncio.create_task(
                    self._execute_single_request(client, req, semaphore)
                )
                tasks.append(task)

                # Progress update every 100 requests
                if (i + 1) % 100 == 0:
                    print(f"  Queued {i + 1}/{len(requests)} requests...")

            # Wait for all requests to complete
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Count errors
            error_count = sum(1 for r in results if isinstance(r, Exception))
            if error_count > 0:
                print(f"  ⚠️  {error_count} requests encountered exceptions")

    async def _execute_single_request(
        self,
        client: httpx.AsyncClient,
        request_data: dict[str, Any],
        semaphore: asyncio.Semaphore,
    ) -> None:
        """Execute a single request.

        Args:
            client: httpx AsyncClient
            request_data: Request data dict
            semaphore: Semaphore for concurrency control
        """
        async with semaphore:
            feature: Feature = request_data["feature"]
            prompt_template: PromptTemplate = request_data["prompt_template"]
            variables: dict = request_data["variables"]
            error_type: str | None = request_data.get("error_type")
            forced_environment: str | None = request_data.get("forced_environment")

            # Track this request
            self.results[feature.tag]["requests"] += 1

            http_request = None
            start_time = time.time()
            try:
                # Resolve template variables
                scope = f"run:{self.run.id}:feature:{feature.tag}"
                resolved_values = resolve_variable_values(
                    variables,
                    scope=scope,
                )
                resolved_prompt = apply_resolved_values(prompt_template.content, resolved_values)
                resolved_request_config = apply_resolved_values_to_data(
                    feature.request_config,
                    resolved_values,
                )
                resolved_extra_headers = apply_resolved_values_to_data(
                    feature.extra_headers,
                    resolved_values,
                )

                # Build HTTP request based on provider and endpoint
                http_request = await self._build_http_request(
                    feature,
                    resolved_prompt,
                    error_type,
                    request_config=resolved_request_config,
                    extra_headers=resolved_extra_headers,
                    forced_environment=forced_environment,
                )

                # Inject prompt-template-level header overrides (Phase 3.1)
                if prompt_template.document_type:
                    http_request["headers"]["X-Preto-Document-Type"] = prompt_template.document_type
                if prompt_template.feature_tag_override:
                    http_request["headers"]["X-Preto-Feature"] = prompt_template.feature_tag_override

                # Execute request (streaming or standard)
                start_time = time.time()
                if http_request["body"].get("stream"):
                    status, response_body, response_headers = await self._send_streaming_request(
                        client, http_request
                    )
                else:
                    status, response_body, response_headers = await self._send_standard_request(
                        client, http_request
                    )
                latency_ms = int((time.time() - start_time) * 1000)

                # Parse guardrail response headers
                guardrail_status = response_headers.get("x-preto-guardrail-status", "none")
                guardrail_pii = response_headers.get("x-preto-guardrail-pii-detected", "false") == "true"
                guardrail_categories = [
                    c.strip()
                    for c in response_headers.get("x-preto-guardrail-categories", "").split(",")
                    if c.strip()
                ]

                # Accumulate guardrail metrics
                grail = self.results[feature.tag]["guardrail"]
                if guardrail_status != "none":
                    grail["scanned"] += 1
                    if guardrail_status == "flagged":
                        grail["flagged"] += 1
                    elif guardrail_status == "blocked":
                        grail["blocked"] += 1
                    if guardrail_pii:
                        grail["pii"] += 1
                    if "injection" in guardrail_categories:
                        grail["injection"] += 1
                    if "toxicity" in guardrail_categories:
                        grail["toxicity"] += 1

                # Parse and accumulate PII masking response headers (Phase 3.1)
                pii_detected = response_headers.get("x-preto-guardrail-pii-detected", "false") == "true"
                pii_count = int(response_headers.get("x-preto-guardrail-pii-count", "0") or "0")
                pii_entities_raw = response_headers.get("x-preto-guardrail-pii-entities", "")
                pii_entities = [e.strip() for e in pii_entities_raw.split(",") if e.strip()]
                pii_action = response_headers.get("x-preto-guardrail-pii-action", "none")

                pii_stats = self.results[feature.tag]["pii"]
                if pii_detected:
                    pii_stats["requests_with_pii"] += 1
                    pii_stats["total_entities_detected"] += pii_count
                    for entity_type in pii_entities:
                        if entity_type not in pii_stats["entity_breakdown"]:
                            pii_stats["entity_breakdown"][entity_type] = {"detected": 0}
                        pii_stats["entity_breakdown"][entity_type]["detected"] += 1
                pii_stats["pii_actions"][pii_action] = pii_stats["pii_actions"].get(pii_action, 0) + 1

                # Handle guardrail-blocked 403 (not a proxy/provider error)
                if status == 403:
                    try:
                        body_json = json.loads(response_body)
                    except Exception:
                        body_json = {}
                    if body_json.get("code") == "guardrail_blocked":
                        self.results[feature.tag]["blocked"] += 1
                        self.blocked_count += 1
                        await sync_to_async(SimulationRequestLog.objects.create)(
                            run=self.run,
                            feature_tag=feature.tag,
                            provider=feature.provider,
                            url=str(client.base_url) + http_request["url"],
                            request_body=http_request["body"],
                            http_status=status,
                            response_body=response_body[:2000],
                            latency_ms=latency_ms,
                        )
                        return  # Guardrail block is expected — not an error

                # Log the request
                await sync_to_async(SimulationRequestLog.objects.create)(
                    run=self.run,
                    feature_tag=feature.tag,
                    provider=feature.provider,
                    url=str(client.base_url) + http_request["url"],
                    request_body=http_request["body"],
                    http_status=status,
                    response_body=response_body[:2000],  # cap at 2000 chars
                    latency_ms=latency_ms,
                )

                # Record success
                self.results[feature.tag]["success"] += 1
                self.results[feature.tag]["latencies"].append(latency_ms / 1000)
                self.success_count += 1

            except Exception as e:
                # Record error
                latency_ms = int((time.time() - start_time) * 1000)
                self.results[feature.tag]["errors"] += 1
                self.error_count += 1
                import traceback
                error_detail = f"{type(e).__name__}: {str(e)}"
                error_msg = f"{feature.tag}: {error_detail}"
                if len(self.run.error_log) < 100:
                    self.run.error_log.append(error_msg)

                # Log failed request
                await sync_to_async(SimulationRequestLog.objects.create)(
                    run=self.run,
                    feature_tag=feature.tag,
                    provider=feature.provider,
                    url=(str(client.base_url) + http_request["url"]) if http_request else "",
                    request_body=http_request["body"] if http_request else {},
                    http_status=None,
                    response_body="",
                    error=error_detail[:500],
                    latency_ms=latency_ms,
                )

                # Print first few errors for debugging
                if self.error_count <= 5:
                    print(f"  ❌ Error in {feature.tag}: {error_detail}")
                    print(f"     {traceback.format_exc()[:500]}")

    async def _build_http_request(
        self,
        feature: Feature,
        prompt: str,
        error_type: str | None = None,
        request_config: dict[str, Any] | None = None,
        extra_headers: dict[str, str] | None = None,
        forced_environment: str | None = None,
    ) -> dict[str, Any]:
        """Build HTTP request dict for a feature.

        Args:
            feature: Feature model instance
            prompt: Resolved prompt content
            error_type: Optional error type to inject

        Returns:
            Request dict with 'url', 'headers', 'body'
        """
        # Resolve API keys from environment if needed
        preto_key = resolve_env_var(self.persona.preto_api_key)
        openai_key = resolve_env_var(self.persona.openai_api_key)
        anthropic_key = resolve_env_var(self.persona.anthropic_api_key)
        nvidia_key = resolve_env_var(self.persona.nvidia_api_key)

        # Select random user ID and environment (use forced_environment if pre-assigned)
        user_id = select_random_user_id(self.persona.user_id_pool)
        if forced_environment:
            environment = forced_environment
        else:
            environment = select_random_environment(self.persona.environment_distribution)

        # Build messages
        messages = [{"role": "user", "content": prompt}]

        # Apply error injection if specified
        model = feature.model
        if error_type == "invalid_model":
            model = "gpt-5-turbo"  # Non-existent model

        # Build request based on provider and endpoint
        if feature.provider == "openai":
            if feature.endpoint == "/chat/completions":
                # Add system prompt if present
                if feature.system_prompt:
                    messages.insert(0, {"role": "system", "content": feature.system_prompt})

                return build_openai_chat_request(
                    feature_tag=feature.tag,
                    model=model,
                    messages=messages,
                    preto_api_key=preto_key,
                    openai_api_key=openai_key,
                    user_id=user_id,
                    environment=environment,
                    streaming=feature.streaming,
                    temperature=feature.temperature,
                    max_tokens=feature.max_tokens,
                    request_config=request_config,
                    extra_headers=extra_headers,
                )
            elif feature.endpoint == "/embeddings":
                return build_openai_embeddings_request(
                    feature_tag=feature.tag,
                    model=model,
                    input_text=prompt,
                    preto_api_key=preto_key,
                    openai_api_key=openai_key,
                    user_id=user_id,
                    environment=environment,
                    request_config=request_config,
                    extra_headers=extra_headers,
                )
            elif feature.endpoint == "/audio/speech":
                voice = "alloy"
                if request_config and isinstance(request_config.get("voice"), str):
                    voice = request_config.pop("voice")
                return build_openai_tts_request(
                    feature_tag=feature.tag,
                    model=model,
                    input_text=prompt,
                    voice=voice,
                    preto_api_key=preto_key,
                    openai_api_key=openai_key,
                    user_id=user_id,
                    environment=environment,
                    request_config=request_config,
                    extra_headers=extra_headers,
                )
        elif feature.provider == "anthropic":
            return build_anthropic_messages_request(
                feature_tag=feature.tag,
                model=model,
                messages=messages,
                system_prompt=feature.system_prompt,
                preto_api_key=preto_key,
                anthropic_api_key=anthropic_key,
                user_id=user_id,
                environment=environment,
                streaming=feature.streaming,
                temperature=feature.temperature,
                max_tokens=feature.max_tokens,
                request_config=request_config,
                extra_headers=extra_headers,
            )

        elif feature.provider == "nvidia":
            # Add system prompt as first message if present (OpenAI-compatible format)
            if feature.system_prompt:
                messages.insert(0, {"role": "system", "content": feature.system_prompt})
            return build_nvidia_request(
                feature_tag=feature.tag,
                model=model,
                messages=messages,
                preto_api_key=preto_key,
                nvidia_api_key=nvidia_key,
                user_id=user_id,
                environment=environment,
                streaming=feature.streaming,
                temperature=feature.temperature,
                max_tokens=feature.max_tokens,
                request_config=request_config,
                extra_headers=extra_headers,
            )
        elif feature.provider == "gemini":
            if feature.system_prompt:
                messages.insert(0, {"role": "system", "content": feature.system_prompt})
            return build_gemini_request(
                feature_tag=feature.tag,
                model=model,
                messages=messages,
                preto_api_key=preto_key,
                gemini_api_key=openai_key,  # stored in persona.openai_api_key field
                user_id=user_id,
                environment=environment,
                streaming=feature.streaming,
                temperature=feature.temperature,
                max_tokens=feature.max_tokens,
                request_config=request_config,
                extra_headers=extra_headers,
            )

        elif feature.provider == "elevenlabs":
            elevenlabs_key = openai_key
            if request_config and isinstance(request_config.get("api_key_env"), str):
                elevenlabs_key = resolve_env_var(request_config.pop("api_key_env"))
            return build_elevenlabs_tts_request(
                feature_tag=feature.tag,
                model=model,
                input_text=prompt,
                endpoint=feature.endpoint,
                preto_api_key=preto_key,
                elevenlabs_api_key=elevenlabs_key,
                user_id=user_id,
                environment=environment,
                request_config=request_config,
                extra_headers=extra_headers,
            )
        elif feature.provider == "deepgram":
            deepgram_key = openai_key
            if request_config and isinstance(request_config.get("api_key_env"), str):
                deepgram_key = resolve_env_var(request_config.pop("api_key_env"))
            return build_deepgram_tts_request(
                feature_tag=feature.tag,
                model=model,
                input_text=prompt,
                endpoint=feature.endpoint,
                preto_api_key=preto_key,
                deepgram_api_key=deepgram_key,
                user_id=user_id,
                environment=environment,
                request_config=request_config,
                extra_headers=extra_headers,
            )

        raise ValueError(f"Unsupported provider/endpoint: {feature.provider}/{feature.endpoint}")

    async def _send_standard_request(
        self, client: httpx.AsyncClient, http_request: dict[str, Any]
    ) -> tuple[int, str, dict[str, str]]:
        """Send a standard (non-streaming) HTTP request with 429 retry/backoff.

        Retries up to 4 times on 429 responses. Respects the Retry-After header
        when present; otherwise uses exponential backoff (2s, 4s, 8s, 16s).

        Returns:
            (http_status, response_text, response_headers)
        """
        max_retries = 4
        base_delay = 2.0

        for attempt in range(max_retries + 1):
            response = await client.post(
                http_request["url"],
                headers=http_request["headers"],
                json=http_request["body"],
                timeout=120.0,
            )

            if response.status_code == 429 and attempt < max_retries:
                # Respect Retry-After header if the upstream sends one
                retry_after_raw = (
                    response.headers.get("retry-after")
                    or response.headers.get("x-ratelimit-reset-requests")
                )
                if retry_after_raw:
                    try:
                        delay = float(retry_after_raw)
                    except ValueError:
                        delay = base_delay * (2 ** attempt)
                else:
                    delay = base_delay * (2 ** attempt)

                print(
                    f"  ⏳ 429 rate-limited (attempt {attempt + 1}/{max_retries + 1}), "
                    f"retrying in {delay:.0f}s — {http_request['url']}"
                )
                await asyncio.sleep(delay)
                continue

            body = response.text
            headers = dict(response.headers)
            # Only raise for non-guardrail errors (403 guardrail blocks handled by caller)
            if response.status_code != 403:
                response.raise_for_status()
            return response.status_code, body, headers

        # All retries exhausted — return the last 429 response as a failure
        return response.status_code, response.text, dict(response.headers)

    async def _send_streaming_request(
        self, client: httpx.AsyncClient, http_request: dict[str, Any]
    ) -> tuple[int, str, dict[str, str]]:
        """Send a streaming HTTP request and consume the stream.

        Returns:
            (http_status, first_chunk_preview, response_headers)
        """
        chunks: list[bytes] = []
        async with client.stream(
            "POST",
            http_request["url"],
            headers=http_request["headers"],
            json=http_request["body"],
            timeout=300.0,
        ) as response:
            response.raise_for_status()
            headers = dict(response.headers)
            async for chunk in response.aiter_bytes():
                if sum(len(c) for c in chunks) < 500:
                    chunks.append(chunk)
        return response.status_code, b"".join(chunks).decode("utf-8", errors="replace"), headers

    async def _save_results(self) -> None:
        """Save results to SimulationRun model."""
        print("\nSaving results...")

        # Aggregate guardrail metrics across all features
        agg = {
            "total_scanned": 0,
            "total_flagged": 0,
            "total_blocked": 0,
            "pii_detections": 0,
            "injection_detections": 0,
            "toxicity_detections": 0,
            "category_breakdown": {"pii": 0, "injection": 0, "toxicity": 0},
        }
        for stats in self.results.values():
            grail = stats.get("guardrail", {})
            agg["total_scanned"] += grail.get("scanned", 0)
            agg["total_flagged"] += grail.get("flagged", 0)
            agg["total_blocked"] += grail.get("blocked", 0)
            agg["pii_detections"] += grail.get("pii", 0)
            agg["injection_detections"] += grail.get("injection", 0)
            agg["toxicity_detections"] += grail.get("toxicity", 0)
            agg["category_breakdown"]["pii"] += grail.get("pii", 0)
            agg["category_breakdown"]["injection"] += grail.get("injection", 0)
            agg["category_breakdown"]["toxicity"] += grail.get("toxicity", 0)

        # Aggregate PII masking metrics across all features (Phase 3.1)
        pii_agg: dict = {
            "requests_with_pii": 0,
            "total_entities_detected": 0,
            "entity_breakdown": {},
            "clean_requests": 0,
            "pii_actions": {},
        }
        for stats in self.results.values():
            pii = stats.get("pii", {})
            pii_agg["requests_with_pii"] += pii.get("requests_with_pii", 0)
            pii_agg["total_entities_detected"] += pii.get("total_entities_detected", 0)
            for entity_type, counts in pii.get("entity_breakdown", {}).items():
                if entity_type not in pii_agg["entity_breakdown"]:
                    pii_agg["entity_breakdown"][entity_type] = {"detected": 0}
                pii_agg["entity_breakdown"][entity_type]["detected"] += counts.get("detected", 0)
            for action, count in pii.get("pii_actions", {}).items():
                pii_agg["pii_actions"][action] = pii_agg["pii_actions"].get(action, 0) + count
        pii_agg["clean_requests"] = max(
            0, self.run.total_requests - pii_agg["requests_with_pii"]
        )

        # Update run fields
        self.run.successful_requests = self.success_count
        self.run.failed_requests = self.error_count
        self.run.feature_breakdown = self.results
        if agg["total_scanned"] > 0:
            self.run.guardrail_results = agg
        if pii_agg["requests_with_pii"] > 0:
            self.run.pii_results = pii_agg

        # Save to database (use sync_to_async for sync DB operations)
        await sync_to_async(
            lambda: self.run.save(
                update_fields=[
                    "successful_requests",
                    "failed_requests",
                    "feature_breakdown",
                    "error_log",
                    "guardrail_results",
                    "pii_results",
                ]
            )
        )()

        print(f"Results saved to SimulationRun #{self.run.id}")


async def run_simulation(run_id: int) -> None:
    """Run a simulation by ID (async version).

    Args:
        run_id: SimulationRun ID
    """
    # Load SimulationRun (sync DB operation)
    run = await sync_to_async(
        lambda: SimulationRun.objects.select_related("persona").get(id=run_id)
    )()

    # Create runner and execute
    runner = SimulationRunner(run)
    await runner.execute()


def run_simulation_sync(run_id: int) -> None:
    """Synchronous wrapper for run_simulation.

    This is the entry point from Django management commands.

    Args:
        run_id: SimulationRun ID
    """
    import asyncio

    # Run in a new event loop
    asyncio.run(run_simulation(run_id))

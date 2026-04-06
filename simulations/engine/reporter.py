"""Run summary reporter.

After a simulation run completes, generates comprehensive summary:
- Total requests sent/succeeded/failed
- Per-feature breakdown (request count, cost, errors)
- Estimated cost using pricing module
- Streaming request count
- Recommendation verification status (if available)

Outputs to:
- stdout (for CLI)
- SimulationRun model fields (for Admin UI)
"""

from decimal import Decimal
from typing import Any

from simulations.engine.pricing import estimate_request_cost, estimate_token_count
from simulations.models import SimulationRun


def generate_summary(run: SimulationRun) -> str:
    """Generate human-readable summary of simulation run.

    Args:
        run: Completed SimulationRun instance

    Returns:
        Multi-line string summary
    """
    lines = []
    lines.append("\n" + "=" * 60)
    lines.append(f"Simulation Run #{run.id} Summary")
    lines.append("=" * 60)

    # Basic info
    lines.append(f"\nPersona: {run.persona.name}")
    lines.append(f"Duration: {run.days} days")
    lines.append(f"Started: {run.started_at}")
    lines.append(f"Completed: {run.completed_at}")
    lines.append(f"Runtime: {run.duration_seconds}s")

    # Request summary
    lines.append(f"\nRequests:")
    lines.append(f"  Total:      {run.total_requests}")
    lines.append(f"  Successful: {run.successful_requests}")
    lines.append(f"  Failed:     {run.failed_requests}")
    if run.total_requests > 0:
        success_rate = (run.successful_requests / run.total_requests) * 100
        lines.append(f"  Success rate: {success_rate:.1f}%")

    # Per-feature breakdown
    if run.feature_breakdown:
        lines.append(f"\nPer-Feature Breakdown:")
        for feature_tag, stats in run.feature_breakdown.items():
            lines.append(f"\n  {feature_tag}:")
            lines.append(f"    Requests: {stats.get('requests', 0)}")
            lines.append(f"    Success:  {stats.get('success', 0)}")
            lines.append(f"    Errors:   {stats.get('errors', 0)}")

            # Average latency
            latencies = stats.get("latencies", [])
            if latencies:
                avg_latency = sum(latencies) / len(latencies)
                lines.append(f"    Avg latency: {avg_latency:.2f}s")

    # Cost estimate
    if run.estimated_cost_usd > 0:
        lines.append(f"\nEstimated Cost: ${run.estimated_cost_usd:.2f} USD")

    # Recommendation verification
    if run.recommendation_results:
        lines.append(f"\nRecommendation Verification:")
        expected = run.recommendation_results.get("expected", [])
        found = run.recommendation_results.get("found", [])
        missing = run.recommendation_results.get("missing", [])

        lines.append(f"  Expected: {', '.join(expected) if expected else 'None'}")
        lines.append(f"  Found:    {', '.join(found) if found else 'None'}")
        if missing:
            lines.append(f"  Missing:  {', '.join(missing)}")

    # Guardrail results
    if run.guardrail_results and run.guardrail_results.get("total_scanned", 0) > 0:
        gr = run.guardrail_results
        lines.append(f"\nGuardrail Results:")
        lines.append(
            f"  Scanned: {gr.get('total_scanned', 0)}  "
            f"Flagged: {gr.get('total_flagged', 0)}  "
            f"Blocked: {gr.get('total_blocked', 0)}"
        )
        lines.append(
            f"  PII: {gr.get('pii_detections', 0)}  "
            f"Injection: {gr.get('injection_detections', 0)}  "
            f"Toxicity: {gr.get('toxicity_detections', 0)}"
        )

    # PII masking results (Phase 3.1)
    if run.pii_results and run.pii_results.get("requests_with_pii", 0) > 0:
        pr = run.pii_results
        total = run.total_requests
        with_pii = pr.get("requests_with_pii", 0)
        clean = pr.get("clean_requests", 0)
        pct = (with_pii / total * 100) if total > 0 else 0.0
        lines.append(f"\nPII Masking Summary:")
        lines.append(f"  Requests with PII detected: {with_pii} / {total} ({pct:.1f}%)")
        lines.append(f"  Total PII entities detected: {pr.get('total_entities_detected', 0)}")
        lines.append(f"  Clean requests (no PII):     {clean} / {total}")

        entity_breakdown = pr.get("entity_breakdown", {})
        if entity_breakdown:
            lines.append(f"\n  Entity Type Breakdown:")
            for entity_type, counts in sorted(entity_breakdown.items()):
                detected = counts.get("detected", 0)
                lines.append(f"    {entity_type:<20} {detected:>4} detected")

        pii_actions = pr.get("pii_actions", {})
        if pii_actions:
            lines.append(f"\n  PII Action Distribution:")
            for action, count in sorted(pii_actions.items()):
                lines.append(f"    {action:<12} {count:>4} requests")

    # Errors
    if run.error_log:
        lines.append(f"\nErrors ({len(run.error_log)}):")
        # Show first 10 errors
        for error in run.error_log[:10]:
            lines.append(f"  - {error}")
        if len(run.error_log) > 10:
            lines.append(f"  ... and {len(run.error_log) - 10} more")

    lines.append("\n" + "=" * 60)
    return "\n".join(lines)


def estimate_cost_for_run(run: SimulationRun) -> Decimal:
    """Estimate total cost for a simulation run based on features.

    This is a rough estimate based on:
    - Feature weights to calculate request counts
    - Average prompt length from templates
    - Model pricing from pricing module

    Args:
        run: SimulationRun instance (can be pending or completed)

    Returns:
        Estimated cost in USD as Decimal

    Note:
        This is called during cost estimation (before run) and after run completion.
        Actual costs may vary based on OpenAI's response lengths.
    """
    from personas.models import Feature

    total_cost = Decimal("0.00")
    total_requests = run.persona.daily_requests * run.days

    # Load features
    features = Feature.objects.filter(
        persona=run.persona,
        is_active=True,
    ).prefetch_related("prompts")

    # Apply feature filter if set
    if run.feature_filter:
        features = features.filter(tag__in=run.feature_filter)

    for feature in features:
        # Calculate request count for this feature
        feature_requests = int(total_requests * (feature.weight / 100))

        # Estimate average tokens
        # Input tokens = system prompt + user message
        system_tokens = 0
        if feature.system_prompt:
            system_tokens = estimate_token_count(feature.system_prompt)

        # Average user message tokens across all prompts
        prompts = list(feature.prompts.filter(is_active=True))
        if prompts:
            avg_prompt_tokens = sum(
                estimate_token_count(p.content) for p in prompts
            ) // len(prompts)
        else:
            avg_prompt_tokens = 100  # Default estimate

        avg_input_tokens = system_tokens + avg_prompt_tokens

        # Output tokens estimate (conservative)
        if "/embeddings" in feature.endpoint:
            avg_output_tokens = 0  # Embeddings have no output
        else:
            # Use max_tokens if set, otherwise conservative estimate
            avg_output_tokens = min(feature.max_tokens or 500, 200)

        # Calculate cost per request
        cost_per_request = estimate_request_cost(
            provider=feature.provider,
            model=feature.model,
            avg_input_tokens=avg_input_tokens,
            avg_output_tokens=avg_output_tokens,
        )

        # Total cost for this feature
        feature_cost = Decimal(str(cost_per_request * feature_requests))
        total_cost += feature_cost

    return total_cost.quantize(Decimal("0.01"))  # Round to 2 decimal places

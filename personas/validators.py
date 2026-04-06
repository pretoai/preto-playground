"""Custom validators for personas app."""

import re
from typing import Any

from django.core.exceptions import ValidationError


def validate_user_id_pool(value: list[str]) -> None:
    """Validate user_id_pool is a non-empty list of strings."""
    if not isinstance(value, list):
        raise ValidationError("user_id_pool must be a list")
    if not value:
        raise ValidationError("user_id_pool must contain at least one user ID")
    if not all(isinstance(item, str) for item in value):
        raise ValidationError("All user IDs must be strings")


def validate_environment_distribution(value: dict[str, int]) -> None:
    """Validate environment_distribution is a dict with positive weights that sum to 100."""
    if not isinstance(value, dict):
        raise ValidationError("environment_distribution must be a dictionary")
    if not value:
        raise ValidationError("environment_distribution must contain at least one environment")

    # Check all values are positive integers
    for env, weight in value.items():
        if not isinstance(weight, int) or weight <= 0:
            raise ValidationError(
                f"Environment '{env}' weight must be a positive integer, got {weight}"
            )

    # Check weights sum to 100
    total = sum(value.values())
    if total != 100:
        raise ValidationError(
            f"Environment weights must sum to 100, got {total}. "
            f"Distribution: {value}"
        )


def validate_error_injection(value: dict[str, Any]) -> None:
    """Validate error_injection config schema."""
    if not isinstance(value, dict):
        raise ValidationError("error_injection must be a dictionary")

    # Optional - can be empty
    if not value:
        return

    allowed_types = {"invalid_model", "rate_limit_429", "server_error_500", "timeout"}
    for error_type, config in value.items():
        if error_type not in allowed_types:
            raise ValidationError(
                f"Unknown error type '{error_type}'. "
                f"Allowed types: {', '.join(sorted(allowed_types))}"
            )
        if not isinstance(config, dict):
            raise ValidationError(f"Config for '{error_type}' must be a dictionary")
        # 'rate' is optional — injector defaults to 0.0 if absent
        if "rate" in config:
            if not isinstance(config["rate"], (int, float)) or not 0 <= config["rate"] <= 1:
                raise ValidationError(
                    f"Rate for '{error_type}' must be a number between 0 and 1, got {config['rate']}"
                )


def validate_expected_recommendations(value: list[str]) -> None:
    """Validate expected_recommendations is a list of valid recommendation types."""
    if not isinstance(value, list):
        raise ValidationError("expected_recommendations must be a list")

    allowed_types = {
        "model_downgrade",
        "duplicate_caching",
        "cheaper_embeddings",
        "prompt_optimization",
        "rate_limit_waste",
        "semantic_caching",
        "context_window_stuffing",
        "tts_model_downgrade",
        "tts_duplicate_detection",
        "agent_run_cost_anomaly",
    }
    for rec in value:
        # Accept both plain strings and rich dicts with a 'type' key
        if isinstance(rec, dict):
            rec_type = rec.get("type")
            if not rec_type:
                raise ValidationError(
                    f"Each recommendation dict must have a 'type' field, got: {rec}"
                )
        elif isinstance(rec, str):
            rec_type = rec
        else:
            raise ValidationError(
                f"Each recommendation must be a string or dict, got {type(rec).__name__}: {rec}"
            )
        if rec_type not in allowed_types:
            raise ValidationError(
                f"Unknown recommendation type '{rec_type}'. "
                f"Allowed types: {', '.join(allowed_types)}"
            )


def validate_anti_patterns(value: list[str]) -> None:
    """Validate anti_patterns is a list of strings."""
    if not isinstance(value, list):
        raise ValidationError("anti_patterns must be a list")
    if not all(isinstance(item, str) for item in value):
        raise ValidationError("All anti-patterns must be strings")


def validate_variable_config(variable_type: str, config: dict[str, Any]) -> None:
    """Validate variable config schema based on variable_type."""
    if not isinstance(config, dict):
        raise ValidationError("Variable config must be a dictionary")

    if variable_type == "random_choice":
        if "values" not in config:
            raise ValidationError("random_choice requires 'values' in config")
        if not isinstance(config["values"], list) or not config["values"]:
            raise ValidationError("'values' must be a non-empty list")

    elif variable_type == "random_int":
        if "min" not in config or "max" not in config:
            raise ValidationError("random_int requires 'min' and 'max' in config")
        if not isinstance(config["min"], int) or not isinstance(config["max"], int):
            raise ValidationError("'min' and 'max' must be integers")
        if config["min"] >= config["max"]:
            raise ValidationError("'min' must be less than 'max'")

    elif variable_type == "random_float":
        if "min" not in config or "max" not in config:
            raise ValidationError("random_float requires 'min' and 'max' in config")
        if not isinstance(config["min"], (int, float)) or not isinstance(
            config["max"], (int, float)
        ):
            raise ValidationError("'min' and 'max' must be numbers")
        if config["min"] >= config["max"]:
            raise ValidationError("'min' must be less than 'max'")
        if "decimals" in config and not isinstance(config["decimals"], int):
            raise ValidationError("'decimals' must be an integer")

    elif variable_type == "sequential":
        if "values" not in config:
            raise ValidationError("sequential requires 'values' in config")
        if not isinstance(config["values"], list) or not config["values"]:
            raise ValidationError("'values' must be a non-empty list")

    elif variable_type == "timestamp":
        if "format" in config and not isinstance(config["format"], str):
            raise ValidationError("'format' must be a string")

    elif variable_type == "faker":
        if "method" not in config:
            raise ValidationError("faker requires 'method' in config")
        if not isinstance(config["method"], str):
            raise ValidationError("'method' must be a string")

    elif variable_type == "uuid":
        # UUID has no required config
        pass

    elif variable_type == "pattern":
        if "pattern" not in config:
            raise ValidationError("pattern requires 'pattern' in config")
        if not isinstance(config["pattern"], str):
            raise ValidationError("'pattern' must be a string")

    elif variable_type == "fake_indian_name":
        # Optional subtype: full | first | last
        if "subtype" in config and config["subtype"] not in ("full", "first", "last"):
            raise ValidationError("'subtype' must be 'full', 'first', or 'last'")

    else:
        allowed_types = [
            "random_choice",
            "random_int",
            "random_float",
            "sequential",
            "uuid",
            "timestamp",
            "faker",
            "pattern",
            "fake_indian_name",
        ]
        raise ValidationError(
            f"Unknown variable type '{variable_type}'. "
            f"Allowed types: {', '.join(allowed_types)}"
        )


def validate_env_var_reference(value: str) -> None:
    """Validate environment variable reference format ${ENV_VAR}."""
    if not value:
        return  # Empty string is valid (optional field)

    # If it starts with ${, validate the format
    if value.startswith("${"):
        pattern = r'^\$\{[A-Z_][A-Z0-9_]*\}$'
        if not re.match(pattern, value):
            raise ValidationError(
                f"Invalid environment variable reference: {value}. "
                f"Format: ${{ENV_VAR}} (uppercase letters, numbers, underscores)"
            )


def validate_feature_weights_sum(persona) -> None:
    """Validate that all active features for a persona have weights that sum to 100.

    This is called from Persona.clean() method.
    """
    from personas.models import Feature  # Import here to avoid circular import

    # Only validate if persona has been saved (has an ID)
    if not persona.id:
        return

    features = Feature.objects.filter(persona=persona, is_active=True)
    if not features.exists():
        return  # No features yet, skip validation

    total_weight = sum(f.weight for f in features)
    if total_weight != 100:
        raise ValidationError(
            f"Feature weights must sum to 100, got {total_weight}. "
            f"Active features: {[f.name for f in features]}"
        )

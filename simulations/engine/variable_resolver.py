"""Variable resolver for template substitution.

Supports 9 variable types:
1. random_choice - Random selection from list
2. random_int - Random integer in range
3. random_float - Random float in range
4. sequential - Cycle through values sequentially
5. uuid - Generate UUID
6. timestamp - Current timestamp with format
7. faker - Faker library method
8. pattern - Generate string from regex-like pattern (uses rstr library)
9. fake_indian_name - Realistic Indian name from hardcoded pool

Also resolves ${ENV_VAR} references in API keys.
"""

import os
import random
import uuid
from datetime import datetime
from typing import Any

from faker import Faker

# Global faker instance
fake = Faker()

# Indian name pools — hardcoded for realistic BFSI simulation
# Faker's Indian names aren't realistic enough for Presidio detection testing
INDIAN_FIRST_NAMES = [
    # Hindi/North Indian
    "Rajesh", "Amit", "Suresh", "Ramesh", "Mahesh", "Dinesh", "Vikas", "Rohit",
    "Sanjay", "Ajay", "Vijay", "Arun", "Deepak", "Rakesh", "Pradeep",
    # Female
    "Priya", "Sunita", "Anita", "Kavita", "Geeta", "Rekha", "Pooja", "Neha",
    "Ritu", "Sapna", "Shilpa", "Divya", "Anjali", "Meena", "Lata",
    # South Indian
    "Arjun", "Karthik", "Venkat", "Suresh", "Prasad", "Ravi", "Srikanth",
    # Bengali
    "Subhash", "Dipankar", "Sandip", "Supriyo", "Tanmoy",
    # Marathi
    "Sachin", "Ganesh", "Nikhil", "Omkar", "Swapnil",
]

INDIAN_LAST_NAMES = [
    # Common Hindi surnames
    "Kumar", "Sharma", "Singh", "Gupta", "Verma", "Mishra", "Pandey", "Tiwari",
    "Yadav", "Joshi", "Dubey", "Srivastava", "Shukla", "Pathak", "Tripathi",
    # Gujarati/Rajasthani
    "Patel", "Shah", "Mehta", "Desai", "Jain", "Agarwal", "Bansal", "Goyal",
    # South Indian
    "Reddy", "Naidu", "Pillai", "Nair", "Menon", "Iyer", "Rao", "Rajan",
    # Bengali
    "Chatterjee", "Mukherjee", "Banerjee", "Das", "Bose",
    # Marathi/Maharashtra
    "Kulkarni", "Deshpande", "Joshi", "Patil", "More",
]

# Counter for sequential variables (scoped key, not just variable name)
_sequential_counters: dict[str, int] = {}


def resolve_variable(
    name: str,
    variable_type: str,
    config: dict[str, Any],
    scope: str | None = None,
) -> str:
    """Resolve a single variable based on its type and config.

    Args:
        name: Variable name (used for sequential counters)
        variable_type: One of 7 supported types
        config: Type-specific configuration
        scope: Optional namespace for stateful variables like sequential

    Returns:
        Resolved value as string
    """
    if variable_type == "random_choice":
        return str(random.choice(config["values"]))

    elif variable_type == "random_int":
        return str(random.randint(config["min"], config["max"]))

    elif variable_type == "random_float":
        decimals = config.get("decimals", 2)
        value = random.uniform(config["min"], config["max"])
        return str(round(value, decimals))

    elif variable_type == "sequential":
        counter_key = f"{scope}:{name}" if scope else name
        # Initialize counter for this variable if not exists
        if counter_key not in _sequential_counters:
            _sequential_counters[counter_key] = 0

        # Get current value and increment counter
        values = config["values"]
        index = _sequential_counters[counter_key] % len(values)
        _sequential_counters[counter_key] += 1
        return str(values[index])

    elif variable_type == "uuid":
        return str(uuid.uuid4())

    elif variable_type == "timestamp":
        format_str = config.get("format", "%Y-%m-%d")
        return datetime.now().strftime(format_str)

    elif variable_type == "faker":
        method = config["method"]
        # Call faker method dynamically
        faker_method = getattr(fake, method)
        return str(faker_method())

    elif variable_type == "pattern":
        # Generate a string matching a regex-like pattern using rstr.
        # rstr supports basic character classes and quantifiers.
        # Complex regex (lookahead/lookbehind) is NOT supported.
        # Patterns used for Indian PII (PAN, Aadhaar, IFSC) are all basic — safe.
        import rstr  # type: ignore[import-untyped]

        return rstr.xeger(config["pattern"])

    elif variable_type == "fake_indian_name":
        # Generate realistic Indian name from hardcoded pool.
        # Faker's Indian names aren't realistic enough for Presidio detection testing.
        subtype = config.get("subtype", "full")  # full | first | last
        if subtype == "first":
            return random.choice(INDIAN_FIRST_NAMES)
        elif subtype == "last":
            return random.choice(INDIAN_LAST_NAMES)
        else:
            return f"{random.choice(INDIAN_FIRST_NAMES)} {random.choice(INDIAN_LAST_NAMES)}"

    else:
        raise ValueError(f"Unknown variable type: {variable_type}")


def resolve_template(
    template: str,
    variables: dict[str, tuple[str, dict[str, Any]]],
    scope: str | None = None,
) -> str:
    """Resolve all {{variable}} placeholders in a template.

    Args:
        template: String with {{variable}} placeholders
        variables: Dict mapping variable names to (type, config) tuples
        scope: Optional namespace for stateful variable resolution

    Returns:
        Template with all placeholders resolved

    Example:
        template = "Order #{{order_id}} for {{customer_name}}"
        variables = {
            "order_id": ("random_int", {"min": 10000, "max": 99999}),
            "customer_name": ("faker", {"method": "name"}),
        }
        result = "Order #42531 for John Doe"
    """
    result = template
    for name, (variable_type, config) in variables.items():
        placeholder = f"{{{{{name}}}}}"  # {{variable_name}}
        if placeholder in result:
            value = resolve_variable(name, variable_type, config, scope=scope)
            result = result.replace(placeholder, value)
    return result


def resolve_data_templates(
    value: Any,
    variables: dict[str, tuple[str, dict[str, Any]]],
    scope: str | None = None,
) -> Any:
    """Resolve template strings recursively inside dict/list/scalar payloads."""
    if isinstance(value, str):
        return resolve_template(value, variables, scope=scope)
    if isinstance(value, list):
        return [resolve_data_templates(item, variables, scope=scope) for item in value]
    if isinstance(value, dict):
        return {
            key: resolve_data_templates(item, variables, scope=scope)
            for key, item in value.items()
        }
    return value


def resolve_variable_values(
    variables: dict[str, tuple[str, dict[str, Any]]],
    scope: str | None = None,
) -> dict[str, str]:
    """Resolve each variable exactly once and return scalar values."""
    return {
        name: resolve_variable(name, variable_type, config, scope=scope)
        for name, (variable_type, config) in variables.items()
    }


def apply_resolved_values(template: str, values: dict[str, str]) -> str:
    """Apply already-resolved variable values to a template string."""
    result = template
    for name, value in values.items():
        result = result.replace(f"{{{{{name}}}}}", value)
    return result


def apply_resolved_values_to_data(value: Any, values: dict[str, str]) -> Any:
    """Apply already-resolved values recursively inside dict/list/scalar payloads."""
    if isinstance(value, str):
        return apply_resolved_values(value, values)
    if isinstance(value, list):
        return [apply_resolved_values_to_data(item, values) for item in value]
    if isinstance(value, dict):
        return {
            key: apply_resolved_values_to_data(item, values)
            for key, item in value.items()
        }
    return value


def resolve_env_var(value: str) -> str:
    """Resolve ${ENV_VAR} references to environment variable values.

    Args:
        value: String that may contain ${ENV_VAR} reference

    Returns:
        If value starts with ${, returns the environment variable value.
        Otherwise, returns the value unchanged.

    Raises:
        ValueError: If environment variable is not found

    Examples:
        resolve_env_var("${OPENAI_API_KEY}") -> "sk-..."
        resolve_env_var("pk_test_123") -> "pk_test_123"
    """
    if not value:
        return value

    if value.startswith("${") and value.endswith("}"):
        env_var_name = value[2:-1]  # Extract ENV_VAR from ${ENV_VAR}
        env_value = os.environ.get(env_var_name)
        if env_value is None:
            raise ValueError(
                f"Environment variable {env_var_name} not found "
                f"(referenced as '{value}')"
            )
        return env_value

    return value


def reset_sequential_counters() -> None:
    """Reset all sequential variable counters to 0.

    Useful for testing or starting fresh simulations.
    """
    global _sequential_counters
    _sequential_counters = {}

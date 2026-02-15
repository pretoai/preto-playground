"""Django app configuration for simulations."""

from django.apps import AppConfig


class SimulationsConfig(AppConfig):
    """App configuration for simulations."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "simulations"

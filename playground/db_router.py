"""Database router for read-only access to preto-api database tables."""

_PRETO_API_MODELS = {"PretoRecommendation", "PretoForecast"}
_PRETO_API_MODEL_NAMES = {"pretorecommendation", "pretoforecast"}


class PretoApiRouter:
    """Route PretoRecommendation and PretoForecast reads to preto_api database."""

    def db_for_read(self, model, **hints):
        """Point unmanaged external models to preto_api database."""
        if model._meta.app_label == "simulations" and model.__name__ in _PRETO_API_MODELS:
            return "preto_api"
        return None

    def db_for_write(self, model, **hints):
        """Never write to preto_api from playground (read-only)."""
        if model._meta.app_label == "simulations" and model.__name__ in _PRETO_API_MODELS:
            return None  # Prevent writes
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Never migrate unmanaged external models."""
        if model_name in _PRETO_API_MODEL_NAMES:
            return False
        return None

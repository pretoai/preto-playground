"""Database router for PretoRecommendation model (read-only access to preto-api database)."""


class PretoApiRouter:
    """Route PretoRecommendation reads to preto_api database."""

    def db_for_read(self, model, **hints):
        """Point PretoRecommendation reads to preto_api database."""
        if model._meta.app_label == "simulations" and model.__name__ == "PretoRecommendation":
            return "preto_api"
        return None

    def db_for_write(self, model, **hints):
        """Never write to preto_api from playground (read-only)."""
        if model._meta.app_label == "simulations" and model.__name__ == "PretoRecommendation":
            return None  # Prevent writes
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Never migrate PretoRecommendation (unmanaged model)."""
        if model_name == "pretorecommendation":
            return False  # Never migrate this model
        return None

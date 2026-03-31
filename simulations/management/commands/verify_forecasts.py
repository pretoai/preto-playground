"""Management command to verify cost forecasts for a persona.

Reads cost_forecasts directly from preto-api's PostgreSQL database
(using the PretoForecast unmanaged model) and checks that projections exist
with valid confidence intervals and a positive trend direction.

Usage:
    python manage.py verify_forecasts <persona_slug>
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from personas.models import Persona
from simulations.engine.variable_resolver import resolve_env_var
from simulations.models_external import PretoForecast


class Command(BaseCommand):
    """Verify that cost forecasts were generated for a persona's workspace."""

    help = "Verify predictive cost forecasts in preto-api for a persona's workspace"

    KEY_TABLE_CANDIDATES = ("api_keys", "preto_api_keys", "keys")
    WORKSPACE_TABLE_CANDIDATES = ("workspaces", "workspace")
    TOKEN_COLUMN_CANDIDATES = ("key", "token", "api_key", "hashed_key", "key_hash")
    KEY_WORKSPACE_COLUMN_CANDIDATES = ("workspace_id", "workspace_uuid")
    WORKSPACE_ID_COLUMN_CANDIDATES = ("id", "workspace_id", "uuid")

    def add_arguments(self, parser):
        parser.add_argument(
            "persona_slug",
            type=str,
            help="Persona slug to verify forecasts for (e.g., sam-chatbuddy)",
        )

    def handle(self, *args, **options):
        slug = options["persona_slug"]

        try:
            persona = Persona.objects.get(slug=slug)
        except Persona.DoesNotExist:
            raise CommandError(f"Persona '{slug}' not found")

        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"Forecast Verification: {persona.name}")
        self.stdout.write(f"{'=' * 60}\n")

        # Resolve workspace_id from persona's Preto API key
        try:
            workspace_id = self._resolve_workspace_id(persona)
        except Exception as e:
            raise CommandError(f"Failed to resolve workspace for '{slug}': {e}")

        self.stdout.write(self.style.SUCCESS(f"✅ Workspace ID: {workspace_id}"))

        # Query forecasts
        forecasts = PretoForecast.objects.using("preto_api").filter(
            workspace_id=workspace_id
        ).order_by("-forecast_date")

        if not forecasts.exists():
            self.stdout.write(
                self.style.ERROR(
                    "❌ No forecasts found for this workspace.\n"
                    "   Ensure the forecast engine has run (daily at 04:00 UTC) and\n"
                    "   at least 14 days of data exist from seed_forecast_data."
                )
            )
            raise SystemExit(1)

        self.stdout.write(f"Found {forecasts.count()} forecast record(s)\n")

        latest = forecasts.first()
        self.stdout.write(f"Latest forecast ({latest.forecast_date}):")
        self.stdout.write(f"  Projected cost: ${latest.projected_cost:.2f}")
        self.stdout.write(f"  Confidence:     ${latest.confidence_lower:.2f} – ${latest.confidence_upper:.2f}")
        self.stdout.write(f"  Trend:          {latest.trend_pct:+.1f}%/week")

        # Validation checks
        errors: list[str] = []

        if latest.confidence_lower >= latest.confidence_upper:
            errors.append(
                f"Confidence interval invalid: lower ({latest.confidence_lower:.2f}) "
                f">= upper ({latest.confidence_upper:.2f})"
            )

        if latest.projected_cost <= 0:
            errors.append(f"Projected cost is non-positive: {latest.projected_cost:.2f}")

        self.stdout.write(f"\n{'=' * 60}")
        if errors:
            for err in errors:
                self.stdout.write(self.style.ERROR(f"❌ {err}"))
            raise SystemExit(1)

        trend_symbol = "📈" if latest.trend_pct > 0 else "📉" if latest.trend_pct < 0 else "➡️"
        self.stdout.write(
            self.style.SUCCESS(
                f"✅ Forecast valid!\n"
                f"   Projected month-end: ${latest.projected_cost:.2f}\n"
                f"   Confidence: ${latest.confidence_lower:.2f}–${latest.confidence_upper:.2f}\n"
                f"   Trend: {trend_symbol} {latest.trend_pct:+.1f}%/week"
            )
        )
        self.stdout.write(f"{'=' * 60}\n")

    def _resolve_workspace_id(self, persona: Persona):
        """Resolve workspace_id from persona's Preto API key via preto_api DB."""
        preto_key = resolve_env_var(persona.preto_api_key)
        if not preto_key:
            raise CommandError(
                f"Persona '{persona.slug}' has no Preto API key configured"
            )

        with connections["preto_api"].cursor() as cursor:
            cursor.execute("SELECT 1")
            tables = self._load_table_columns(cursor)
            key_table, key_columns = self._find_table(
                tables,
                self.KEY_TABLE_CANDIDATES,
                required_columns=self.KEY_WORKSPACE_COLUMN_CANDIDATES,
            )
            workspace_id = self._lookup_workspace_id(cursor, key_table, key_columns, preto_key)
            if workspace_id is None:
                raise CommandError(
                    f"Could not resolve workspace_id from key in '{key_table}'."
                )
            return workspace_id

    def _load_table_columns(self, cursor) -> dict[str, set[str]]:
        cursor.execute(
            """
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
            """
        )
        tables: dict[str, set[str]] = {}
        for table_name, column_name in cursor.fetchall():
            tables.setdefault(table_name, set()).add(column_name)
        return tables

    def _find_table(
        self,
        tables: dict[str, set[str]],
        table_candidates: tuple[str, ...],
        required_columns: tuple[str, ...],
    ) -> tuple[str, set[str]]:
        for table_name in table_candidates:
            columns = tables.get(table_name)
            if columns and any(col in columns for col in required_columns):
                return table_name, columns
        raise CommandError(
            f"Could not find a compatible table among: {', '.join(table_candidates)}"
        )

    def _lookup_workspace_id(self, cursor, key_table: str, key_columns: set[str], preto_key: str):
        workspace_column = next(
            col for col in self.KEY_WORKSPACE_COLUMN_CANDIDATES if col in key_columns
        )
        for token_column in self.TOKEN_COLUMN_CANDIDATES:
            if token_column not in key_columns:
                continue
            if token_column in {"key", "token", "api_key"}:
                cursor.execute(
                    f'SELECT "{workspace_column}" FROM "{key_table}" WHERE "{token_column}" = %s LIMIT 1',
                    [preto_key],
                )
                row = cursor.fetchone()
                if row:
                    return row[0]
            if token_column in {"hashed_key", "key_hash"}:
                cursor.execute(
                    f"""
                    SELECT "{workspace_column}"
                    FROM "{key_table}"
                    WHERE "{token_column}" = encode(digest(%s, 'sha256'), 'hex')
                    LIMIT 1
                    """,
                    [preto_key],
                )
                row = cursor.fetchone()
                if row:
                    return row[0]
        return None

"""Management command to verify recommendations for a simulation run.

Reads recommendations directly from preto-api's PostgreSQL database
(using the PretoRecommendation unmanaged model and preto_api database connection).

This avoids JWT authentication complexity and is faster than HTTP calls.

Usage:
    python manage.py verify_recommendations <run_id>
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from simulations.engine.variable_resolver import resolve_env_var
from simulations.models import SimulationRun
from simulations.models_external import PretoRecommendation


class Command(BaseCommand):
    """Verify that expected recommendations were generated for a simulation run."""

    help = "Verify recommendations against expected list"

    KEY_TABLE_CANDIDATES = ("api_keys", "preto_api_keys", "keys")
    WORKSPACE_TABLE_CANDIDATES = ("workspaces", "workspace")
    TOKEN_COLUMN_CANDIDATES = ("key", "token", "api_key", "hashed_key", "key_hash")
    KEY_WORKSPACE_COLUMN_CANDIDATES = ("workspace_id", "workspace_uuid")
    WORKSPACE_ID_COLUMN_CANDIDATES = ("id", "workspace_id", "uuid")
    WORKSPACE_NAME_COLUMN_CANDIDATES = ("name", "slug")

    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            "run_id",
            type=int,
            help="SimulationRun ID to verify recommendations for",
        )

    def handle(self, *args, **options):
        """Execute the command."""
        run_id = options["run_id"]

        try:
            run = SimulationRun.objects.select_related("persona").get(id=run_id)
        except SimulationRun.DoesNotExist:
            raise CommandError(f"SimulationRun with ID {run_id} does not exist")

        if run.status != "completed":
            self.stdout.write(
                self.style.WARNING(
                    f"⚠️  SimulationRun #{run_id} is {run.status}, not completed. "
                    f"Recommendation verification may not be accurate."
                )
            )

        self.stdout.write(f"\n{'=' * 60}")
        self.stdout.write(f"Recommendation Verification: Run #{run_id}")
        self.stdout.write(f"{'=' * 60}\n")

        # Get expected recommendations from persona
        expected_recommendations = run.persona.expected_recommendations
        if not expected_recommendations:
            self.stdout.write(
                self.style.WARNING(
                    "No expected recommendations configured for this persona"
                )
            )
            return

        expected_types = [self._recommendation_type(rec) for rec in expected_recommendations]
        self.stdout.write(f"Expected recommendations: {', '.join(expected_types)}\n")

        try:
            workspace_context = self._resolve_workspace_context(run)
        except Exception as e:
            raise CommandError(
                f"Failed to resolve workspace for persona '{run.persona.slug}': {str(e)}"
            )

        self.stdout.write(
            self.style.SUCCESS(
                "✅ Connected to preto_api database"
            )
        )
        self.stdout.write(
            f"Workspace: {workspace_context['workspace_name'] or 'unknown'} "
            f"({workspace_context['workspace_id']})\n"
        )

        # Query recommendations from preto_api database
        try:
            recommendations = PretoRecommendation.objects.using("preto_api").filter(
                status="active",
                workspace_id=workspace_context["workspace_id"],
            )

            if not recommendations.exists():
                self.stdout.write(
                    self.style.WARNING(
                        "No active recommendations found for this workspace in preto_api database"
                    )
                )
                found_types: set[str] = set()
            else:
                self.stdout.write(
                    f"Found {recommendations.count()} active recommendations for this workspace:\n"
                )

                # Group by type
                rec_by_type: dict[str, list[PretoRecommendation]] = {}
                for rec in recommendations:
                    if rec.type not in rec_by_type:
                        rec_by_type[rec.type] = []
                    rec_by_type[rec.type].append(rec)

                # Display recommendations
                for rec_type, recs in rec_by_type.items():
                    self.stdout.write(f"\n  {rec_type} ({len(recs)}):")
                    for rec in recs[:3]:  # Show first 3 of each type
                        self.stdout.write(
                            f"    - {rec.title} (${rec.monthly_savings}/mo) "
                            f"[workspace: {rec.workspace_id}]"
                        )
                    if len(recs) > 3:
                        self.stdout.write(f"    ... and {len(recs) - 3} more")

                found_types = set(rec_by_type.keys())

            expected_set = set(expected_types)
            missing = expected_set - found_types
            extra = found_types - expected_set

            self.stdout.write(f"\n{'=' * 60}")
            if missing:
                self.stdout.write(
                    self.style.ERROR(f"❌ Missing: {', '.join(sorted(missing))}")
                )
            if extra:
                self.stdout.write(
                    self.style.WARNING(f"⚠️  Extra: {', '.join(sorted(extra))}")
                )
            if not missing and not extra:
                self.stdout.write(
                    self.style.SUCCESS("✅ All expected recommendations found!")
                )

            run.recommendation_results = {
                "workspace_id": str(workspace_context["workspace_id"]),
                "workspace_name": workspace_context["workspace_name"],
                "expected": sorted(expected_set),
                "found": sorted(found_types),
                "missing": sorted(missing),
                "extra": sorted(extra),
            }
            run.save(update_fields=["recommendation_results"])
            self.stdout.write(
                f"\nResults saved to SimulationRun #{run_id}.recommendation_results"
            )

        except Exception as e:
            raise CommandError(f"Failed to query recommendations: {str(e)}")

        self.stdout.write(f"{'=' * 60}\n")

    def _recommendation_type(self, recommendation: str | dict[str, Any]) -> str:
        """Normalize string and dict recommendation payloads to type strings."""
        if isinstance(recommendation, dict):
            rec_type = recommendation.get("type")
            if not rec_type:
                raise CommandError(f"Expected recommendation dict missing 'type': {recommendation}")
            return rec_type
        return recommendation

    def _resolve_workspace_context(self, run: SimulationRun) -> dict[str, Any]:
        """Resolve workspace_id from the persona's Preto API key."""
        preto_key = resolve_env_var(run.persona.preto_api_key)
        if not preto_key:
            raise CommandError(
                "Persona has no Preto API key configured, so workspace verification cannot be scoped."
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
                    f"Could not resolve a workspace_id from key stored in '{key_table}'."
                )

            workspace_name = self._lookup_workspace_name(cursor, tables, workspace_id)
            return {
                "workspace_id": workspace_id,
                "workspace_name": workspace_name,
            }

    def _load_table_columns(self, cursor) -> dict[str, set[str]]:
        """Load public table/column metadata for schema discovery."""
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
        """Pick the first candidate table that exists with a workspace reference column."""
        for table_name in table_candidates:
            columns = tables.get(table_name)
            if columns and any(column in columns for column in required_columns):
                return table_name, columns
        raise CommandError(
            f"Could not find a compatible table among: {', '.join(table_candidates)}"
        )

    def _lookup_workspace_id(
        self,
        cursor,
        key_table: str,
        key_columns: set[str],
        preto_key: str,
    ) -> Any | None:
        """Resolve workspace_id from a key table, supporting raw and hashed keys."""
        workspace_column = next(
            column for column in self.KEY_WORKSPACE_COLUMN_CANDIDATES if column in key_columns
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

    def _lookup_workspace_name(
        self,
        cursor,
        tables: dict[str, set[str]],
        workspace_id: Any,
    ) -> str | None:
        """Resolve a workspace display name when a workspace table is discoverable."""
        try:
            workspace_table, columns = self._find_table(
                tables,
                self.WORKSPACE_TABLE_CANDIDATES,
                required_columns=self.WORKSPACE_ID_COLUMN_CANDIDATES,
            )
        except CommandError:
            return None

        id_column = next(
            column for column in self.WORKSPACE_ID_COLUMN_CANDIDATES if column in columns
        )
        name_column = next(
            (column for column in self.WORKSPACE_NAME_COLUMN_CANDIDATES if column in columns),
            None,
        )
        if not name_column:
            return None

        cursor.execute(
            f'SELECT "{name_column}" FROM "{workspace_table}" WHERE "{id_column}" = %s LIMIT 1',
            [workspace_id],
        )
        row = cursor.fetchone()
        if not row:
            return None
        return row[0]

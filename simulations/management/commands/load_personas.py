"""Management command to load personas from markdown reference file."""

import json
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from personas.models import Feature, Persona, PromptTemplate, Variable


class Command(BaseCommand):
    """Load personas, features, prompts, and variables from markdown reference file."""

    help = "Load starter personas from preto-playground-persona-data-reference.md"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            type=str,
            default="docs/preto-playground-persona-data-reference.md",
            help="Path to persona data reference markdown file",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Parse and validate without creating database objects",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing personas before loading (DESTRUCTIVE)",
        )
        parser.add_argument(
            "--persona",
            type=str,
            help="Load only this persona (slug: sam-chatbuddy, alex-codereview, jordan-insurebot)",
        )

    def handle(self, *args, **options):
        source = Path(options["source"])
        dry_run = options["dry_run"]
        reset = options["reset"]
        persona_filter = options["persona"]

        if not source.exists():
            raise CommandError(f"Source file not found: {source}")

        self.stdout.write(f"Reading persona data from: {source}")

        # Read markdown file
        content = source.read_text()

        # Parse personas from markdown
        personas_data = self.parse_markdown(content, persona_filter)

        if dry_run:
            self.stdout.write(self.style.WARNING("\n=== DRY RUN MODE - No database changes ==="))
            self.print_summary(personas_data)
            return

        # Reset if requested
        if reset:
            self.reset_database()

        # Create personas in database
        with transaction.atomic():
            created_personas = self.create_personas(personas_data)

        # Print summary
        self.stdout.write(self.style.SUCCESS("\n=== Load Complete ==="))
        self.print_created_summary(created_personas)

    def reset_database(self):
        """Delete all existing personas (and cascading deletes features, prompts, variables)."""
        count = Persona.objects.count()
        if count == 0:
            self.stdout.write("No existing personas to delete")
            return

        self.stdout.write(self.style.WARNING(f"\nDeleting {count} existing personas..."))
        Persona.objects.all().delete()
        self.stdout.write(self.style.SUCCESS("Database reset complete"))

    def parse_markdown(self, content, persona_filter=None):
        """Parse markdown content and extract persona data."""
        self.stdout.write("\nParsing markdown...")

        personas = []

        # Split by persona sections (# PERSONA N: NAME)
        persona_sections = re.split(r"(?=^# PERSONA \d+:)", content, flags=re.MULTILINE)

        for section in persona_sections:
            if not section.strip() or not section.startswith("# PERSONA"):
                continue

            # Extract persona name and slug from header
            header_match = re.search(r"# PERSONA \d+: (.+)", section)
            if not header_match:
                continue

            persona_name = header_match.group(1).strip()

            # Extract slug from header (e.g., "SAM — ChatBuddy" -> "sam-chatbuddy")
            # The actual slug is in the metadata table
            slug_match = re.search(r'\| \*\*Slug\*\* \| `([^`]+)`', section)
            if not slug_match:
                self.stdout.write(self.style.WARNING(f"Skipping {persona_name}: No slug found"))
                continue

            persona_slug = slug_match.group(1)

            # Filter by persona if requested
            if persona_filter and persona_slug != persona_filter:
                continue

            self.stdout.write(f"\nParsing: {persona_name} ({persona_slug})")

            # Parse persona metadata
            persona_data = self.parse_persona_metadata(section, persona_name, persona_slug)

            # Parse features
            persona_data["features"] = self.parse_features(section)

            personas.append(persona_data)

        if not personas:
            raise CommandError("No personas found in markdown file")

        return personas

    def parse_persona_metadata(self, section, name, slug):
        """Extract persona metadata from markdown tables."""
        # Remove commas from daily_requests (e.g., "4,000" -> "4000")
        daily_requests_str = self.extract_table_value(section, "Daily Requests").replace(",", "")

        data = {
            "name": name,
            "slug": slug,
            "description": self.extract_table_value(section, "Description"),
            "role": self.extract_table_value(section, "Role"),
            "company": self.extract_table_value(section, "Company"),
            "industry": self.extract_table_value(section, "Industry"),
            "monthly_ai_spend": self.extract_table_value(section, "Monthly AI Spend"),
            "pain_point": self.extract_table_value(section, "Pain Point"),
            "plan": self.extract_table_value(section, "Plan"),
            "prompt_logging": True,  # All personas have this enabled
            "daily_requests": int(daily_requests_str),
            "default_days": int(self.extract_table_value(section, "Default Days")),
            "preto_api_key": self.extract_table_value(section, "Preto API Key"),
            "anthropic_api_key": self.extract_table_value(section, "Anthropic API Key"),
            "openai_api_key": self.extract_table_value(section, "OpenAI API Key").split(" ")[0],  # Remove "(for embeddings only)" comment
            "is_active": True,
        }

        # Parse JSON fields
        data["user_id_pool"] = self.extract_json_field(section, "User ID Pool")
        data["environment_distribution"] = self.extract_json_field(section, "Environment Distribution")
        data["error_injection"] = self.extract_json_field(section, "Error Injection", after="### Error Injection")
        data["expected_recommendations"] = self.extract_json_field(section, "Expected Recommendations", after="### Expected Recommendations")

        return data

    def extract_table_value(self, text, field_name):
        """Extract value from markdown table row."""
        # Match: | **Field Name** | value |
        pattern = rf'\| \*\*{re.escape(field_name)}\*\* \| (.+?) \|'
        match = re.search(pattern, text)
        if match:
            value = match.group(1).strip()
            # Remove markdown formatting
            value = re.sub(r'`([^`]+)`', r'\1', value)  # Remove backticks
            value = re.sub(r'\*\(.*?\)\*', '', value)  # Remove italic comments
            return value.strip()
        return ""

    def extract_json_field(self, text, field_name, after=None):
        """Extract JSON from code block or inline code after a specific header."""
        # Initialize section_match
        section_match = None

        # Build search pattern - field_name might be with or without ### prefix
        search_name = after if after else field_name
        # Also try with ### prefix for headers
        header_search_name = f"### {search_name}" if not search_name.startswith("###") else search_name


        # Try inline code patterns FIRST (higher priority for simple fields)
        if not after:
            # Try inline code with single backticks - array format (use \s+ to match multiple newlines)
            section_match = re.search(rf'{re.escape(header_search_name)}\s+`(\[[^`]+\])`', text)
            if not section_match:
                section_match = re.search(rf'{re.escape(field_name)}\s+`(\[[^`]+\])`', text)

        if not section_match:
            # Try inline code with single backticks - object format (use \s+ to match multiple newlines)
            if after:
                section_match = re.search(rf'{re.escape(after)}\s+`(\{{[^`]+\}})`', text)
            else:
                section_match = re.search(rf'{re.escape(header_search_name)}\s+`(\{{[^`]+\}})`', text)
                if not section_match:
                    section_match = re.search(rf'{re.escape(field_name)}\s+`(\{{[^`]+\}})`', text)

        # Try code block patterns SECOND (for fields like Error Injection, Expected Recommendations)
        if not section_match:
            if after:
                # Find the section after the header - try code block
                section_match = re.search(rf'{re.escape(after)}.*?```json\s*(\{{.*?\}})\s*```', text, re.DOTALL)
            else:
                # Try with ### header first, then without
                section_match = re.search(rf'{re.escape(header_search_name)}.*?```json\s*(\{{.*?\}})\s*```', text, re.DOTALL)
                if not section_match:
                    section_match = re.search(rf'{re.escape(field_name)}.*?```json\s*(\{{.*?\}})\s*```', text, re.DOTALL)

        if not section_match:
            # Try array format in code block
            if after:
                section_match = re.search(rf'{re.escape(after)}.*?```json\s*(\[.*?\])\s*```', text, re.DOTALL)
            else:
                section_match = re.search(rf'{re.escape(header_search_name)}.*?```json\s*(\[.*?\])\s*```', text, re.DOTALL)
                if not section_match:
                    section_match = re.search(rf'{re.escape(field_name)}.*?```json\s*(\[.*?\])\s*```', text, re.DOTALL)

        if section_match:
            json_str = section_match.group(1).strip()
            try:
                return json.loads(json_str)
            except json.JSONDecodeError as e:
                self.stdout.write(self.style.WARNING(f"Invalid JSON for {field_name}: {e}"))
                return {} if '{' in json_str else []

        return {} if not after or 'distribution' in field_name.lower() else []

    def parse_features(self, section):
        """Parse all features from persona section."""
        features = []

        # Split by feature sections (### Feature N: Name)
        feature_sections = re.split(r"(?=^### Feature \d+:)", section, flags=re.MULTILINE)

        for feat_section in feature_sections:
            if not feat_section.strip() or not feat_section.startswith("### Feature"):
                continue

            # Extract feature name
            feat_header_match = re.search(r"### Feature \d+: (.+)", feat_section)
            if not feat_header_match:
                continue

            feature_name = feat_header_match.group(1).strip()

            # Skip "REMAINS OPENAI" suffix
            feature_name = re.sub(r'\s*\(REMAINS OPENAI.*?\)', '', feature_name)

            # Extract weight and remove % symbol if present
            weight_str = self.extract_table_value(feat_section, "Weight")
            weight = int(weight_str.rstrip('%').strip())

            feature_data = {
                "name": feature_name,
                "tag": self.extract_table_value(feat_section, "Tag"),
                "provider": self.extract_table_value(feat_section, "Provider"),
                "endpoint": self.extract_table_value(feat_section, "Endpoint"),
                "model": self.extract_table_value(feat_section, "Model"),
                "weight": weight,
                "streaming": self.extract_table_value(feat_section, "Streaming").lower() in ["yes", "✅ yes", "true"],
                "is_active": True,
            }

            # Optional fields
            temp = self.extract_table_value(feat_section, "Temperature")
            if temp:
                feature_data["temperature"] = float(temp)

            max_tok = self.extract_table_value(feat_section, "Max Tokens")
            if max_tok:
                feature_data["max_tokens"] = int(max_tok)

            # System prompt (in code block)
            system_prompt_match = re.search(r'\*\*System Prompt:\*\*\s*```\s*(.+?)\s*```', feat_section, re.DOTALL)
            if system_prompt_match:
                feature_data["system_prompt"] = system_prompt_match.group(1).strip()

            # Duplicate config
            dup_enabled = self.extract_table_value(feat_section, "Duplicate Enabled")
            feature_data["duplicate_enabled"] = dup_enabled.lower() in ["yes", "✅ yes", "true"]

            dup_rate = self.extract_table_value(feat_section, "Duplicate Rate")
            if dup_rate and dup_rate != "0":
                # Remove % symbol and convert to 0.0-1.0 decimal (matches model field definition)
                feature_data["duplicate_rate"] = int(dup_rate.rstrip('%').strip()) / 100.0

            # Anti-patterns JSON
            feature_data["anti_patterns"] = self.extract_json_field(feat_section, "Anti-Patterns", after="**Anti-Patterns:**")

            # Parse prompts
            feature_data["prompts"] = self.parse_prompts(feat_section)

            # Parse variables
            feature_data["variables"] = self.parse_variables(feat_section)

            features.append(feature_data)

        return features

    def parse_prompts(self, feature_section):
        """Parse prompt templates from feature section."""
        prompts = []

        # Find prompt table (after "**Prompt Templates:**" or "**Prompt Templates (input strings for embeddings):**")
        prompt_table_match = re.search(
            r'\*\*Prompt Templates.*?\*\*.*?\n\n(\|.*?\n)+',
            feature_section,
            re.DOTALL
        )

        if not prompt_table_match:
            return prompts

        table_text = prompt_table_match.group(0)

        # Parse table rows (skip header and separator)
        rows = [line.strip() for line in table_text.split('\n') if line.strip().startswith('|')]

        for row in rows[2:]:  # Skip header and separator
            if not row or '---' in row:
                continue

            # Split by | and clean up
            cells = [cell.strip() for cell in row.split('|')[1:-1]]  # Remove empty first/last

            if len(cells) < 2:
                continue

            content = cells[1].strip()
            is_duplicate_pool = len(cells) >= 3 and ('yes' in cells[2].lower() or '✅' in cells[2])

            # Remove backticks and markdown formatting
            content = re.sub(r'`([^`]+)`', r'\1', content)

            prompts.append({
                "content": content,
                "is_duplicate_pool": is_duplicate_pool,
                "is_active": True,
            })

        return prompts

    def parse_variables(self, feature_section):
        """Parse variables from feature section."""
        variables = []

        # Find variables table
        var_table_match = re.search(
            r'\*\*Variables:\*\*.*?\n\n(\|.*?\n)+',
            feature_section,
            re.DOTALL
        )

        if not var_table_match:
            return variables

        table_text = var_table_match.group(0)

        # Check if table says "None"
        if "**None**" in table_text or "None" in table_text.split('\n')[2]:
            return variables

        # Parse table rows
        rows = [line.strip() for line in table_text.split('\n') if line.strip().startswith('|')]

        for row in rows[2:]:  # Skip header and separator
            if not row or '---' in row:
                continue

            cells = [cell.strip() for cell in row.split('|')[1:-1]]

            if len(cells) < 3:
                continue

            name = cells[0].strip()
            var_type = cells[1].strip()
            config_str = cells[2].strip()

            # Remove backticks
            name = re.sub(r'`([^`]+)`', r'\1', name)
            var_type = re.sub(r'`([^`]+)`', r'\1', var_type)
            config_str = re.sub(r'`([^`]+)`', r'\1', config_str)

            # Parse JSON config
            try:
                config = json.loads(config_str)
            except json.JSONDecodeError:
                self.stdout.write(self.style.WARNING(f"Invalid JSON for variable {name}: {config_str}"))
                config = {}

            variables.append({
                "name": name,
                "variable_type": var_type,
                "config": config,
            })

        return variables

    def create_personas(self, personas_data):
        """Create persona objects in database."""
        created = []

        for persona_data in personas_data:
            self.stdout.write(f"\nCreating persona: {persona_data['name']}")

            # Create persona
            features_data = persona_data.pop("features")

            persona = Persona.objects.create(**persona_data)
            self.stdout.write(self.style.SUCCESS(f"  ✓ Created persona: {persona.slug}"))

            # Create features
            for feature_data in features_data:
                prompts_data = feature_data.pop("prompts")
                variables_data = feature_data.pop("variables")

                feature = Feature.objects.create(
                    persona=persona,
                    **feature_data
                )
                self.stdout.write(f"    ✓ Created feature: {feature.tag} (weight: {feature.weight}%)")

                # Create prompts
                for prompt_data in prompts_data:
                    PromptTemplate.objects.create(
                        feature=feature,
                        **prompt_data
                    )
                self.stdout.write(f"      ✓ Created {len(prompts_data)} prompts")

                # Create variables
                for variable_data in variables_data:
                    Variable.objects.create(
                        feature=feature,
                        **variable_data
                    )
                if variables_data:
                    self.stdout.write(f"      ✓ Created {len(variables_data)} variables")

            created.append({
                "persona": persona,
                "features": Feature.objects.filter(persona=persona).count(),
                "prompts": PromptTemplate.objects.filter(feature__persona=persona).count(),
                "variables": Variable.objects.filter(feature__persona=persona).count(),
            })

        return created

    def print_summary(self, personas_data):
        """Print summary of parsed data."""
        self.stdout.write("\n=== Parsed Data Summary ===")

        for persona_data in personas_data:
            self.stdout.write(f"\n{persona_data['name']} ({persona_data['slug']})")
            self.stdout.write(f"  Daily requests: {persona_data['daily_requests']}")
            self.stdout.write(f"  Features: {len(persona_data['features'])}")

            total_prompts = sum(len(f['prompts']) for f in persona_data['features'])
            total_variables = sum(len(f['variables']) for f in persona_data['features'])
            total_weight = sum(f['weight'] for f in persona_data['features'])

            self.stdout.write(f"  Total prompts: {total_prompts}")
            self.stdout.write(f"  Total variables: {total_variables}")
            self.stdout.write(f"  Total weight: {total_weight}% {'✓' if total_weight == 100 else '⚠️  WARNING: Should be 100'}")

    def print_created_summary(self, created_personas):
        """Print summary of created database objects."""
        total_personas = len(created_personas)
        total_features = sum(p["features"] for p in created_personas)
        total_prompts = sum(p["prompts"] for p in created_personas)
        total_variables = sum(p["variables"] for p in created_personas)

        self.stdout.write(f"\nCreated:")
        self.stdout.write(f"  {total_personas} personas")
        self.stdout.write(f"  {total_features} features")
        self.stdout.write(f"  {total_prompts} prompt templates")
        self.stdout.write(f"  {total_variables} variables")

        self.stdout.write("\nPersonas created:")
        for p in created_personas:
            self.stdout.write(
                f"  • {p['persona'].slug}: "
                f"{p['features']} features, "
                f"{p['prompts']} prompts, "
                f"{p['variables']} variables"
            )

        self.stdout.write(self.style.SUCCESS(f"\n✓ All {total_personas} personas loaded successfully"))
        self.stdout.write("\nNext steps:")
        self.stdout.write("  1. Verify in Django Admin: http://localhost:8001/admin/")
        self.stdout.write("  2. Estimate costs: python manage.py estimate_cost <slug> --days 7")
        self.stdout.write("  3. Create simulation runs in Django Admin")
        self.stdout.write("  4. Execute: python manage.py run_simulation <run_id>")

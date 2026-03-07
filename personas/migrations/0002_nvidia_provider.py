import personas.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("personas", "0001_initial"),
    ]

    operations = [
        # Add nvidia_api_key to Persona
        migrations.AddField(
            model_name="persona",
            name="nvidia_api_key",
            field=models.CharField(
                blank=True,
                help_text="NVIDIA NIM API key (e.g., 'nvapi-...' or '${NVIDIA_API_KEY}')",
                max_length=200,
                validators=[personas.validators.validate_env_var_reference],
            ),
        ),
        # Add nvidia to Feature.provider choices
        migrations.AlterField(
            model_name="feature",
            name="provider",
            field=models.CharField(
                choices=[
                    ("openai", "OpenAI"),
                    ("anthropic", "Anthropic"),
                    ("nvidia", "NVIDIA NIM"),
                ],
                default="openai",
                max_length=20,
            ),
        ),
    ]

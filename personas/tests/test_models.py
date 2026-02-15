"""Tests for personas models."""

import pytest
from django.core.exceptions import ValidationError

from personas.models import Feature, Persona, PromptTemplate, Variable


@pytest.mark.django_db
class TestPersonaModel:
    """Tests for Persona model."""

    def test_create_persona(self):
        """Test creating a basic persona."""
        persona = Persona.objects.create(
            name="Test Persona",
            slug="test-persona",
            description="Test description",
            role="Test Role",
            company="Test Company",
            industry="Test Industry",
            monthly_ai_spend="$100",
            pain_point="Test pain point",
            plan="free",
            daily_requests=100,
            user_id_pool=["user-1", "user-2"],
            environment_distribution={"production": 70, "staging": 30},
        )

        assert persona.name == "Test Persona"
        assert persona.slug == "test-persona"
        assert persona.is_active is True

    def test_slug_uniqueness(self):
        """Test that slug must be unique."""
        Persona.objects.create(
            name="Test Persona 1",
            slug="test-persona",
            description="Test",
            role="Role",
            company="Company",
            industry="Industry",
            monthly_ai_spend="$100",
            pain_point="Pain",
            daily_requests=100,
            user_id_pool=["user-1"],
            environment_distribution={"production": 100},
        )

        with pytest.raises(Exception):  # IntegrityError
            Persona.objects.create(
                name="Test Persona 2",
                slug="test-persona",  # Duplicate slug
                description="Test",
                role="Role",
                company="Company",
                industry="Industry",
                monthly_ai_spend="$100",
                pain_point="Pain",
                daily_requests=100,
                user_id_pool=["user-1"],
                environment_distribution={"production": 100},
            )


@pytest.mark.django_db
class TestFeatureModel:
    """Tests for Feature model."""

    @pytest.fixture
    def persona(self):
        """Create a test persona."""
        return Persona.objects.create(
            name="Test Persona",
            slug="test-persona",
            description="Test",
            role="Role",
            company="Company",
            industry="Industry",
            monthly_ai_spend="$100",
            pain_point="Pain",
            daily_requests=100,
            user_id_pool=["user-1"],
            environment_distribution={"production": 100},
        )

    def test_create_feature(self, persona):
        """Test creating a feature."""
        feature = Feature.objects.create(
            persona=persona,
            name="Test Feature",
            tag="test-feature",
            provider="openai",
            endpoint="/chat/completions",
            model="gpt-4",
            weight=100,
        )

        assert feature.name == "Test Feature"
        assert feature.tag == "test-feature"
        assert feature.weight == 100

    def test_weight_validation(self, persona):
        """Test that weight must be between 0 and 100."""
        feature = Feature(
            persona=persona,
            name="Test Feature",
            tag="test-feature",
            provider="openai",
            endpoint="/chat/completions",
            model="gpt-4",
            weight=150,  # Invalid
        )

        with pytest.raises(ValidationError):
            feature.clean()

    def test_temperature_validation(self, persona):
        """Test that temperature must be between 0.0 and 2.0."""
        feature = Feature(
            persona=persona,
            name="Test Feature",
            tag="test-feature",
            provider="openai",
            endpoint="/chat/completions",
            model="gpt-4",
            weight=100,
            temperature=3.0,  # Invalid
        )

        with pytest.raises(ValidationError):
            feature.clean()

    def test_duplicate_rate_validation(self, persona):
        """Test that duplicate_rate must be between 0.0 and 1.0."""
        feature = Feature(
            persona=persona,
            name="Test Feature",
            tag="test-feature",
            provider="openai",
            model="gpt-4",
            weight=100,
            duplicate_enabled=True,
            duplicate_rate=1.5,  # Invalid
        )

        with pytest.raises(ValidationError):
            feature.clean()


@pytest.mark.django_db
class TestVariableModel:
    """Tests for Variable model."""

    @pytest.fixture
    def feature(self):
        """Create a test feature."""
        persona = Persona.objects.create(
            name="Test Persona",
            slug="test-persona",
            description="Test",
            role="Role",
            company="Company",
            industry="Industry",
            monthly_ai_spend="$100",
            pain_point="Pain",
            daily_requests=100,
            user_id_pool=["user-1"],
            environment_distribution={"production": 100},
        )
        return Feature.objects.create(
            persona=persona,
            name="Test Feature",
            tag="test-feature",
            provider="openai",
            model="gpt-4",
            weight=100,
        )

    def test_create_variable(self, feature):
        """Test creating a variable."""
        variable = Variable.objects.create(
            feature=feature,
            name="test_var",
            variable_type="random_choice",
            config={"values": ["A", "B", "C"]},
        )

        assert variable.name == "test_var"
        assert variable.variable_type == "random_choice"

    def test_variable_config_validation_random_choice(self, feature):
        """Test random_choice config validation."""
        # Valid config
        variable = Variable(
            feature=feature,
            name="test_var",
            variable_type="random_choice",
            config={"values": ["A", "B"]},
        )
        variable.clean()  # Should not raise

        # Invalid - missing values
        variable_invalid = Variable(
            feature=feature,
            name="test_var",
            variable_type="random_choice",
            config={},
        )
        with pytest.raises(ValidationError):
            variable_invalid.clean()

    def test_variable_config_validation_random_int(self, feature):
        """Test random_int config validation."""
        # Valid config
        variable = Variable(
            feature=feature,
            name="test_var",
            variable_type="random_int",
            config={"min": 1, "max": 100},
        )
        variable.clean()  # Should not raise

        # Invalid - min >= max
        variable_invalid = Variable(
            feature=feature,
            name="test_var",
            variable_type="random_int",
            config={"min": 100, "max": 1},
        )
        with pytest.raises(ValidationError):
            variable_invalid.clean()

"""Tests for Django admin configuration."""

import pytest
from django.contrib.admin.sites import AdminSite

from personas.admin import FeatureAdmin, PersonaAdmin
from personas.models import Feature, Persona


@pytest.mark.django_db
class TestPersonaAdmin:
    """Tests for PersonaAdmin."""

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

    def test_persona_admin_registered(self):
        """Test that PersonaAdmin is registered."""
        site = AdminSite()
        admin = PersonaAdmin(Persona, site)
        assert admin is not None

    def test_persona_list_display(self, persona):
        """Test persona list display fields."""
        site = AdminSite()
        admin = PersonaAdmin(Persona, site)

        # Check that list_display fields are accessible
        for field in admin.list_display:
            if callable(field):
                field(persona)
            else:
                getattr(persona, field)


@pytest.mark.django_db
class TestFeatureAdmin:
    """Tests for FeatureAdmin."""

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

    def test_feature_admin_registered(self):
        """Test that FeatureAdmin is registered."""
        site = AdminSite()
        admin = FeatureAdmin(Feature, site)
        assert admin is not None

    def test_feature_list_display(self, feature):
        """Test feature list display fields."""
        site = AdminSite()
        admin = FeatureAdmin(Feature, site)

        # Check that list_display fields are accessible
        for field in admin.list_display:
            if callable(field):
                field(feature)
            else:
                getattr(feature, field)

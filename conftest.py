"""pytest configuration for preto-playground."""

import os
import sys

# Add project root to Python path
sys.path.insert(0, os.path.dirname(__file__))


def pytest_configure(config):
    """Configure pytest."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "playground.settings")

    # Setup Django
    import django

    django.setup()

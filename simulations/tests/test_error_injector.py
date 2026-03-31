"""Tests for error injection validation contract."""

import pytest
from django.core.exceptions import ValidationError

from personas.validators import validate_error_injection


class TestValidateErrorInjection:
    """Tests for supported error injection types."""

    def test_invalid_model_is_allowed(self):
        validate_error_injection({"invalid_model": {"rate": 0.1}})

    def test_unsupported_error_type_is_rejected(self):
        with pytest.raises(ValidationError, match="Unknown error type 'timeout'"):
            validate_error_injection({"timeout": {"rate": 0.1}})

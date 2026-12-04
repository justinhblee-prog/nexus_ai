"""Regression coverage for optional Studio settings warning handling."""

import logging
from unittest.mock import Mock

import pytest

from supabase_admin import SupabaseAdminError, SupabaseAdminRestClient


def test_missing_optional_studio_settings_logs_warning_and_returns_empty(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = object.__new__(SupabaseAdminRestClient)
    client._call = Mock(side_effect=SupabaseAdminError("migration not applied", 404))

    with caplog.at_level(logging.WARNING, logger="supabase_admin"):
        result = client.get_job_studio_settings("job-1", "workspace-1")

    assert result == {}
    assert "Studio settings are unavailable for job job-1" in caplog.text

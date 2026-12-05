"""Regression coverage for optional Studio settings warning handling."""

import unittest
from unittest.mock import Mock

from supabase_admin import SupabaseAdminError, SupabaseAdminRestClient


class SupabaseAdminLoggingTests(unittest.TestCase):
    def test_missing_optional_studio_settings_logs_warning_and_returns_empty(self) -> None:
        client = object.__new__(SupabaseAdminRestClient)
        client._call = Mock(side_effect=SupabaseAdminError("migration not applied", 404))

        with self.assertLogs("supabase_admin", level="WARNING") as captured:
            result = client.get_job_studio_settings("job-1", "workspace-1")

        self.assertEqual(result, {})
        self.assertIn("Studio settings are unavailable for job job-1", captured.output[0])

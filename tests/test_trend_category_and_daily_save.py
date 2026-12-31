import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import hosted_trend_worker as worker
import supabase_admin
import trend_radar

ROOT = Path(__file__).resolve().parents[1]


class CategoryTests(unittest.TestCase):
    def test_migration_adds_nullable_category_to_both_tables(self):
        sql = (ROOT / "supabase/migrations/20261231200000_nexus_trend_category.sql").read_text(
            encoding="utf-8").lower()
        self.assertEqual(sql.count("add column if not exists category_id text"), 2)
        self.assertNotIn("not null default", sql)
        self.assertNotIn("drop ", sql)

    def test_radar_keeps_only_numeric_category(self):
        self.assertEqual(trend_radar.collection_field_values({"category_id": "23"})["category_id"], "23")
        for bad in (None, "", "Comedy", "12345"):
            self.assertIsNone(trend_radar.collection_field_values({"category_id": bad})["category_id"])

    def test_missing_category_column_keeps_the_other_fields(self):
        admin = Mock()
        admin.upsert_public_trend_signals.side_effect = [
            worker.SupabaseAdminError("missing column", 400), None]
        worker._upsert_with_collection_fallback(
            admin, "upsert_public_trend_signals", [{"topic": "a", "views": 5, "category_id": "23"}])
        self.assertEqual(admin.upsert_public_trend_signals.call_args.args[0],
                         [{"topic": "a", "views": 5}])


class DailySaveTests(unittest.TestCase):
    def test_duplicate_conflict_keys_keep_the_first_row(self):
        row = {"region": "KR", "source_name": "s", "topic": "t"}
        rows = [{**row, "rank_no": 1}, {**row, "rank_no": 9}, {**row, "region": "US", "rank_no": 2}]
        self.assertEqual([item["rank_no"] for item in worker._unique_signal_rows(rows)], [1, 2])

    def test_server_error_is_retried_once(self):
        admin = Mock()
        admin.upsert_public_trend_signals.side_effect = [worker.SupabaseAdminError("x", 502), None]
        with patch.object(worker.time, "sleep"):
            worker._upsert_with_collection_fallback(admin, "upsert_public_trend_signals", [{"topic": "a"}])
        self.assertEqual(admin.upsert_public_trend_signals.call_count, 2)

    def test_second_server_error_is_raised(self):
        admin = Mock()
        admin.upsert_public_trend_signals.side_effect = worker.SupabaseAdminError("x", 502)
        with patch.object(worker.time, "sleep"), self.assertRaises(worker.SupabaseAdminError):
            worker._upsert_with_collection_fallback(admin, "upsert_public_trend_signals", [{"topic": "a"}])
        self.assertEqual(admin.upsert_public_trend_signals.call_count, 2)

    def test_error_keeps_status_and_code_but_not_row_data(self):
        response = Mock(status_code=500)
        response.json.return_value = {"code": "21000", "message": "row data here"}
        self.assertEqual(supabase_admin._error_code(response), "21000")
        response.json.return_value = {"code": "not a code!"}
        self.assertIsNone(supabase_admin._error_code(response))


if __name__ == "__main__":
    unittest.main()

import re
import unittest
from pathlib import Path

import supabase_rest


class AllowedTablesCoverApiRoutesTests(unittest.TestCase):
    def test_auto_approval_rule_table_is_allowed(self):
        self.assertIn("workspace_auto_approval_rules", supabase_rest._ALLOWED_TABLES)

    def test_every_table_the_api_selects_is_allowed(self):
        source = Path(__file__).resolve().parents[1].joinpath("api_server.py").read_text(encoding="utf-8")
        used = set(re.findall(r'client\.(?:select|insert|update|delete|count)\(\s*"([a-z_]+)"', source))
        self.assertGreater(len(used), 5, "pattern found no table names: update the regex")
        missing = sorted(name for name in used if name not in supabase_rest._ALLOWED_TABLES)
        self.assertEqual(missing, [], "tables used by api_server but missing from _ALLOWED_TABLES")


if __name__ == "__main__":
    unittest.main()

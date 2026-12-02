import os
import sqlite3
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from nexus_backup import BackupError, _safe_archive_path, create_backup, restore_backup, verify_backup


PASSWORD = "correct horse battery staple 2026"


class NexusBackupTests(unittest.TestCase):
    def _make_local_state(self, root: Path) -> None:
        (root / "data").mkdir(parents=True)
        connection = sqlite3.connect(root / "data" / "studio_data.db")
        connection.execute("CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("INSERT INTO settings VALUES ('yt', 'local-youtube-api-key')")
        connection.commit()
        connection.close()

        (root / "output").mkdir()
        (root / "output" / "studio-test.mp4").write_bytes(b"fake-mp4-content-for-backup-test")
        (root / "export").mkdir()
        (root / "export" / "captions.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nNEXUS\n", encoding="utf-8")
        (root / "tokens").mkdir()
        (root / "tokens" / "yt_token_BrainGlitch.json").write_text(
            '{"refresh_token":"sensitive-refresh-token-for-backup"}', encoding="utf-8"
        )
        (root / "tokens" / "client_secret.json").write_text(
            '{"client_secret":"sensitive-google-client-secret"}', encoding="utf-8"
        )
        (root / ".env").write_text(
            "NEXUS_API_PASSWORD=local-password-that-must-not-be-backed-up\n", encoding="utf-8"
        )

    def test_encrypted_backup_round_trips_sqlite_media_and_oauth_tokens_without_env(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            self._make_local_state(root)
            backup = Path(temporary) / "nexus-backup.nxb"
            restored = Path(temporary) / "restored"

            result = create_backup(root, backup, PASSWORD)

            self.assertTrue(result["encrypted"])
            self.assertFalse(result["environment_file_included"])
            self.assertEqual(result["file_count"], 5)
            encrypted_bytes = backup.read_bytes()
            self.assertNotIn(b"sensitive-refresh-token-for-backup", encrypted_bytes)
            self.assertNotIn(b"sensitive-google-client-secret", encrypted_bytes)
            self.assertNotIn(b"local-password-that-must-not-be-backed-up", encrypted_bytes)

            verified = verify_backup(backup, PASSWORD)
            self.assertTrue(verified["valid"])
            self.assertEqual(verified["file_count"], 5)

            restore_result = restore_backup(backup, restored, PASSWORD)
            self.assertEqual(restore_result["file_count"], 5)
            self.assertFalse((restored / ".env").exists())
            self.assertEqual(
                (restored / "tokens" / "yt_token_BrainGlitch.json").read_text(encoding="utf-8"),
                '{"refresh_token":"sensitive-refresh-token-for-backup"}',
            )
            self.assertEqual(
                (restored / "output" / "studio-test.mp4").read_bytes(),
                b"fake-mp4-content-for-backup-test",
            )
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(restored.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE((restored / "tokens").stat().st_mode), 0o700)
                self.assertEqual(
                    stat.S_IMODE((restored / "tokens" / "yt_token_BrainGlitch.json").stat().st_mode),
                    0o600,
                )
            connection = sqlite3.connect(restored / "data" / "studio_data.db")
            try:
                row = connection.execute("SELECT value FROM settings WHERE key='yt'").fetchone()
            finally:
                connection.close()
            self.assertEqual(row[0], "local-youtube-api-key")

    def test_wrong_password_and_ciphertext_tampering_fail_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            self._make_local_state(root)
            backup = Path(temporary) / "nexus-backup.nxb"
            create_backup(root, backup, PASSWORD)

            with self.assertRaises(BackupError):
                verify_backup(backup, "a completely wrong backup password")
            altered = Path(temporary) / "altered.nxb"
            raw = bytearray(backup.read_bytes())
            raw[len(raw) // 2] ^= 0x01
            altered.write_bytes(raw)
            with self.assertRaises(BackupError):
                verify_backup(altered, PASSWORD)

    def test_restore_requires_a_new_destination_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            self._make_local_state(root)
            backup = Path(temporary) / "nexus-backup.nxb"
            create_backup(root, backup, PASSWORD)
            destination = Path(temporary) / "existing"
            destination.mkdir()
            (destination / "keep.txt").write_text("preserve", encoding="utf-8")
            with self.assertRaises(BackupError):
                restore_backup(backup, destination, PASSWORD)
            self.assertEqual((destination / "keep.txt").read_text(encoding="utf-8"), "preserve")

            empty_destination = Path(temporary) / "empty"
            empty_destination.mkdir()
            with self.assertRaises(BackupError):
                restore_backup(backup, empty_destination, PASSWORD)
            self.assertEqual(list(empty_destination.iterdir()), [])

    def test_backup_refuses_to_write_inside_included_sensitive_directories(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            self._make_local_state(root)
            with self.assertRaises(BackupError):
                create_backup(root, root / "tokens" / "nested-backup.nxb", PASSWORD)

    def test_archive_paths_are_confined_to_expected_local_data_roots(self):
        for unsafe in ("../.env", "/etc/passwd", "tokens\\secret.json", "other/file.txt", "data//file.txt", "data/./file.txt", "data/C:/secrets.txt"):
            with self.subTest(path=unsafe):
                with self.assertRaises(BackupError):
                    _safe_archive_path(unsafe)

    def test_backup_never_overwrites_archive_created_during_encryption(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            self._make_local_state(root)
            backup = Path(temporary) / "nexus-backup.nxb"
            real_open = os.open

            def create_racing_file(path, flags, mode=0o777, **kwargs):
                if Path(path) == backup and not backup.exists():
                    backup.write_bytes(b"created-by-another-process")
                return real_open(path, flags, mode, **kwargs)

            with patch("nexus_backup.os.open", side_effect=create_racing_file):
                with self.assertRaises(BackupError):
                    create_backup(root, backup, PASSWORD)

            self.assertEqual(backup.read_bytes(), b"created-by-another-process")

    def test_backup_never_overwrites_an_existing_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            root.mkdir()
            self._make_local_state(root)
            backup = Path(temporary) / "nexus-backup.nxb"
            backup.write_bytes(b"keep-existing")
            with self.assertRaises(BackupError):
                create_backup(root, backup, PASSWORD)
            self.assertEqual(backup.read_bytes(), b"keep-existing")


if __name__ == "__main__":
    unittest.main()

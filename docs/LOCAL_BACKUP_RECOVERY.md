# NEXUS local backup and recovery

## What the encrypted backup contains

The backup utility includes the local SQLite database, generated videos and export files, and the local OAuth token/client-secret files under these folders:

- data/
- output/
- export/
- tokens/

The SQLite database is captured with SQLite's online backup API so committed WAL data is included consistently while the application is running. Other files are checked for changes during capture; wait until video renders/exports are idle and retry if a file is still changing. The complete archive is encrypted with AES-256-GCM; the key is derived from a user-entered password using PBKDF2-HMAC-SHA256. The utility never prints or stores the backup password.

The repository .env file is deliberately excluded because it contains operator credentials and may contain Supabase, OAuth or encryption secrets. Keep a separate copy in a password manager or another secure secret store. After a recovery, rerun the local setup script and restore any required environment-only values from that secure store.

## Create and verify a backup

Run from the repository root:

    python scripts/nexus_backup.py backup

The command creates an encrypted archive under backups/ with a UTC timestamp, asks for a new password twice, and refuses to overwrite an existing archive. The backups/ folder is git-ignored by default. Copy the resulting .nxb file to a separate encrypted drive or other secure backup location; do not keep the only copy on the same disk.

Verify an archive before relying on it:

    python scripts/nexus_backup.py verify --input "backups/nexus-YYYYMMDDTHHMMSSZ.nxb"

The verification command decrypts the archive to a temporary directory, validates the authenticated-encryption tag, checks the manifest, and verifies every file size and SHA-256 digest. A wrong password or modified archive fails closed.

## Restore without overwriting live data

Restore into a new directory:

    python scripts/nexus_backup.py restore --input "E:/NEXUS-Backups/nexus-backup.nxb" --destination "E:/NEXUS-Restore-Review"

The restore command requires a destination path that does not already exist. It verifies the entire archive before extracting, rejects paths outside the four permitted data folders, rejects symbolic links, and never overwrites existing files. It does not stop containers, delete existing data, or replace the live repository automatically. On POSIX hosts, the restored root and directories are restricted to mode 0700 and files to 0600 so OAuth token and client-secret files do not inherit world-readable defaults; on Windows, the destination inherits the parent directory's Windows ACL. Before a Windows restore, choose a parent folder whose ACL is limited to the intended operator account and verify it with `icacls "E:\\NEXUS-Restore-Review"` after extraction; the utility does not rewrite Windows ACL entries.

For a controlled recovery:

1. Verify the backup first.
2. Stop the local NEXUS services using the normal Compose stop command; do not remove volumes.
3. Restore to a new review directory and inspect the database, videos, exports and token files.
4. Make a separate backup of the current local state before any manual replacement.
5. Copy the restored data/, output/, export/ and tokens/ directories into the repository only after confirming the target state and ensuring NEXUS is stopped.
6. Run the authenticated setup and local verification scripts; confirm the restored channel/job data and media before resuming work.

If the backup password is lost, the archive cannot be decrypted. Keep it separate from the backup file. This utility performs local file recovery only; it does not modify hosted Supabase, activate workers, upload content, or publish anything.

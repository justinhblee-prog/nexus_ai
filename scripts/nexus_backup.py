#!/usr/bin/env python3
"""Encrypted, non-destructive local NEXUS data backup and restore."""

from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import stat
import struct
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


MAGIC = b"NEXUSBK1"
FORMAT_VERSION = 1
KDF_ITERATIONS = 600_000
SALT_BYTES = 16
NONCE_BYTES = 12
TAG_BYTES = 16
HEADER_BYTES = len(MAGIC) + SALT_BYTES + NONCE_BYTES + 4
CHUNK_BYTES = 1024 * 1024
ALLOWED_ROOTS = ("data", "output", "export", "tokens")
MANIFEST_NAME = "nexus-backup-manifest.json"
DEFAULT_ROOT = Path(__file__).resolve().parents[1]


class BackupError(RuntimeError):
    """Raised when a backup cannot be safely created, verified, or restored."""


def _derive_key(password: str, salt: bytes, iterations: int = KDF_ITERATIONS) -> bytes:
    if not isinstance(password, str) or len(password) < 16:
        raise BackupError("Backup password must contain at least 16 characters")
    if iterations < 300_000 or iterations > 2_000_000:
        raise BackupError("Backup key-derivation parameters are outside the supported range")
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations)
    return kdf.derive(password.encode("utf-8"))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _snapshot_sqlite(source_path: Path, target_path: Path) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(str(source_path), timeout=30)
    target = sqlite3.connect(str(target_path), timeout=30)
    try:
        source.execute("PRAGMA busy_timeout=30000")
        source.backup(target, pages=256, sleep=0.05)
        target.commit()
    finally:
        target.close()
        source.close()


def _stage_local_files(root: Path, staging: Path) -> list[dict[str, Any]]:
    copied: list[dict[str, Any]] = []
    for directory in ALLOWED_ROOTS:
        source_dir = root / directory
        if not source_dir.exists():
            continue
        if source_dir.is_symlink() or not source_dir.is_dir():
            raise BackupError(f"Backup source root is not a regular directory: {directory}")
        for source in sorted(source_dir.rglob("*")):
            if source.is_symlink():
                continue
            if not source.is_file():
                continue
            relative = source.relative_to(root).as_posix()
            if relative.endswith(("-wal", "-shm")):
                # SQLite's online backup API incorporates committed WAL state.
                continue
            target = staging.joinpath(*PurePosixPath(relative).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            if relative == "data/studio_data.db":
                _snapshot_sqlite(source, target)
            else:
                before_copy = source.stat()
                shutil.copy2(source, target)
                after_copy = source.stat()
                if (
                    before_copy.st_size != after_copy.st_size
                    or before_copy.st_mtime_ns != after_copy.st_mtime_ns
                ):
                    target.unlink(missing_ok=True)
                    raise BackupError(f"Source file changed during backup; retry after it is idle: {relative}")
            copied.append({
                "path": relative,
                "size": target.stat().st_size,
                "sha256": _sha256_file(target),
            })
    if not copied:
        raise BackupError("No local NEXUS data found in data/, output/, export/, or tokens/")
    return copied


def _write_zip(staging: Path, manifest: dict[str, Any], zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "w") as archive:
        for entry in manifest["files"]:
            path = staging.joinpath(*PurePosixPath(entry["path"]).parts)
            suffix = path.suffix.lower()
            compression = zipfile.ZIP_STORED if suffix in {
                ".mp4", ".mp3", ".png", ".jpg", ".jpeg", ".webp", ".wav"
            } else zipfile.ZIP_DEFLATED
            archive.write(path, arcname=entry["path"], compress_type=compression)
        archive.writestr(
            MANIFEST_NAME,
            json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2),
            compress_type=zipfile.ZIP_DEFLATED,
        )


def _encrypt_file(source: Path, destination: Path, password: str) -> None:
    salt = secrets.token_bytes(SALT_BYTES)
    nonce = secrets.token_bytes(NONCE_BYTES)
    header = MAGIC + salt + nonce + struct.pack(">I", KDF_ITERATIONS)
    key = _derive_key(password, salt)
    encryptor = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
    encryptor.authenticate_additional_data(header)

    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise BackupError("Backup destination already exists; refusing to overwrite it")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=destination.name + ".", suffix=".tmp", dir=destination.parent, delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(header)
            with source.open("rb") as input_stream:
                for chunk in iter(lambda: input_stream.read(CHUNK_BYTES), b""):
                    output.write(encryptor.update(chunk))
            output.write(encryptor.finalize())
            output.write(encryptor.tag)
            output.flush()
            os.fsync(output.fileno())
        try:
            # O_EXCL makes the final destination claim atomic: a file created
            # after the earlier existence checks is never replaced.
            descriptor = os.open(
                destination,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600,
            )
        except FileExistsError as exc:
            raise BackupError(
                "Backup destination appeared during creation; refusing to overwrite it"
            ) from exc
        try:
            with os.fdopen(descriptor, "wb") as output_stream, temporary.open("rb") as input_stream:
                shutil.copyfileobj(input_stream, output_stream, length=CHUNK_BYTES)
                output_stream.flush()
                os.fsync(output_stream.fileno())
        except Exception:
            destination.unlink(missing_ok=True)
            raise
        temporary.unlink()
        temporary = None
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def _decrypt_file(source: Path, destination: Path, password: str) -> None:
    size = source.stat().st_size
    if size < HEADER_BYTES + TAG_BYTES:
        raise BackupError("Backup file is truncated or has an invalid header")
    with source.open("rb") as input_stream:
        header = input_stream.read(HEADER_BYTES)
        if len(header) != HEADER_BYTES or header[:len(MAGIC)] != MAGIC:
            raise BackupError("Backup file format is not recognized")
        offset = len(MAGIC)
        salt = header[offset:offset + SALT_BYTES]
        offset += SALT_BYTES
        nonce = header[offset:offset + NONCE_BYTES]
        offset += NONCE_BYTES
        iterations = struct.unpack(">I", header[offset:offset + 4])[0]
        key = _derive_key(password, salt, iterations)
        input_stream.seek(-TAG_BYTES, os.SEEK_END)
        tag = input_stream.read(TAG_BYTES)
        ciphertext_bytes = size - HEADER_BYTES - TAG_BYTES
        input_stream.seek(HEADER_BYTES)
        decryptor = Cipher(algorithms.AES(key), modes.GCM(nonce, tag)).decryptor()
        decryptor.authenticate_additional_data(header)
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            with destination.open("wb") as output:
                remaining = ciphertext_bytes
                while remaining:
                    chunk = input_stream.read(min(CHUNK_BYTES, remaining))
                    if not chunk:
                        raise BackupError("Backup ciphertext ended unexpectedly")
                    remaining -= len(chunk)
                    output.write(decryptor.update(chunk))
                output.write(decryptor.finalize())
        except InvalidTag as exc:
            destination.unlink(missing_ok=True)
            raise BackupError("Backup password is incorrect or the backup was modified") from exc
        except Exception:
            destination.unlink(missing_ok=True)
            raise


def _safe_archive_path(value: str) -> PurePosixPath:
    if not isinstance(value, str) or not value or "\\" in value or ":" in value or "\x00" in value:
        raise BackupError("Backup contains an invalid file path")
    path = PurePosixPath(value)
    if path.is_absolute() or path.as_posix() != value or any(part in ("", ".", "..") for part in path.parts):
        raise BackupError("Backup contains an unsafe or non-canonical file path")
    if not path.parts or path.parts[0] not in ALLOWED_ROOTS:
        raise BackupError("Backup contains a path outside the permitted data directories")
    return path


def _validate_zip(zip_path: Path) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(zip_path, "r") as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or MANIFEST_NAME not in names:
                raise BackupError("Backup archive has duplicate entries or no manifest")
            manifest = json.loads(archive.read(MANIFEST_NAME).decode("utf-8"))
            if (
                not isinstance(manifest, dict)
                or manifest.get("format") != "nexus-local-backup"
                or manifest.get("version") != FORMAT_VERSION
                or not isinstance(manifest.get("files"), list)
            ):
                raise BackupError("Backup manifest format is invalid")

            expected_names = set()
            for entry in manifest["files"]:
                if not isinstance(entry, dict):
                    raise BackupError("Backup manifest contains an invalid file entry")
                relative = str(entry.get("path", ""))
                _safe_archive_path(relative)
                if relative in expected_names:
                    raise BackupError("Backup manifest contains duplicate file paths")
                expected_names.add(relative)
                if not isinstance(entry.get("size"), int) or entry["size"] < 0:
                    raise BackupError("Backup manifest contains an invalid file size")
                if not isinstance(entry.get("sha256"), str) or len(entry["sha256"]) != 64:
                    raise BackupError("Backup manifest contains an invalid file digest")
                try:
                    info = archive.getinfo(relative)
                except KeyError as exc:
                    raise BackupError("Backup archive is missing a declared file") from exc
                file_mode = info.external_attr >> 16
                if info.is_dir() or stat.S_ISLNK(file_mode) or info.file_size != entry["size"]:
                    raise BackupError("Backup archive file metadata does not match its manifest")
                digest = hashlib.sha256()
                with archive.open(info, "r") as stream:
                    for chunk in iter(lambda: stream.read(CHUNK_BYTES), b""):
                        digest.update(chunk)
                if not secrets.compare_digest(digest.hexdigest(), entry["sha256"]):
                    raise BackupError("Backup file digest does not match its manifest")

            actual_names = {name for name in names if name != MANIFEST_NAME}
            if actual_names != expected_names:
                raise BackupError("Backup archive contains undeclared files")
            return manifest
    except zipfile.BadZipFile as exc:
        raise BackupError("Decrypted backup is not a valid ZIP archive") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackupError("Backup manifest could not be decoded") from exc


def create_backup(
    root: Path | str,
    destination: Path | str,
    password: str,
) -> dict[str, Any]:
    root_path = Path(root).resolve()
    destination_path = Path(destination).expanduser().resolve()
    if not root_path.is_dir():
        raise BackupError("NEXUS source root does not exist")
    for directory in ALLOWED_ROOTS:
        protected = (root_path / directory).resolve()
        if destination_path == protected or protected in destination_path.parents:
            raise BackupError("Backup output must be outside data, output, export, and tokens directories")
    if destination_path.exists():
        raise BackupError("Backup destination already exists; refusing to overwrite it")
    if len(password) < 16:
        raise BackupError("Backup password must contain at least 16 characters")

    with tempfile.TemporaryDirectory(prefix="nexus-backup-stage-") as temporary_dir:
        temporary = Path(temporary_dir)
        staging = temporary / "files"
        staging.mkdir()
        entries = _stage_local_files(root_path, staging)
        manifest = {
            "format": "nexus-local-backup",
            "version": FORMAT_VERSION,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "included_roots": list(ALLOWED_ROOTS),
            "files": entries,
            "environment_file_included": False,
        }
        zip_path = temporary / "nexus-backup.zip"
        _write_zip(staging, manifest, zip_path)
        _encrypt_file(zip_path, destination_path, password)
    return {
        "path": str(destination_path),
        "file_count": len(entries),
        "total_bytes": sum(item["size"] for item in entries),
        "encrypted": True,
        "environment_file_included": False,
    }


def _with_decrypted_archive(backup_path: Path | str, password: str, callback):
    source = Path(backup_path).expanduser().resolve()
    if not source.is_file():
        raise BackupError("Backup file does not exist")
    with tempfile.TemporaryDirectory(prefix="nexus-backup-verify-") as temporary_dir:
        zip_path = Path(temporary_dir) / "decrypted.zip"
        _decrypt_file(source, zip_path, password)
        manifest = _validate_zip(zip_path)
        return callback(zip_path, manifest)


def verify_backup(backup_path: Path | str, password: str) -> dict[str, Any]:
    return _with_decrypted_archive(
        backup_path,
        password,
        lambda _zip_path, manifest: {
            "valid": True,
            "created_at": manifest["created_at"],
            "file_count": len(manifest["files"]),
            "total_bytes": sum(item["size"] for item in manifest["files"]),
            "environment_file_included": False,
        },
    )


def restore_backup(
    backup_path: Path | str,
    destination: Path | str,
    password: str,
) -> dict[str, Any]:
    raw_destination = Path(destination).expanduser()
    if raw_destination.is_symlink():
        raise BackupError("Restore destination must not be a symbolic link")
    destination_path = raw_destination.resolve()
    if destination_path.exists():
        raise BackupError("Restore destination must be a new, non-existent directory")

    created_destination = True

    def extract(zip_path: Path, manifest: dict[str, Any]) -> dict[str, Any]:
        destination_path.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(zip_path, "r") as archive:
                for entry in manifest["files"]:
                    relative = _safe_archive_path(entry["path"])
                    target = destination_path.joinpath(*relative.parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(entry["path"], "r") as source, target.open("xb") as output:
                        shutil.copyfileobj(source, output, length=CHUNK_BYTES)
                    # Restored databases and OAuth credentials must not inherit
                    # world-readable defaults on POSIX hosts.
                    target.chmod(0o600)
                for directory in sorted(
                    (item for item in destination_path.rglob("*") if item.is_dir()),
                    key=lambda item: len(item.parts),
                    reverse=True,
                ):
                    directory.chmod(0o700)
                destination_path.chmod(0o700)
            return {
                "destination": str(destination_path),
                "file_count": len(manifest["files"]),
                "restored_bytes": sum(item["size"] for item in manifest["files"]),
                "environment_file_included": False,
            }
        except Exception:
            if created_destination and destination_path.exists():
                shutil.rmtree(destination_path, ignore_errors=True)
            raise

    return _with_decrypted_archive(backup_path, password, extract)


def _prompt_new_password() -> str:
    password = getpass.getpass("새 백업 암호 (16자 이상): ")
    confirmation = getpass.getpass("백업 암호 확인: ")
    if password != confirmation:
        raise BackupError("Backup password confirmation does not match")
    if len(password) < 16:
        raise BackupError("Backup password must contain at least 16 characters")
    return password


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    backup_parser = commands.add_parser("backup", help="create an encrypted local data backup")
    backup_parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    backup_parser.add_argument("--output", type=Path)

    verify_parser = commands.add_parser("verify", help="decrypt and verify an existing backup")
    verify_parser.add_argument("--input", type=Path, required=True)

    restore_parser = commands.add_parser("restore", help="restore into a new, non-existent directory")
    restore_parser.add_argument("--input", type=Path, required=True)
    restore_parser.add_argument("--destination", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "backup":
            password = _prompt_new_password()
            output = args.output or (
                args.root / "backups" /
                f"nexus-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.nxb"
            )
            result = create_backup(args.root, output, password)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.command == "verify":
            password = getpass.getpass("백업 암호: ")
            result = verify_backup(args.input, password)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            password = getpass.getpass("백업 암호: ")
            result = restore_backup(args.input, args.destination, password)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (BackupError, OSError, sqlite3.Error, zipfile.BadZipFile) as exc:
        parser.exit(2, f"backup error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())

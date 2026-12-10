"""Verified PostgreSQL backup restoration & integrity validation tool (measures RTO)."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from cryptography.fernet import Fernet


def _derive_fernet_key(secret: str) -> bytes:
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _run_psql(
    *,
    db_name: str,
    db_user: str,
    db_host: str,
    db_port: int,
    db_password: str,
    docker_container: str | None,
    sql_input: bytes | None = None,
    command: str | None = None,
) -> bytes:
    env = dict(os.environ)
    env["PGPASSWORD"] = db_password

    if docker_container:
        cmd = [
            "docker",
            "exec",
            "-i",
            "-e",
            f"PGPASSWORD={db_password}",
            docker_container,
            "psql",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            db_user,
            "-d",
            db_name,
        ]
    else:
        cmd = [
            "psql",
            "-v",
            "ON_ERROR_STOP=1",
            "-h",
            db_host,
            "-p",
            str(db_port),
            "-U",
            db_user,
            "-d",
            db_name,
        ]
    if command is not None:
        cmd.extend(["-t", "-A", "-c", command])

    res = subprocess.run(cmd, env=env, input=sql_input, capture_output=True, check=False)  # noqa: S603
    if res.returncode != 0:
        raise RuntimeError(
            f"psql command failed ({res.returncode}): {res.stderr.decode('utf-8', 'replace')}"
        )
    return res.stdout


def restore_and_verify(
    *,
    backup_file: Path,
    target_db: str,
    db_user: str,
    db_host: str,
    db_port: int,
    db_password: str,
    docker_container: str | None,
    encryption_secret: str | None,
    recreate_target: bool,
) -> dict[str, object]:
    """Verify backup integrity, restore into target DB, check schema/RLS, and measure RTO."""
    start = time.perf_counter()
    raw_bytes = backup_file.read_bytes()
    manifest_path = Path(f"{backup_file}.manifest.json")
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    )

    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    expected_sha = manifest.get("sha256")
    if expected_sha and actual_sha != expected_sha:
        raise RuntimeError(f"Checksum mismatch! expected={expected_sha}, actual={actual_sha}")

    if manifest.get("encrypted") or backup_file.suffix == ".enc":
        if not encryption_secret:
            raise RuntimeError("Encrypted backup requires --encryption-secret / BACKUP_ENCRYPTION_KEY")
        raw_bytes = Fernet(_derive_fernet_key(encryption_secret)).decrypt(raw_bytes)

    if recreate_target:
        _run_psql(
            db_name="postgres",
            db_user=db_user,
            db_host=db_host,
            db_port=db_port,
            db_password=db_password,
            docker_container=docker_container,
            command=f'DROP DATABASE IF EXISTS "{target_db}";',
        )
        _run_psql(
            db_name="postgres",
            db_user=db_user,
            db_host=db_host,
            db_port=db_port,
            db_password=db_password,
            docker_container=docker_container,
            command=f'CREATE DATABASE "{target_db}";',
        )

    _run_psql(
        db_name=target_db,
        db_user=db_user,
        db_host=db_host,
        db_port=db_port,
        db_password=db_password,
        docker_container=docker_container,
        sql_input=raw_bytes,
    )

    alembic_ver = (
        _run_psql(
            db_name=target_db,
            db_user=db_user,
            db_host=db_host,
            db_port=db_port,
            db_password=db_password,
            docker_container=docker_container,
            command="SELECT version_num FROM alembic_version LIMIT 1;",
        )
        .decode("utf-8")
        .strip()
    )

    rls_count = int(
        _run_psql(
            db_name=target_db,
            db_user=db_user,
            db_host=db_host,
            db_port=db_port,
            db_password=db_password,
            docker_container=docker_container,
            command="SELECT count(*) FROM pg_policies WHERE schemaname = 'public';",
        )
        .decode("utf-8")
        .strip()
    )

    users_count = int(
        _run_psql(
            db_name=target_db,
            db_user=db_user,
            db_host=db_host,
            db_port=db_port,
            db_password=db_password,
            docker_container=docker_container,
            command="SELECT count(*) FROM users;",
        )
        .decode("utf-8")
        .strip()
    )

    rto_seconds = round(time.perf_counter() - start, 3)
    return {
        "status": "verified",
        "target_database": target_db,
        "backup_file": str(backup_file),
        "checksum_verified": bool(expected_sha),
        "alembic_version": alembic_ver,
        "rls_policy_count": rls_count,
        "users_count": users_count,
        "rto_seconds": rto_seconds,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore and verify FinPilot PostgreSQL backup.")
    parser.add_argument("--backup-file", required=True)
    parser.add_argument("--target-db", required=True)
    parser.add_argument("--db-user", default=os.getenv("POSTGRES_USER", "finpilot"))
    parser.add_argument("--db-host", default=os.getenv("POSTGRES_HOST", "localhost"))
    parser.add_argument("--db-port", type=int, default=int(os.getenv("POSTGRES_PORT", "5432")))
    parser.add_argument("--db-password", default=os.getenv("POSTGRES_PASSWORD", ""))
    parser.add_argument("--docker-container", default=None)
    parser.add_argument("--encryption-secret", default=os.getenv("BACKUP_ENCRYPTION_KEY"))
    parser.add_argument("--recreate-target", action="store_true")
    args = parser.parse_args()

    result = restore_and_verify(
        backup_file=Path(args.backup_file),
        target_db=args.target_db,
        db_user=args.db_user,
        db_host=args.db_host,
        db_port=args.db_port,
        db_password=args.db_password,
        docker_container=args.docker_container,
        encryption_secret=args.encryption_secret,
        recreate_target=args.recreate_target,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

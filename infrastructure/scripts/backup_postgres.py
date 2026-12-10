"""Automated PostgreSQL backup tool with SHA-256 integrity manifest & optional encryption."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography.fernet import Fernet


def _derive_fernet_key(secret: str) -> bytes:
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def run_backup(
    *,
    output_dir: Path,
    db_name: str,
    db_user: str,
    db_host: str,
    db_port: int,
    db_password: str,
    docker_container: str | None,
    encryption_secret: str | None,
    retention_days: int,
) -> dict[str, object]:
    """Execute pg_dump, compute integrity hash, optionally encrypt, and prune old backups."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%SZ")
    base_name = f"finpilot_{db_name}_{ts}.sql"
    raw_sql_path = output_dir / base_name

    env = dict(os.environ)
    env["PGPASSWORD"] = db_password

    if docker_container:
        cmd = [
            "docker",
            "exec",
            "-e",
            f"PGPASSWORD={db_password}",
            docker_container,
            "pg_dump",
            "-U",
            db_user,
            "-d",
            db_name,
            "--clean",
            "--if-exists",
            "--no-owner",
        ]
    else:
        cmd = [
            "pg_dump",
            "-h",
            db_host,
            "-p",
            str(db_port),
            "-U",
            db_user,
            "-d",
            db_name,
            "--clean",
            "--if-exists",
            "--no-owner",
        ]

    res = subprocess.run(cmd, env=env, capture_output=True, check=False)  # noqa: S603
    if res.returncode != 0:
        raise RuntimeError(f"pg_dump failed ({res.returncode}): {res.stderr.decode('utf-8', 'replace')}")

    payload = res.stdout
    encrypted = False
    artifact_path = raw_sql_path
    if encryption_secret:
        fernet = Fernet(_derive_fernet_key(encryption_secret))
        payload = fernet.encrypt(payload)
        artifact_path = output_dir / f"{base_name}.enc"
        encrypted = True

    artifact_path.write_bytes(payload)
    sha256 = hashlib.sha256(payload).hexdigest()

    manifest = {
        "database": db_name,
        "artifact": artifact_path.name,
        "created_at": datetime.now(tz=UTC).isoformat(),
        "byte_size": len(payload),
        "sha256": sha256,
        "encrypted": encrypted,
    }
    manifest_path = Path(f"{artifact_path}.manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    pruned = 0
    cutoff = datetime.now(tz=UTC) - timedelta(days=retention_days)
    for item in output_dir.glob("finpilot_*.sql*"):
        if datetime.fromtimestamp(item.stat().st_mtime, tz=UTC) < cutoff:
            item.unlink(missing_ok=True)
            pruned += 1

    manifest["pruned_files"] = pruned
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Create verified FinPilot PostgreSQL backup.")
    parser.add_argument("--output-dir", default="backups/postgres")
    parser.add_argument("--db-name", default=os.getenv("POSTGRES_DB", "finpilot"))
    parser.add_argument("--db-user", default=os.getenv("POSTGRES_USER", "finpilot"))
    parser.add_argument("--db-host", default=os.getenv("POSTGRES_HOST", "localhost"))
    parser.add_argument("--db-port", type=int, default=int(os.getenv("POSTGRES_PORT", "5432")))
    parser.add_argument("--db-password", default=os.getenv("POSTGRES_PASSWORD", ""))
    parser.add_argument("--docker-container", default=None)
    parser.add_argument("--encryption-secret", default=os.getenv("BACKUP_ENCRYPTION_KEY"))
    parser.add_argument("--retention-days", type=int, default=14)
    args = parser.parse_args()

    result = run_backup(
        output_dir=Path(args.output_dir),
        db_name=args.db_name,
        db_user=args.db_user,
        db_host=args.db_host,
        db_port=args.db_port,
        db_password=args.db_password,
        docker_container=args.docker_container,
        encryption_secret=args.encryption_secret,
        retention_days=args.retention_days,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

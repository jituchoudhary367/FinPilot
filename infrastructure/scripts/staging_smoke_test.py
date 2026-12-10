"""Post-deployment automated staging/production smoke verification script."""

from __future__ import annotations

import argparse
import json
import sys
import uuid

import httpx


def run_smoke(base_url: str, frontend_url: str | None) -> dict[str, object]:
    """Verify health probes, auth, workspace, research workflow, QA, & report PDF export."""
    results: dict[str, object] = {"base_url": base_url, "checks": {}}
    checks: dict[str, object] = results["checks"]  # type: ignore[assignment]

    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        for ep in ("/health/live", "/health/ready", "/health/dependencies"):
            r = client.get(ep)
            r.raise_for_status()
            checks[ep] = r.json().get("status")

        suffix = uuid.uuid4().hex[:8]
        email = f"smoke-{suffix}@example.com"
        pw = f"SmokeTest!{suffix}99"
        reg = client.post(
            "/api/v1/auth/register",
            json={"full_name": "Smoke Verifier", "email": email, "password": pw},
        )
        reg.raise_for_status()
        csrf = reg.json()["csrf_token"]
        headers = {"X-CSRF-Token": csrf}

        ws = client.post(
            "/api/v1/workspaces",
            headers=headers,
            json={"name": f"smoke-ws-{suffix}"},
        )
        ws.raise_for_status()
        ws_id = ws.json()["id"]
        ws_headers = {**headers, "X-Workspace-ID": ws_id}

        run = client.post(
            "/api/v1/research",
            headers=ws_headers,
            json={
                "title": f"Smoke Check {suffix}",
                "query": "Assess macroeconomic interest rate trends cleanly",
                "research_category": "macroeconomic_research",
                "dispatch_to_celery": False,
                "execute_immediately": True,
            },
        )
        run.raise_for_status()
        run_id = run.json()["run"]["id"]
        checks["research_status"] = run.json()["run"]["status"]

        qa = client.get(f"/api/v1/research/{run_id}/qa", headers=ws_headers)
        qa.raise_for_status()
        checks["qa_status"] = qa.json()["qa_status"]

        rep = client.post(
            "/api/v1/reports/generate",
            headers=ws_headers,
            json={"research_id": run_id},
        )
        rep.raise_for_status()
        rep_id = rep.json()["id"]
        checks["report_version"] = rep.json()["latest_version"]

        exp = client.post(
            f"/api/v1/reports/{rep_id}/export",
            headers=ws_headers,
            json={"export_format": "pdf", "allow_failed_diagnostic": True},
        )
        exp.raise_for_status()
        assert exp.content.startswith(b"%PDF-"), "Expected PDF magic bytes"
        checks["pdf_export_bytes"] = len(exp.content)

    if frontend_url:
        with httpx.Client(timeout=15.0) as fclient:
            fr = fclient.get(f"{frontend_url.rstrip('/')}/overview")
            fr.raise_for_status()
            checks["frontend_overview_http"] = fr.status_code

    results["status"] = "passed"
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run FinPilot deployment smoke suite.")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--frontend-url", default="http://localhost:3000")
    args = parser.parse_args()
    summary = run_smoke(args.base_url, args.frontend_url)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Concurrent load and latency benchmark script for live FinPilot API & Report endpoints."""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
import uuid

import httpx


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 2)


async def _worker_scenario(
    client: httpx.AsyncClient,
    *,
    ws_headers: dict[str, str],
    iterations: int,
    latencies: dict[str, list[float]],
    errors: list[str],
) -> None:
    for i in range(iterations):
        # 1. Readiness probe
        t0 = time.perf_counter()
        r_health = await client.get("/health/ready")
        latencies["health_ready"].append((time.perf_counter() - t0) * 1000)
        if r_health.status_code != 200:
            errors.append(f"health_ready:{r_health.status_code}")

        # 2. Create & execute research workflow
        t1 = time.perf_counter()
        r_res = await client.post(
            "/api/v1/research",
            headers=ws_headers,
            json={
                "title": f"Load Benchmark {i}",
                "query": "Evaluate inflation and rate regime sensitivity cleanly",
                "research_category": "macroeconomic_research",
                "dispatch_to_celery": False,
                "execute_immediately": True,
            },
        )
        latencies["research_execute"].append((time.perf_counter() - t1) * 1000)
        if r_res.status_code != 201:
            errors.append(f"research_execute:{r_res.status_code}")
            continue
        run_id = r_res.json()["run"]["id"]

        # 3. Generate report
        t2 = time.perf_counter()
        r_rep = await client.post(
            "/api/v1/reports/generate",
            headers=ws_headers,
            json={"research_id": run_id},
        )
        latencies["report_generate"].append((time.perf_counter() - t2) * 1000)
        if r_rep.status_code != 201:
            errors.append(f"report_generate:{r_rep.status_code}")
            continue
        rep_id = r_rep.json()["id"]

        # 4. Export PDF
        t3 = time.perf_counter()
        r_pdf = await client.post(
            f"/api/v1/reports/{rep_id}/export",
            headers=ws_headers,
            json={"export_format": "pdf", "allow_failed_diagnostic": True},
        )
        latencies["report_pdf_export"].append((time.perf_counter() - t3) * 1000)
        if r_pdf.status_code != 200:
            errors.append(f"report_pdf_export:{r_pdf.status_code}")


async def run_load_test(base_url: str, concurrency: int, iterations: int) -> dict[str, object]:
    """Run concurrent end-to-end API load scenarios and record real measured percentiles."""
    latencies: dict[str, list[float]] = {
        "health_ready": [],
        "research_execute": [],
        "report_generate": [],
        "report_pdf_export": [],
    }
    errors: list[str] = []

    async with httpx.AsyncClient(base_url=base_url, timeout=60.0) as client:
        suffix = uuid.uuid4().hex[:8]
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Load Tester",
                "email": f"load-{suffix}@example.com",
                "password": f"LoadTest!{suffix}99",
            },
        )
        reg.raise_for_status()
        csrf = reg.json()["csrf_token"]
        ws = await client.post(
            "/api/v1/workspaces",
            headers={"X-CSRF-Token": csrf},
            json={"name": f"load-ws-{suffix}"},
        )
        ws.raise_for_status()
        ws_headers = {"X-CSRF-Token": csrf, "X-Workspace-ID": ws.json()["id"]}

        # Copy auth cookies into per-worker clients or share single client cleanly over HTTP pool.
        t_start = time.perf_counter()
        await asyncio.gather(
            *[
                _worker_scenario(
                    client,
                    ws_headers=ws_headers,
                    iterations=iterations,
                    latencies=latencies,
                    errors=errors,
                )
                for _ in range(concurrency)
            ]
        )
        total_secs = round(time.perf_counter() - t_start, 3)

    summary_stats: dict[str, object] = {}
    total_reqs = 0
    for op, vals in latencies.items():
        svals = sorted(vals)
        total_reqs += len(svals)
        summary_stats[op] = {
            "count": len(svals),
            "min_ms": round(min(svals), 2) if svals else 0.0,
            "p50_ms": _percentile(svals, 50),
            "p95_ms": _percentile(svals, 95),
            "p99_ms": _percentile(svals, 99),
            "mean_ms": round(statistics.mean(svals), 2) if svals else 0.0,
        }

    return {
        "base_url": base_url,
        "concurrency": concurrency,
        "iterations_per_worker": iterations,
        "total_requests": total_reqs,
        "total_duration_seconds": total_secs,
        "throughput_rps": round(total_reqs / total_secs, 2) if total_secs > 0 else 0.0,
        "error_count": len(errors),
        "errors_sample": errors[:10],
        "operations": summary_stats,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute FinPilot live HTTP load test.")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--iterations", type=int, default=3)
    args = parser.parse_args()
    report = asyncio.run(run_load_test(args.base_url, args.concurrency, args.iterations))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
import argparse
import itertools
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run concurrent ASR backend requests.")
    parser.add_argument("--backend-url", required=True)
    parser.add_argument("--cases", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--duration-seconds", type=int, default=0)
    parser.add_argument("--summary-window-seconds", type=int, default=60)
    return parser.parse_args()


def percentile(values: list[float], ratio: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round((len(ordered) - 1) * ratio))))
    return ordered[index]


def build_window_summaries(results: list[dict], window_seconds: int) -> list[dict]:
    if not results or window_seconds <= 0:
        return []

    started_values = [row["started_at_epoch"] for row in results if "started_at_epoch" in row]
    if not started_values:
        return []

    anchor = min(started_values)
    buckets: dict[int, dict] = {}
    for row in results:
        started_at_epoch = row.get("started_at_epoch")
        if started_at_epoch is None:
            continue
        window_index = int(max(0.0, started_at_epoch - anchor) // window_seconds)
        bucket = buckets.setdefault(
            window_index,
            {
                "window_index": window_index,
                "start_offset_sec": window_index * window_seconds,
                "end_offset_sec": (window_index + 1) * window_seconds,
                "request_count": 0,
                "success_count": 0,
                "failure_count": 0,
                "elapsed_values": [],
            },
        )
        bucket["request_count"] += 1
        if row.get("ok"):
            bucket["success_count"] += 1
            bucket["elapsed_values"].append(row.get("elapsed_sec", 0.0))
        else:
            bucket["failure_count"] += 1

    summaries = []
    for window_index in sorted(buckets):
        bucket = buckets[window_index]
        elapsed_values = bucket.pop("elapsed_values")
        bucket["average_elapsed_sec"] = round(sum(elapsed_values) / len(elapsed_values), 3) if elapsed_values else 0.0
        bucket["p95_elapsed_sec"] = round(percentile(elapsed_values, 0.95), 3) if elapsed_values else 0.0
        bucket["max_elapsed_sec"] = round(max(elapsed_values), 3) if elapsed_values else 0.0
        summaries.append(bucket)
    return summaries


def build_report(
    results: list[dict],
    *,
    backend_url: str,
    concurrency: int,
    configured_case_count: int,
    duration_seconds: int,
    summary_window_seconds: int,
) -> dict:
    elapsed_values = [row["elapsed_sec"] for row in results if row.get("ok")]
    execution_mode = "duration" if duration_seconds > 0 else "fixed-count"
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "backend_url": backend_url,
        "execution_mode": execution_mode,
        "configured_case_count": configured_case_count,
        "executed_count": len(results),
        "requested_duration_sec": duration_seconds,
        "concurrency": concurrency,
        "success_count": sum(1 for row in results if row.get("ok")),
        "failure_count": sum(1 for row in results if not row.get("ok")),
        "average_elapsed_sec": round(sum(elapsed_values) / len(elapsed_values), 3) if elapsed_values else 0.0,
        "p95_elapsed_sec": round(percentile(elapsed_values, 0.95), 3) if elapsed_values else 0.0,
        "max_elapsed_sec": round(max(elapsed_values), 3) if elapsed_values else 0.0,
        "summary_window_seconds": summary_window_seconds,
        "window_summaries": build_window_summaries(results, summary_window_seconds),
        "results": sorted(results, key=lambda item: item["id"]),
    }


def main() -> int:
    args = parse_args()
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    lock = threading.Lock()
    reports = []

    def run_case(case: dict) -> dict:
        started_at_epoch = time.time()
        started = time.perf_counter()
        try:
            response = session.post(args.backend_url, json=case["payload"], timeout=args.timeout)
            response.raise_for_status()
            body = response.json()
            elapsed = round(time.perf_counter() - started, 3)
            return {
                "id": case["id"],
                "file": case["file"],
                "started_at": datetime.fromtimestamp(started_at_epoch, timezone.utc).isoformat(),
                "started_at_epoch": round(started_at_epoch, 3),
                "ok": True,
                "elapsed_sec": elapsed,
                "status_code": response.status_code,
                "result_count": len(body.get("results") or []),
            }
        except Exception as exc:
            return {
                "id": case["id"],
                "file": case["file"],
                "started_at": datetime.fromtimestamp(started_at_epoch, timezone.utc).isoformat(),
                "started_at_epoch": round(started_at_epoch, 3),
                "ok": False,
                "elapsed_sec": round(time.perf_counter() - started, 3),
                "error": str(exc),
            }

    if args.duration_seconds > 0:
        deadline = time.monotonic() + args.duration_seconds
        case_counter = itertools.count(1)
        case_cycle = itertools.cycle(cases)
        case_cycle_lock = threading.Lock()

        def next_case() -> dict | None:
            with case_cycle_lock:
                if time.monotonic() >= deadline:
                    return None
                template_case = next(case_cycle)
                return {
                    "id": next(case_counter),
                    "file": template_case["file"],
                    "payload": template_case["payload"],
                }

        def run_until_deadline() -> list[dict]:
            worker_rows = []
            while True:
                case = next_case()
                if case is None:
                    return worker_rows
                worker_rows.append(run_case(case))

        with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as executor:
            futures = [executor.submit(run_until_deadline) for _ in range(max(1, args.concurrency))]
            for future in as_completed(futures):
                rows = future.result()
                with lock:
                    reports.extend(rows)
    else:
        with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as executor:
            futures = [executor.submit(run_case, case) for case in cases]
            for future in as_completed(futures):
                row = future.result()
                with lock:
                    reports.append(row)

    report = build_report(
        reports,
        backend_url=args.backend_url,
        concurrency=args.concurrency,
        configured_case_count=len(cases),
        duration_seconds=args.duration_seconds,
        summary_window_seconds=args.summary_window_seconds,
    )
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["failure_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

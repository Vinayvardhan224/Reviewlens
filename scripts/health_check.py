#!/usr/bin/env python3
"""
ReviewLens Deployment Health Check & Keep-Warm Probe.
Probes APP_URL from modules/app_config.py using requests, retrying with backoff
for up to 90 seconds, and prints OK / FAIL with elapsed response timing.
"""

import argparse
from pathlib import Path
import sys
import time
from typing import Optional

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.app_config import get_app_url  # noqa: E402


def run_health_check(
    url: Optional[str] = None,
    max_wait_seconds: float = 90.0,
    request_timeout: float = 15.0,
    initial_backoff: float = 2.0,
) -> int:
    """
    Poll `url` (defaults to get_app_url()) until HTTP < 400 or `max_wait_seconds` elapses.
    Returns 0 on OK, 1 on FAIL.
    """
    target_url = (url or get_app_url()).strip()
    start_time = time.monotonic()
    deadline = start_time + float(max_wait_seconds)
    backoff = float(initial_backoff)
    last_detail = "No response received"
    attempts = 0

    while True:
        attempts += 1
        req_start = time.monotonic()
        try:
            resp = requests.get(target_url, timeout=request_timeout, allow_redirects=True)
            req_elapsed = time.monotonic() - req_start
            if 200 <= int(resp.status_code) < 400:
                total_elapsed = time.monotonic() - start_time
                print(
                    f"OK: {target_url} responded HTTP {resp.status_code} "
                    f"in {req_elapsed:.2f}s (total {total_elapsed:.2f}s, attempts={attempts})"
                )
                return 0
            last_detail = f"HTTP {resp.status_code}"
        except Exception as exc:
            last_detail = f"{type(exc).__name__}: {exc}"

        now = time.monotonic()
        remaining = deadline - now
        if remaining <= 0:
            total_elapsed = now - start_time
            print(
                f"FAIL: {target_url} unreachable after {total_elapsed:.2f}s "
                f"(attempts={attempts}, last_error={last_detail})"
            )
            return 1

        sleep_for = min(backoff, remaining, 15.0)
        if sleep_for > 0:
            time.sleep(sleep_for)
        backoff = min(backoff * 2.0, 15.0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe ReviewLens deployment health.")
    parser.add_argument("--url", default=None, help="Target URL override (defaults to APP_URL).")
    parser.add_argument("--max-wait", type=float, default=90.0, help="Max retry window in seconds.")
    args = parser.parse_args()
    return run_health_check(url=args.url, max_wait_seconds=args.max_wait)


if __name__ == "__main__":
    sys.exit(main())

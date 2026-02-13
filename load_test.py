from __future__ import annotations

import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import requests


API_URL = "http://127.0.0.1:5000/api/search"
REQUESTS = 60
CONCURRENCY = 8


def run_one() -> float:
    payload = {
        "query": "benchmark",
        "time_range": "7d",
        "include_keywords": "",
        "exclude_keywords": "",
        "max_items": 220,
    }
    start = time.perf_counter()
    response = requests.post(API_URL, json=payload, timeout=10)
    response.raise_for_status()
    return (time.perf_counter() - start) * 1000


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(values)
    index = int(round((p / 100.0) * (len(sorted_values) - 1)))
    return sorted_values[index]


def main() -> None:
    durations: list[float] = []
    with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
        futures = [pool.submit(run_one) for _ in range(REQUESTS)]
        for fut in futures:
            durations.append(fut.result())

    print(f"requests={REQUESTS} concurrency={CONCURRENCY}")
    print(f"mean_ms={statistics.mean(durations):.2f}")
    print(f"p95_ms={percentile(durations, 95):.2f}")
    print(f"max_ms={max(durations):.2f}")


if __name__ == "__main__":
    main()


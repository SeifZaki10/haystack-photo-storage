import requests
import time
import random
import math
import subprocess
import json

from concurrent.futures import ThreadPoolExecutor

BASE_URL = "http://localhost:8080"


def upload_photos():

    photo_ids = []

    with open("test.png", "rb") as f:
        image_bytes = f.read()

    for i in range(50):

        response = requests.post(
            f"{BASE_URL}/photos",
            data=image_bytes,
            headers={"Content-Type": "image/png"},
            timeout=60
        )

        response.raise_for_status()

        photo_ids.append(response.json()["id"])

        print(f"Uploaded {i + 1}/50")

    assert len(set(photo_ids)) == 50

    return photo_ids


def get_metrics():

    response = requests.get(
        f"{BASE_URL}/metrics",
        timeout=10
    )

    response.raise_for_status()

    metrics = {}

    for line in response.text.splitlines():

        for name in [
            "haystack_cache_hits_total",
            "haystack_cache_misses_total",
            "haystack_store_reads_total"
        ]:

            if line.startswith(name + " "):
                metrics[name] = float(line.split()[1])

    return metrics


def read_photo(photo_id):

    start = time.perf_counter()

    try:
        response = requests.get(
            f"{BASE_URL}/photos/{photo_id}?size=full",
            timeout=90
        )

        latency = (time.perf_counter() - start) * 1000

        return response.status_code, latency

    except requests.RequestException:

        return 0, 0


def benchmark(name, selected_ids):

    before = get_metrics()

    start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=16) as executor:

        results = list(
            executor.map(read_photo, selected_ids)
        )

    elapsed = time.perf_counter() - start

    after = get_metrics()

    latencies = sorted([
        latency
        for status, latency in results
        if status == 200
    ])

    hits = (
        after["haystack_cache_hits_total"]
        - before["haystack_cache_hits_total"]
    )

    misses = (
        after["haystack_cache_misses_total"]
        - before["haystack_cache_misses_total"]
    )

    store_reads = (
        after["haystack_store_reads_total"]
        - before["haystack_store_reads_total"]
    )

    result = {
        "experiment": name,
        "successful_reads": len(latencies),
        "failed_reads": len(results) - len(latencies),
        "p50_ms": round(
            latencies[math.ceil(len(latencies) * 0.50) - 1], 2
        ) if latencies else None,
        "p99_ms": round(
            latencies[math.ceil(len(latencies) * 0.99) - 1], 2
        ) if latencies else None,
        "throughput": round(len(latencies) / elapsed, 2),
        "cache_hits": hits,
        "cache_misses": misses,
        "store_reads": store_reads,
        "cache_hit_rate": round(
            hits / (hits + misses) * 100, 2
        ) if hits + misses else 0
    }

    print(json.dumps(result, indent=4))

    return result


if __name__ == "__main__":

    photo_ids = upload_photos()

    random.seed(42)

    selected_ids = random.choices(
        photo_ids,
        k=200
    )

    # Warm the directory cache in both experiments
    for photo_id in photo_ids:
        requests.get(
            f"{BASE_URL}/photos/{photo_id}?size=thumb",
            timeout=30
        ).raise_for_status()

    print("\n--- WITH PHOTO CACHE ---")

    with_cache = benchmark(
        "With Photo Cache",
        selected_ids
    )

    print("\n--- WITHOUT PHOTO CACHE ---")

    subprocess.run(
        ["docker", "stop", "photo-cache"],
        check=True
    )

    try:

        without_cache = benchmark(
            "Without Photo Cache",
            selected_ids
        )

    finally:

        subprocess.run(
            ["docker", "start", "photo-cache"],
            check=True
        )

    with open("benchmark_results.json", "w") as f:

        json.dump(
            [with_cache, without_cache],
            f,
            indent=4
        )

    print("\nResults saved to benchmark_results.json")
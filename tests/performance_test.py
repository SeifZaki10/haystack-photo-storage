import requests
import time
import random
import math
from concurrent.futures import ThreadPoolExecutor

BASE_URL = "http://localhost:8080"

photo_ids = []


def bulk_upload():

    with open("test.png", "rb") as f:
        image_bytes = f.read()

    start = time.perf_counter()

    for i in range(50):

        response = requests.post(
            f"{BASE_URL}/photos",
            data=image_bytes,
            headers={"Content-Type": "image/png"},
            timeout=60
        )

        if response.status_code != 201:
            raise RuntimeError(
                f"Upload failed: {response.status_code}"
            )

        photo_ids.append(response.json()["id"])

        print(f"Uploaded {i + 1}/50")

    elapsed = time.perf_counter() - start

    assert len(set(photo_ids)) == 50

    print("Bulk upload passed")
    print("Unique IDs:", len(set(photo_ids)))
    print("Upload time:", elapsed, "seconds")


def read_photo(photo_id):

    start = time.perf_counter()

    response = requests.get(
        f"{BASE_URL}/photos/{photo_id}?size=full",
        timeout=60
    )

    latency = (time.perf_counter() - start) * 1000

    return response.status_code, latency


def concurrent_reads():

    selected_ids = random.choices(
        photo_ids,
        k=200
    )

    start = time.perf_counter()

    with ThreadPoolExecutor(max_workers=16) as executor:

        results = list(
            executor.map(read_photo, selected_ids)
        )

    elapsed = time.perf_counter() - start

    successful = [
        latency
        for status, latency in results
        if status == 200
    ]

    print("Successful reads:", len(successful))
    print("Failed reads:", 200 - len(successful))

    if successful:

        latencies = sorted(successful)

        p50 = latencies[math.ceil(0.50 * len(latencies)) - 1]

        p99 = latencies[math.ceil(0.99 * len(latencies)) - 1]

        print("P50 latency:", round(p50, 2), "ms")
        print("P99 latency:", round(p99, 2), "ms")

    print("Throughput:", len(successful) / elapsed, "reads/sec")

    assert len(successful) == 200


if __name__ == "__main__":

    bulk_upload()

    concurrent_reads()
import os
import uuid
import requests
import threading
import time

from fastapi import FastAPI, HTTPException, Body, Response

from frontend.replication import ReplicationManager
from frontend.cache import CacheManager
from frontend.image_processor import ImageProcessor

from prometheus_client import (
    Counter,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST
)


def synchronization_loop():

    while True:

        try:
            synchronize_replicas()

        except Exception as e:
            print("Synchronization error:", e)

        time.sleep(30)







app = FastAPI()

replication = ReplicationManager()
cache = CacheManager()
processor = ImageProcessor()

DIRECTORY_URL = os.getenv(
    "DIRECTORY_URL",
    "http://localhost:8003"
)

photo_locks = [
    threading.Lock()
    for _ in range(256)
]


deleted_ids = set()

cache_hits = Counter(
    "haystack_cache_hits_total",
    "Number of photo cache hits"
)

cache_misses = Counter(
    "haystack_cache_misses_total",
    "Number of photo cache misses"
)

store_reads = Counter(
    "haystack_store_reads_total",
    "Number of successful photo store reads"
)

read_latency = Histogram(
    "haystack_read_latency_seconds",
    "Photo read latency in seconds"
)


def get_photo_lock(photo_id):

    index = hash(photo_id) % len(photo_locks)

    return photo_locks[index]






@app.post("/photos", status_code=201)
def upload_photo(
    image_bytes: bytes = Body(media_type="image/png")
):

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Empty image"
        )

    photo_id = str(uuid.uuid4())

    # Process image
    try:
        images = processor.process(image_bytes)

    except (ValueError, OSError):
        raise HTTPException(
            status_code=400,
            detail="Invalid PNG image"
        )

    # Replicate full image
    full_stores = replication.write_photo(
        f"{photo_id}:full",
        images["full"]
    )

    # Replicate thumbnail
    thumb_stores = replication.write_photo(
        f"{photo_id}:thumb",
        images["thumb"]
    )

    # Verify replication
    if (
        len(set(full_stores)) != 2
        or set(full_stores) != set(thumb_stores)
    ):

        replication.delete_photo(f"{photo_id}:full")
        replication.delete_photo(f"{photo_id}:thumb")

        raise HTTPException(
            status_code=503,
            detail="Replication failed"
        )

    # Register metadata
    try:
        response = requests.post(
            f"{DIRECTORY_URL}/photos",
            json={
                "photo_id": photo_id,
                "stores": full_stores
            },
            timeout=5
        )

        response.raise_for_status()

    except requests.exceptions.RequestException:
        raise HTTPException(
            status_code=503,
            detail="Directory unavailable"
        )

    return {"id": photo_id}




def get_metadata(photo_id):

    # Check directory cache
    metadata = cache.get_metadata(photo_id)

    if metadata is not None:
        return metadata

    # Cache miss: ask Directory
    try:
        response = requests.get(
            f"{DIRECTORY_URL}/photos/{photo_id}",
            timeout=3
        )

        if response.status_code == 404:
            return None

        response.raise_for_status()

        metadata = response.json()

    except requests.exceptions.RequestException:
        raise HTTPException(
            status_code=503,
            detail="Directory unavailable"
        )

    # Save metadata in cache
    cache.set_metadata(photo_id, metadata)

    return metadata



def read_photo_internal(photo_id: str, size: str = "full"):

    if photo_id in deleted_ids:

        raise HTTPException(
            status_code=404,
            detail="Photo not found"
        )
    
    # Validate requested size
    if size not in ["full", "thumb"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid image size"
        )

    # Get photo metadata
    metadata = get_metadata(photo_id)

    # Check if photo exists
    if metadata is None or metadata["deleted"]:
        raise HTTPException(
            status_code=404,
            detail="Photo not found"
        )

    # Check photo cache
    image_bytes = cache.get_photo(photo_id, size)

    if image_bytes is not None:

        cache_hits.inc()

        return Response(
            content=image_bytes,
            media_type="image/webp"
        )



    # Cache miss: read from stores
    cache_misses.inc()

    object_id = f"{photo_id}:{size}"

    image_bytes = replication.read_photo(
        object_id,
        metadata["stores"]
    )

    if image_bytes is None:
        raise HTTPException(
            status_code=503,
            detail="Photo stores unavailable"
        )
   
    store_reads.inc()

    # Save image in cache
    cache.set_photo(photo_id, size, image_bytes)

    return Response(
        content=image_bytes,
        media_type="image/webp"
    )


@app.get("/photos/{photo_id}")
def read_photo(photo_id: str, size: str = "full"):

    with read_latency.time():

        with get_photo_lock(photo_id):

            return read_photo_internal(photo_id, size)




def delete_photo_internal(photo_id: str):

    # Mark photo as deleted in Directory
    try:
        response = requests.delete(
            f"{DIRECTORY_URL}/photos/{photo_id}",
            timeout=5
        )

        if response.status_code == 404:
            raise HTTPException(
                status_code=404,
                detail="Photo not found"
            )

        response.raise_for_status()

    except requests.exceptions.RequestException:
        raise HTTPException(
            status_code=503,
            detail="Directory unavailable"
        )
    
    deleted_ids.add(photo_id)

    # Invalidate both caches
    cache_ok = cache.invalidate(photo_id)

    # Delete full image from both stores
    full_deleted = replication.delete_photo(
        f"{photo_id}:full"
    )

    # Delete thumbnail from both stores
    thumb_deleted = replication.delete_photo(
        f"{photo_id}:thumb"
    )

    print("Full deleted from:", full_deleted)
    print("Thumb deleted from:", thumb_deleted)

    if not cache_ok:
        raise HTTPException(
            status_code=503,
            detail="Cache invalidation incomplete"
        )

    return Response(status_code=204)



@app.delete("/photos/{photo_id}")
def delete_photo(photo_id: str):

    with get_photo_lock(photo_id):

        return delete_photo_internal(photo_id)




def synchronize_replicas():

    try:
        response = requests.get(
            f"{DIRECTORY_URL}/deleted-photos",
            timeout=5
        )

        response.raise_for_status()

        deleted_photos = response.json()["photos"]

    except requests.exceptions.RequestException:
        return

    for photo_id in deleted_photos:

        with get_photo_lock(photo_id):

            deleted_ids.add(photo_id)

            cache.invalidate(photo_id)

            replication.delete_photo(
                f"{photo_id}:full"
            )

            replication.delete_photo(
                f"{photo_id}:thumb"
            )


@app.on_event("startup")
def start_synchronization():

    response = requests.get(
        f"{DIRECTORY_URL}/deleted-photos",
        timeout=5
    )

    response.raise_for_status()

    deleted_ids.update(
        response.json()["photos"]
    )

    thread = threading.Thread(
        target=synchronization_loop,
        daemon=True
    )

    thread.start()



def is_healthy(url):

    try:
        response = requests.get(
            f"{url}/healthz",
            timeout=5
        )

        print("Health check URL:", url)
        print("Status code:", response.status_code)

        return response.status_code == 200

    except requests.exceptions.RequestException as e:

        print("Health check failed:", url)
        print("Error:", e)

        return False




@app.get("/healthz")
def health():

    print("Directory URL:", DIRECTORY_URL)
    print("Store URLs:", replication.stores)

    directory_ok = is_healthy(DIRECTORY_URL)

    available_stores = [
        store_url
        for store_url in replication.stores
        if is_healthy(store_url)
    ]

    print("Directory OK:", directory_ok)
    print("Available stores:", available_stores)

    if not directory_ok or not available_stores:
        raise HTTPException(
            status_code=503,
            detail="System unavailable"
        )

    return {
        "status": "healthy",
        "available_stores": available_stores
    }




@app.get("/metrics")
def metrics():

    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )
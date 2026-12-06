import os

from fastapi import FastAPI, Request, HTTPException, Response

from store.storage import PhotoStore


app = FastAPI()

data_dir = os.getenv("DATA_DIR", "store_data")

store = PhotoStore(data_dir)


@app.put("/objects/{photo_id}")
async def write_object(photo_id: str, request: Request):

    image_bytes = await request.body()

    if not image_bytes:
        raise HTTPException(
            status_code=400,
            detail="Empty image"
        )

    store.write_photo(photo_id, image_bytes)

    return {"status": "stored"}


@app.get("/objects/{photo_id}")
def read_object(photo_id: str):

    image_bytes = store.read_photo(photo_id)

    if image_bytes is None:
        raise HTTPException(
            status_code=404,
            detail="Photo not found"
        )

    return Response(
        content=image_bytes,
        media_type="application/octet-stream"
    )


@app.delete("/objects/{photo_id}")
def delete_object(photo_id: str):

    store.delete_photo(photo_id)

    return Response(status_code=204)


@app.post("/compact")
def compact_store():

    store.compact()

    return {"status": "compacted"}


@app.get("/healthz")
def health():

    return {"status": "healthy"}
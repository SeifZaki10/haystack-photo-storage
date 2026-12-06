from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel
from directory.database import Directory

app = FastAPI()

directory = Directory()


class PhotoMetadata(BaseModel):
    photo_id: str
    stores: list[str]


@app.post("/photos", status_code=201)
def add_photo(photo: PhotoMetadata):

    directory.add_photo(
        photo.photo_id,
        photo.stores
    )

    return {"status": "created"}


@app.get("/photos/{photo_id}")
def get_photo(photo_id: str):

    photo = directory.get_photo(photo_id)

    if photo is None:
        raise HTTPException(
            status_code=404,
            detail="Photo not found"
        )

    return photo


@app.delete("/photos/{photo_id}")
def delete_photo(photo_id: str):

    deleted = directory.delete_photo(photo_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Photo not found"
        )

    return Response(status_code=204)


@app.get("/healthz")
def health():

    try:
        conn = directory.get_connection()
        conn.close()

        return {"status": "healthy"}

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        )


@app.get("/deleted-photos")
def get_deleted_photos():

    return {
        "photos": directory.get_deleted_photos()
    }
import os
import redis
import json
from redis.retry import Retry
from redis.backoff import NoBackoff

class CacheManager:

    def __init__(self):

        self.directory_cache = redis.Redis(
            host=os.getenv("DIRECTORY_CACHE_HOST", "localhost"),
            port=int(os.getenv("DIRECTORY_CACHE_PORT", "6379")),
            socket_timeout=1,
            socket_connect_timeout=1,
            retry=Retry(NoBackoff(), 0)
        )

        self.photo_cache = redis.Redis(
            host=os.getenv("PHOTO_CACHE_HOST", "localhost"),
            port=int(os.getenv("PHOTO_CACHE_PORT", "6380")),
            socket_timeout=1,
            socket_connect_timeout=1,
            retry=Retry(NoBackoff(), 0)
        )


    def set_metadata(self, photo_id, metadata):

        try:
            self.directory_cache.set(
                f"metadata:{photo_id}",
                json.dumps(metadata),
                ex=60
            )

        except redis.exceptions.RedisError:
            pass

    def get_metadata(self, photo_id):

        try:
            data = self.directory_cache.get(
                f"metadata:{photo_id}"
            )

            if data is None:
                return None

            return json.loads(data)

        except redis.exceptions.RedisError:
            return None



    def set_photo(self, photo_id, size, image_bytes):

        try:
            self.photo_cache.set(
                f"photo:{photo_id}:{size}",
                image_bytes,
                ex=300
            )

        except redis.exceptions.RedisError:
            pass


    def get_photo(self, photo_id, size):

        try:
            return self.photo_cache.get(
                f"photo:{photo_id}:{size}"
            )

        except redis.exceptions.RedisError:
            return None


    def invalidate(self, photo_id):

        metadata_ok = True
        photos_ok = True

        try:
            self.directory_cache.delete(
                f"metadata:{photo_id}"
            )

        except redis.exceptions.RedisError:
            metadata_ok = False

        try:
            self.photo_cache.delete(
                f"photo:{photo_id}:full",
                f"photo:{photo_id}:thumb"
            )

        except redis.exceptions.RedisError:
            photos_ok = False

        return metadata_ok and photos_ok



if __name__ == "__main__":

    cache = CacheManager()

    metadata = {
        "stores": ["store1", "store2"],
        "deleted": False
    }

    cache.set_metadata("101", metadata)

    print("Metadata:")
    print(cache.get_metadata("101"))

    cache.set_photo("101", "full", b"AAAAAAA")
    cache.set_photo("101", "thumb", b"AAA")

    print("Full photo:")
    print(cache.get_photo("101", "full"))

    print("Thumbnail:")
    print(cache.get_photo("101", "thumb"))

    cache.invalidate("101")

    print("After invalidation:")

    print(cache.get_metadata("101"))
    print(cache.get_photo("101", "full"))
    print(cache.get_photo("101", "thumb"))
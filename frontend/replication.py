import requests
import os


class ReplicationManager:

    def __init__(self):

        self.stores = os.getenv(
            "STORE_URLS",
            "http://localhost:8001,http://localhost:8002"
        ).split(",")



    def write_photo(self, photo_id, image_bytes):

        successful_stores = []

        for store in self.stores:

            try:

                response = requests.put(
                    f"{store}/objects/{photo_id}",
                    data=image_bytes,
                    timeout=5
                )

                if response.status_code == 200:
                    successful_stores.append(store)

            except requests.RequestException:
                print(f"Write failed on {store}")

        return successful_stores




    def read_photo(self, photo_id, stores=None):

        if stores is None:
            stores = self.stores

        for store in stores:

            try:

                response = requests.get(
                    f"{store}/objects/{photo_id}",
                    timeout=2
                )

                if response.status_code == 200:
                    return response.content

            except requests.RequestException:
                print(f"Read failed on {store}")

        return None

    

    def delete_photo(self, photo_id):

        successful_stores = []

        for store in self.stores:

            try:

                response = requests.delete(
                    f"{store}/objects/{photo_id}",
                    timeout=5
                )

                if response.status_code == 204:
                    successful_stores.append(store)

            except requests.RequestException:
                print(f"Delete failed on {store}")

        return successful_stores



if __name__ == "__main__":

    manager = ReplicationManager()

    print("Read photo:", manager.read_photo("101"))
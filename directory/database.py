import os
import psycopg2


class Directory:

    def __init__(self):

        self.db_config = {
            "host": os.getenv("DB_HOST", "localhost"),
            "port": os.getenv("DB_PORT", "5432"),
            "database": os.getenv("DB_NAME", "haystack"),
            "user": os.getenv("DB_USER", "haystack"),
            "password": os.getenv("DB_PASSWORD", "haystack123")
        }

        self.create_table()

    def get_connection(self):

        return psycopg2.connect(**self.db_config)


    def create_table(self):

        conn = self.get_connection()

        try:
            with conn:
                with conn.cursor() as cursor:

                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS photos (
                            photo_id VARCHAR(255) PRIMARY KEY,
                            stores TEXT[] NOT NULL,
                            deleted BOOLEAN DEFAULT FALSE NOT NULL
                        )
                    """)

        finally:
            conn.close()



    def add_photo(self, photo_id, stores):

        conn = self.get_connection()

        try:
            with conn:
                with conn.cursor() as cursor:

                    cursor.execute("""
                        INSERT INTO photos (photo_id, stores)
                        VALUES (%s, %s)
                    """, (photo_id, stores))

        finally:
            conn.close()


    def get_photo(self, photo_id):

        conn = self.get_connection()

        try:
            with conn:
                with conn.cursor() as cursor:

                    cursor.execute("""
                        SELECT stores, deleted
                        FROM photos
                        WHERE photo_id = %s
                    """, (photo_id,))

                    row = cursor.fetchone()

                    if row is None:
                        return None

                    return {
                        "stores": row[0],
                        "deleted": row[1]
                    }

        finally:
            conn.close()



    def delete_photo(self, photo_id):

        conn = self.get_connection()

        try:
            with conn:
                with conn.cursor() as cursor:

                    cursor.execute("""
                        UPDATE photos
                        SET deleted = TRUE
                        WHERE photo_id = %s
                    """, (photo_id,))

                    return cursor.rowcount > 0

        finally:
            conn.close()

    def get_deleted_photos(self):

        conn = self.get_connection()

        try:
            with conn:
                with conn.cursor() as cursor:

                    cursor.execute("""
                        SELECT photo_id
                        FROM photos
                        WHERE deleted = TRUE
                    """)

                    rows = cursor.fetchall()

                    return [row[0] for row in rows]

        finally:
            conn.close()



if __name__ == "__main__":

    import uuid

    directory = Directory()

    photo_id = str(uuid.uuid4())

    stores = [
        "http://localhost:8001",
        "http://localhost:8002"
    ]

    # Test Add
    directory.add_photo(photo_id, stores)

    # Test Get
    print("Before delete:")
    print(directory.get_photo(photo_id))

    # Test Delete
    print("Delete result:")
    print(directory.delete_photo(photo_id))

    # Test Get after delete
    print("After delete:")
    print(directory.get_photo(photo_id))

    # Test unknown photo
    print("Unknown photo:")
    print(directory.get_photo("999999"))
import os
import threading
import struct


class PhotoStore:

    def __init__(self, data_dir="data"):

        self.data_dir = data_dir

        os.makedirs(self.data_dir, exist_ok=True)

        self.volume_path = os.path.join(
            self.data_dir, "volume.dat"
        )

        self.index = {}

        self.lock = threading.Lock()

        with open(self.volume_path, "ab"):
            pass
       
        self.rebuild_index()

        
    def write_photo(self, photo_id, image_bytes):

        if not image_bytes:
            raise ValueError("Image cannot be empty")

        with self.lock:

            id_bytes = photo_id.encode("utf-8")

            header = struct.pack(
                ">II",
                len(id_bytes),
                len(image_bytes)
            )

            with open(self.volume_path, "ab") as f:

                f.write(header)

                f.write(id_bytes)

                offset = f.tell()

                f.write(image_bytes)

                f.flush()
                os.fsync(f.fileno())

                size = len(image_bytes)

            self.index[photo_id] = {
                "offset": offset,
                "size": size
            }

    def read_photo(self, photo_id):

        with self.lock:

            if photo_id not in self.index:
                return None

            metadata = self.index[photo_id]

            offset = metadata["offset"]
            size = metadata["size"]

            with open(self.volume_path, "rb") as f:

                f.seek(offset)

                image_bytes = f.read(size)

            return image_bytes



    def rebuild_index(self):

        with self.lock:

            self.index.clear()

            file_size = os.path.getsize(self.volume_path)

            valid_end = 0

            with open(self.volume_path, "r+b") as f:

                while True:

                    header = f.read(8)

                    if not header:
                        break

                    if len(header) != 8:
                        break

                    id_length, image_size = struct.unpack(
                        ">II", header
                    )

                    if id_length == 0:
                        break

                    if f.tell() + id_length + image_size > file_size:
                        break

                    id_bytes = f.read(id_length)

                    photo_id = id_bytes.decode("utf-8")

                    offset = f.tell()

                    if image_size == 0:

                        self.index.pop(photo_id, None)

                    else:

                        self.index[photo_id] = {
                            "offset": offset,
                            "size": image_size
                        }

                        f.seek(image_size, os.SEEK_CUR)

                    valid_end = f.tell()

                if valid_end < file_size:
                    f.truncate(valid_end)
                    f.flush()
                    os.fsync(f.fileno())


    

    def delete_photo(self, photo_id):

        with self.lock:

            if photo_id not in self.index:
                return False

            id_bytes = photo_id.encode("utf-8")

            header = struct.pack(
                ">II",
                len(id_bytes),
                0
            )

            with open(self.volume_path, "ab") as f:

                f.write(header)

                f.write(id_bytes)

                f.flush()
                os.fsync(f.fileno())

            del self.index[photo_id]

            return True


    def compact(self):

        with self.lock:

            temp_path = os.path.join(
                self.data_dir, "volume.tmp"
            )

            new_index = {}

            with open(self.volume_path, "rb") as old_file:

                with open(temp_path, "wb") as new_file:

                    for photo_id, metadata in self.index.items():

                        old_file.seek(metadata["offset"])

                        image_bytes = old_file.read(
                            metadata["size"]
                        )

                        if len(image_bytes) != metadata["size"]:
                            raise IOError("Incomplete image")

                        id_bytes = photo_id.encode("utf-8")

                        header = struct.pack(
                            ">II",
                            len(id_bytes),
                            len(image_bytes)
                        )

                        new_file.write(header)

                        new_file.write(id_bytes)

                        new_offset = new_file.tell()

                        new_file.write(image_bytes)

                        new_index[photo_id] = {
                            "offset": new_offset,
                            "size": len(image_bytes)
                        }

                    new_file.flush()
                    os.fsync(new_file.fileno())

            os.replace(temp_path, self.volume_path)

            self.index = new_index

      

if __name__ == "__main__":

    store = PhotoStore("test_compaction")

    store.write_photo("101", b"AAAAA")
    store.write_photo("102", b"BBBBBBB")
    store.write_photo("103", b"CCCCCC")

    store.delete_photo("102")

    print("Before compaction:")
    print("Index:", store.index)

    print("File size:",
          os.path.getsize(store.volume_path))

    store.compact()

    print("\nAfter compaction:")
    print("Index:", store.index)

    print("File size:",
          os.path.getsize(store.volume_path))

    print("\nReading photos:")

    print("Photo 101:", store.read_photo("101"))
    print("Photo 102:", store.read_photo("102"))
    print("Photo 103:", store.read_photo("103"))

    # Test recovery after compaction
    store = PhotoStore("test_compaction")

    print("\nAfter restart:")
    print("Index:", store.index)
    print("Photo 102:", store.read_photo("102"))
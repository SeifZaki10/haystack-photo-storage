from PIL import Image
from io import BytesIO


class ImageProcessor:

    def process(self, image_bytes):

        with Image.open(BytesIO(image_bytes)) as image:

            if image.format != "PNG":
                raise ValueError("Only PNG images are supported")

            image = image.convert("RGBA")

            # Full image
            full_buffer = BytesIO()

            image.save(
                full_buffer,
                format="WEBP",
                quality=85
            )

            full_bytes = full_buffer.getvalue()

            # Thumbnail
            thumb = image.copy()

            thumb.thumbnail((200, 200))

            thumb_buffer = BytesIO()

            thumb.save(
                thumb_buffer,
                format="WEBP",
                quality=80
            )

            thumb_bytes = thumb_buffer.getvalue()

            return {
                "full": full_bytes,
                "thumb": thumb_bytes
            }



if __name__ == "__main__":

    processor = ImageProcessor()

    with open("test.png", "rb") as f:
        original = f.read()

    result = processor.process(original)

    print("Original size:", len(original))
    print("Full size:", len(result["full"]))
    print("Thumbnail size:", len(result["thumb"]))

    with open("full.webp", "wb") as f:
        f.write(result["full"])

    with open("thumb.webp", "wb") as f:
        f.write(result["thumb"])
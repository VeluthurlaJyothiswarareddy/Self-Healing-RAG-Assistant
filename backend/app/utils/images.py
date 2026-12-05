import io

from PIL import Image, ImageOps

from app.utils.errors import AppError

IMAGE_TYPES = {"png", "jpg", "jpeg", "webp"}
IMAGE_MIME = "image/jpeg"
MAX_SIDE = 1536


def prepare_image(content: bytes) -> bytes:
    """Validate an upload and return a downscaled JPEG, small enough to store and send to the model."""
    try:
        image = Image.open(io.BytesIO(content))
        image = ImageOps.exif_transpose(image).convert("RGBA")
    except Exception as exc:
        raise AppError("The file is not a readable image", status_code=400) from exc

    image.thumbnail((MAX_SIDE, MAX_SIDE))
    # JPEG has no transparency, so put the image on white.
    flat = Image.new("RGB", image.size, "white")
    flat.paste(image, mask=image.getchannel("A"))

    output = io.BytesIO()
    flat.save(output, "JPEG", quality=85)
    return output.getvalue()

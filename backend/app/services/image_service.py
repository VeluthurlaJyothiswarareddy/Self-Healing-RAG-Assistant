import base64

from bson import ObjectId

from app.config import get_settings
from app.db.client import get_database
from app.services.llm_service import get_llm_service
from app.utils.images import IMAGE_MIME, IMAGE_TYPES

DESCRIBE_PROMPT = """Describe this image so it can be found and questioned later.
Transcribe all visible text exactly. Then describe the objects, people, layout, colours,
and any charts or tables including their values. Do not guess at anything not visible."""


def to_data_url(data: bytes) -> str:
    return f"data:{IMAGE_MIME};base64,{base64.b64encode(data).decode()}"


def is_image_chunk(chunk: dict) -> bool:
    return chunk.get("metadata", {}).get("file_type") in IMAGE_TYPES


async def describe_image(data: bytes, filename: str) -> str:
    description = await get_llm_service().generate(
        DESCRIBE_PROMPT, f"File name: {filename}", images=[to_data_url(data)]
    )
    return f"Image file: {filename}\n{description}"


async def load_images(chunks: list) -> tuple[list[str], list[str]]:
    """Return (file names, data URLs) of the images behind the retrieved chunks."""
    ids = list(dict.fromkeys(c["document_id"] for c in chunks if is_image_chunk(c)))
    db = get_database()
    names, urls = [], []
    for document_id in ids[: get_settings().max_images_per_question]:
        doc = await db.documents.find_one({"_id": ObjectId(document_id)}, {"file_name": 1, "image_data": 1})
        if doc and doc.get("image_data"):
            names.append(doc["file_name"])
            urls.append(to_data_url(doc["image_data"]))
    return names, urls

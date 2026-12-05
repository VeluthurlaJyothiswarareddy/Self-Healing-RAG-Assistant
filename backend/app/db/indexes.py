import json
from pathlib import Path

from app.config import get_settings

DEFINITIONS = Path(__file__).parent


def search_index_definitions() -> list[dict]:
    """The Atlas Search indexes the app needs, with names and dimensions taken from settings."""
    settings = get_settings()
    vector = json.loads((DEFINITIONS / "vector_index.json").read_text())
    vector["name"] = settings.vector_index_name
    vector["definition"]["fields"][0]["numDimensions"] = settings.embedding_dimensions
    keyword = json.loads((DEFINITIONS / "keyword_index.json").read_text())
    keyword["name"] = settings.keyword_index_name
    return [vector, keyword]


async def ensure_search_indexes(db) -> list[str]:
    """Create any missing Atlas Search index. Atlas builds it in the background."""
    if "vector_documents" not in await db.list_collection_names():
        await db.create_collection("vector_documents")
    existing = {index["name"] async for index in db.vector_documents.list_search_indexes()}
    missing = [d for d in search_index_definitions() if d["name"] not in existing]
    if missing:
        await db.command("createSearchIndexes", "vector_documents", indexes=missing)
    return [d["name"] for d in missing]


async def ensure_indexes(db) -> None:
    await db.users.create_index("email", unique=True)
    await db.chats.create_index([("user_id", 1), ("updated_at", -1)])
    await db.messages.create_index([("chat_id", 1), ("created_at", 1)])
    await db.documents.create_index([("user_id", 1), ("chat_id", 1)])
    await db.vector_documents.create_index("document_id")
    await db.vector_documents.create_index([("user_id", 1), ("chat_id", 1)])

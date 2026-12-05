from datetime import datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.services import document_service
from app.services.document_service import DocumentService
from app.utils.errors import AppError, NotFoundError


@pytest.fixture(autouse=True)
def fake_external_services(monkeypatch):
    embeddings = AsyncMock()
    embeddings.embed_texts.side_effect = lambda chunks: [[0.1, 0.2] for _ in chunks]
    monkeypatch.setattr(document_service, "get_embedding_service", lambda: embeddings)
    monkeypatch.setattr(document_service, "describe_image", AsyncMock(return_value="a red box"))


async def test_upload_stores_the_document_and_its_chunks(db):
    doc = await DocumentService(db).process_upload("a.txt", b"hello", "u1", "c1")
    assert doc["file_name"] == "a.txt" and doc["is_image"] is False
    chunk = await db.vector_documents.find_one({"document_id": doc["id"]})
    assert (chunk["chunk_text"], chunk["user_id"], chunk["chat_id"]) == ("hello", "u1", "c1")


async def test_image_upload_stores_the_bytes_but_does_not_return_them(db, make_image):
    doc = await DocumentService(db).process_upload("pic.png", make_image(), "u1", "c1")
    assert doc["is_image"] is True and "image_data" not in doc
    assert (await db.documents.find_one({}))["image_data"]
    assert "image_data" not in (await DocumentService(db).list_chat_documents("c1"))[0]


async def test_upload_over_the_size_limit_is_rejected(db):
    with pytest.raises(AppError, match="maximum size"):
        await DocumentService(db).process_upload("big.txt", b"x" * (20 * 1024 * 1024 + 1), "u1", "c1")
    assert await db.documents.count_documents({}) == 0


async def test_only_the_owner_can_read_an_image(db, make_image):
    service = DocumentService(db)
    doc = await service.process_upload("pic.png", make_image(), "owner", "c1")
    assert await service.get_image(doc["id"], "owner")
    for intruder in ("someone-else", ""):
        with pytest.raises(NotFoundError):
            await service.get_image(doc["id"], intruder)


async def test_new_images_are_those_uploaded_after_the_last_question(db):
    now = datetime(2026, 1, 1, 12)
    await db.messages.insert_one({"chat_id": "c1", "role": "user", "created_at": now})
    await db.documents.insert_one({"chat_id": "c1", "file_type": "png", "upload_time": now - timedelta(minutes=1)})
    new = await db.documents.insert_one({"chat_id": "c1", "file_type": "png", "upload_time": now + timedelta(minutes=1)})
    await db.documents.insert_one({"chat_id": "c1", "file_type": "pdf", "upload_time": now + timedelta(minutes=1)})
    assert await DocumentService(db).get_new_image_ids("c1") == [str(new.inserted_id)]


async def test_delete_removes_the_document_and_chunks(db):
    service = DocumentService(db)
    doc = await service.process_upload("a.txt", b"hello", "u1", "c1")
    await service.delete_document(doc["id"], "u1")
    assert await db.documents.count_documents({}) == 0
    assert await db.vector_documents.count_documents({}) == 0

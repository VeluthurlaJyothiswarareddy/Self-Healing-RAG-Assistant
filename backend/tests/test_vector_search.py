import pytest

from app.services.vector_search_service import VectorSearchService, _cosine_similarity


@pytest.mark.parametrize(
    "a, b, expected",
    [([1, 0], [1, 0], 1.0), ([1, 0], [0, 1], 0.0), ([1, 0], [-1, 0], -1.0), ([0, 0], [1, 1], 0.0)],
)
def test_cosine_similarity(a, b, expected):
    assert _cosine_similarity(a, b) == pytest.approx(expected)


def test_merge_removes_duplicates_and_keeps_the_best(db):
    results = [
        {"chunk_id": "a", "similarity_score": 0.2},
        {"chunk_id": "b", "similarity_score": 0.9},
        {"chunk_id": "a", "similarity_score": 0.8},
        {"chunk_id": "c", "similarity_score": 0.1},
    ]
    merged = VectorSearchService(db)._merge_and_rerank(results, top_k=2)
    assert [(r["chunk_id"], r["similarity_score"]) for r in merged] == [("b", 0.9), ("a", 0.8)]


async def test_fallback_search_only_returns_the_filtered_chat(db):
    await db.vector_documents.insert_many(
        [
            {"chat_id": "mine", "chunk_text": "far", "embedding": [0.0, 1.0]},
            {"chat_id": "mine", "chunk_text": "near", "embedding": [1.0, 0.0]},
            {"chat_id": "theirs", "chunk_text": "secret", "embedding": [1.0, 0.0]},
        ]
    )
    results = await VectorSearchService(db)._fallback_search([1.0, 0.0], {"chat_id": "mine"}, 5, "chat_documents")
    assert [r["chunk_text"] for r in results] == ["near", "far"]

from unittest.mock import AsyncMock

from app.db.indexes import search_index_definitions
from app.services.vector_search_service import (
    VectorSearchService,
    _search_filter_clauses,
    reciprocal_rank_fusion,
)


def chunk(chunk_id, score=0.5):
    return {"chunk_id": chunk_id, "similarity_score": score}


def ids(results):
    return [r["chunk_id"] for r in results]


def test_a_chunk_found_by_both_methods_ranks_first():
    fused = reciprocal_rank_fusion([[chunk("v"), chunk("both")], [chunk("k"), chunk("both")]], top_k=3)
    assert ids(fused)[0] == "both"
    assert sorted(ids(fused)[1:]) == ["k", "v"]


def test_fusion_limits_results_and_keeps_the_vector_score():
    fused = reciprocal_rank_fusion([[chunk("a", 0.9)], [chunk("a", 0.1), chunk("b")]], top_k=1)
    assert ids(fused) == ["a"] and fused[0]["similarity_score"] == 0.9


def test_keyword_filter_keeps_the_same_access_limits():
    assert _search_filter_clauses({"user_id": "u", "chat_id": {"$ne": "c"}}) == {
        "filter": [{"equals": {"path": "user_id", "value": "u"}}],
        "mustNot": [{"equals": {"path": "chat_id", "value": "c"}}],
    }
    assert _search_filter_clauses({"user_id": None}) == {
        "filter": [{"equals": {"path": "user_id", "value": None}}]
    }


async def test_hybrid_search_combines_both_methods(db):
    service = VectorSearchService(db)
    service._vector_search = AsyncMock(return_value=[chunk("semantic"), chunk("shared")])
    service._keyword_search = AsyncMock(return_value=[chunk("shared"), chunk("exact-code")])
    results = await service.search_queries(
        [[1.0]], query_texts=["ERR-42"], user_id="u", chat_id="c", scope="chat_documents"
    )
    assert ids(results)[0] == "shared" and "exact-code" in ids(results)
    assert service._keyword_search.call_args.args[0] == "ERR-42"


async def test_vector_results_survive_when_keyword_search_is_unavailable(db):
    # The in-memory database has neither $search nor $vectorSearch, so both Atlas calls fail.
    await db.vector_documents.insert_one(
        {"user_id": "u", "chat_id": "c", "chunk_text": "hello", "embedding": [1.0, 0.0]}
    )
    results = await VectorSearchService(db).search(
        [1.0, 0.0], user_id="u", chat_id="c", scope="chat_documents", query_text="hello"
    )
    assert [r["chunk_text"] for r in results] == ["hello"]
    assert results[0]["similarity_score"] == 1.0


def test_index_definitions_follow_the_settings():
    vector, keyword = search_index_definitions()
    assert (vector["name"], vector["type"]) == ("vector_index", "vectorSearch")
    assert vector["definition"]["fields"][0]["numDimensions"] == 1536
    assert (keyword["name"], keyword["type"]) == ("keyword_index", "search")

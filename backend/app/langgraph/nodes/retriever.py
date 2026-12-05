from app.db.client import get_database
from app.services.embedding_service import get_embedding_service
from app.services.vector_search_service import VectorSearchService


async def retriever_node(state: dict) -> dict:
    if state.get("retrieval_scope") == "none":
        return {"retrieved_docs": []}

    db = get_database()
    vector_service = VectorSearchService(db)
    embedding_service = get_embedding_service()

    queries = state.get("retrieval_queries") or [state["question"]]
    embeddings = []
    for q in queries:
        embeddings.append(await embedding_service.embed_query(q))

    docs = await vector_service.search_queries(
        embeddings,
        query_texts=queries,
        user_id=state.get("user_id"),
        chat_id=state.get("chat_id"),
        scope=state.get("retrieval_scope", "mixed"),
        exclude_current_chat=state.get("exclude_current_chat", False),
    )

    # Images attached to this question are always included, whatever the search ranked.
    new_ids = state.get("new_image_ids")
    if new_ids:
        attached = [
            {
                "chunk_id": str(c["_id"]),
                "chunk_text": c.get("chunk_text", ""),
                "source_file": c.get("source_file", "unknown"),
                "metadata": c.get("metadata", {}),
                "chunk_number": c.get("chunk_number", 0),
                "document_id": c.get("document_id"),
                "similarity_score": 1.0,
            }
            async for c in db.vector_documents.find({"document_id": {"$in": new_ids}}, {"embedding": 0})
        ]
        seen = {c["chunk_id"] for c in attached}
        docs = attached + [d for d in docs if d["chunk_id"] not in seen]
    return {"retrieved_docs": docs}

from app.langgraph.prompts import INSUFFICIENT_MESSAGE
from app.services.llm_service import get_llm_service


def _format_context(docs: list) -> str:
    if not docs:
        return "No context available."
    parts = []
    for i, doc in enumerate(docs, 1):
        parts.append(
            f"[Source {i}: {doc.get('source_file', 'unknown')} | chunk {doc.get('chunk_id', '')}]\n"
            f"{doc.get('chunk_text', '')}"
        )
    return "\n\n".join(parts)


def _build_sources(docs: list) -> list:
    return [
        {
            "source_file": d.get("source_file", "unknown"),
            "chunk_id": d.get("chunk_id", ""),
            "score": d.get("similarity_score", 0.0),
            "chunk_text": d.get("chunk_text", "")[:300],
        }
        for d in docs
    ]


async def answer_generator_node(state: dict) -> dict:
    if state.get("conversational"):
        llm = get_llm_service()
        answer = await llm.generate(
            "You are a helpful assistant. Respond briefly and naturally to conversational messages.",
            state["question"],
        )
        return {"answer": answer, "sources": [], "confidence": 100.0}

    docs = state.get("retrieved_docs", [])
    if not docs:
        return {
            "answer": INSUFFICIENT_MESSAGE,
            "sources": [],
            "confidence": 0.0,
        }

    llm = get_llm_service()
    history = state.get("chat_history", [])
    context = _format_context(docs)

    system = """You are a grounded RAG assistant.
Use ONLY the supplied context to answer.
Never invent information.
Include citations like [Source: filename].
If the answer is not in context, respond exactly: I don't have enough information to answer this confidently."""

    user = f"""Conversation history (for tone only, retrieval context has priority):
{history}

Question: {state['question']}

Context:
{context}"""

    answer = await llm.generate(system, user)
    sources = _build_sources(docs)
    return {"answer": answer, "sources": sources}

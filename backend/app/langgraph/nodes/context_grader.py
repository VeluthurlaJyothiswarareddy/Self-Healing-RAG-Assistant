from app.langgraph.nodes.answer_generator import format_context
from app.services.image_service import is_image_chunk
from app.services.llm_service import get_llm_service


async def context_grader_node(state: dict) -> dict:
    if state.get("retrieval_scope") == "none":
        return {"good_context": True}

    docs = state.get("retrieved_docs", [])
    if not docs:
        return {"good_context": False}

    # The answer model sees the image itself, which holds more than its description.
    if any(is_image_chunk(d) for d in docs):
        return {"good_context": True}

    llm = get_llm_service()
    context = format_context(docs)

    system = """Evaluate whether retrieved context is sufficient to answer the question.
Return JSON: {"good_context": true|false, "reason": "..."}"""
    user = f"Question: {state['question']}\n\nContext:\n{context}"

    result = await llm.generate_json(system, user)
    return {"good_context": bool(result.get("good_context", False))}

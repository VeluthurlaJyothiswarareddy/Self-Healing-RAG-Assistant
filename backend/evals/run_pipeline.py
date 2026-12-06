"""Run every dataset question through the real pipeline and save what came out.

    python -m evals.run_pipeline                  # agentic mode
    python -m evals.run_pipeline --mode classic   # the fixed pipeline, for comparison

The documents in evals/corpus are uploaded under a throwaway user and removed afterwards.
Scoring is separate (ragas_report.py, test_deepeval.py), so results can be re-scored for free.
"""
import argparse
import asyncio
import json
import time
import uuid
from datetime import datetime
from pathlib import Path

from langchain_core.messages import AIMessage

from app.agentic.graph import build_agent_graph
from app.config import get_settings
from app.db.client import close_client, get_database
from app.db.indexes import ensure_search_indexes
from app.langgraph.graph import build_graph
from app.services.document_service import DocumentService
from app.services.embedding_service import get_embedding_service
from app.services.vector_search_service import VectorSearchService
from app.utils.errors import AppError

HERE = Path(__file__).parent
RETRY_WAIT = 30  # seconds; the chat model's rate limit is per minute


def load_dataset() -> list[dict]:
    return [json.loads(line) for line in (HERE / "dataset.jsonl").read_text().splitlines() if line.strip()]


async def upload_corpus(db, user_id: str, chat_id: str) -> list[str]:
    service = DocumentService(db)
    names = []
    for path in sorted((HERE / "corpus").glob("*.md")):
        await service.process_upload(path.name, path.read_bytes(), user_id, chat_id)
        names.append(path.name)
    return names


async def wait_for_indexes(db, user_id: str, chat_id: str, timeout: int = 180) -> None:
    """Atlas indexes new chunks a few seconds after they are written."""
    expected = await db.vector_documents.count_documents({"chat_id": chat_id})
    search = VectorSearchService(db)
    embedding = await get_embedding_service().embed_query("Aster Labs")
    flt = {"user_id": user_id, "chat_id": chat_id}
    deadline = time.time() + timeout
    while time.time() < deadline:
        vector = await search._vector_search(embedding, flt, 50, "chat_documents")
        keyword = await search._keyword_search("Aster Labs", embedding, flt, 50, "chat_documents")
        if len(vector) >= expected and keyword:
            return
        await asyncio.sleep(3)
    print("Warning: the search indexes were not fully ready; results may be incomplete.")


def summarise(mode: str, state: dict, result: dict) -> dict:
    if mode == "agentic":
        calls = [c["name"] for m in result.get("messages", []) if isinstance(m, AIMessage) for c in m.tool_calls]
        contexts = list(dict.fromkeys(c for e in result.get("evidence", []) if e.get("found") for c in e.get("contexts", [])))
        extra = {"tool_calls": calls}
    else:
        contexts = [d["chunk_text"] for d in result.get("retrieved_docs", [])]
        extra = {"tool_calls": None}
    sources = result.get("sources", [])
    return {
        "answer": result.get("answer", ""),
        "contexts": contexts,
        "source_files": sorted({s["source_file"] for s in sources}),
        "confidence": result.get("confidence"),
        "critic_verdict": result.get("final_verdict"),
        "scope": result.get("retrieval_scope"),
        **extra,
    }


async def run_case(graph, mode: str, case: dict, user_id: str, chat_id: str, files: list[str]) -> dict:
    question = case["question"]
    state = {
        "user_id": user_id, "chat_id": chat_id, "question": question,
        "chat_history": [{"role": "user", "content": question}],  # the app puts the new question last
        "uploaded_files": files, "new_image_ids": [], "retry_count": 0, "retrieved_docs": [], "sources": [],
    }
    for attempt in range(3):
        started = time.time()
        try:
            result = await graph.ainvoke(state)
            return {**case, **summarise(mode, state, result), "seconds": round(time.time() - started, 1), "error": None}
        except AppError as exc:
            error = exc.message
            if attempt < 2:
                print(f"    retrying in {RETRY_WAIT}s: {error[:80]}")
                await asyncio.sleep(RETRY_WAIT)
    return {**case, "answer": "", "contexts": [], "source_files": [], "tool_calls": [], "error": error}


async def main(mode: str, delay: float, keep: bool) -> Path:
    db = get_database()
    await ensure_search_indexes(db)
    user_id, chat_id = f"eval-{uuid.uuid4().hex[:8]}", f"eval-chat-{uuid.uuid4().hex[:8]}"
    try:
        files = await upload_corpus(db, user_id, chat_id)
        print(f"Uploaded {len(files)} files; waiting for the search indexes...")
        await wait_for_indexes(db, user_id, chat_id)

        graph = build_agent_graph() if mode == "agentic" else build_graph()
        cases = load_dataset()
        results = []
        for number, case in enumerate(cases, 1):
            row = await run_case(graph, mode, case, user_id, chat_id, files)
            results.append(row)
            print(f"[{number}/{len(cases)}] {case['id']}: {row['seconds'] if row['error'] is None else 'ERROR'}s "
                  f"tools={row['tool_calls']} scope={row.get('scope')}")
            if number < len(cases):
                await asyncio.sleep(delay)
    finally:
        if not keep:
            ids = [str(d["_id"]) async for d in db.documents.find({"chat_id": chat_id}, {"_id": 1})]
            await db.documents.delete_many({"chat_id": chat_id})
            await db.vector_documents.delete_many({"document_id": {"$in": ids}})
        await close_client()

    settings = get_settings()
    out = HERE / "results" / f"run-{mode}-{datetime.now():%Y%m%d-%H%M%S}.json"
    out.parent.mkdir(exist_ok=True)
    meta = {"mode": mode, "chat_model": settings.chat_model, "hybrid_search": settings.hybrid_search,
            "top_k": settings.top_k, "chunk_size": settings.chunk_size, "web_search": settings.web_search_enabled}
    out.write_text(json.dumps({"meta": meta, "cases": results}, indent=2, ensure_ascii=False))
    print("Saved", out)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["agentic", "classic"], default="agentic")
    parser.add_argument("--delay", type=float, default=20, help="seconds between questions (rate limits)")
    parser.add_argument("--keep", action="store_true", help="leave the uploaded corpus in the database")
    args = parser.parse_args()
    asyncio.run(main(args.mode, args.delay, args.keep))

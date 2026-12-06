"""Read-only tools the agent can call.

The model only chooses tool names and arguments. Who the user is comes from the graph
state, so the model cannot be talked into reading another user's files.
"""
from app.config import get_settings
from app.db.client import get_database
from app.services.embedding_service import get_embedding_service
from app.services.image_service import to_data_url
from app.services.llm_service import get_llm_service
from app.services.vector_search_service import VectorSearchService
from app.services.web_search_service import search_web

MAX_DOCUMENT_CHARS = 6000
MAX_SNIPPET_CHARS = 500


def _spec(name: str, description: str, **parameters: str) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {k: {"type": "string", "description": v} for k, v in parameters.items()},
                "required": list(parameters),
            },
        },
    }


def tool_specs() -> list[dict]:
    specs = [
        _spec("search_documents", "Search the uploaded documents. Try this first.", query="What to look for"),
        _spec("list_files", "List the names of the files the user can access."),
        _spec("read_document", "Read a whole file, for summaries.", file_name="Exact file name"),
        _spec(
            "look_at_image",
            "Look at an uploaded image to answer a question about it.",
            file_name="Exact image file name",
            question="What you want to know",
        ),
    ]
    if get_settings().web_search_enabled:
        specs.append(
            _spec(
                "web_search",
                "Search the public web. Use when the documents do not contain the answer.",
                query="A short search query. Never include private text from the user's documents.",
            )
        )
    return specs


def _accessible(state: dict) -> dict:
    """Documents in this chat, the user's other documents and global ones."""
    return {"user_id": {"$in": [state["user_id"], None]}}


async def _find_file(state: dict, file_name: str, projection: dict) -> dict | None:
    return await get_database().documents.find_one(
        {**_accessible(state), "file_name": file_name}, projection, sort=[("upload_time", -1)]
    )


def _evidence(
    text: str, sources: list | None = None, found: bool | None = None, contexts: list[str] | None = None
) -> dict:
    """found says whether the tool actually returned information (by default: it has sources).

    contexts are the separate pieces of text the answer can draw on (used by the evaluations).
    """
    return {
        "text": text,
        "sources": sources or [],
        "found": bool(sources) if found is None else found,
        "contexts": contexts if contexts is not None else [text],
    }


async def search_documents(state: dict, query: str) -> dict:
    embedding = await get_embedding_service().embed_query(query)
    chunks = await VectorSearchService(get_database()).search(
        embedding, user_id=state["user_id"], chat_id=state["chat_id"], scope="mixed", query_text=query
    )
    if not chunks:
        return _evidence("No matching documents.")
    text = "\n\n".join(f"[{c['source_file']}]\n{c['chunk_text']}" for c in chunks)
    sources = [
        {
            "source_file": c["source_file"],
            "chunk_id": c["chunk_id"],
            "score": c["similarity_score"],
            "chunk_text": c["chunk_text"][:300],
        }
        for c in chunks
    ]
    return _evidence(text, sources, contexts=[c["chunk_text"] for c in chunks])


async def list_files(state: dict) -> dict:
    cursor = get_database().documents.find(_accessible(state), {"file_name": 1, "chat_id": 1})
    names = [
        f"- {d['file_name']}" + (" (attached to this chat)" if d.get("chat_id") == state["chat_id"] else "")
        async for d in cursor
    ]
    # "There are no files" is a real answer too.
    return _evidence("Files:\n" + "\n".join(names) if names else "No files have been uploaded.", found=True)


async def read_document(state: dict, file_name: str) -> dict:
    doc = await _find_file(state, file_name, {"file_name": 1, "text_content": 1})
    if not doc:
        return _evidence(f"No file named {file_name!r}.")
    text = doc.get("text_content", "")
    note = "\n[Truncated: only the start of the file is shown.]" if len(text) > MAX_DOCUMENT_CHARS else ""
    shown = text[:MAX_DOCUMENT_CHARS]
    source = {"source_file": file_name, "chunk_id": str(doc["_id"]), "score": 1.0, "chunk_text": shown[:300]}
    return _evidence(f"[{file_name}]\n{shown}{note}", [source])


async def look_at_image(state: dict, file_name: str, question: str) -> dict:
    doc = await _find_file(state, file_name, {"image_data": 1})
    if not doc or not doc.get("image_data"):
        return _evidence(f"No image named {file_name!r}.")
    seen = await get_llm_service().generate(
        "Answer from what is visible in the image. Do not guess.", question, images=[to_data_url(doc["image_data"])]
    )
    source = {"source_file": file_name, "chunk_id": str(doc["_id"]), "score": 1.0, "chunk_text": seen[:300]}
    return _evidence(f"[Image {file_name}]\n{seen}", [source], contexts=[seen])


async def web_search(state: dict, query: str) -> dict:
    if not get_settings().web_search_enabled:
        return _evidence("Web search is turned off.")
    results = await search_web(query)
    if not results:
        return _evidence("The web search returned nothing.")
    text = "\n\n".join(f"[Web: {r['title']}] {r['url']}\n{r['snippet'][:MAX_SNIPPET_CHARS]}" for r in results)
    sources = [
        {"source_file": r["title"] or r["url"], "chunk_id": r["url"], "url": r["url"], "score": 0.0,
         "chunk_text": r["snippet"][:300]}
        for r in results
    ]
    return _evidence(text, sources, contexts=[r["snippet"] for r in results])


TOOLS = {f.__name__: f for f in (search_documents, list_files, read_document, look_at_image, web_search)}


async def run_tool(state: dict, name: str, args: dict) -> dict:
    tool = TOOLS.get(name)
    if not tool:
        return _evidence(f"Unknown tool {name!r}.")
    try:
        return await tool(state, **args)
    except TypeError:
        return _evidence(f"Wrong arguments for {name}.")
    except Exception as exc:
        return _evidence(f"{name} failed: {getattr(exc, 'message', 'unexpected error')}")

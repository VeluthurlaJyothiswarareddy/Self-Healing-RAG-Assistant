import logging

from app.langgraph.graph import run_rag_workflow, stream_rag_workflow
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService
from app.services.llm_service import get_llm_service
from app.utils.errors import AppError, NotFoundError

logger = logging.getLogger(__name__)


class MessageService:
    def __init__(self, db):
        self.db = db
        self.chat_service = ChatService(db)
        self.document_service = DocumentService(db)

    async def send_message(self, chat_id: str, user_id: str, content: str) -> dict:
        chat, initial_state = await self._prepare(chat_id, user_id, content)
        result = await run_rag_workflow(initial_state)
        reply = await self._save_reply(chat_id, result)
        await self._set_title(chat, content, reply["answer"])
        return reply

    async def stream_message(self, chat_id: str, user_id: str, content: str):
        """Yield (event, data) pairs while the answer is being generated."""
        try:
            chat, initial_state = await self._prepare(chat_id, user_id, content)
            result = {}
            async for event, data in stream_rag_workflow(initial_state):
                if event == "result":
                    result = data
                else:
                    yield event, data
            reply = await self._save_reply(chat_id, result)
        except AppError as exc:
            logger.warning("Streaming reply failed: %s", exc.message)
            yield "error", {"detail": exc.message}
            return
        except Exception:
            logger.exception("Streaming reply failed")
            yield "error", {"detail": "Internal server error"}
            return

        yield "done", reply
        try:
            await self._set_title(chat, content, reply["answer"])
        except Exception:
            logger.exception("Could not set chat title")

    async def _prepare(self, chat_id: str, user_id: str, content: str) -> tuple[dict, dict]:
        chat = await self.chat_service.get_chat(chat_id)
        if not chat or chat["user_id"] != user_id:
            raise NotFoundError("Chat not found")

        # Must be read before this question is saved.
        new_image_ids = await self.document_service.get_new_image_ids(chat_id)
        await self.chat_service.save_message(chat_id, "user", content)

        history = await self.chat_service.get_recent_messages(chat_id, limit=10)
        uploaded_files = await self.document_service.get_uploaded_filenames(chat_id)

        return chat, {
            "user_id": user_id,
            "chat_id": chat_id,
            "question": content,
            "chat_history": history,
            "uploaded_files": uploaded_files,
            "new_image_ids": new_image_ids,
            "retry_count": 0,
            "retrieved_docs": [],
            "sources": [],
        }

    async def _save_reply(self, chat_id: str, result: dict) -> dict:
        answer = result.get("answer", "I don't have enough information to answer this confidently.")
        sources = result.get("sources", [])
        confidence = float(result.get("confidence", 0))
        verdict = result.get("final_verdict") or result.get("critique", {}).get("verdict", "FAIL")
        scope = result.get("retrieval_scope", "none")

        await self.chat_service.save_message(
            chat_id,
            "assistant",
            answer,
            sources=sources,
            confidence=confidence,
        )

        return {
            "answer": answer,
            "sources": sources,
            "confidence": confidence,
            "critic_verdict": verdict,
            "retrieval_scope": scope,
        }

    async def _set_title(self, chat: dict, content: str, answer: str) -> None:
        messages = await self.chat_service.get_recent_messages(chat["id"], limit=2)
        if len(messages) <= 2 and chat.get("title") == "New Chat":
            llm = get_llm_service()
            title = await llm.generate(
                "Generate a short chat title (max 6 words) for this conversation. Return title only.",
                f"User: {content}\nAssistant: {answer[:200]}",
            )
            await self.chat_service.update_chat_title(chat["id"], title.strip().strip('"'))

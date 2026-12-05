import json
import logging
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.utils.errors import LLMError

logger = logging.getLogger(__name__)


class LLMService:
    def __init__(self):
        self.settings = get_settings()
        self._llm = ChatOpenAI(
            model=self.settings.chat_model,
            temperature=self.settings.chat_temperature,
            openai_api_key=self.settings.groq_api_key,
            openai_api_base=self.settings.groq_api_base,
        )
        self._vision_llm = ChatOpenAI(
            model=self.settings.vision_model,
            temperature=self.settings.chat_temperature,
            openai_api_key=self.settings.groq_api_key,
            openai_api_base=self.settings.groq_api_base,
        )

    async def generate(
        self, system_prompt: str, user_prompt: str, images: list[str] | None = None
    ) -> str:
        """Images are data URLs; when given, the vision model is used."""
        llm, content = self._llm, user_prompt
        if images:
            llm = self._vision_llm
            content = [{"type": "text", "text": user_prompt}] + [
                {"type": "image_url", "image_url": {"url": url}} for url in images
            ]
        try:
            response = await llm.ainvoke(
                [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=content),
                ]
            )
            return response.content.strip()
        except Exception as exc:
            logger.exception("LLM generation failed")
            raise LLMError(str(exc)) from exc

    async def chat(self, messages: list, tools: list[dict] | None = None):
        """One chat turn. The reply may contain tool calls instead of text."""
        llm = self._llm.bind_tools(tools) if tools else self._llm
        try:
            return await llm.ainvoke(messages)
        except Exception as exc:
            logger.exception("LLM generation failed")
            raise LLMError(str(exc)) from exc

    async def generate_json(
        self, system_prompt: str, user_prompt: str, images: list[str] | None = None
    ) -> dict[str, Any]:
        text = await self.generate(
            system_prompt + "\nRespond with valid JSON only. No markdown fences.",
            user_prompt,
            images=images,
        )
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text[:-3]
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMError("Failed to parse LLM JSON response") from exc


_llm_service: LLMService | None = None


def get_llm_service() -> LLMService:
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service

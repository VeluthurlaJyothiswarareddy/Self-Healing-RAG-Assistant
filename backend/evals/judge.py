"""The judge model shared by RAGAS and DeepEval.

It is deliberately a different model family from the one that writes the answers
(gpt-oss), because a model tends to rate its own style generously.

EVAL_JUDGE_PROVIDER=groq (default, free, but limited to 8,000 tokens a minute so scoring is slow)
EVAL_JUDGE_PROVIDER=openrouter (fast, needs OpenRouter credit; default model anthropic/claude-haiku-5.5)
EVAL_JUDGE_MODEL overrides the model for either provider.
"""
import json
import os

# Must be set before deepeval is imported: no usage data is sent anywhere.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.models import DeepEvalBaseLLM
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.config import get_settings

PROVIDER = os.getenv("EVAL_JUDGE_PROVIDER", "groq").lower()
DEFAULT_MODELS = {"groq": "qwen/qwen3.8-27b", "openrouter": "anthropic/claude-haiku-5.5"}
JUDGE_MODEL = os.getenv("EVAL_JUDGE_MODEL", DEFAULT_MODELS[PROVIDER])
MAX_JUDGE_TOKENS = 2000  # a cap also stops a request being refused for "too many possible tokens"


def judge_chat_model() -> ChatOpenAI:
    settings = get_settings()
    key, base = (
        (settings.groq_api_key, settings.groq_api_base)
        if PROVIDER == "groq"
        else (settings.openrouter_api_key, settings.openrouter_api_base)
    )
    return ChatOpenAI(
        model=JUDGE_MODEL,
        temperature=0,
        openai_api_key=key,
        openai_api_base=base,
        max_tokens=MAX_JUDGE_TOKENS,
        max_retries=8,
        timeout=180,
    )


def judge_embeddings() -> OpenAIEmbeddings:
    """The same embedding model as the app, used by RAGAS answer relevancy."""
    settings = get_settings()
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        openai_api_key=settings.openrouter_api_key,
        openai_api_base=settings.openrouter_api_base,
        dimensions=settings.embedding_dimensions,
    )


class OpenRouterJudge(DeepEvalBaseLLM):
    """Lets DeepEval use the judge model above instead of its OpenAI default."""

    def __init__(self):
        self.model = judge_chat_model()

    def load_model(self):
        return self.model

    def get_model_name(self) -> str:
        return JUDGE_MODEL

    def generate(self, prompt: str, schema=None):
        if schema is None:
            return self.model.invoke(prompt).content
        try:
            return self.model.with_structured_output(schema, method="function_calling").invoke(prompt)
        except Exception:
            text = self.model.invoke(prompt + "\nReply with JSON only.").content
            start, end = text.find("{"), text.rfind("}") + 1
            return schema(**json.loads(text[start:end]))

    async def a_generate(self, prompt: str, schema=None):
        return self.generate(prompt, schema)

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

# Always load .env from backend/ root, regardless of where uvicorn is started.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    mongodb_uri: str = "mongodb://localhost:27017"
    database_name: str = "self_healing_rag"

    groq_api_key: str = ""
    groq_api_base: str = "https://api.groq.com/openai/v1"

    openrouter_api_key: str = ""
    openrouter_api_base: str = "https://openrouter.ai/api/v1"

    embedding_model: str = "openai/text-embedding-3-small"
    embedding_dimensions: int = 1536

    chat_model: str = "openai/gpt-oss-120b"
    chat_temperature: float = 0.0
    vision_model: str = "qwen/qwen3.8-27b"
    max_images_per_question: int = 3

    max_retries: int = 3
    top_k: int = 5
    chunk_size: int = 1000
    chunk_overlap: int = 200
    max_upload_mb: int = 20
    vector_index_name: str = "vector_index"
    hybrid_search: bool = True
    keyword_index_name: str = "keyword_index"

    rag_mode: str = "agentic"  # "agentic" or "classic"
    agent_max_tool_calls: int = 5
    agent_max_retries: int = 1
    web_search_enabled: bool = True
    web_search_results: int = 4
    tavily_api_key: str = ""  # optional; DuckDuckGo is used without it

    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    admin_key: str = "admin-secret"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

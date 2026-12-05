"""Shared fixtures. No test talks to the real MongoDB, Groq or OpenRouter."""
import os

# Set before the app is imported. Environment variables override backend/.env.
os.environ.update(
    MONGODB_URI="mongodb://invalid.test:27017",
    DATABASE_NAME="unit_tests",
    GROQ_API_KEY="test-key",
    OPENROUTER_API_KEY="test-key",
    MAX_RETRIES="3",
    RAG_MODE="agentic",
    AGENT_MAX_TOOL_CALLS="5",
    AGENT_MAX_RETRIES="1",
    WEB_SEARCH_ENABLED="true",
    TAVILY_API_KEY="",
    TOP_K="5",
    CHUNK_SIZE="1000",
    CHUNK_OVERLAP="200",
    MAX_UPLOAD_MB="20",
    MAX_IMAGES_PER_QUESTION="3",
)

import io
from unittest.mock import AsyncMock

import pytest
from mongomock_motor import AsyncMongoMockClient
from PIL import Image


@pytest.fixture
def db():
    """A fresh in-memory database for each test."""
    return AsyncMongoMockClient()["unit_tests"]


@pytest.fixture
def fake_llm():
    llm = AsyncMock()
    llm.generate.return_value = "a generated answer"
    llm.generate_json.return_value = {}
    return llm


@pytest.fixture
def make_image():
    def _make(size=(100, 50), fmt="PNG", color=(255, 0, 0, 255)):
        buffer = io.BytesIO()
        image = Image.new("RGBA", size, color)
        if fmt == "JPEG":
            image = image.convert("RGB")
        image.save(buffer, fmt)
        return buffer.getvalue()

    return _make

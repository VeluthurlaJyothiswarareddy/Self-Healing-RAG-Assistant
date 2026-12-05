from unittest.mock import AsyncMock

import pytest
from langchain_core.messages import AIMessage

from app.agentic import graph as agent_graph
from app.agentic import tools as agent_tools
from app.services import web_search_service
from app.utils.errors import LLMError

WEB = [{"title": "Virat Kohli", "url": "https://example.org/vk", "snippet": "Indian cricketer"}]


def call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"id-{name}"}])


@pytest.fixture
def llm(monkeypatch, fake_llm, db):
    monkeypatch.setattr(agent_graph, "get_llm_service", lambda: fake_llm)
    monkeypatch.setattr(agent_tools, "get_database", lambda: db)
    monkeypatch.setattr(agent_tools, "search_web", AsyncMock(return_value=WEB))
    return fake_llm


async def run(question, **extra):
    state = {"user_id": "u1", "chat_id": "c1", "question": question, "chat_history": [], **extra}
    return await agent_graph.build_agent_graph().ainvoke(state)


async def test_agent_uses_the_web_and_returns_linked_sources(llm):
    llm.chat.side_effect = [call("web_search", query="Virat Kohli"), AIMessage(content="A cricketer.")]
    llm.generate_json.return_value = {"verdict": "PASS", "confidence": 90}
    result = await run("tell me about virat kohli")
    assert result["answer"] == "A cricketer."
    assert result["sources"][0]["url"] == "https://example.org/vk"
    assert result["retrieval_scope"] == "web"


async def test_web_search_is_forced_if_the_model_answers_without_evidence(llm):
    llm.chat.side_effect = [AIMessage(content="I don't know."), AIMessage(content="A cricketer.")]
    llm.generate_json.return_value = {"verdict": "PASS", "confidence": 80}
    result = await run("tell me about virat kohli")
    agent_tools.search_web.assert_awaited_once_with("tell me about virat kohli")
    assert result["answer"] == "A cricketer."


async def test_an_unverified_answer_is_shown_with_a_warning(llm):
    llm.chat.side_effect = [AIMessage(content="draft 1"), AIMessage(content="draft 2"), AIMessage(content="draft 3")]
    llm.generate_json.return_value = {"verdict": "FAIL", "confidence": 30, "reason": "weak"}
    result = await run("an obscure question")
    assert result["answer"] == agent_graph.UNVERIFIED_NOTE + "draft 3"
    assert llm.chat.await_count == 3  # first try, after web search, one retry


async def test_small_talk_needs_no_tools_or_critic(llm):
    llm.chat.side_effect = [AIMessage(content="Hey!")]
    result = await run("hey")
    assert (result["answer"], result["sources"], result["confidence"]) == ("Hey!", [], 100.0)
    llm.generate_json.assert_not_called()


async def test_tool_calls_are_capped(llm):
    # A new message each time, as a real model returns.
    llm.chat.side_effect = lambda *args, **kwargs: call("list_files")
    llm.generate.return_value = "final from evidence"
    llm.generate_json.return_value = {"verdict": "PASS", "confidence": 70}
    result = await run("what files are there?")
    assert result["tool_calls"] == 5
    assert result["answer"] == "final from evidence"


async def test_a_broken_tool_call_still_produces_an_answer(llm):
    llm.chat.side_effect = LLMError("tool_use_failed")
    llm.generate.return_value = "fallback"
    llm.generate_json.return_value = {"verdict": "PASS", "confidence": 60}
    assert (await run("question"))["answer"] == "fallback"


async def test_tools_cannot_read_another_users_files(llm, db):
    await db.documents.insert_many([
        {"user_id": "u1", "chat_id": "c1", "file_name": "mine.txt", "text_content": "my text"},
        {"user_id": "u2", "chat_id": "c9", "file_name": "theirs.txt", "text_content": "secret"},
        {"user_id": None, "chat_id": None, "file_name": "global.txt", "text_content": "handbook"},
    ])
    state = {"user_id": "u1", "chat_id": "c1"}
    listing = (await agent_tools.run_tool(state, "list_files", {}))["text"]
    assert "mine.txt" in listing and "global.txt" in listing and "theirs.txt" not in listing
    read = await agent_tools.run_tool(state, "read_document", {"file_name": "theirs.txt"})
    assert "secret" not in read["text"]
    # The model cannot override who the user is.
    forged = await agent_tools.run_tool(state, "list_files", {"user_id": "u2"})
    assert "theirs.txt" not in forged["text"]


async def test_search_is_retried_once(monkeypatch):
    attempts = []

    def flaky(query, limit):
        attempts.append(query)
        if len(attempts) == 1:
            raise RuntimeError("No results found.")
        return WEB

    monkeypatch.setattr(web_search_service, "_duckduckgo", flaky)
    assert await web_search_service.search_web("q") == WEB


async def test_search_returns_nothing_instead_of_raising_when_not_installed(monkeypatch):
    def missing(query, limit):
        raise ModuleNotFoundError("No module named 'ddgs'")

    monkeypatch.setattr(web_search_service, "_duckduckgo", missing)
    assert await web_search_service.search_web("q") == []


async def test_a_rejected_answer_never_shows_high_confidence(llm):
    llm.chat.side_effect = lambda *args, **kwargs: AIMessage(content="shaky")
    llm.generate_json.return_value = {"verdict": "FAIL", "confidence": 95}
    result = await run("an obscure question")
    assert result["sources"] and result["confidence"] == 40.0


async def test_empty_searches_never_produce_a_verified_answer(llm, monkeypatch):
    # Regression: "I have no evidence" was shown with 95% confidence.
    monkeypatch.setattr(agent_tools, "search_web", AsyncMock(return_value=[]))
    llm.chat.side_effect = lambda *args, **kwargs: AIMessage(content="I have no evidence.")
    llm.generate.return_value = "MS Dhoni is a former Indian cricket captain."
    llm.generate_json.return_value = {"verdict": "PASS", "confidence": 95}
    result = await run("Who is MS Dhoni?")
    assert result["answer"] == agent_graph.OFFLINE_NOTE + "MS Dhoni is a former Indian cricket captain."
    assert result["confidence"] == 0.0
    llm.generate_json.assert_not_called()


@pytest.mark.parametrize("text, expected", [("hey bro", True), ("Hello there!", True), ("hey who is dhoni", False)])
def test_small_talk_detection(text, expected):
    assert agent_graph.is_small_talk(text) is expected

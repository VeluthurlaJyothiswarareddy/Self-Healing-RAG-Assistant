import pytest

from app.langgraph.nodes import answer_generator, context_grader, critic, intent_router
from app.langgraph.nodes.final_decision import final_decision_node
from app.langgraph.prompts import INSUFFICIENT_MESSAGE

TEXT_CHUNK = {
    "chunk_id": "c1",
    "document_id": "d1",
    "source_file": "facts.txt",
    "chunk_text": "x" * 900 + " END-OF-CHUNK",
    "similarity_score": 0.9,
    "metadata": {"file_type": "txt"},
}
IMAGE_CHUNK = {**TEXT_CHUNK, "source_file": "photo.png", "metadata": {"file_type": "png"}}


@pytest.fixture(autouse=True)
def use_fake_llm(monkeypatch, fake_llm):
    for module in (answer_generator, context_grader, critic, intent_router):
        monkeypatch.setattr(module, "get_llm_service", lambda: fake_llm)


@pytest.mark.parametrize("greeting", ["hi", "Hello", "thanks!", "good morning"])
async def test_greetings_skip_retrieval_without_calling_the_model(greeting, fake_llm):
    result = await intent_router.intent_router_node({"question": greeting})
    assert result["conversational"] is True
    assert result["retrieval_scope"] == "none"
    fake_llm.generate_json.assert_not_called()


async def test_question_with_uploads_searches_this_chat(fake_llm):
    state = {"question": "What is the budget?", "uploaded_files": ["facts.txt"]}
    result = await intent_router.intent_router_node(state)
    assert result["retrieval_scope"] == "chat_documents"
    assert result["retrieval_queries"] == ["What is the budget?"]
    fake_llm.generate_json.assert_not_called()


async def test_without_uploads_the_model_chooses_the_scope(fake_llm):
    fake_llm.generate_json.return_value = {"retrieval_scope": "global_documents", "retrieval_queries": "policy"}
    result = await intent_router.intent_router_node({"question": "What is the leave policy?"})
    assert result["retrieval_scope"] == "global_documents"
    assert result["retrieval_queries"] == ["policy"]


async def test_no_documents_gives_the_insufficient_message(fake_llm):
    result = await answer_generator.answer_generator_node({"question": "q", "retrieved_docs": []})
    assert result == {"answer": INSUFFICIENT_MESSAGE, "sources": [], "confidence": 0.0}
    fake_llm.generate.assert_not_called()


async def test_answer_lists_its_sources():
    state = {"question": "q", "retrieved_docs": [TEXT_CHUNK]}
    result = await answer_generator.answer_generator_node(state)
    assert result["answer"] == "a generated answer"
    assert result["sources"][0]["source_file"] == "facts.txt"
    assert len(result["sources"][0]["chunk_text"]) == 300


async def test_critic_sees_the_whole_chunk(fake_llm):
    # Regression: the critic used to see 500 characters and reject correct answers.
    fake_llm.generate_json.return_value = {"verdict": "pass", "confidence": "88"}
    state = {"question": "q", "answer": "a", "retrieved_docs": [TEXT_CHUNK]}
    result = await critic.critic_node(state)
    assert "END-OF-CHUNK" in fake_llm.generate_json.call_args.args[1]
    assert result["final_verdict"] == "PASS"
    assert result["confidence"] == 88.0


async def test_critic_fails_an_insufficient_answer_without_calling_the_model(fake_llm):
    state = {"question": "q", "answer": INSUFFICIENT_MESSAGE, "retrieved_docs": [TEXT_CHUNK]}
    result = await critic.critic_node(state)
    assert result["final_verdict"] == "FAIL"
    fake_llm.generate_json.assert_not_called()


async def test_grader_accepts_image_context_without_calling_the_model(fake_llm):
    state = {"question": "q", "retrieved_docs": [IMAGE_CHUNK]}
    assert await context_grader.context_grader_node(state) == {"good_context": True}
    fake_llm.generate_json.assert_not_called()


async def test_final_decision_gives_up_after_max_retries():
    result = await final_decision_node({"final_verdict": "FAIL", "retry_count": 3})
    assert result["answer"] == INSUFFICIENT_MESSAGE
    assert result["sources"] == []


async def test_final_decision_keeps_a_passing_answer():
    assert await final_decision_node({"final_verdict": "PASS", "retry_count": 3}) == {}

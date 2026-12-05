import pytest

from app.langgraph.edges import (
    route_after_context_grader,
    route_after_critic,
    route_after_final_decision,
    route_after_intent,
)


@pytest.mark.parametrize(
    "state, expected",
    [
        ({"conversational": True}, "answer_generator"),
        ({"retrieval_scope": "none"}, "answer_generator"),
        ({"retrieval_scope": "chat_documents"}, "retriever"),
    ],
)
def test_route_after_intent(state, expected):
    assert route_after_intent(state) == expected


@pytest.mark.parametrize(
    "good_context, expected",
    [(True, "answer_generator"), (False, "query_rewriter")],
)
def test_route_after_context_grader(good_context, expected):
    state = {"retrieval_scope": "chat_documents", "good_context": good_context}
    assert route_after_context_grader(state) == expected


@pytest.mark.parametrize(
    "verdict, retries, expected",
    [
        ("PASS", 0, "final_decision"),
        ("FAIL", 0, "query_rewriter"),
        ("FAIL", 2, "query_rewriter"),
        ("FAIL", 3, "final_decision"),  # retry limit reached
    ],
)
def test_route_after_critic(verdict, retries, expected):
    assert route_after_critic({"final_verdict": verdict, "retry_count": retries}) == expected


@pytest.mark.parametrize(
    "verdict, retries, expected",
    [("PASS", 0, "end"), ("FAIL", 3, "end"), ("FAIL", 1, "query_rewriter")],
)
def test_route_after_final_decision(verdict, retries, expected):
    assert route_after_final_decision({"final_verdict": verdict, "retry_count": retries}) == expected

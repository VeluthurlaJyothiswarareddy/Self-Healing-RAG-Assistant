from langgraph.graph import END, StateGraph

from app.agentic.graph import build_agent_graph
from app.config import get_settings
from app.langgraph.edges import (
    route_after_context_grader,
    route_after_critic,
    route_after_final_decision,
    route_after_intent,
)
from app.langgraph.nodes.answer_generator import answer_generator_node
from app.langgraph.nodes.context_grader import context_grader_node
from app.langgraph.nodes.critic import critic_node
from app.langgraph.nodes.final_decision import final_decision_node
from app.langgraph.nodes.intent_router import intent_router_node
from app.langgraph.nodes.query_rewriter import query_rewriter_node
from app.langgraph.nodes.re_retriever import re_retriever_node
from app.langgraph.nodes.regenerator import regenerator_node
from app.langgraph.nodes.retriever import retriever_node
from app.langgraph.state import GraphState


def build_graph():
    graph = StateGraph(GraphState)

    graph.add_node("intent_router", intent_router_node)
    graph.add_node("retriever", retriever_node)
    graph.add_node("context_grader", context_grader_node)
    graph.add_node("answer_generator", answer_generator_node)
    graph.add_node("critic", critic_node)
    graph.add_node("query_rewriter", query_rewriter_node)
    graph.add_node("re_retriever", re_retriever_node)
    graph.add_node("regenerator", regenerator_node)
    graph.add_node("final_decision", final_decision_node)

    graph.set_entry_point("intent_router")

    graph.add_conditional_edges(
        "intent_router",
        route_after_intent,
        {
            "retriever": "retriever",
            "answer_generator": "answer_generator",
        },
    )

    graph.add_edge("retriever", "context_grader")

    graph.add_conditional_edges(
        "context_grader",
        route_after_context_grader,
        {
            "answer_generator": "answer_generator",
            "query_rewriter": "query_rewriter",
        },
    )

    graph.add_edge("answer_generator", "critic")

    graph.add_conditional_edges(
        "critic",
        route_after_critic,
        {
            "final_decision": "final_decision",
            "query_rewriter": "query_rewriter",
        },
    )

    graph.add_edge("query_rewriter", "re_retriever")
    graph.add_edge("re_retriever", "regenerator")
    graph.add_edge("regenerator", "critic")

    graph.add_conditional_edges(
        "final_decision",
        route_after_final_decision,
        {
            "end": END,
            "query_rewriter": "query_rewriter",
        },
    )

    return graph.compile()


_graphs: dict = {}


def get_rag_graph():
    mode = "classic" if get_settings().rag_mode.lower() == "classic" else "agentic"
    if mode not in _graphs:
        _graphs[mode] = build_graph() if mode == "classic" else build_agent_graph()
    return _graphs[mode]


async def run_rag_workflow(initial_state: dict) -> dict:
    graph = get_rag_graph()
    result = await graph.ainvoke(initial_state)
    return result


# Nodes whose LLM output is the answer shown to the user.
ANSWER_NODES = {"answer_generator", "regenerator", "agent"}


async def stream_rag_workflow(initial_state: dict):
    """Yield (event, data) pairs: "status", "reset", "token" and finally "result"."""
    graph = get_rag_graph()
    async for event in graph.astream_events(initial_state, version="v2"):
        kind = event["event"]
        node = event.get("metadata", {}).get("langgraph_node")

        if kind == "on_chain_start" and event["name"] == node and node != "__start__":
            if node in ANSWER_NODES:
                # A new draft is starting; any earlier one was rejected.
                yield "reset", {}
            yield "status", {"node": node}
        elif kind == "on_chain_end" and event["name"] == node == "agent":
            output = event["data"].get("output") or {}
            reply = (output.get("messages") or [None])[-1]
            for call in getattr(reply, "tool_calls", None) or []:
                yield "status", {"node": f"tool:{call['name']}"}
        elif kind == "on_chat_model_stream" and node in ANSWER_NODES:
            text = event["data"]["chunk"].content
            if text:
                yield "token", {"text": text}
        elif kind == "on_chain_end" and not event.get("parent_ids"):
            yield "result", event["data"]["output"]

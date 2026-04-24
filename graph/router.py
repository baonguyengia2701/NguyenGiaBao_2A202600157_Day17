"""
LangGraph Router — Graph builder & routing logic.

Defines the LangGraph flow:
  retrieve_memory → build_prompt → generate_response → save_memory → END
"""

from __future__ import annotations

from langgraph.graph import StateGraph, END

from graph.state import MemoryState
from graph.nodes import (
    retrieve_memory,
    build_prompt,
    generate_response,
    save_memory,
)


def build_graph() -> StateGraph:
    """
    Build và compile LangGraph cho Multi-Memory Agent.
    
    Flow:
    ┌─────────────────┐
    │ retrieve_memory  │  ← Gom memory từ 4 backends
    └────────┬────────┘
             │
    ┌────────▼────────┐
    │  build_prompt    │  ← Inject memory vào prompt (4 sections)
    └────────┬────────┘
             │
    ┌────────▼────────┐
    │ generate_response│  ← Gọi LLM
    └────────┬────────┘
             │
    ┌────────▼────────┐
    │  save_memory     │  ← Extract & save facts + episodes
    └────────┬────────┘
             │
           [END]
    """
    # Build graph
    graph = StateGraph(MemoryState)

    # Add nodes
    graph.add_node("retrieve_memory", retrieve_memory)
    graph.add_node("build_prompt", build_prompt)
    graph.add_node("generate_response", generate_response)
    graph.add_node("save_memory", save_memory)

    # Define edges (linear flow)
    graph.set_entry_point("retrieve_memory")
    graph.add_edge("retrieve_memory", "build_prompt")
    graph.add_edge("build_prompt", "generate_response")
    graph.add_edge("generate_response", "save_memory")
    graph.add_edge("save_memory", END)

    # Compile
    compiled = graph.compile()
    return compiled


def get_graph_description() -> str:
    """Trả về mô tả text flow cho demo/documentation."""
    return """
    Multi-Memory Agent — LangGraph Flow
    ====================================
    
    1. [retrieve_memory]
       → Đọc từ 4 backends: short-term, profile, episodic, semantic
       → Gom tất cả vào MemoryState
    
    2. [build_prompt]  
       → Inject memory vào system prompt với 4 sections rõ ràng
       → Áp dụng token budget trimming
    
    3. [generate_response]
       → Gọi LLM (GPT-4o-mini) với augmented prompt
       → Update short-term memory
    
    4. [save_memory]
       → LLM extract facts từ conversation
       → Update profile (conflict resolution: recency wins)
       → Save episode nếu có task outcome
    
    → END
    """

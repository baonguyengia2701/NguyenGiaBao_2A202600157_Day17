"""
MemoryState — TypedDict cho LangGraph state.

Đây là cấu trúc state trung tâm mà tất cả nodes đọc/ghi.
"""

from __future__ import annotations
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages


class MemoryState(TypedDict):
    """State dict truyền qua các nodes trong LangGraph."""

    # ── Input ────────────────────────────────────────────────────
    user_input: str                         # Current user message

    # ── Conversation ─────────────────────────────────────────────
    messages: Annotated[list, add_messages]  # Full message history (LangGraph managed)

    # ── Memory Sections (populated by retrieve_memory node) ─────
    user_profile: dict                       # From long-term profile memory
    episodes: list[dict]                     # From episodic memory
    semantic_hits: list[str]                 # From semantic memory search
    recent_messages: list[dict]              # From short-term memory

    # ── Control ──────────────────────────────────────────────────
    memory_budget: int                       # Max tokens for memory injection
    augmented_prompt: str                    # Prompt sau khi inject memory

    # ── Output ───────────────────────────────────────────────────
    response: str                            # Agent response

"""
Graph Nodes — Các node trong LangGraph pipeline.

Flow: retrieve_memory → build_prompt → generate_response → save_memory
"""

from __future__ import annotations

import json
import os
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from graph.state import MemoryState
from prompts.system_prompt import SYSTEM_PROMPT_TEMPLATE, FACT_EXTRACTION_PROMPT
from utils.token_budget import trim_memory_sections
from utils.conflict_resolver import ConflictResolver

# ── Shared memory instances (injected from main.py) ─────────────
_short_term = None
_profile = None
_episodic = None
_semantic = None
_llm = None


def init_nodes(short_term, profile, episodic, semantic, llm=None):
    """Initialize shared memory instances và LLM cho các nodes."""
    global _short_term, _profile, _episodic, _semantic, _llm
    _short_term = short_term
    _profile = profile
    _episodic = episodic
    _semantic = semantic
    _llm = llm or ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.7,
        api_key=os.getenv("OPENAI_API_KEY"),
    )


# ── Node 1: Retrieve Memory ─────────────────────────────────────

def retrieve_memory(state: MemoryState) -> dict:
    """
    Gom memory từ tất cả 4 backends vào state.
    
    - Short-term: recent messages
    - Long-term profile: user facts
    - Episodic: past episodes
    - Semantic: relevant knowledge chunks
    """
    user_input = state.get("user_input", "")

    return {
        "user_profile": _profile.retrieve(),
        "episodes": _episodic.retrieve_recent(5),
        "semantic_hits": _semantic.retrieve(user_input, top_k=3) if user_input else [],
        "recent_messages": _short_term.retrieve(),
        "memory_budget": state.get("memory_budget", 3000),
    }


# ── Node 2: Build Prompt ────────────────────────────────────────

def build_prompt(state: MemoryState) -> dict:
    """
    Inject memory vào prompt với 4 sections rõ ràng.
    Áp dụng token budget trimming.
    """
    # Convert memory data thành text
    profile_text = _profile.retrieve_text()
    episodes_text = _episodic.retrieve_text(5)
    recent_text = _short_term.retrieve_text()

    semantic_hits = state.get("semantic_hits", [])
    if semantic_hits:
        semantic_text = "\n".join(f"- {hit}" for hit in semantic_hits)
    else:
        semantic_text = "No relevant semantic knowledge found."

    # Trim theo token budget
    budget = state.get("memory_budget", 3000)
    trimmed = trim_memory_sections(
        profile_text=profile_text,
        episodes_text=episodes_text,
        semantic_text=semantic_text,
        recent_text=recent_text,
        total_budget=budget,
    )

    # Build augmented prompt
    augmented = SYSTEM_PROMPT_TEMPLATE.format(
        user_profile=trimmed["user_profile"],
        episodes=trimmed["episodes"],
        semantic_hits=trimmed["semantic_hits"],
        recent_messages=trimmed["recent_messages"],
    )

    return {"augmented_prompt": augmented}


# ── Node 3: Generate Response ───────────────────────────────────

def generate_response(state: MemoryState) -> dict:
    """Gọi LLM với augmented prompt (đã inject memory)."""
    augmented_prompt = state.get("augmented_prompt", "")
    user_input = state.get("user_input", "")

    messages = [
        SystemMessage(content=augmented_prompt),
        HumanMessage(content=user_input),
    ]

    response = _llm.invoke(messages)

    # Update short-term memory
    _short_term.add("user", user_input)
    _short_term.add("assistant", response.content)

    return {
        "response": response.content,
        "messages": [
            HumanMessage(content=user_input),
            response,
        ],
    }


# ── Node 4: Save Memory ────────────────────────────────────────

def save_memory(state: MemoryState) -> dict:
    """
    Trích xuất facts & episodes từ conversation rồi lưu.
    
    - Dùng LLM để extract facts (có error handling)
    - Update profile với conflict resolution
    - Save episode nếu có task outcome
    """
    user_input = state.get("user_input", "")
    response = state.get("response", "")

    # Build conversation text for extraction
    conversation = f"User: {user_input}\nAssistant: {response}"

    try:
        # Gọi LLM để extract facts
        extraction = _llm.invoke(
            FACT_EXTRACTION_PROMPT.format(conversation=conversation)
        )
        raw = extraction.content.strip()

        # Parse JSON — xử lý trường hợp LLM trả markdown code block
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        extracted = json.loads(raw)

    except (json.JSONDecodeError, Exception) as e:
        # Fallback: không extract được thì skip
        print(f"[save_memory] Extraction failed: {e}")
        return {}

    # Update profile facts (với conflict handling)
    facts = extracted.get("facts", [])
    if facts:
        resolver = ConflictResolver()

        # Detect & log conflicts
        conflicts = resolver.detect_conflicts(_profile.retrieve(), facts)
        if conflicts:
            print(f"[save_memory] Conflicts detected: {conflicts}")

        # Apply updates (recency wins)
        _profile.update_facts(facts)
        print(f"[save_memory] Updated {len(facts)} profile facts")

    # Save episode nếu cần
    episode_info = extracted.get("episode", {})
    if episode_info.get("should_save"):
        ep = _episodic.add_episode(
            summary=episode_info.get("summary", ""),
            outcome=episode_info.get("outcome", ""),
            context={"user_input": user_input},
        )
        print(f"[save_memory] Saved episode #{ep['id']}")

    return {}

"""
Token Budget — Token counting & trimming.

Uses tiktoken when available, falls back to word-count estimation.
Trim memory sections to fit within context window.
"""

from __future__ import annotations

# Try to use tiktoken, fallback to word count
_encoder = None

def _get_encoder():
    global _encoder
    if _encoder is not None:
        return _encoder
    try:
        import tiktoken
        _encoder = tiktoken.encoding_for_model("gpt-4o-mini")
        return _encoder
    except Exception:
        try:
            import tiktoken
            _encoder = tiktoken.get_encoding("cl100k_base")
            return _encoder
        except Exception:
            return None


def count_tokens(text: str, model: str = "gpt-4o-mini") -> int:
    """Count tokens. Uses tiktoken if available, else estimates ~0.75 tokens per word."""
    enc = _get_encoder()
    if enc is not None:
        try:
            return len(enc.encode(text))
        except Exception:
            pass
    # Fallback: estimate tokens from word count (avg ~1.3 tokens per word for English)
    return int(len(text.split()) * 1.3)


def trim_text_to_budget(text: str, max_tokens: int, model: str = "gpt-4o-mini") -> str:
    """Trim text to not exceed max_tokens."""
    enc = _get_encoder()
    if enc is not None:
        try:
            tokens = enc.encode(text)
            if len(tokens) <= max_tokens:
                return text
            return enc.decode(tokens[:max_tokens]) + "\n... [trimmed]"
        except Exception:
            pass
    
    # Fallback: estimate by words
    words = text.split()
    estimated_word_limit = int(max_tokens / 1.3)
    if len(words) <= estimated_word_limit:
        return text
    return " ".join(words[:estimated_word_limit]) + "\n... [trimmed]"


def trim_memory_sections(
    profile_text: str,
    episodes_text: str,
    semantic_text: str,
    recent_text: str,
    total_budget: int = 3000,
    model: str = "gpt-4o-mini",
) -> dict[str, str]:
    """
    Trim memory sections to fit token budget.
    
    Priority (high -> low):
    1. Profile (most important, usually small)
    2. Recent conversation (latest context)
    3. Episodic (past experiences)
    4. Semantic (supplementary knowledge)
    """
    sections = {
        "profile": profile_text,
        "recent": recent_text,
        "episodes": episodes_text,
        "semantic": semantic_text,
    }

    # Budget allocation by priority
    budgets = {
        "profile": int(total_budget * 0.15),   # 15%
        "recent": int(total_budget * 0.35),     # 35%
        "episodes": int(total_budget * 0.25),   # 25%
        "semantic": int(total_budget * 0.25),   # 25%
    }

    trimmed = {}
    remaining = total_budget

    for key in ["profile", "recent", "episodes", "semantic"]:
        text = sections[key]
        tokens_used = count_tokens(text, model)

        if tokens_used <= budgets[key]:
            trimmed[key] = text
            remaining -= tokens_used
        else:
            available = min(budgets[key], remaining)
            trimmed[key] = trim_text_to_budget(text, available, model)
            remaining -= min(tokens_used, available)

    return {
        "user_profile": trimmed["profile"],
        "recent_messages": trimmed["recent"],
        "episodes": trimmed["episodes"],
        "semantic_hits": trimmed["semantic"],
    }

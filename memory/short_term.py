"""
Short-term Memory — Sliding Window / Conversation Buffer.

Backend: In-memory list with sliding window.
Role: Giữ N messages gần nhất trong conversation hiện tại.
"""

from __future__ import annotations
from datetime import datetime


class ShortTermMemory:
    """Sliding window giữ lại max_turns cặp (user + assistant) messages gần nhất."""

    def __init__(self, max_turns: int = 10):
        self.max_turns = max_turns
        self.messages: list[dict] = []

    def add(self, role: str, content: str) -> None:
        """Thêm message mới vào buffer."""
        self.messages.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })
        # Trim: giữ tối đa max_turns * 2 messages (mỗi turn = user + assistant)
        max_messages = self.max_turns * 2
        if len(self.messages) > max_messages:
            self.messages = self.messages[-max_messages:]

    def retrieve(self) -> list[dict]:
        """Trả về tất cả messages trong window hiện tại."""
        return [{"role": m["role"], "content": m["content"]} for m in self.messages]

    def retrieve_text(self) -> str:
        """Trả về messages dạng text để inject vào prompt."""
        if not self.messages:
            return "No recent conversation."
        lines = []
        for m in self.messages:
            prefix = "User" if m["role"] == "user" else "Assistant"
            lines.append(f"{prefix}: {m['content']}")
        return "\n".join(lines)

    def get_last_n(self, n: int = 5) -> list[dict]:
        """Lấy N messages gần nhất."""
        return self.retrieve()[-n:]

    def clear(self) -> None:
        """Xóa toàn bộ short-term memory."""
        self.messages = []

    def __len__(self) -> int:
        return len(self.messages)

    def __repr__(self) -> str:
        return f"ShortTermMemory(messages={len(self.messages)}, max_turns={self.max_turns})"

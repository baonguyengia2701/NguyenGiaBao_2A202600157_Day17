"""
Episodic Memory — JSON List / Log Store.

Backend: JSON file on disk.
Role: Lưu lại các "episodes" — những sự kiện, task outcomes,
      bài học quan trọng mà agent có thể recall lại sau này.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path


class EpisodicMemory:
    """Log store cho episodes (task outcomes, important events)."""

    def __init__(self, path: str = "data/episodes.json"):
        self.path = Path(path)
        self.episodes: list[dict] = self._load()

    # ── Persistence ──────────────────────────────────────────────

    def _load(self) -> list[dict]:
        """Load episodes từ file."""
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return []
        return []

    def save(self) -> None:
        """Ghi episodes ra file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.episodes, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # ── Add ──────────────────────────────────────────────────────

    def add_episode(
        self,
        summary: str,
        outcome: str,
        context: dict | None = None,
        tags: list[str] | None = None,
    ) -> dict:
        """
        Thêm episode mới.
        
        Args:
            summary: Mô tả ngắn về episode (e.g., "Debug Docker networking")
            outcome: Kết quả (e.g., "Resolved by using service name instead of localhost")
            context: Metadata bổ sung
            tags: Tags để dễ tìm kiếm
        """
        episode = {
            "id": len(self.episodes) + 1,
            "summary": summary,
            "outcome": outcome,
            "context": context or {},
            "tags": tags or [],
            "timestamp": datetime.now().isoformat(),
        }
        self.episodes.append(episode)
        self.save()
        return episode

    # ── Retrieval ────────────────────────────────────────────────

    def retrieve_recent(self, n: int = 5) -> list[dict]:
        """Lấy N episodes gần nhất."""
        return self.episodes[-n:]

    def retrieve_all(self) -> list[dict]:
        """Trả về toàn bộ episodes."""
        return self.episodes.copy()

    def search(self, keyword: str) -> list[dict]:
        """Tìm episodes theo keyword trong summary hoặc outcome."""
        keyword_lower = keyword.lower()
        return [
            e for e in self.episodes
            if keyword_lower in e["summary"].lower()
            or keyword_lower in e["outcome"].lower()
            or any(keyword_lower in tag.lower() for tag in e.get("tags", []))
        ]

    def retrieve_text(self, n: int = 5) -> str:
        """Trả về episodes dạng text để inject vào prompt."""
        recent = self.retrieve_recent(n)
        if not recent:
            return "No past episodes recorded."
        lines = []
        for ep in recent:
            lines.append(
                f"- [{ep['timestamp'][:10]}] {ep['summary']} → {ep['outcome']}"
            )
        return "\n".join(lines)

    # ── Utility ──────────────────────────────────────────────────

    def clear(self) -> None:
        """Xóa toàn bộ episodes."""
        self.episodes = []
        self.save()

    def __len__(self) -> int:
        return len(self.episodes)

    def __repr__(self) -> str:
        return f"EpisodicMemory(episodes={len(self.episodes)}, path='{self.path}')"

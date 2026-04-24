"""
Long-term Profile Memory — JSON Key-Value Store.

Backend: JSON file on disk.
Role: Lưu user profile facts (tên, sở thích, dị ứng, v.v.) 
      với conflict handling (fact mới ghi đè fact cũ).
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path


class LongTermProfileMemory:
    """KV store cho user profile facts, persist trên JSON file."""

    def __init__(self, path: str = "data/user_profile.json"):
        self.path = Path(path)
        self.profile: dict = self._load()

    # ── Persistence ──────────────────────────────────────────────

    def _load(self) -> dict:
        """Load profile từ file, trả về dict rỗng nếu chưa tồn tại."""
        if self.path.exists():
            try:
                return json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return {}
        return {}

    def save(self) -> None:
        """Ghi profile ra file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.profile, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # ── CRUD ─────────────────────────────────────────────────────

    def update_fact(self, key: str, value: str) -> None:
        """
        Thêm hoặc cập nhật một fact.
        Fact mới LUÔN ghi đè fact cũ (recency wins) — đây là conflict handling.
        Giữ lại previous_value để audit trail.
        """
        previous = self.profile.get(key, {}).get("value")
        self.profile[key] = {
            "value": value,
            "updated_at": datetime.now().isoformat(),
            "previous_value": previous,
        }
        self.save()

    def update_facts(self, facts: list[dict]) -> None:
        """
        Batch update nhiều facts.
        Mỗi fact: {"key": "...", "value": "...", "action": "add|update|delete"}
        """
        for fact in facts:
            action = fact.get("action", "add")
            key = fact["key"]
            if action in ("add", "update"):
                self.update_fact(key, fact["value"])
            elif action == "delete":
                self.delete_fact(key)

    def get_fact(self, key: str) -> str | None:
        """Lấy value của một fact theo key."""
        entry = self.profile.get(key)
        return entry["value"] if entry else None

    def delete_fact(self, key: str) -> bool:
        """Xóa một fact, trả về True nếu xóa thành công."""
        if key in self.profile:
            del self.profile[key]
            self.save()
            return True
        return False

    # ── Retrieval ────────────────────────────────────────────────

    def retrieve(self) -> dict:
        """Trả về toàn bộ profile (raw dict)."""
        return self.profile.copy()

    def retrieve_text(self) -> str:
        """Trả về profile dạng text để inject vào prompt."""
        if not self.profile:
            return "No user profile information available."
        lines = []
        for key, entry in self.profile.items():
            lines.append(f"- {key}: {entry['value']}")
        return "\n".join(lines)

    # ── Utility ──────────────────────────────────────────────────

    def clear(self) -> None:
        """Xóa toàn bộ profile (GDPR deletion)."""
        self.profile = {}
        self.save()

    def __len__(self) -> int:
        return len(self.profile)

    def __repr__(self) -> str:
        return f"LongTermProfileMemory(facts={len(self.profile)}, path='{self.path}')"

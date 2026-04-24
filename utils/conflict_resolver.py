"""
Conflict Resolver — Xử lý mâu thuẫn trong profile facts.

Nguyên tắc: Recency wins — fact mới luôn ghi đè fact cũ.
Giữ audit trail qua previous_value.
"""

from __future__ import annotations

from datetime import datetime


class ConflictResolver:
    """Resolver cho conflict khi user update facts."""

    @staticmethod
    def resolve(existing_profile: dict, new_facts: list[dict]) -> dict:
        """
        Merge new facts vào existing profile.
        
        Rules:
        - action "add": thêm fact mới
        - action "update": ghi đè fact cũ (recency wins)  
        - action "delete": xóa fact
        - Luôn lưu previous_value để audit trail
        
        Args:
            existing_profile: Current profile dict
            new_facts: List of {"key": ..., "value": ..., "action": ...}
            
        Returns:
            Updated profile dict
        """
        for fact in new_facts:
            key = fact.get("key", "").strip()
            value = fact.get("value", "").strip()
            action = fact.get("action", "add").lower()

            if not key:
                continue

            if action in ("add", "update"):
                previous_value = None
                if key in existing_profile:
                    prev_entry = existing_profile[key]
                    previous_value = (
                        prev_entry.get("value")
                        if isinstance(prev_entry, dict)
                        else prev_entry
                    )

                existing_profile[key] = {
                    "value": value,
                    "updated_at": datetime.now().isoformat(),
                    "previous_value": previous_value,
                    "action": action,
                }

            elif action == "delete":
                existing_profile.pop(key, None)

        return existing_profile

    @staticmethod
    def detect_conflicts(existing_profile: dict, new_facts: list[dict]) -> list[dict]:
        """
        Phát hiện conflicts giữa facts hiện tại và facts mới.
        
        Returns:
            List of conflict descriptions
        """
        conflicts = []
        for fact in new_facts:
            key = fact.get("key", "").strip()
            if key in existing_profile:
                old_value = existing_profile[key]
                if isinstance(old_value, dict):
                    old_value = old_value.get("value", "")
                new_value = fact.get("value", "")
                if old_value != new_value:
                    conflicts.append({
                        "key": key,
                        "old_value": old_value,
                        "new_value": new_value,
                        "resolution": "recency_wins",
                    })
        return conflicts

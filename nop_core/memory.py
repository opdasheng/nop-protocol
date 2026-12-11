"""NOP Runtime Memory Layer — Portable Cross-Model Memory Chip (真我 / ZHENWO).

Solves the continual-learning & vendor-lock-in gap:
Memories belong to the human/agent principal, stored in SQLite, automatically
recalled into NOP frames regardless of which AI model/node executes the task,
and exportable/importable as portable `.nopmem.json` chips.
"""

from __future__ import annotations

from contextlib import closing
import json
import os
import sqlite3
import time
import uuid
from typing import Any, Dict, List, Optional


class MemoryLayer:
    """SQLite-backed portable memory chip for cross-model continual learning."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        parent = os.path.dirname(db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS memories (
                        memory_id TEXT PRIMARY KEY,
                        owner_id TEXT NOT NULL,
                        category TEXT NOT NULL,
                        content TEXT NOT NULL,
                        tags_json TEXT NOT NULL,
                        importance REAL NOT NULL,
                        recall_count INTEGER NOT NULL DEFAULT 0,
                        created_at REAL NOT NULL,
                        updated_at REAL NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_memories_owner ON memories(owner_id)"
                )

    def add(
        self,
        owner_id: str,
        content: str,
        category: str = "preference",
        tags: Optional[List[str]] = None,
        importance: float = 0.8,
        memory_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean = content.strip()
        if not clean:
            raise ValueError("Memory content cannot be empty.")
        mid = memory_id or f"mem_{uuid.uuid4().hex[:10]}"
        now = time.time()
        clean_tags = [str(t).strip().lower() for t in (tags or []) if str(t).strip()]
        imp = round(max(0.1, min(1.0, float(importance))), 3)

        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO memories (
                        memory_id, owner_id, category, content, tags_json,
                        importance, recall_count, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                    ON CONFLICT(memory_id) DO UPDATE SET
                        category=excluded.category,
                        content=excluded.content,
                        tags_json=excluded.tags_json,
                        importance=excluded.importance,
                        updated_at=excluded.updated_at
                    """,
                    (
                        mid,
                        owner_id,
                        category,
                        clean,
                        json.dumps(clean_tags, ensure_ascii=False),
                        imp,
                        now,
                        now,
                    ),
                )
                row = conn.execute(
                    "SELECT * FROM memories WHERE memory_id = ?", (mid,)
                ).fetchone()
        return self._row_to_dict(row)

    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "memory_id": row["memory_id"],
            "owner_id": row["owner_id"],
            "category": row["category"],
            "content": row["content"],
            "tags": json.loads(row["tags_json"]),
            "importance": float(row["importance"]),
            "recall_count": int(row["recall_count"]),
            "created_at": float(row["created_at"]),
            "updated_at": float(row["updated_at"]),
        }

    def list_memories(self, owner_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT * FROM memories
                WHERE owner_id = ?
                ORDER BY importance DESC, updated_at DESC
                LIMIT ?
                """,
                (owner_id, limit),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def delete(self, memory_id: str) -> bool:
        with closing(self._connect()) as conn:
            with conn:
                cur = conn.execute("DELETE FROM memories WHERE memory_id = ?", (memory_id,))
        return cur.rowcount > 0

    def recall(
        self,
        owner_id: str,
        query: str,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Rank memories by token/character overlap + importance and increment recall counter."""
        all_mems = self.list_memories(owner_id, limit=200)
        if not all_mems:
            return []

        q_lower = query.lower()
        q_tokens = set(t for t in q_lower.replace("，", " ").replace(",", " ").split() if len(t) >= 2)
        q_chars = set(ch for ch in q_lower if not ch.isspace())

        scored: List[tuple] = []
        for mem in all_mems:
            haystack = f"{mem['category']} {mem['content']} {' '.join(mem['tags'])}".lower()
            token_hits = sum(1 for tok in q_tokens if tok in haystack)
            tag_hits = sum(2 for tag in mem["tags"] if tag and tag in q_lower)
            h_chars = set(ch for ch in haystack if not ch.isspace())
            overlap_ratio = len(q_chars.intersection(h_chars)) / max(1, min(len(q_chars), 20))
            score = mem["importance"] * 0.45 + min(1.0, overlap_ratio) * 0.25 + (token_hits + tag_hits) * 0.30
            scored.append((score, mem))

        scored.sort(key=lambda item: item[0], reverse=True)
        selected = [m for _, m in scored[:top_k]]

        if selected:
            now = time.time()
            with closing(self._connect()) as conn:
                with conn:
                    for mem in selected:
                        conn.execute(
                            "UPDATE memories SET recall_count = recall_count + 1, updated_at = ? WHERE memory_id = ?",
                            (now, mem["memory_id"]),
                        )
                        mem["recall_count"] += 1
        return selected

    def export_chip(self, owner_id: str) -> Dict[str, Any]:
        """Export owner's memories as a portable .nopmem.json Memory Chip."""
        memories = self.list_memories(owner_id, limit=1000)
        return {
            "chip_format": "nop-memory-chip/v0.1",
            "owner_id": owner_id,
            "exported_at": time.time(),
            "count": len(memories),
            "memories": memories,
        }

    def import_chip(
        self, chip: Dict[str, Any], target_owner_id: Optional[str] = None
    ) -> int:
        """Import memories from a portable .nopmem.json chip into this runtime."""
        if chip.get("chip_format") != "nop-memory-chip/v0.1":
            raise ValueError("Unsupported memory chip format.")
        owner = target_owner_id or str(chip.get("owner_id", "default_owner"))
        imported = 0
        for item in chip.get("memories", []):
            self.add(
                owner_id=owner,
                content=item["content"],
                category=item.get("category", "imported"),
                tags=item.get("tags", []),
                importance=float(item.get("importance", 0.8)),
                memory_id=item.get("memory_id"),
            )
            imported += 1
        return imported


def seed_founder_memories(memory_layer: MemoryLayer, owner_id: str = "agent_qisheng_01") -> None:
    """Seed clean, secret-free baseline preferences so the portable chip is useful from Day 1."""
    if memory_layer.list_memories(owner_id, limit=1):
        return
    seeds = [
        (
            "identity",
            "主理人王奇圣（QiSheng Wang），NOP AI LIMITED / 丸霹斯（香港）科技有限公司创始人。",
            ["founder", "nop", "identity"],
            1.0,
        ),
        (
            "covenant",
            "沟通铁律：直说、不捧场、不用虚话；优先可运行的代码与可量化结果，不做空洞 PPT。",
            ["style", "direct", "engineering"],
            0.98,
        ),
        (
            "strategy",
            "NOP 核心定位：原生兼容 A2A / MCP / UCP-ACP / AP2 / x402，做中立路由、预算风控与验货托管清算中枢。",
            ["nop", "a2a", "x402", "routing", "escrow"],
            0.95,
        ),
        (
            "domain",
            "业务熟悉领域：跨境供应链选品、海外 TikTok 短视频矩阵钩子与多语言本地化分发。",
            ["tiktok", "commerce", "hook", "crossborder"],
            0.88,
        ),
    ]
    for category, content, tags, importance in seeds:
        memory_layer.add(
            owner_id=owner_id,
            content=content,
            category=category,
            tags=tags,
            importance=importance,
        )

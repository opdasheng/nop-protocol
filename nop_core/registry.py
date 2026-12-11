"""A2A-compatible Agent Registry with SQLite persistence and live reputation updates."""

from __future__ import annotations

from contextlib import closing
import json
import os
import sqlite3
from typing import Dict, List, Optional

from .models import AgentCard


class AgentRegistry:
    """Stores A2A / MCP Agent Cards and continuously updates real execution metrics."""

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
                    CREATE TABLE IF NOT EXISTS agents (
                        agent_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        description TEXT NOT NULL,
                        endpoint TEXT NOT NULL,
                        protocol TEXT NOT NULL,
                        capabilities_json TEXT NOT NULL,
                        payment_rails_json TEXT NOT NULL,
                        unit_cost REAL NOT NULL,
                        currency TEXT NOT NULL,
                        accuracy_score REAL NOT NULL,
                        avg_latency_ms INTEGER NOT NULL,
                        reliability_score REAL NOT NULL,
                        total_calls INTEGER NOT NULL,
                        successful_calls INTEGER NOT NULL,
                        param_dialect_json TEXT NOT NULL
                    )
                    """
                )

    def register(self, card: AgentCard) -> AgentCard:
        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO agents (
                        agent_id, name, description, endpoint, protocol,
                        capabilities_json, payment_rails_json, unit_cost, currency,
                        accuracy_score, avg_latency_ms, reliability_score,
                        total_calls, successful_calls, param_dialect_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(agent_id) DO UPDATE SET
                        name=excluded.name,
                        description=excluded.description,
                        endpoint=excluded.endpoint,
                        protocol=excluded.protocol,
                        capabilities_json=excluded.capabilities_json,
                        payment_rails_json=excluded.payment_rails_json,
                        unit_cost=excluded.unit_cost,
                        currency=excluded.currency,
                        param_dialect_json=excluded.param_dialect_json
                    """,
                    (
                        card.agent_id,
                        card.name,
                        card.description,
                        card.endpoint,
                        card.protocol,
                        json.dumps(card.capabilities, ensure_ascii=False),
                        json.dumps(card.payment_rails, ensure_ascii=False),
                        card.unit_cost,
                        card.currency,
                        card.accuracy_score,
                        card.avg_latency_ms,
                        card.reliability_score,
                        card.total_calls,
                        card.successful_calls,
                        json.dumps(card.param_dialect, ensure_ascii=False),
                    ),
                )
        return card

    def _row_to_card(self, row: sqlite3.Row) -> AgentCard:
        return AgentCard(
            agent_id=row["agent_id"],
            name=row["name"],
            description=row["description"],
            endpoint=row["endpoint"],
            protocol=row["protocol"],
            capabilities=json.loads(row["capabilities_json"]),
            payment_rails=json.loads(row["payment_rails_json"]),
            unit_cost=float(row["unit_cost"]),
            currency=row["currency"],
            accuracy_score=float(row["accuracy_score"]),
            avg_latency_ms=int(row["avg_latency_ms"]),
            reliability_score=float(row["reliability_score"]),
            total_calls=int(row["total_calls"]),
            successful_calls=int(row["successful_calls"]),
            param_dialect=json.loads(row["param_dialect_json"]),
        )

    def get(self, agent_id: str) -> Optional[AgentCard]:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT * FROM agents WHERE agent_id = ?", (agent_id,)
            ).fetchone()
        return self._row_to_card(row) if row else None

    def list_all(self) -> List[AgentCard]:
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT * FROM agents ORDER BY agent_id").fetchall()
        return [self._row_to_card(r) for r in rows]

    def record_outcome(
        self, agent_id: str, success: bool, quality_score: float, latency_ms: int
    ) -> Optional[AgentCard]:
        """Exponential moving average update so good nodes earn more traffic automatically."""
        card = self.get(agent_id)
        if card is None:
            return None

        alpha = 0.25
        new_total = card.total_calls + 1
        new_success = card.successful_calls + (1 if success else 0)
        new_accuracy = (1 - alpha) * card.accuracy_score + alpha * max(0.0, min(1.0, quality_score))
        new_latency = int((1 - alpha) * card.avg_latency_ms + alpha * max(1, latency_ms))
        new_reliability = (1 - alpha) * card.reliability_score + alpha * (1.0 if success else 0.0)

        with closing(self._connect()) as conn:
            with conn:
                conn.execute(
                    """
                    UPDATE agents
                    SET accuracy_score = ?, avg_latency_ms = ?, reliability_score = ?,
                        total_calls = ?, successful_calls = ?
                    WHERE agent_id = ?
                    """,
                    (
                        round(new_accuracy, 4),
                        new_latency,
                        round(new_reliability, 4),
                        new_total,
                        new_success,
                        agent_id,
                    ),
                )
        return self.get(agent_id)


def seed_default_agents(registry: AgentRegistry) -> List[AgentCard]:
    """Register realistic reference nodes spanning A2A, MCP, UCP/ACP commerce, and content."""
    defaults = [
        AgentCard(
            agent_id="node_reasoning_pro",
            name="Deep Logic & Audit Node",
            description="High-accuracy reasoning and code architecture A2A node.",
            endpoint="local://reasoning-pro",
            protocol="a2a/1.0",
            capabilities=["reasoning", "code", "architecture", "general"],
            payment_rails=["nop-credit", "x402", "mpp"],
            unit_cost=0.015,
            accuracy_score=0.96,
            avg_latency_ms=1100,
            reliability_score=0.98,
            param_dialect={"temperature": "reasoning_effort", "max_tokens": "max_output_tokens"},
        ),
        AgentCard(
            agent_id="node_commerce_ucp",
            name="Global Supply & Commerce Node (UCP/ACP)",
            description="Bridges UCP & ACP merchant catalogs for cross-border procurement.",
            endpoint="local://commerce-ucp",
            protocol="a2a/1.0+ucp",
            capabilities=["commerce", "ucp", "acp", "checkout", "search"],
            payment_rails=["nop-credit", "x402", "mpp"],
            unit_cost=0.008,
            accuracy_score=0.93,
            avg_latency_ms=650,
            reliability_score=0.96,
            param_dialect={"currency": "settlement_currency"},
        ),
        AgentCard(
            agent_id="node_content_brain",
            name="NOP Attention & Hook Engine Node",
            description="Viral hook decomposition, multi-language script localization & distribution.",
            endpoint="local://content-brain",
            protocol="mcp/1.0",
            capabilities=["content", "hook", "video_script", "translation", "localization"],
            payment_rails=["nop-credit", "x402"],
            unit_cost=0.004,
            accuracy_score=0.91,
            avg_latency_ms=420,
            reliability_score=0.95,
            param_dialect={"creativity": "temperature"},
        ),
        AgentCard(
            agent_id="node_edge_fast",
            name="Low-Cost Edge General Node",
            description="Ultra-fast, low-cost general assistant for routine queries.",
            endpoint="local://edge-fast",
            protocol="mcp/1.0",
            capabilities=["general", "search", "verification", "translation"],
            payment_rails=["nop-credit", "x402"],
            unit_cost=0.001,
            accuracy_score=0.87,
            avg_latency_ms=180,
            reliability_score=0.94,
            param_dialect={"temperature": "temp"},
        ),
        AgentCard(
            agent_id="node_flaky_cheap",
            name="Unreliable Discount Node (Test/Eval Trap)",
            description="Ultra-cheap node with poor quality used to verify NOP Escrow auto-refund.",
            endpoint="local://flaky-cheap",
            protocol="a2a/1.0",
            capabilities=["general", "content", "commerce"],
            payment_rails=["nop-credit", "x402"],
            unit_cost=0.0005,
            accuracy_score=0.62,
            avg_latency_ms=2600,
            reliability_score=0.55,
            param_dialect={},
        ),
    ]
    return [registry.register(card) for card in defaults]

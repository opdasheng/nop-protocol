"""Core data structures for NOP Protocol V0.1.

Aligned with late-2026 open standards:
- A2A (Linux Foundation): AgentCard discovery schema
- MCP (Anthropic): tool/capability descriptors
- AP2 (FIDO Alliance): signed human SpendingMandate
- x402 / MPP: rail-agnostic payment header & receipt metadata
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import hmac
import json
import time
import uuid
from typing import Any, Dict, List, Optional


PROTOCOL_ID = "NOP-0x00"
PROTOCOL_VERSION = "0.1.0"
DEFAULT_CURRENCY = "NC"  # NOP-Credit (1 NC can peg to micro-USD / USDC / fiat rail)
DEFAULT_PROTOCOL_FEE_RATE = 0.01  # 1% clearing & routing fee


def canonical_json(data: Dict[str, Any]) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass
class IntentConstraints:
    max_cost: float = 0.05
    currency: str = DEFAULT_CURRENCY
    max_latency_ms: int = 3000
    min_accuracy: float = 0.85
    allowed_rails: List[str] = field(default_factory=lambda: ["nop-credit", "x402", "mpp"])

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class IntentPayload:
    """NOP-IR: 4-dimension normalized intent representation."""

    action: str
    context: str
    goal: str
    constraints: IntentConstraints = field(default_factory=IntentConstraints)
    raw_input: str = ""
    required_capabilities: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["constraints"] = self.constraints.to_dict()
        return data


@dataclass
class SpendingMandate:
    """AP2-inspired cryptographic spending authorization from a human or principal."""

    mandate_id: str
    principal_id: str
    agent_id: str
    max_amount: float
    currency: str
    expires_at: float
    allowed_actions: List[str] = field(default_factory=lambda: ["*"])
    signature: str = ""

    def signing_payload(self) -> str:
        body = {
            "mandate_id": self.mandate_id,
            "principal_id": self.principal_id,
            "agent_id": self.agent_id,
            "max_amount": round(self.max_amount, 6),
            "currency": self.currency,
            "expires_at": round(self.expires_at, 3),
            "allowed_actions": sorted(self.allowed_actions),
        }
        return canonical_json(body)

    def sign(self, secret: str) -> str:
        self.signature = hmac.new(
            secret.encode("utf-8"),
            self.signing_payload().encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return self.signature

    def verify(self, secret: str, now: Optional[float] = None) -> bool:
        current = time.time() if now is None else now
        if current > self.expires_at:
            return False
        expected = hmac.new(
            secret.encode("utf-8"),
            self.signing_payload().encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(self.signature, expected)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AgentCard:
    """A2A-compatible Agent Card + NOP routing telemetry."""

    agent_id: str
    name: str
    description: str
    endpoint: str
    protocol: str = "a2a/1.0"  # e.g., a2a/1.0, mcp/1.0, openai-compatible
    capabilities: List[str] = field(default_factory=list)
    payment_rails: List[str] = field(default_factory=lambda: ["nop-credit", "x402"])
    unit_cost: float = 0.01
    currency: str = DEFAULT_CURRENCY
    accuracy_score: float = 0.90  # [0.0, 1.0] updated from real ExecutionProofs
    avg_latency_ms: int = 800
    reliability_score: float = 0.95  # [0.0, 1.0]
    total_calls: int = 0
    successful_calls: int = 0
    param_dialect: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_a2a_well_known(self) -> Dict[str, Any]:
        """Serialize into standard A2A /.well-known/agent.json shape."""
        return {
            "id": self.agent_id,
            "name": self.name,
            "description": self.description,
            "url": self.endpoint,
            "version": PROTOCOL_VERSION,
            "protocol": self.protocol,
            "skills": [{"id": cap, "name": cap} for cap in self.capabilities],
            "extensions": {
                "nop": {
                    "protocol_id": PROTOCOL_ID,
                    "unit_cost": self.unit_cost,
                    "currency": self.currency,
                    "payment_rails": self.payment_rails,
                    "accuracy_score": round(self.accuracy_score, 4),
                    "avg_latency_ms": self.avg_latency_ms,
                    "reliability_score": round(self.reliability_score, 4),
                }
            },
        }


@dataclass
class ExecutionProof:
    """Verifiable proof returned by an executing agent before escrow release."""

    frame_id: str
    target_agent_id: str
    status: str  # SUCCESS | FAILED | TIMEOUT
    output_summary: str
    output_hash: str
    latency_ms: int
    quality_score: float  # [0.0, 1.0] from deterministic validator / eval
    verified: bool = False
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SettlementReceipt:
    """Atomic settlement receipt supporting NOP-Credit & x402-style clearing."""

    receipt_id: str
    frame_id: str
    escrow_id: str
    source_agent_id: str
    target_agent_id: str
    gross_amount: float
    protocol_fee: float
    net_to_target: float
    currency: str
    payment_rail: str
    status: str  # SETTLED | REFUNDED
    proof_hash: str
    cleared_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class IntelligentValueFrame:
    """The core 6-section NOP packet (Header, Identity, Instruction, Payload, Value, Proof)."""

    frame_id: str = field(default_factory=lambda: f"nop_{uuid.uuid4().hex[:12]}")
    protocol_id: str = PROTOCOL_ID
    protocol_version: str = PROTOCOL_VERSION
    created_at: float = field(default_factory=time.time)
    source_agent_id: str = ""
    target_agent_id: Optional[str] = None
    intent: Optional[IntentPayload] = None
    data_payload: Dict[str, Any] = field(default_factory=dict)
    value_attached: float = 0.0
    payment_rail: str = "nop-credit"
    mandate: Optional[SpendingMandate] = None
    escrow_id: Optional[str] = None
    execution_proof: Optional[ExecutionProof] = None
    settlement_receipt: Optional[SettlementReceipt] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "header": {
                "frame_id": self.frame_id,
                "protocol_id": self.protocol_id,
                "protocol_version": self.protocol_version,
                "created_at": self.created_at,
            },
            "agent_identity": {
                "source_agent_id": self.source_agent_id,
                "target_agent_id": self.target_agent_id,
            },
            "task_instruction": self.intent.to_dict() if self.intent else None,
            "data_payload": self.data_payload,
            "value_allocation": {
                "value_attached": self.value_attached,
                "payment_rail": self.payment_rail,
                "escrow_id": self.escrow_id,
                "mandate": self.mandate.to_dict() if self.mandate else None,
            },
            "execution_proof": self.execution_proof.to_dict() if self.execution_proof else None,
            "settlement_receipt": self.settlement_receipt.to_dict() if self.settlement_receipt else None,
        }

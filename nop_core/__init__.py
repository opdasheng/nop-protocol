"""NOP Protocol V0.2 Core Package (Protocol ID: NOP-0x00)."""

from .engine import NOPEngine
from .memory import MemoryLayer
from .models import (
    AgentCard,
    ExecutionProof,
    IntelligentValueFrame,
    IntentConstraints,
    IntentPayload,
    SettlementReceipt,
    SpendingMandate,
)

__version__ = "0.2.0"
__protocol_id__ = "NOP-0x00"

__all__ = [
    "NOPEngine",
    "MemoryLayer",
    "AgentCard",
    "ExecutionProof",
    "IntelligentValueFrame",
    "IntentConstraints",
    "IntentPayload",
    "SpendingMandate",
    "SettlementReceipt",
]

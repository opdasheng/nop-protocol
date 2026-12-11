"""Unified NOP Protocol V0.2 Engine.

Orchestrates:
  Portable Memory Chip (ZHENWO)
  -> NOP-IR Intent Encapsulation + AP2 Spending Mandate Guard
  -> A2A/MCP Registry & NOP-Score Dynamic Routing
  -> SQLite ACID Escrow Lock
  -> Pluggable Live/Local Execution
  -> Deterministic ExecutionProof Verification
  -> Atomic Settlement (1% Treasury Fee) or 100% Auto-Refund + Reputation Update
"""

from __future__ import annotations

import os
from typing import Any, Callable, Dict, List, Optional

from .adapters import detect_configured_providers, execute_node, load_dotenv
from .intent import create_mandate, encapsulate_intent
from .memory import MemoryLayer, seed_founder_memories
from .models import (
    DEFAULT_CURRENCY,
    PROTOCOL_ID,
    PROTOCOL_VERSION,
    AgentCard,
    ExecutionProof,
    IntelligentValueFrame,
    SpendingMandate,
)
from .registry import AgentRegistry, seed_default_agents
from .router import RouteDecision, select_optimal_agent
from .settlement import SettlementLedger, TREASURY_ACCOUNT
from .tracer import NOPTracer
from .verifier import verify_execution_proof


ExecutorFn = Callable[[AgentCard, Dict[str, Any]], Dict[str, Any]]
DEFAULT_CALLER_ID = "agent_qisheng_01"


class NOPEngine:
    """Core runtime hub combining Protocol, Memory, Routing, Escrow, and Tracing."""

    def __init__(
        self,
        data_dir: str = "./data",
        signing_secret: Optional[str] = None,
        seed_defaults: bool = True,
        executor: Optional[ExecutorFn] = None,
        dotenv_path: str = ".env",
    ) -> None:
        load_dotenv(dotenv_path)
        os.makedirs(data_dir, exist_ok=True)
        self.data_dir = data_dir
        self.signing_secret = (
            signing_secret
            or os.environ.get("NOP_MANDATE_SECRET")
            or "nop-dev-mandate-secret-change-in-prod"
        )
        self.registry = AgentRegistry(os.path.join(data_dir, "nop_registry.db"))
        self.ledger = SettlementLedger(os.path.join(data_dir, "nop_ledger.db"))
        self.memory = MemoryLayer(os.path.join(data_dir, "nop_memory.db"))
        self.tracer = NOPTracer(os.path.join(data_dir, "traces", "nop_traces.jsonl"))
        self.executor = executor or execute_node
        self._frames: Dict[str, IntelligentValueFrame] = {}

        if seed_defaults:
            if not self.registry.list_all():
                seed_default_agents(self.registry)
            self._auto_register_live_env_nodes()
            seed_founder_memories(self.memory, owner_id=DEFAULT_CALLER_ID)
            if self.ledger.get_balance(DEFAULT_CALLER_ID) == 0.0:
                self.ledger.credit_account(DEFAULT_CALLER_ID, 1.0)

    def _auto_register_live_env_nodes(self) -> None:
        """If live provider env vars exist, auto-register live model nodes alongside defaults."""
        providers = detect_configured_providers()
        if providers["openai_compatible"]:
            model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
            self.registry.register(
                AgentCard(
                    agent_id="live_openai_node",
                    name=f"Live OpenAI-Compat ({model})",
                    description="Live external LLM via OPENAI_API_KEY / OPENAI_BASE_URL.",
                    endpoint=f"openai://{model}",
                    protocol="openai-compat/v1",
                    capabilities=["reasoning", "code", "content", "hook", "translation", "general", "commerce"],
                    payment_rails=["nop-credit", "x402", "mpp"],
                    unit_cost=0.012,
                    accuracy_score=0.95,
                    avg_latency_ms=1400,
                    reliability_score=0.97,
                )
            )
        if providers["anthropic"]:
            model = os.environ.get("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")
            self.registry.register(
                AgentCard(
                    agent_id="live_anthropic_node",
                    name=f"Live Claude ({model})",
                    description="Live external Claude node via ANTHROPIC_API_KEY.",
                    endpoint=f"anthropic://{model}",
                    protocol="anthropic/messages",
                    capabilities=["reasoning", "code", "architecture", "content", "hook", "general"],
                    payment_rails=["nop-credit", "x402", "mpp"],
                    unit_cost=0.016,
                    accuracy_score=0.97,
                    avg_latency_ms=1500,
                    reliability_score=0.98,
                )
            )
        if providers["gemini"]:
            model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
            self.registry.register(
                AgentCard(
                    agent_id="live_gemini_node",
                    name=f"Live Gemini ({model})",
                    description="Live external Gemini node via GEMINI_API_KEY.",
                    endpoint=f"gemini://{model}",
                    protocol="gemini/v1beta",
                    capabilities=["reasoning", "search", "content", "translation", "commerce", "general"],
                    payment_rails=["nop-credit", "x402", "mpp"],
                    unit_cost=0.006,
                    accuracy_score=0.94,
                    avg_latency_ms=900,
                    reliability_score=0.97,
                )
            )

    def system_status(self) -> Dict[str, Any]:
        return {
            "status": "AWAKEN",
            "protocol_id": PROTOCOL_ID,
            "version": "0.2.0",
            "default_caller_id": DEFAULT_CALLER_ID,
            "default_caller_balance": self.ledger.get_balance(DEFAULT_CALLER_ID),
            "treasury_balance": self.ledger.get_balance(TREASURY_ACCOUNT),
            "registered_nodes": len(self.registry.list_all()),
            "founder_memory_count": len(self.memory.list_memories(DEFAULT_CALLER_ID)),
            "live_providers": detect_configured_providers(),
            "fee_rate": self.ledger.fee_rate,
        }

    def well_known_agent_card(self, base_url: str = "http://127.0.0.1:8787") -> Dict[str, Any]:
        """Publish NOP itself as a standard A2A /.well-known/agent.json hub."""
        return {
            "id": "nop_router_hub",
            "name": "NOP AI Universal Router, Memory & Escrow Hub",
            "description": (
                "Neutral intent routing, portable cross-model memory chip (ZHENWO), "
                "AP2 mandate guard, and verifiable escrow clearing over A2A/MCP/UCP-ACP/x402."
            ),
            "url": base_url,
            "version": PROTOCOL_VERSION,
            "protocol": "a2a/1.0",
            "capabilities": {
                "intent_encapsulation": f"{base_url}/v1/intent/encapsulate",
                "dynamic_routing": f"{base_url}/v1/router/dispatch",
                "escrow_settlement": f"{base_url}/v1/settlement/commit",
                "voyage": f"{base_url}/v1/voyage",
                "memory_chip": f"{base_url}/v1/memory",
            },
            "extensions": {
                "nop": {
                    "protocol_id": PROTOCOL_ID,
                    "protocol_fee_rate": self.ledger.fee_rate,
                    "supported_rails": ["nop-credit", "x402", "mpp"],
                    "registered_nodes": len(self.registry.list_all()),
                }
            },
        }

    def issue_mandate(
        self,
        principal_id: str,
        agent_id: str,
        max_amount: float,
        currency: str = DEFAULT_CURRENCY,
        ttl_seconds: int = 3600,
        allowed_actions: Optional[List[str]] = None,
    ) -> SpendingMandate:
        return create_mandate(
            principal_id=principal_id,
            agent_id=agent_id,
            max_amount=max_amount,
            signing_secret=self.signing_secret,
            currency=currency,
            ttl_seconds=ttl_seconds,
            allowed_actions=allowed_actions,
        )

    def api_encapsulate(
        self,
        raw_input: str,
        source_agent_id: str,
        value_attached: float,
        mandate: Optional[SpendingMandate] = None,
        action: Optional[str] = None,
        context: Optional[str] = None,
        goal: Optional[str] = None,
        constraints: Optional[Dict[str, Any]] = None,
        required_capabilities: Optional[List[str]] = None,
        data_payload: Optional[Dict[str, Any]] = None,
        payment_rail: str = "nop-credit",
        use_memory: bool = True,
    ) -> IntelligentValueFrame:
        payload = dict(data_payload or {})
        if use_memory:
            recalled = self.memory.recall(owner_id=source_agent_id, query=raw_input, top_k=3)
            payload["recalled_memories"] = [
                {
                    "memory_id": m["memory_id"],
                    "category": m["category"],
                    "content": m["content"],
                }
                for m in recalled
            ]

        frame = encapsulate_intent(
            raw_input=raw_input,
            source_agent_id=source_agent_id,
            value_attached=value_attached,
            signing_secret=self.signing_secret,
            mandate=mandate,
            action=action,
            context=context,
            goal=goal,
            constraints=constraints,
            required_capabilities=required_capabilities,
            data_payload=payload,
            payment_rail=payment_rail,
        )
        self._frames[frame.frame_id] = frame
        self.tracer.record(
            "INTENT_ENCAPSULATED",
            frame.frame_id,
            {
                "source_agent_id": source_agent_id,
                "action": frame.intent.action if frame.intent else None,
                "value_attached": frame.value_attached,
                "mandate_id": mandate.mandate_id if mandate else None,
                "recalled_memories": len(payload.get("recalled_memories", [])),
            },
        )
        return frame

    def api_dispatch(
        self,
        frame: IntelligentValueFrame,
        preferred_agent_id: Optional[str] = None,
    ) -> RouteDecision:
        decision = select_optimal_agent(
            frame=frame,
            registry=self.registry,
            preferred_agent_id=preferred_agent_id,
        )
        card = decision.selected_agent
        frame.target_agent_id = card.agent_id

        escrow_id = self.ledger.lock_escrow(
            frame_id=frame.frame_id,
            source_agent_id=frame.source_agent_id,
            target_agent_id=card.agent_id,
            amount=card.unit_cost,
            currency=card.currency,
            payment_rail=frame.payment_rail,
        )
        frame.escrow_id = escrow_id
        self.tracer.record(
            "ROUTE_DISPATCHED_AND_ESCROW_LOCKED",
            frame.frame_id,
            {
                "target_agent_id": card.agent_id,
                "nop_score": round(decision.nop_score, 4),
                "escrow_id": escrow_id,
                "locked_amount": card.unit_cost,
            },
        )
        return decision

    def api_commit_settlement(
        self,
        frame: IntelligentValueFrame,
        proof: ExecutionProof,
    ) -> IntelligentValueFrame:
        if not frame.escrow_id or not frame.target_agent_id or not frame.intent:
            raise RuntimeError("Frame must be dispatched with an active escrow before commit.")

        min_quality = frame.intent.constraints.min_accuracy
        receipt = self.ledger.commit_or_refund(
            escrow_id=frame.escrow_id,
            proof=proof,
            min_quality_threshold=min_quality,
        )
        frame.execution_proof = proof
        frame.settlement_receipt = receipt

        self.registry.record_outcome(
            agent_id=frame.target_agent_id,
            success=(receipt.status == "SETTLED"),
            quality_score=proof.quality_score,
            latency_ms=proof.latency_ms,
        )
        self.tracer.record(
            f"SETTLEMENT_{receipt.status}",
            frame.frame_id,
            {
                "receipt_id": receipt.receipt_id,
                "target_agent_id": receipt.target_agent_id,
                "gross_amount": receipt.gross_amount,
                "protocol_fee": receipt.protocol_fee,
                "net_to_target": receipt.net_to_target,
                "quality_score": proof.quality_score,
            },
        )
        return frame

    def run_voyage(
        self,
        raw_input: str,
        source_agent_id: str,
        value_attached: float,
        mandate: Optional[SpendingMandate] = None,
        constraints: Optional[Dict[str, Any]] = None,
        preferred_agent_id: Optional[str] = None,
        payment_rail: str = "nop-credit",
        data_payload: Optional[Dict[str, Any]] = None,
        use_memory: bool = True,
        remember_outcome: bool = False,
    ) -> Dict[str, Any]:
        """Execute a complete end-to-end NOP voyage in one call."""
        frame = self.api_encapsulate(
            raw_input=raw_input,
            source_agent_id=source_agent_id,
            value_attached=value_attached,
            mandate=mandate,
            constraints=constraints,
            payment_rail=payment_rail,
            data_payload=data_payload,
            use_memory=use_memory,
        )
        decision = self.api_dispatch(frame=frame, preferred_agent_id=preferred_agent_id)
        exec_result = self.executor(decision.selected_agent, decision.translated_request)
        proof = verify_execution_proof(frame, decision.selected_agent, exec_result)
        self.api_commit_settlement(frame=frame, proof=proof)

        if remember_outcome and frame.settlement_receipt and frame.settlement_receipt.status == "SETTLED":
            self.memory.add(
                owner_id=source_agent_id,
                content=(
                    f"已成功执行 {frame.intent.action}（节点 {decision.selected_agent.agent_id}）："
                    f"{raw_input[:60]} -> 质量分 {proof.quality_score}"
                ),
                category="episode",
                tags=[frame.intent.action.lower(), decision.selected_agent.agent_id],
                importance=0.7,
            )

        return {
            "frame": frame.to_dict(),
            "routing": decision.to_dict(),
            "provider_mode": exec_result.get("provider_mode", "unknown"),
        }

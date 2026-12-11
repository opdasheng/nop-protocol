"""API 2: NOP-DNS Dynamic Router & Cross-Protocol Dialect Mapper."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .models import AgentCard, IntelligentValueFrame
from .registry import AgentRegistry


class RoutingError(RuntimeError):
    """Raised when no registered A2A/MCP agent satisfies the frame constraints."""


@dataclass
class RouteDecision:
    selected_agent: AgentCard
    nop_score: float
    ranked_candidates: List[Dict[str, Any]]
    translated_request: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "selected_agent_id": self.selected_agent.agent_id,
            "selected_agent_name": self.selected_agent.name,
            "protocol": self.selected_agent.protocol,
            "endpoint": self.selected_agent.endpoint,
            "unit_cost": self.selected_agent.unit_cost,
            "nop_score": round(self.nop_score, 4),
            "ranked_candidates": self.ranked_candidates,
            "translated_request": self.translated_request,
        }


def compute_nop_score(
    card: AgentCard,
    max_cost: float,
    max_latency_ms: int,
    w_accuracy: float = 0.50,
    w_reliability: float = 0.20,
    w_speed: float = 0.15,
    w_cost: float = 0.15,
) -> float:
    """Compute normalized NOP-Score in [0.0, 1.0]: higher accuracy, reliability, speed, lower cost."""
    speed_norm = max(0.0, min(1.0, 1.0 - (card.avg_latency_ms / max(1, max_latency_ms))))
    cost_norm = max(0.0, min(1.0, 1.0 - (card.unit_cost / max(1e-6, max_cost))))
    score = (
        w_accuracy * card.accuracy_score
        + w_reliability * card.reliability_score
        + w_speed * speed_norm
        + w_cost * cost_norm
    )
    return round(score, 6)


def map_parameters_to_dialect(frame: IntelligentValueFrame, card: AgentCard) -> Dict[str, Any]:
    """Translate NOP-IR intent + constraints into the target node's protocol/model dialect."""
    assert frame.intent is not None
    base_params: Dict[str, Any] = {
        "temperature": 0.2 if frame.intent.action == "DEEP_REASONING" else 0.6,
        "max_tokens": 1024,
        "currency": frame.intent.constraints.currency,
    }
    mapped_params: Dict[str, Any] = {}
    for key, val in base_params.items():
        target_key = card.param_dialect.get(key, key)
        mapped_params[target_key] = val

    return {
        "protocol": card.protocol,
        "frame_id": frame.frame_id,
        "action": frame.intent.action,
        "context": frame.intent.context,
        "goal": frame.intent.goal,
        "input": frame.intent.raw_input,
        "payload": frame.data_payload,
        "parameters": mapped_params,
    }


def select_optimal_agent(
    frame: IntelligentValueFrame,
    registry: AgentRegistry,
    preferred_agent_id: Optional[str] = None,
) -> RouteDecision:
    """Select the highest NOP-Score node satisfying capability, accuracy, latency, cost, and rail."""
    if frame.intent is None:
        raise RoutingError("Frame has no encapsulated intent.")

    constraints = frame.intent.constraints
    required_caps = set(frame.intent.required_capabilities)
    agents = registry.list_all()

    if preferred_agent_id:
        forced = registry.get(preferred_agent_id)
        if forced is None:
            raise RoutingError(f"Preferred agent '{preferred_agent_id}' not found in registry.")
        if forced.unit_cost > frame.value_attached:
            raise RoutingError(
                f"Preferred agent unit_cost ({forced.unit_cost}) exceeds attached value ({frame.value_attached})."
            )
        score = compute_nop_score(forced, constraints.max_cost, constraints.max_latency_ms)
        return RouteDecision(
            selected_agent=forced,
            nop_score=score,
            ranked_candidates=[
                {
                    "agent_id": forced.agent_id,
                    "nop_score": round(score, 4),
                    "unit_cost": forced.unit_cost,
                    "accuracy": forced.accuracy_score,
                    "avg_latency_ms": forced.avg_latency_ms,
                }
            ],
            translated_request=map_parameters_to_dialect(frame, forced),
        )

    eligible: List[tuple] = []
    rejection_reasons: List[str] = []

    for card in agents:
        if required_caps and not (required_caps.intersection(set(card.capabilities))):
            rejection_reasons.append(f"{card.agent_id}:capability_mismatch")
            continue
        if frame.payment_rail not in card.payment_rails:
            rejection_reasons.append(f"{card.agent_id}:rail_unsupported")
            continue
        if card.unit_cost > frame.value_attached or card.unit_cost > constraints.max_cost:
            rejection_reasons.append(f"{card.agent_id}:over_budget")
            continue
        if card.accuracy_score < constraints.min_accuracy:
            rejection_reasons.append(f"{card.agent_id}:below_min_accuracy")
            continue
        if card.avg_latency_ms > constraints.max_latency_ms:
            rejection_reasons.append(f"{card.agent_id}:over_latency")
            continue

        score = compute_nop_score(card, constraints.max_cost, constraints.max_latency_ms)
        eligible.append((score, card))

    if not eligible:
        raise RoutingError(
            "No eligible agent matched constraints. Details: " + ", ".join(rejection_reasons)
        )

    eligible.sort(key=lambda item: item[0], reverse=True)
    best_score, best_card = eligible[0]
    ranked = [
        {
            "agent_id": c.agent_id,
            "nop_score": round(s, 4),
            "unit_cost": c.unit_cost,
            "accuracy": c.accuracy_score,
            "avg_latency_ms": c.avg_latency_ms,
        }
        for s, c in eligible
    ]

    return RouteDecision(
        selected_agent=best_card,
        nop_score=best_score,
        ranked_candidates=ranked,
        translated_request=map_parameters_to_dialect(frame, best_card),
    )

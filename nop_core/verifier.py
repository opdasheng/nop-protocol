"""Deterministic Execution Proof Verifier before Escrow Settlement."""

from __future__ import annotations

from typing import Any, Dict, List

from .models import AgentCard, ExecutionProof, IntelligentValueFrame, sha256_hex


REFUSAL_MARKERS = (
    "error:",
    "failed to execute",
    "i cannot fulfill",
    "traceback (most recent call last)",
)


def verify_execution_proof(
    frame: IntelligentValueFrame,
    card: AgentCard,
    exec_result: Dict[str, Any],
) -> ExecutionProof:
    """Score & verify an execution output against SLA and deterministic quality gates."""
    assert frame.intent is not None
    output_text = str(exec_result.get("output", "")).strip()
    status = str(exec_result.get("status", "FAILED")).upper()
    raw_quality = float(exec_result.get("quality_score", 0.0))
    latency_ms = int(exec_result.get("latency_ms", card.avg_latency_ms))

    lowered = output_text.lower()
    has_refusal_or_error = any(marker in lowered for marker in REFUSAL_MARKERS)
    within_sla = latency_ms <= frame.intent.constraints.max_latency_ms
    sufficient_length = len(output_text) >= 12

    # Optional deterministic must_contain keywords in data_payload
    must_contain: List[str] = list(frame.data_payload.get("must_contain", []))
    keywords_ok = all(kw.lower() in lowered for kw in must_contain)

    verified = (
        status == "SUCCESS"
        and sufficient_length
        and not has_refusal_or_error
        and within_sla
        and keywords_ok
    )

    adjusted_quality = raw_quality
    if not verified:
        adjusted_quality = min(raw_quality, 0.45)

    return ExecutionProof(
        frame_id=frame.frame_id,
        target_agent_id=card.agent_id,
        status=status,
        output_summary=output_text,
        output_hash=sha256_hex(f"{frame.frame_id}|{card.agent_id}|{output_text}"),
        latency_ms=latency_ms,
        quality_score=round(max(0.0, min(1.0, adjusted_quality)), 4),
        verified=verified,
    )

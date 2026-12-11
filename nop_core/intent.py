"""API 1: NOP-IR Intent Encapsulation Layer + AP2 Spending Mandate Guard."""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from .models import (
    DEFAULT_CURRENCY,
    IntelligentValueFrame,
    IntentConstraints,
    IntentPayload,
    SpendingMandate,
)


# Deterministic keyword-to-intent mapping for V0.1 zero-dependency core.
# Can be backed by any LLM extractor via Protocol Adapter without changing the Frame schema.
INTENT_RULES: List[Tuple[str, str, List[str], List[str]]] = [
    (
        "QUERY_AND_PURCHASE",
        "Agentic_Commerce",
        ["commerce", "ucp", "acp", "checkout"],
        ["买", "购买", "下单", "采购", "货源", "进货", "buy", "purchase", "procure", "checkout", "shop"],
    ),
    (
        "DEEP_REASONING",
        "Analysis_And_Architecture",
        ["reasoning", "code", "architecture"],
        ["推理", "架构", "代码", "算法", "审计", "分析", "reason", "architect", "debug", "audit", "math"],
    ),
    (
        "CONTENT_AND_HOOK",
        "Attention_Distribution",
        ["content", "hook", "video_script"],
        ["爆款", "视频", "钩子", "文案", "脚本", "矩阵", "tiktok", "hook", "viral", "script", "video"],
    ),
    (
        "TRANSLATE_AND_LOCALIZE",
        "Cross_Border_Ops",
        ["translation", "localization"],
        ["翻译", "本地化", "出海", "阿拉伯", "英语", "translate", "localize", "multilingual"],
    ),
    (
        "SEARCH_AND_VERIFY",
        "Real_Time_Intelligence",
        ["search", "verification"],
        ["搜索", "查证", "趋势", "热点", "情报", "search", "verify", "trend", "radar"],
    ),
]


class MandateValidationError(ValueError):
    """Raised when an AP2 spending mandate is invalid, expired, or exceeded."""


def create_mandate(
    principal_id: str,
    agent_id: str,
    max_amount: float,
    signing_secret: str,
    currency: str = DEFAULT_CURRENCY,
    ttl_seconds: int = 3600,
    allowed_actions: Optional[List[str]] = None,
) -> SpendingMandate:
    mandate = SpendingMandate(
        mandate_id=f"mnd_{uuid.uuid4().hex[:10]}",
        principal_id=principal_id,
        agent_id=agent_id,
        max_amount=max_amount,
        currency=currency,
        expires_at=time.time() + ttl_seconds,
        allowed_actions=allowed_actions or ["*"],
    )
    mandate.sign(signing_secret)
    return mandate


def normalize_intent(
    raw_input: str,
    action: Optional[str] = None,
    context: Optional[str] = None,
    goal: Optional[str] = None,
    constraints: Optional[Dict[str, Any]] = None,
    required_capabilities: Optional[List[str]] = None,
) -> IntentPayload:
    """Distill messy natural language into the 4-part NOP-IR schema."""
    lowered = raw_input.lower()
    inferred_action = "GENERAL_TASK"
    inferred_context = "Universal_Agent_Network"
    inferred_caps: List[str] = ["general"]

    for rule_action, rule_context, rule_caps, keywords in INTENT_RULES:
        if any(kw in lowered for kw in keywords):
            inferred_action = rule_action
            inferred_context = rule_context
            inferred_caps = list(rule_caps)
            break

    c_in = constraints or {}
    parsed_constraints = IntentConstraints(
        max_cost=float(c_in.get("max_cost", 0.05)),
        currency=str(c_in.get("currency", DEFAULT_CURRENCY)),
        max_latency_ms=int(c_in.get("max_latency_ms", 3000)),
        min_accuracy=float(c_in.get("min_accuracy", 0.85)),
        allowed_rails=list(c_in.get("allowed_rails", ["nop-credit", "x402", "mpp"])),
    )

    return IntentPayload(
        action=action or inferred_action,
        context=context or inferred_context,
        goal=goal or f"Fulfill:{(action or inferred_action)}",
        constraints=parsed_constraints,
        raw_input=raw_input.strip(),
        required_capabilities=required_capabilities or inferred_caps,
    )


def verify_mandate_for_frame(
    mandate: SpendingMandate,
    source_agent_id: str,
    action: str,
    requested_value: float,
    currency: str,
    signing_secret: str,
) -> None:
    """Enforce AP2 spending limits before routing or moving value."""
    if not mandate.verify(signing_secret):
        raise MandateValidationError("AP2 mandate signature invalid or expired.")
    if mandate.agent_id != source_agent_id:
        raise MandateValidationError(
            f"Mandate bound to agent '{mandate.agent_id}', not '{source_agent_id}'."
        )
    if mandate.currency != currency:
        raise MandateValidationError(
            f"Mandate currency '{mandate.currency}' != requested '{currency}'."
        )
    if requested_value > mandate.max_amount:
        raise MandateValidationError(
            f"Requested value {requested_value} exceeds AP2 mandate limit {mandate.max_amount}."
        )
    if "*" not in mandate.allowed_actions and action not in mandate.allowed_actions:
        raise MandateValidationError(
            f"Action '{action}' not permitted by AP2 mandate ({mandate.allowed_actions})."
        )


def encapsulate_intent(
    raw_input: str,
    source_agent_id: str,
    value_attached: float,
    signing_secret: str,
    mandate: Optional[SpendingMandate] = None,
    action: Optional[str] = None,
    context: Optional[str] = None,
    goal: Optional[str] = None,
    constraints: Optional[Dict[str, Any]] = None,
    required_capabilities: Optional[List[str]] = None,
    data_payload: Optional[Dict[str, Any]] = None,
    payment_rail: str = "nop-credit",
) -> IntelligentValueFrame:
    """Package raw request into a validated Intelligent Value Frame."""
    if value_attached < 0:
        raise ValueError("value_attached must be non-negative.")

    intent = normalize_intent(
        raw_input=raw_input,
        action=action,
        context=context,
        goal=goal,
        constraints=constraints,
        required_capabilities=required_capabilities,
    )

    if value_attached > intent.constraints.max_cost:
        raise ValueError(
            f"value_attached ({value_attached}) exceeds constraint max_cost ({intent.constraints.max_cost})."
        )

    if mandate is not None:
        verify_mandate_for_frame(
            mandate=mandate,
            source_agent_id=source_agent_id,
            action=intent.action,
            requested_value=value_attached,
            currency=intent.constraints.currency,
            signing_secret=signing_secret,
        )

    return IntelligentValueFrame(
        source_agent_id=source_agent_id,
        intent=intent,
        data_payload=data_payload or {},
        value_attached=round(value_attached, 6),
        payment_rail=payment_rail,
        mandate=mandate,
    )

"""Pluggable Live Model & External A2A/MCP Adapters (Zero External Dependencies).

Supports:
- local://...              -> Built-in deterministic reference nodes (works offline with 0 keys)
- openai://model           -> Real OpenAI or any OpenAI-compatible relay (OPENAI_API_KEY / OPENAI_BASE_URL)
- anthropic://model        -> Real Claude Messages API (ANTHROPIC_API_KEY / ANTHROPIC_BASE_URL)
- gemini://model           -> Real Google Gemini API (GEMINI_API_KEY)
- http:// or https://      -> Any external A2A / MCP HTTP agent node
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from .models import AgentCard, PROTOCOL_ID


def load_dotenv(dotenv_path: str = ".env") -> None:
    """Minimal safe .env loader without external dependencies; never overrides existing env vars."""
    if not os.path.exists(dotenv_path):
        return
    with open(dotenv_path, "r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


def build_system_prompt(translated_request: Dict[str, Any]) -> str:
    memories: List[Dict[str, Any]] = translated_request.get("payload", {}).get("recalled_memories", [])
    mem_block = ""
    if memories:
        lines = [f"- [{m.get('category', 'mem')}] {m.get('content', '')}" for m in memories]
        mem_block = "\n\nPortable NOP Memory Chip Context:\n" + "\n".join(lines)
    return (
        f"You are an autonomous agent node connected to NOP Protocol ({PROTOCOL_ID}).\n"
        f"Normalized Action: {translated_request.get('action')}\n"
        f"Context: {translated_request.get('context')}\n"
        f"Goal: {translated_request.get('goal')}\n"
        f"Respond concisely, directly, and factually with actionable output."
        f"{mem_block}"
    )


def build_openai_payload(model: str, translated_request: Dict[str, Any]) -> Dict[str, Any]:
    params = translated_request.get("parameters", {})
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": build_system_prompt(translated_request)},
            {"role": "user", "content": str(translated_request.get("input", ""))},
        ],
        "temperature": float(params.get("temperature", 0.4)),
        "max_tokens": int(params.get("max_tokens", 800)),
    }


def build_anthropic_payload(model: str, translated_request: Dict[str, Any]) -> Dict[str, Any]:
    params = translated_request.get("parameters", {})
    return {
        "model": model,
        "max_tokens": int(params.get("max_tokens", 800)),
        "system": build_system_prompt(translated_request),
        "messages": [{"role": "user", "content": str(translated_request.get("input", ""))}],
    }


def build_gemini_payload(translated_request: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "systemInstruction": {"parts": [{"text": build_system_prompt(translated_request)}]},
        "contents": [
            {"role": "user", "parts": [{"text": str(translated_request.get("input", ""))}]}
        ],
    }


def _http_post_json(url: str, headers: Dict[str, str], payload: Dict[str, Any], timeout: int = 30) -> Dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def execute_node(card: AgentCard, translated_request: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch a translated NOP request to a live provider, HTTP A2A endpoint, or local node."""
    endpoint = card.endpoint
    t0 = time.time()

    if endpoint.startswith("openai://"):
        model = endpoint.split("openai://", 1)[1]
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        if not api_key:
            return {
                "status": "FAILED",
                "output": "ERROR: OPENAI_API_KEY not configured in environment/.env",
                "quality_score": 0.0,
                "latency_ms": 1,
                "provider_mode": "live_missing_key",
            }
        payload = build_openai_payload(model, translated_request)
        resp = _http_post_json(
            f"{base_url}/chat/completions",
            {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            payload,
        )
        content = resp["choices"][0]["message"]["content"]
        return {
            "status": "SUCCESS",
            "output": content,
            "quality_score": 0.94,
            "latency_ms": int((time.time() - t0) * 1000),
            "provider_mode": "live_openai",
        }

    if endpoint.startswith("anthropic://"):
        model = endpoint.split("anthropic://", 1)[1]
        api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        base_url = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1").rstrip("/")
        if not api_key:
            return {
                "status": "FAILED",
                "output": "ERROR: ANTHROPIC_API_KEY not configured in environment/.env",
                "quality_score": 0.0,
                "latency_ms": 1,
                "provider_mode": "live_missing_key",
            }
        payload = build_anthropic_payload(model, translated_request)
        resp = _http_post_json(
            f"{base_url}/messages",
            {
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
            payload,
        )
        blocks = resp.get("content", [])
        text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        return {
            "status": "SUCCESS",
            "output": text,
            "quality_score": 0.95,
            "latency_ms": int((time.time() - t0) * 1000),
            "provider_mode": "live_anthropic",
        }

    if endpoint.startswith("gemini://"):
        model = endpoint.split("gemini://", 1)[1]
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            return {
                "status": "FAILED",
                "output": "ERROR: GEMINI_API_KEY not configured in environment/.env",
                "quality_score": 0.0,
                "latency_ms": 1,
                "provider_mode": "live_missing_key",
            }
        payload = build_gemini_payload(translated_request)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        resp = _http_post_json(url, {"Content-Type": "application/json"}, payload)
        parts = resp["candidates"][0]["content"]["parts"]
        text = "\n".join(p.get("text", "") for p in parts if "text" in p)
        return {
            "status": "SUCCESS",
            "output": text,
            "quality_score": 0.94,
            "latency_ms": int((time.time() - t0) * 1000),
            "provider_mode": "live_gemini",
        }

    if endpoint.startswith("http://") or endpoint.startswith("https://"):
        resp = _http_post_json(
            endpoint,
            {"Content-Type": "application/json", "X-NOP-Protocol": PROTOCOL_ID},
            translated_request,
        )
        return {
            "status": resp.get("status", "SUCCESS"),
            "output": resp.get("output", json.dumps(resp, ensure_ascii=False)[:300]),
            "quality_score": float(resp.get("quality_score", 0.92)),
            "latency_ms": int((time.time() - t0) * 1000),
            "provider_mode": "live_http_a2a",
        }

    # Built-in deterministic local reference nodes (always work cleanly offline with 0 keys)
    if endpoint == "local://flaky-cheap":
        return {
            "status": "SUCCESS",
            "output": "ERROR: truncated hallucinated response with missing required fields",
            "quality_score": 0.42,
            "latency_ms": 2450,
            "provider_mode": "local_flaky_eval",
        }

    action = translated_request.get("action", "GENERAL_TASK")
    user_input = translated_request.get("input", "")
    memories = translated_request.get("payload", {}).get("recalled_memories", [])
    mem_note = f" | 载入记忆芯片 {len(memories)} 条" if memories else ""

    if action == "QUERY_AND_PURCHASE":
        out = (
            f"[{card.name} · {card.protocol}] 已完成 UCP/ACP 跨目录比价与验厂清单："
            f"目标「{user_input[:60]}」-> 推荐 3 家源头供应商（单价在预算内，支持 AP2 授权托管下单）{mem_note}。"
        )
    elif action == "CONTENT_AND_HOOK":
        out = (
            f"[{card.name} · {card.protocol}] 已针对「{user_input[:60]}」生成 3 条 2 秒停滑钩子："
            f"(1) 反常识痛点开场 (2) 实拍前后对比 (3) 价格锚点冲击，已匹配多语种分发节奏{mem_note}。"
        )
    elif action == "DEEP_REASONING":
        out = (
            f"[{card.name} · {card.protocol}] 已完成架构与边界审计：「{user_input[:60]}」"
            f"-> 关键风险已标出：并发幂等、状态落盘与失败回滚闭环{mem_note}。"
        )
    else:
        out = (
            f"[{card.name} · {card.protocol}] 已完成 {action} 任务交付：「{user_input[:80]}」{mem_note}。"
        )

    return {
        "status": "SUCCESS",
        "output": out,
        "quality_score": min(0.99, max(0.88, card.accuracy_score)),
        "latency_ms": card.avg_latency_ms,
        "provider_mode": "local_reference",
    }


def detect_configured_providers() -> Dict[str, bool]:
    """Report which live external API providers have env vars ready (never exposes key values!)."""
    return {
        "openai_compatible": bool(os.environ.get("OPENAI_API_KEY", "").strip()),
        "anthropic": bool(os.environ.get("ANTHROPIC_API_KEY", "").strip()),
        "gemini": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
    }

"""Zero-dependency HTTP server & Command Center host for NOP Protocol V0.2 (Cloud-Ready)."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from urllib.parse import parse_qs, urlparse
from typing import Any, Dict, Optional, Tuple, Union

from .engine import DEFAULT_CALLER_ID, NOPEngine
from .intent import MandateValidationError
from .models import AgentCard, ExecutionProof, PROTOCOL_ID, SpendingMandate
from .router import RoutingError
from .settlement import SettlementError


WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


def _parse_mandate(raw: Optional[Dict[str, Any]]) -> Optional[SpendingMandate]:
    if not raw:
        return None
    return SpendingMandate(
        mandate_id=raw["mandate_id"],
        principal_id=raw["principal_id"],
        agent_id=raw["agent_id"],
        max_amount=float(raw["max_amount"]),
        currency=raw.get("currency", "NC"),
        expires_at=float(raw["expires_at"]),
        allowed_actions=list(raw.get("allowed_actions", ["*"])),
        signature=raw.get("signature", ""),
    )


def resolve_public_base_url(
    headers: Dict[str, str], fallback_base_url: str
) -> str:
    """Determine public HTTPS URL for /.well-known/agent.json behind proxies (Cloudflare/Render/Fly)."""
    configured = os.environ.get("NOP_PUBLIC_URL", "").strip().rstrip("/")
    if configured:
        return configured
    host = headers.get("host", "").strip()
    if host:
        proto = headers.get("x-forwarded-proto", "").strip()
        if not proto:
            proto = "http" if host.startswith(("127.0.0.1", "localhost")) else "https"
        return f"{proto}://{host}"
    return fallback_base_url.rstrip("/")


class NOPHTTPApp:
    """Transport-agnostic HTTP router for NOP V0.2 (API + Command Center UI + CORS)."""

    def __init__(self, engine: NOPEngine) -> None:
        self.engine = engine

    def _load_ui_html(self) -> str:
        index_path = os.path.join(WEB_DIR, "index.html")
        if not os.path.exists(index_path):
            return "<h1>NOP Protocol V0.2 Running</h1><p>UI file missing.</p>"
        with open(index_path, "r", encoding="utf-8") as fh:
            return fh.read()

    def handle(
        self,
        method: str,
        raw_path: str,
        headers: Optional[Dict[str, str]] = None,
        body: Optional[Dict[str, Any]] = None,
        base_url: str = "http://127.0.0.1:8787",
    ) -> Tuple[int, Dict[str, str], Union[Dict[str, Any], str]]:
        parsed = urlparse(raw_path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        hdrs = {k.lower(): v for k, v in (headers or {}).items()}
        payload = body or {}
        public_base = resolve_public_base_url(hdrs, base_url)
        resp_headers: Dict[str, str] = {
            "X-NOP-Protocol": PROTOCOL_ID,
            "Content-Type": "application/json; charset=utf-8",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, Authorization, X-PAYMENT, X-NOP-Protocol",
            "Access-Control-Expose-Headers": "X-PAYMENT-REQUIRED, X-NOP-Protocol",
        }

        if method.upper() == "OPTIONS":
            return 204, resp_headers, ""

        if method.upper() == "GET":
            if path == "/mcp":
                return 200, resp_headers, {
                    "protocol": "model-context-protocol",
                    "transport": "streamable-http",
                    "endpoint": f"{public_base}/mcp",
                    "tools": [
                        {"name": "nop_route_and_execute", "description": "Route intent across A2A/MCP/LLM nodes with escrow settlement"},
                        {"name": "nop_tiktok_hook_engine", "description": "NOP Node #0 viral hook generator"},
                        {"name": "nop_list_nodes", "description": "List registered nodes & live NOP-Score telemetry"},
                        {"name": "nop_memory_recall", "description": "Recall portable ZHENWO memory chip entries"},
                        {"name": "nop_memory_save", "description": "Save new entry into portable ZHENWO memory chip"},
                        {"name": "nop_ledger_status", "description": "Inspect SQLite ACID balances and receipts"},
                    ],
                }
            if path in ("/", "/index.html"):
                resp_headers["Content-Type"] = "text/html; charset=utf-8"
                return 200, resp_headers, self._load_ui_html()
            if path == "/robots.txt":
                resp_headers["Content-Type"] = "text/plain; charset=utf-8"
                return 200, resp_headers, "User-agent: *\nAllow: /\nAllow: /.well-known/agent.json\n"
            if path == "/.well-known/agent.json":
                return 200, resp_headers, self.engine.well_known_agent_card(public_base)
            if path == "/health":
                return 200, resp_headers, {"status": "AWAKEN", "protocol_id": PROTOCOL_ID, "public_url": public_base}
            if path == "/v1/status":
                status = self.engine.system_status()
                status["public_url"] = public_base
                return 200, resp_headers, status
            if path == "/v1/agents":
                cards = [c.to_a2a_well_known() for c in self.engine.registry.list_all()]
                return 200, resp_headers, {"agents": cards, "count": len(cards)}
            if path == "/v1/ledger":
                return 200, resp_headers, self.engine.ledger.snapshot()
            if path == "/v1/traces":
                return 200, resp_headers, {"traces": self.engine.tracer.read_recent(60)}
            if path == "/v1/memory":
                owner = qs.get("owner_id", [DEFAULT_CALLER_ID])[0]
                mems = self.engine.memory.list_memories(owner)
                return 200, resp_headers, {"owner_id": owner, "memories": mems, "count": len(mems)}
            if path == "/v1/memory/export":
                owner = qs.get("owner_id", [DEFAULT_CALLER_ID])[0]
                return 200, resp_headers, self.engine.memory.export_chip(owner)
            return 404, resp_headers, {"error": f"Unknown GET endpoint: {path}"}

        if method.upper() == "POST":
            try:
                if path == "/mcp":
                    rpc_id = payload.get("id")
                    rpc_method = payload.get("method", "")
                    rpc_params = payload.get("params") or {}
                    if rpc_method == "initialize":
                        return 200, resp_headers, {
                            "jsonrpc": "2.0",
                            "id": rpc_id,
                            "result": {
                                "protocolVersion": "2025-03-26",
                                "capabilities": {"tools": {"listChanged": False}},
                                "serverInfo": {"name": "nop-protocol-mcp", "version": "0.4.0"},
                            },
                        }
                    if rpc_method in ("notifications/initialized", "ping"):
                        return 200, resp_headers, {"jsonrpc": "2.0", "id": rpc_id, "result": {}}
                    if rpc_method == "tools/list":
                        _, _, info = self.handle("GET", "/mcp", headers, None, base_url)
                        assert isinstance(info, dict)
                        return 200, resp_headers, {
                            "jsonrpc": "2.0",
                            "id": rpc_id,
                            "result": {"tools": info["tools"]},
                        }
                    if rpc_method == "tools/call":
                        tname = rpc_params.get("name", "")
                        targs = rpc_params.get("arguments") or {}
                        if tname == "nop_list_nodes":
                            out_obj: Any = {
                                "count": len(self.engine.registry.list_all()),
                                "nodes": [c.to_a2a_well_known() for c in self.engine.registry.list_all()],
                            }
                        elif tname == "nop_ledger_status":
                            out_obj = self.engine.ledger.snapshot()
                        elif tname == "nop_memory_recall":
                            out_obj = {
                                "memories": self.engine.memory.recall(
                                    owner_id=targs.get("owner_id", DEFAULT_CALLER_ID),
                                    query=str(targs.get("query", "")),
                                    top_k=5,
                                )
                            }
                        elif tname == "nop_memory_save":
                            out_obj = self.engine.memory.add(
                                owner_id=targs.get("owner_id", DEFAULT_CALLER_ID),
                                content=str(targs.get("content", "")),
                                category=targs.get("category", "preference"),
                                tags=targs.get("tags", []),
                            )
                        elif tname in ("nop_route_and_execute", "nop_tiktok_hook_engine"):
                            raw_q = (
                                str(targs.get("raw_input", ""))
                                if tname == "nop_route_and_execute"
                                else f"生成 TikTok 爆款钩子：{targs.get('product_and_market', '')}"
                            )
                            budget = float(targs.get("budget_nc", 0.02))
                            mandate = self.engine.issue_mandate("human_qisheng", DEFAULT_CALLER_ID, max(budget, 0.05))
                            out_obj = self.engine.run_voyage(
                                raw_input=raw_q,
                                source_agent_id=DEFAULT_CALLER_ID,
                                value_attached=budget,
                                mandate=mandate,
                                preferred_agent_id="node_content_brain" if tname == "nop_tiktok_hook_engine" else targs.get("preferred_agent_id"),
                                use_memory=True,
                            )
                        else:
                            return 400, resp_headers, {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": f"Unknown MCP tool: {tname}"}}
                        return 200, resp_headers, {
                            "jsonrpc": "2.0",
                            "id": rpc_id,
                            "result": {"content": [{"type": "text", "text": json.dumps(out_obj, ensure_ascii=False, indent=2)}]},
                        }
                    return 400, resp_headers, {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": f"Unsupported MCP method: {rpc_method}"}}

                if path == "/v1/agents/register":
                    card = AgentCard(
                        agent_id=payload["agent_id"],
                        name=payload["name"],
                        description=payload.get("description", ""),
                        endpoint=payload["endpoint"],
                        protocol=payload.get("protocol", "a2a/1.0"),
                        capabilities=list(payload.get("capabilities", ["general"])),
                        payment_rails=list(payload.get("payment_rails", ["nop-credit", "x402"])),
                        unit_cost=float(payload.get("unit_cost", 0.005)),
                        currency=payload.get("currency", "NC"),
                        accuracy_score=float(payload.get("accuracy_score", 0.90)),
                        avg_latency_ms=int(payload.get("avg_latency_ms", 600)),
                        reliability_score=float(payload.get("reliability_score", 0.95)),
                    )
                    self.engine.registry.register(card)
                    return 201, resp_headers, {"registered": card.to_a2a_well_known()}

                if path == "/v1/accounts/deposit":
                    bal = self.engine.ledger.credit_account(
                        account_id=payload["account_id"],
                        amount=float(payload["amount"]),
                        currency=payload.get("currency", "NC"),
                    )
                    return 200, resp_headers, {"account_id": payload["account_id"], "balance": bal}

                if path == "/v1/mandates/issue":
                    mandate = self.engine.issue_mandate(
                        principal_id=payload.get("principal_id", "human_qisheng"),
                        agent_id=payload.get("agent_id", DEFAULT_CALLER_ID),
                        max_amount=float(payload["max_amount"]),
                        currency=payload.get("currency", "NC"),
                        ttl_seconds=int(payload.get("ttl_seconds", 3600)),
                        allowed_actions=payload.get("allowed_actions"),
                    )
                    return 201, resp_headers, {"mandate": mandate.to_dict()}

                if path == "/v1/memory":
                    mem = self.engine.memory.add(
                        owner_id=payload.get("owner_id", DEFAULT_CALLER_ID),
                        content=payload["content"],
                        category=payload.get("category", "preference"),
                        tags=payload.get("tags", []),
                        importance=float(payload.get("importance", 0.85)),
                    )
                    return 201, resp_headers, {"memory": mem}

                if path == "/v1/memory/delete":
                    deleted = self.engine.memory.delete(payload["memory_id"])
                    return 200, resp_headers, {"deleted": deleted, "memory_id": payload["memory_id"]}

                if path == "/v1/memory/import":
                    count = self.engine.memory.import_chip(
                        chip=payload["chip"],
                        target_owner_id=payload.get("target_owner_id"),
                    )
                    return 200, resp_headers, {"imported": count}

                if path == "/v1/intent/encapsulate":
                    frame = self.engine.api_encapsulate(
                        raw_input=payload["raw_input"],
                        source_agent_id=payload["source_agent_id"],
                        value_attached=float(payload["value_attached"]),
                        mandate=_parse_mandate(payload.get("mandate")),
                        action=payload.get("action"),
                        context=payload.get("context"),
                        goal=payload.get("goal"),
                        constraints=payload.get("constraints"),
                        required_capabilities=payload.get("required_capabilities"),
                        data_payload=payload.get("data_payload"),
                        payment_rail=payload.get("payment_rail", "nop-credit"),
                        use_memory=bool(payload.get("use_memory", True)),
                    )
                    return 200, resp_headers, {"frame": frame.to_dict()}

                if path == "/v1/router/dispatch":
                    frame_id = payload["frame_id"]
                    frame = self.engine._frames.get(frame_id)
                    if frame is None:
                        return 404, resp_headers, {"error": f"Frame '{frame_id}' not found."}
                    decision = self.engine.api_dispatch(
                        frame=frame,
                        preferred_agent_id=payload.get("preferred_agent_id"),
                    )
                    return 200, resp_headers, {"frame": frame.to_dict(), "routing": decision.to_dict()}

                if path == "/v1/settlement/commit":
                    frame_id = payload["frame_id"]
                    frame = self.engine._frames.get(frame_id)
                    if frame is None:
                        return 404, resp_headers, {"error": f"Frame '{frame_id}' not found."}
                    proof_in = payload["execution_proof"]
                    proof = ExecutionProof(
                        frame_id=frame.frame_id,
                        target_agent_id=frame.target_agent_id or "",
                        status=proof_in["status"],
                        output_summary=proof_in.get("output_summary", ""),
                        output_hash=proof_in.get("output_hash", ""),
                        latency_ms=int(proof_in.get("latency_ms", 500)),
                        quality_score=float(proof_in.get("quality_score", 0.0)),
                        verified=bool(proof_in.get("verified", False)),
                    )
                    updated = self.engine.api_commit_settlement(frame=frame, proof=proof)
                    return 200, resp_headers, {"frame": updated.to_dict()}

                if path == "/v1/voyage":
                    x_payment = hdrs.get("x-payment")
                    value_attached = float(payload.get("value_attached", 0.0))
                    if value_attached <= 0 and not x_payment:
                        challenge = {
                            "error": "Payment Required",
                            "protocol": "x402+nop-0x00",
                            "accepts": [
                                {
                                    "scheme": "escrow-exact",
                                    "rail": "nop-credit",
                                    "min_amount": 0.001,
                                    "currency": "NC",
                                    "pay_to": "nop_escrow_hub",
                                },
                                {
                                    "scheme": "exact",
                                    "rail": "x402",
                                    "asset": "USDC",
                                    "min_amount": 0.001,
                                },
                            ],
                        }
                        resp_headers["X-PAYMENT-REQUIRED"] = json.dumps(challenge["accepts"])
                        return 402, resp_headers, challenge

                    if value_attached <= 0 and x_payment:
                        parsed_payment = json.loads(x_payment)
                        value_attached = float(parsed_payment.get("amount", 0.01))

                    mandate = _parse_mandate(payload.get("mandate"))
                    if mandate is None and payload.get("mandate_max_amount") is not None:
                        mandate = self.engine.issue_mandate(
                            principal_id="human_qisheng",
                            agent_id=payload.get("source_agent_id", DEFAULT_CALLER_ID),
                            max_amount=float(payload["mandate_max_amount"]),
                        )

                    result = self.engine.run_voyage(
                        raw_input=payload["raw_input"],
                        source_agent_id=payload.get("source_agent_id", DEFAULT_CALLER_ID),
                        value_attached=value_attached,
                        mandate=mandate,
                        constraints=payload.get("constraints"),
                        preferred_agent_id=payload.get("preferred_agent_id") or None,
                        payment_rail=payload.get("payment_rail", "nop-credit"),
                        data_payload=payload.get("data_payload"),
                        use_memory=bool(payload.get("use_memory", True)),
                        remember_outcome=bool(payload.get("remember_outcome", False)),
                    )
                    return 200, resp_headers, result

                return 404, resp_headers, {"error": f"Unknown POST endpoint: {path}"}

            except MandateValidationError as exc:
                return 403, resp_headers, {"error": str(exc), "code": "AP2_MANDATE_REJECTED"}
            except SettlementError as exc:
                return 402, resp_headers, {"error": str(exc), "code": "PAYMENT_OR_ESCROW_ERROR"}
            except (RoutingError, ValueError, KeyError) as exc:
                return 400, resp_headers, {"error": str(exc), "code": "INVALID_REQUEST_OR_ROUTE"}
            except Exception as exc:
                return 500, resp_headers, {"error": str(exc), "code": "INTERNAL_ERROR"}

        return 405, resp_headers, {"error": f"Method not allowed: {method}"}


def create_server(
    engine: NOPEngine, host: str = "127.0.0.1", port: int = 8787
) -> ThreadingHTTPServer:
    app = NOPHTTPApp(engine)

    class NOPRequestHandler(BaseHTTPRequestHandler):
        def _send(
            self,
            status_code: int,
            headers: Dict[str, str],
            payload: Union[Dict[str, Any], str],
        ) -> None:
            if isinstance(payload, str):
                body = payload.encode("utf-8")
            else:
                body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Length", str(len(body)))
            for k, v in headers.items():
                self.send_header(k, v)
            self.end_headers()
            if body:
                self.wfile.write(body)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            return json.loads(raw) if raw.strip() else {}

        def log_message(self, format: str, *args: Any) -> None:
            if os.environ.get("NOP_HTTP_VERBOSE") == "1":
                super().log_message(format, *args)

        def do_OPTIONS(self) -> None:
            base_url = f"http://{self.server.server_address[0]}:{self.server.server_address[1]}"
            status, headers, payload = app.handle(
                "OPTIONS", self.path, dict(self.headers.items()), None, base_url
            )
            self._send(status, headers, payload)

        def do_GET(self) -> None:
            base_url = f"http://{self.server.server_address[0]}:{self.server.server_address[1]}"
            status, headers, payload = app.handle(
                "GET", self.path, dict(self.headers.items()), None, base_url
            )
            self._send(status, headers, payload)

        def do_POST(self) -> None:
            base_url = f"http://{self.server.server_address[0]}:{self.server.server_address[1]}"
            try:
                body = self._read_json()
            except json.JSONDecodeError as exc:
                self._send(
                    400,
                    {
                        "X-NOP-Protocol": PROTOCOL_ID,
                        "Content-Type": "application/json; charset=utf-8",
                    },
                    {"error": f"Invalid JSON: {exc}"},
                )
                return
            status, headers, payload = app.handle(
                "POST", self.path, dict(self.headers.items()), body, base_url
            )
            self._send(status, headers, payload)

    return ThreadingHTTPServer((host, port), NOPRequestHandler)


def main() -> None:
    cloud_port = os.environ.get("PORT", "").strip()
    default_host = "0.0.0.0" if cloud_port else "127.0.0.1"
    host = os.environ.get("NOP_HOST", default_host)
    port = int(cloud_port or os.environ.get("NOP_PORT", "8787"))
    data_dir = os.environ.get("NOP_DATA_DIR", "./data")
    engine = NOPEngine(data_dir=data_dir)
    server = create_server(engine, host=host, port=port)
    public = os.environ.get("NOP_PUBLIC_URL") or f"http://{host}:{port}"
    print(f"[NOP-0x00] AWAKEN — Command Center: {public}/")
    print(f"[NOP-0x00] Standard A2A Agent Card: {public}/.well-known/agent.json")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[NOP-0x00] Shutting down cleanly.")
        server.server_close()


if __name__ == "__main__":
    main()

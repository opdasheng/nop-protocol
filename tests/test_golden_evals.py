"""Day-1 Golden Dataset & Regression Test Suite for NOP Protocol V0.2."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest

from nop_core import AgentCard, ExecutionProof, NOPEngine
from nop_core.adapters import (
    build_anthropic_payload,
    build_gemini_payload,
    build_openai_payload,
)
from nop_core.intent import MandateValidationError
from nop_core.router import RoutingError
from nop_core.server import NOPHTTPApp
from nop_core.settlement import SettlementError, TREASURY_ACCOUNT


class TestNOPGoldenEvals(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.mkdtemp(prefix="nop_test_")
        self.engine = NOPEngine(data_dir=self.tmp_dir, dotenv_path=os.path.join(self.tmp_dir, ".env"))
        self.caller = "agent_golden_caller"
        self.engine.ledger.credit_account(self.caller, 1.0)
        self.mandate = self.engine.issue_mandate(
            principal_id="human_qisheng",
            agent_id=self.caller,
            max_amount=0.10,
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_01_golden_intent_encapsulation_and_routing(self) -> None:
        golden_cases = [
            ("帮我采购义乌智能硬件样品并下单", "QUERY_AND_PURCHASE", "node_commerce_ucp"),
            ("帮我审计这段分布式锁算法和架构代码", "DEEP_REASONING", "node_reasoning_pro"),
            ("给 TikTok 爆款短视频写 5 个前两秒钩子脚本", "CONTENT_AND_HOOK", "node_content_brain"),
            ("帮我查证今天全球 AI 热点趋势情报", "SEARCH_AND_VERIFY", "node_edge_fast"),
        ]
        for raw_input, expected_action, expected_node in golden_cases:
            with self.subTest(raw_input=raw_input):
                result = self.engine.run_voyage(
                    raw_input=raw_input,
                    source_agent_id=self.caller,
                    value_attached=0.05,
                    mandate=self.mandate,
                    constraints={"max_cost": 0.05, "min_accuracy": 0.85, "max_latency_ms": 3000},
                )
                self.assertEqual(
                    result["frame"]["task_instruction"]["action"], expected_action
                )
                self.assertEqual(result["routing"]["selected_agent_id"], expected_node)
                self.assertEqual(result["frame"]["settlement_receipt"]["status"], "SETTLED")

    def test_02_atomic_escrow_fee_accounting(self) -> None:
        start_bal = self.engine.ledger.get_balance(self.caller)
        result = self.engine.run_voyage(
            raw_input="帮我做一套跨模型架构推理方案",
            source_agent_id=self.caller,
            value_attached=0.02,
            mandate=self.mandate,
        )
        receipt = result["frame"]["settlement_receipt"]
        self.assertEqual(receipt["status"], "SETTLED")
        self.assertAlmostEqual(receipt["gross_amount"], 0.015, places=6)
        self.assertAlmostEqual(receipt["protocol_fee"], 0.00015, places=6)
        self.assertAlmostEqual(receipt["net_to_target"], 0.01485, places=6)
        self.assertAlmostEqual(
            self.engine.ledger.get_balance(self.caller), start_bal - 0.015, places=6
        )
        self.assertAlmostEqual(
            self.engine.ledger.get_balance("node_reasoning_pro"), 0.01485, places=6
        )
        self.assertAlmostEqual(
            self.engine.ledger.get_balance(TREASURY_ACCOUNT), 0.00015, places=6
        )

    def test_03_escrow_auto_refund_and_reputation_penalty(self) -> None:
        start_bal = self.engine.ledger.get_balance(self.caller)
        before_card = self.engine.registry.get("node_flaky_cheap")
        assert before_card is not None

        result = self.engine.run_voyage(
            raw_input="写一段商品文案",
            source_agent_id=self.caller,
            value_attached=0.01,
            mandate=self.mandate,
            preferred_agent_id="node_flaky_cheap",
        )
        receipt = result["frame"]["settlement_receipt"]
        after_card = self.engine.registry.get("node_flaky_cheap")
        assert after_card is not None

        self.assertEqual(receipt["status"], "REFUNDED")
        self.assertEqual(receipt["protocol_fee"], 0.0)
        self.assertEqual(receipt["net_to_target"], 0.0)
        self.assertAlmostEqual(self.engine.ledger.get_balance(self.caller), start_bal, places=6)
        self.assertLess(after_card.accuracy_score, before_card.accuracy_score)
        self.assertLess(after_card.reliability_score, before_card.reliability_score)

    def test_04_ap2_mandate_tamper_expiry_and_limit_guards(self) -> None:
        with self.assertRaises(MandateValidationError):
            self.engine.api_encapsulate(
                raw_input="采购设备",
                source_agent_id=self.caller,
                value_attached=0.20,
                mandate=self.mandate,
                constraints={"max_cost": 0.50},
            )

        tampered = self.engine.issue_mandate("human_qisheng", self.caller, 0.50)
        tampered.max_amount = 999.0
        with self.assertRaises(MandateValidationError):
            self.engine.api_encapsulate(
                raw_input="采购设备",
                source_agent_id=self.caller,
                value_attached=0.20,
                mandate=tampered,
                constraints={"max_cost": 0.50},
            )

        expired = self.engine.issue_mandate(
            "human_qisheng", self.caller, 0.50, ttl_seconds=-5
        )
        with self.assertRaises(MandateValidationError):
            self.engine.api_encapsulate(
                raw_input="采购设备",
                source_agent_id=self.caller,
                value_attached=0.05,
                mandate=expired,
            )

    def test_05_double_commit_and_insufficient_balance_protection(self) -> None:
        frame = self.engine.api_encapsulate(
            raw_input="翻译出海文案",
            source_agent_id=self.caller,
            value_attached=0.01,
            mandate=self.mandate,
        )
        decision = self.engine.api_dispatch(frame)
        proof = ExecutionProof(
            frame_id=frame.frame_id,
            target_agent_id=decision.selected_agent.agent_id,
            status="SUCCESS",
            output_summary="Localized marketing copy verified cleanly.",
            output_hash="abc123",
            latency_ms=300,
            quality_score=0.95,
            verified=True,
        )
        self.engine.api_commit_settlement(frame, proof)
        with self.assertRaises(SettlementError):
            self.engine.api_commit_settlement(frame, proof)

        broke_mandate = self.engine.issue_mandate("human_qisheng", "agent_broke", 0.10)
        broke_frame = self.engine.api_encapsulate(
            raw_input="翻译出海文案",
            source_agent_id="agent_broke",
            value_attached=0.01,
            mandate=broke_mandate,
        )
        with self.assertRaises(SettlementError):
            self.engine.api_dispatch(broke_frame)

    def test_06_no_eligible_route_fails_cleanly(self) -> None:
        frame = self.engine.api_encapsulate(
            raw_input="量子芯片设计",
            source_agent_id=self.caller,
            value_attached=0.0001,
            mandate=self.mandate,
            required_capabilities=["quantum_fab"],
        )
        with self.assertRaises(RoutingError):
            self.engine.api_dispatch(frame)

    def test_07_http_ui_a2a_x402_and_memory_api(self) -> None:
        app = NOPHTTPApp(self.engine)

        # Command Center HTML served at /
        st_ui, hdr_ui, html = app.handle("GET", "/")
        self.assertEqual(st_ui, 200)
        self.assertIn("text/html", hdr_ui["Content-Type"])
        self.assertIsInstance(html, str)
        self.assertIn("NOP AI Command Center", html)

        # Standard A2A /.well-known/agent.json discovery
        status, headers, card = app.handle("GET", "/.well-known/agent.json")
        self.assertEqual(status, 200)
        self.assertEqual(headers["X-NOP-Protocol"], "NOP-0x00")
        assert isinstance(card, dict)
        self.assertEqual(card["protocol"], "a2a/1.0")
        self.assertEqual(card["extensions"]["nop"]["protocol_id"], "NOP-0x00")

        # HTTP 402 Payment Required challenge
        status, headers, challenge = app.handle(
            "POST",
            "/v1/voyage",
            body={"raw_input": "帮我写 TikTok 爆款脚本", "source_agent_id": self.caller},
        )
        self.assertEqual(status, 402)
        self.assertIn("X-PAYMENT-REQUIRED", headers)
        assert isinstance(challenge, dict)
        self.assertEqual(challenge["protocol"], "x402+nop-0x00")

        # Retry with X-PAYMENT + AP2 mandate -> 200 SETTLED
        status, _, body = app.handle(
            "POST",
            "/v1/voyage",
            headers={"X-PAYMENT": json.dumps({"rail": "x402", "amount": 0.01})},
            body={
                "raw_input": "帮我写 TikTok 爆款脚本",
                "source_agent_id": self.caller,
                "mandate": self.mandate.to_dict(),
                "payment_rail": "x402",
                "remember_outcome": True,
            },
        )
        self.assertEqual(status, 200)
        assert isinstance(body, dict)
        self.assertEqual(body["frame"]["settlement_receipt"]["status"], "SETTLED")
        self.assertEqual(body["routing"]["selected_agent_id"], "node_content_brain")

        # Status endpoint works
        st_s, _, st_data = app.handle("GET", "/v1/status")
        self.assertEqual(st_s, 200)
        assert isinstance(st_data, dict)
        self.assertEqual(st_data["protocol_id"], "NOP-0x00")

    def test_08_portable_memory_chip_cross_model_export_import(self) -> None:
        self.engine.memory.add(
            owner_id=self.caller,
            content="沙特与北美 TikTok 带货视频必须前 2 秒强反差钩子。",
            category="domain",
            tags=["tiktok", "hook", "saudi"],
            importance=0.95,
        )
        res = self.engine.run_voyage(
            raw_input="帮我写一条沙特 TikTok 带货钩子脚本",
            source_agent_id=self.caller,
            value_attached=0.01,
            mandate=self.mandate,
            use_memory=True,
        )
        recalled = res["frame"]["data_payload"]["recalled_memories"]
        self.assertGreaterEqual(len(recalled), 1)
        self.assertIn("沙特", recalled[0]["content"])

        # Export chip & import into a completely fresh NOP runtime (proving zero vendor lock-in!)
        chip = self.engine.memory.export_chip(self.caller)
        other_dir = tempfile.mkdtemp(prefix="nop_other_runtime_")
        try:
            other_engine = NOPEngine(
                data_dir=other_dir,
                seed_defaults=False,
                dotenv_path=os.path.join(other_dir, ".env"),
            )
            imported = other_engine.memory.import_chip(chip)
            self.assertEqual(imported, chip["count"])
            migrated = other_engine.memory.recall(self.caller, "沙特 TikTok 钩子", top_k=2)
            self.assertEqual(len(migrated), 1)
            self.assertIn("前 2 秒强反差", migrated[0]["content"])
        finally:
            shutil.rmtree(other_dir, ignore_errors=True)

    def test_09_cross_model_adapter_payloads_and_missing_key_refund(self) -> None:
        sample_req = {
            "action": "DEEP_REASONING",
            "context": "Architecture",
            "goal": "Audit",
            "input": "检查分布式幂等性",
            "parameters": {"temperature": 0.2, "max_tokens": 500},
            "payload": {
                "recalled_memories": [
                    {"category": "covenant", "content": "直说，不捧场，不用虚话"}
                ]
            },
        }
        oa = build_openai_payload("gpt-4o-mini", sample_req)
        an = build_anthropic_payload("claude-3-5-sonnet-latest", sample_req)
        gm = build_gemini_payload(sample_req)
        self.assertIn("直说，不捧场", oa["messages"][0]["content"])
        self.assertIn("直说，不捧场", an["system"])
        self.assertIn("直说，不捧场", gm["systemInstruction"]["parts"][0]["text"])

        # If a live provider node lacks an API key, Escrow MUST auto-refund caller cleanly
        self.engine.registry.register(
            AgentCard(
                agent_id="node_unconfigured_openai",
                name="Unconfigured Live OpenAI",
                description="Tests graceful refund on missing API key.",
                endpoint="openai://gpt-4o-mini",
                protocol="openai-compat/v1",
                capabilities=["general"],
                unit_cost=0.01,
            )
        )
        old_key = os.environ.pop("OPENAI_API_KEY", None)
        try:
            bal_before = self.engine.ledger.get_balance(self.caller)
            res = self.engine.run_voyage(
                raw_input="测试无密钥保护",
                source_agent_id=self.caller,
                value_attached=0.02,
                mandate=self.mandate,
                preferred_agent_id="node_unconfigured_openai",
            )
            self.assertEqual(res["frame"]["settlement_receipt"]["status"], "REFUNDED")
            self.assertAlmostEqual(
                self.engine.ledger.get_balance(self.caller), bal_before, places=6
            )
        finally:
            if old_key is not None:
                os.environ["OPENAI_API_KEY"] = old_key

    def test_10_deterministic_must_contain_verifier_gate(self) -> None:
        # Output misses required keyword -> Escrow auto-refunds!
        start_bal = self.engine.ledger.get_balance(self.caller)
        res = self.engine.run_voyage(
            raw_input="帮我写一段 TikTok 爆款钩子",
            source_agent_id=self.caller,
            value_attached=0.01,
            mandate=self.mandate,
            data_payload={"must_contain": ["REQUIRED_MAGIC_TOKEN_XYZ"]},
        )
        self.assertEqual(res["frame"]["settlement_receipt"]["status"], "REFUNDED")
        self.assertAlmostEqual(
            self.engine.ledger.get_balance(self.caller), start_bal, places=6
        )

    def test_11_day1_tracing_persists_events(self) -> None:
        self.engine.run_voyage(
            raw_input="帮我翻译这段英文产品详情页",
            source_agent_id=self.caller,
            value_attached=0.01,
            mandate=self.mandate,
        )
        events = self.engine.tracer.read_recent(20)
        event_names = [e["event"] for e in events]
        self.assertIn("INTENT_ENCAPSULATED", event_names)
        self.assertIn("ROUTE_DISPATCHED_AND_ESCROW_LOCKED", event_names)
        self.assertIn("SETTLEMENT_SETTLED", event_names)

    def test_12_cloud_cors_robots_and_public_domain_discovery(self) -> None:
        app = NOPHTTPApp(self.engine)

        # CORS preflight works
        st_opt, hdr_opt, _ = app.handle("OPTIONS", "/v1/voyage")
        self.assertEqual(st_opt, 204)
        self.assertEqual(hdr_opt["Access-Control-Allow-Origin"], "*")
        self.assertIn("X-PAYMENT", hdr_opt["Access-Control-Allow-Headers"])

        # Public domain behind Cloudflare / Render / Fly advertises https://nop.network cleanly
        st_card, hdr_card, card = app.handle(
            "GET",
            "/.well-known/agent.json",
            headers={"Host": "nop.network", "X-Forwarded-Proto": "https"},
        )
        self.assertEqual(st_card, 200)
        self.assertEqual(hdr_card["Access-Control-Allow-Origin"], "*")
        assert isinstance(card, dict)
        self.assertEqual(card["url"], "https://nop.network")
        self.assertEqual(
            card["capabilities"]["voyage"], "https://nop.network/v1/voyage"
        )

        # robots.txt exposes agent discovery cleanly
        st_rob, _, rob_txt = app.handle("GET", "/robots.txt")
        self.assertEqual(st_rob, 200)
        assert isinstance(rob_txt, str)
        self.assertIn("/.well-known/agent.json", rob_txt)

    def test_13_mcp_jsonrpc_server_and_tools(self) -> None:
        app = NOPHTTPApp(self.engine)

        # Initialize handshake
        st_i, _, init_res = app.handle(
            "POST", "/mcp", body={"jsonrpc": "2.0", "id": 1, "method": "initialize"}
        )
        self.assertEqual(st_i, 200)
        assert isinstance(init_res, dict)
        self.assertEqual(init_res["result"]["serverInfo"]["name"], "nop-protocol-mcp")

        # tools/list returns 6 NOP tools
        st_l, _, list_res = app.handle(
            "POST", "/mcp", body={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        )
        self.assertEqual(st_l, 200)
        assert isinstance(list_res, dict)
        names = [t["name"] for t in list_res["result"]["tools"]]
        self.assertEqual(len(names), 6)
        self.assertIn("nop_route_and_execute", names)
        self.assertIn("nop_tiktok_hook_engine", names)
        self.assertIn("nop_memory_recall", names)

        # tools/call invokes nop_tiktok_hook_engine end-to-end with escrow settlement
        st_c, _, call_res = app.handle(
            "POST",
            "/mcp",
            body={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "nop_tiktok_hook_engine",
                    "arguments": {"product_and_market": "Saudi portable fan"},
                },
            },
        )
        self.assertEqual(st_c, 200)
        assert isinstance(call_res, dict)
        inner = json.loads(call_res["result"]["content"][0]["text"])
        self.assertEqual(inner["frame"]["settlement_receipt"]["status"], "SETTLED")
        self.assertEqual(inner["routing"]["selected_agent_id"], "node_content_brain")


if __name__ == "__main__":
    unittest.main(verbosity=2)

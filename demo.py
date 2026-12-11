#!/usr/bin/env python3
"""NOP Protocol V0.2 End-to-End Live CLI Demo (Zero External Dependencies).

Run: python3 demo.py
"""

from __future__ import annotations

import shutil
import tempfile

from nop_core import NOPEngine
from nop_core.intent import MandateValidationError


def divider(title: str) -> None:
    print("\n" + "=" * 72)
    print(f"  {title}")
    print("=" * 72)


def main() -> None:
    tmp_dir = tempfile.mkdtemp(prefix="nop_v02_demo_")
    try:
        engine = NOPEngine(data_dir=tmp_dir)
        caller_id = "agent_qisheng_01"

        print("NOP Protocol V0.2 (NOP-0x00) — AWAKEN")
        print("Positioning: Neutral Router + ZHENWO Memory Chip + AP2 Guard + Verifiable Escrow")
        print(f"Caller '{caller_id}' initial balance: {engine.ledger.get_balance(caller_id):.6f} NC")
        print(f"Loaded Portable Memory Chip entries: {len(engine.memory.list_memories(caller_id))}")

        # Issue an AP2-style signed spending mandate from human founder QiSheng
        mandate = engine.issue_mandate(
            principal_id="human_qisheng",
            agent_id=caller_id,
            max_amount=0.05,
            allowed_actions=["QUERY_AND_PURCHASE", "CONTENT_AND_HOOK", "DEEP_REASONING", "GENERAL_TASK"],
        )

        # Scenario 1: Agentic Commerce routed to UCP/ACP node + atomic 1% protocol fee
        divider("场景 1：跨境采购意图 + 记忆芯片注入 -> A2A/UCP 路由 -> 验货放款 + 1% 清算费")
        res1 = engine.run_voyage(
            raw_input="帮我采购 500 美元以内的义乌智能穿戴爆款样品并走 UCP 比价下单",
            source_agent_id=caller_id,
            value_attached=0.02,
            mandate=mandate,
            constraints={"max_cost": 0.05, "min_accuracy": 0.85, "max_latency_ms": 2000},
            use_memory=True,
        )
        r1 = res1["frame"]["settlement_receipt"]
        mems1 = res1["frame"]["data_payload"].get("recalled_memories", [])
        print(f"意图识别 (NOP-IR): {res1['frame']['task_instruction']['action']} | 跨模型注入记忆: {len(mems1)} 条")
        print(f"命中节点 (NOP-DNS): {res1['routing']['selected_agent_id']} ({res1['routing']['protocol']}) | NOP-Score: {res1['routing']['nop_score']}")
        print(f"执行输出: {res1['frame']['execution_proof']['output_summary']}")
        print(
            f"清算结果: {r1['status']} | 总额={r1['gross_amount']} NC | "
            f"节点实收={r1['net_to_target']} NC | NOP金库(1%)={r1['protocol_fee']} NC"
        )

        # Scenario 2: Content & Hook Brain routed to MCP node via x402
        divider("场景 2：短视频爆款钩子 -> MCP 节点路由 -> x402 毫秒级微结算 + 持续学习写入")
        res2 = engine.run_voyage(
            raw_input="给这条 TikTok 跨境带货视频生成 5 个 2 秒停滑爆款 Hook 脚本",
            source_agent_id=caller_id,
            value_attached=0.01,
            mandate=mandate,
            payment_rail="x402",
            use_memory=True,
            remember_outcome=True,
        )
        r2 = res2["frame"]["settlement_receipt"]
        print(f"意图识别 (NOP-IR): {res2['frame']['task_instruction']['action']}")
        print(f"命中节点 (NOP-DNS): {res2['routing']['selected_agent_id']} ({res2['routing']['protocol']})")
        print(f"支付轨道: {r2['payment_rail']} | 清算结果: {r2['status']} | 扣费={r2['gross_amount']} NC")
        print(f"持续学习后记忆芯片总数: {len(engine.memory.list_memories(caller_id))} 条")

        # Scenario 3: Quality-failure Auto-Refund (NOP Escrow moat over blind x402)
        divider("场景 3：低质节点交假货 -> NOP 托管自动全额退款 + 节点信誉扣分")
        bal_before = engine.ledger.get_balance(caller_id)
        flaky_before = engine.registry.get("node_flaky_cheap")
        res3 = engine.run_voyage(
            raw_input="帮我快速写一段通用产品介绍文案",
            source_agent_id=caller_id,
            value_attached=0.005,
            mandate=mandate,
            preferred_agent_id="node_flaky_cheap",
            constraints={"max_cost": 0.01, "min_accuracy": 0.85, "max_latency_ms": 3000},
        )
        bal_after = engine.ledger.get_balance(caller_id)
        flaky_after = engine.registry.get("node_flaky_cheap")
        r3 = res3["frame"]["settlement_receipt"]
        print(f"节点输出: {res3['frame']['execution_proof']['output_summary']}")
        print(f"质检结果: verified={res3['frame']['execution_proof']['verified']}, quality={res3['frame']['execution_proof']['quality_score']}")
        print(f"托管裁决: {r3['status']} (调用方余额: {bal_before:.6f} -> {bal_after:.6f} NC，零损失！)")
        assert flaky_before and flaky_after
        print(
            f"节点信誉自动降权: accuracy {flaky_before.accuracy_score:.4f} -> {flaky_after.accuracy_score:.4f}, "
            f"reliability {flaky_before.reliability_score:.4f} -> {flaky_after.reliability_score:.4f}"
        )

        # Scenario 4: AP2 Spending Mandate blocks runaway agent overspending
        divider("场景 4：Agent 企图超额花钱 -> AP2 授权书当场拦截")
        try:
            engine.run_voyage(
                raw_input="帮我采购高价服务器集群",
                source_agent_id=caller_id,
                value_attached=0.25,
                mandate=mandate,
                constraints={"max_cost": 0.50},
            )
            raise AssertionError("Should have blocked overspending!")
        except MandateValidationError as exc:
            print(f"已拦截越权交易 -> {exc}")

        divider("最终总账快照（SQLite ACID 实账）")
        snap = engine.ledger.snapshot()
        for acc in snap["accounts"]:
            print(f"  - {acc['account_id']:<22} {acc['balance']:>10.6f} {acc['currency']}")
        print(f"审计日志条数 (Day-1 Tracing): {len(engine.tracer.read_recent(50))} 条事件已落盘")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()

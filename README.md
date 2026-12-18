# NOP Protocol (`NOP-0x00`)

**A neutral intent-routing and settlement layer for AI agents.**
Apache-2.0 · Maintained by NOP AI LIMITED

As AI agents multiply, every framework is inventing its own way for agents
to find each other, route tasks, carry memory, and pay each other. A2A, MCP,
AP2 and x402 are emerging as the shared standards. NOP Protocol is a
model-agnostic reference implementation that sits on top of those standards
instead of competing with them:

- **Neutral multi-model routing** — NOP-Score (accuracy / speed / cost)
  dispatch with adapters for OpenAI, Anthropic, Gemini and external A2A nodes
- **MCP + A2A surfaces** — Streamable HTTP MCP server (`/mcp`) and a standard
  A2A agent card (`/.well-known/agent.json`)
- **AP2 budget firewall** — spending-mandate signature, expiry and
  budget-limit checks before any agent payment
- **Verifiable escrow settlement** — execution proofs, release on success,
  automatic refund on failure
- **ZHENWO memory chip** — portable cross-model memory, export/import as
  `.nopmem.json`

## Quick start

```bash
git clone https://github.com/opdasheng/nop-protocol.git
cd nop-protocol
./start.sh   # zero external dependencies, Python 3.9+
```

Console: `http://127.0.0.1:8787/` · Agent card:
`http://127.0.0.1:8787/.well-known/agent.json`

To connect a real model, copy `.env.example` to `.env` and add one API key
(for example `OPENAI_API_KEY`). The `.env` file is git-ignored and never
enters the repository.

Run the demo and tests:

```bash
python3 demo.py
python3 -m unittest discover -s tests -v
```

---

## 中文文档

### NOP Protocol V0.2 (`NOP-0x00`)

**丸霹斯（香港）科技有限公司 / NOP AI LIMITED**

> **定位（2026 协议版图校准版）**：不重复发明底层电话线与支付通道，而是原生兼容 **A2A / MCP / UCP-ACP / AP2 / x402-MPP**，做架设在碎片化协议之上的**中立意图路由 + 真我跨模型记忆芯片 + AP2 预算防火墙 + 可验证托管清算中枢**（AI 世界的「高德地图 + 支付宝担保交易 + 个人记忆芯片」）。

---

## 一键启动可视化控制台（零外部依赖，Mac 自带 Python 3.9+ 即跑）

```bash
git clone https://github.com/opdasheng/nop-protocol.git
cd nop-protocol
./start.sh
```

打开浏览器访问：
- **NOP Command Center 控制台**：`http://127.0.0.1:8787/`
- **标准 A2A 节点名片**：`http://127.0.0.1:8787/.well-known/agent.json`

### 接入真实大模型（OpenAI / DeepSeek / 中转站 / Claude / Gemini）
1. 复制 `.env.example` 为 `.env`（`.env` 已被 `.gitignore` 严格忽略，不会进代码库）：
   ```bash
   cp .env.example .env
   ```
2. 填入任意一个 API Key（如 `OPENAI_API_KEY` + 可选 `OPENAI_BASE_URL` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY`）。
3. 重新运行 `./start.sh`，NOP 会自动把真实模型节点注册进路由海图，并自动把你的「真我记忆芯片」跨模型注入。

---

## 核心架构模块

| 模块 | 文件 | 职责 |
|---|---|---|
| 数据帧与协议模型 | `nop_core/models.py` | 6 段式 `IntelligentValueFrame`、A2A `AgentCard`、AP2 `SpendingMandate`、`ExecutionProof`、`SettlementReceipt` |
| API 1 意图封装与风控 | `nop_core/intent.py` | `NOP-IR` 四元组提纯 + AP2 签名/过期/限额校验 |
| API 2 注册表与动态路由 | `nop_core/registry.py`, `nop_core/router.py` | SQLite 节点海图 + `NOP-Score` 评分派单 + 跨模型参数方言映射 |
| API 3 托管与原子清算 | `nop_core/settlement.py` | SQLite ACID 实账防双花：锁托管 → 验货放款（1% 进金库）→ 不达标自动全额退款并扣信誉分 |
| 真我记忆芯片（ZHENWO） | `nop_core/memory.py` | 跨模型可迁移记忆存储、自动召回注入、`.nopmem.json` 导出/导入 |
| 多模型与外部节点适配 | `nop_core/adapters.py` | 原生支持 `openai://`、`anthropic://`、`gemini://`、外部 `https://` A2A 节点与内置离线节点 |
| 确定性质检与审计追踪 | `nop_core/verifier.py`, `nop_core/tracer.py` | SLA/关键词/拒答质检门禁 + Day-1 JSONL 结构化审计日志 |
| 网关与控制台 UI | `nop_core/server.py`, `nop_core/web/index.html` | 暴露 `/v1/*` API、HTTP `402 Payment Required`（x402 握手）及暗金控制台 |

---

## 命令行演示与黄金回归测试

```bash
# 运行 4 大场景 CLI 实跑演示
python3 demo.py

# 运行 11 组 Day-1 黄金评测与回归测试
python3 -m unittest discover -s tests -v
```

# NOP AI / 丸霹斯科技 — Coding Agent Instructions (`AGENTS.md`)

> For **OpenAI Codex**, **Claude Code**, **Antigravity**, and any other AI coding agent working in this repository.
> Full founder & strategy context lives in `GEMINI.md`, `docs/FOUNDER_AND_NOP_ARCHIVE.md`, and `docs/TOOLKIT_AND_INSIGHTS.md`.

---

## 1. Who You Are Working For
- **Founder**: 王奇圣 (`QiSheng Wang`), Founder of **丸霹斯（香港）科技有限公司 / NOP AI LIMITED**.
- **Mission**: `NOP-0x00` — *"We don't build ships; we build the ocean."* Neutral AI Agent routing, portable cross-model memory chip (**ZHENWO**), AP2 cryptographic spending guard, and verifiable escrow clearing natively compatible with **A2A, MCP, UCP/ACP, AP2, and x402/MPP**.
- **Standing Covenants**:
  1. **Direct, honest, zero fluff** (直说，不捧场，不用虚话).
  2. **Ship runnable, tested code** — no empty hype wrappers or fragile frameworks.
  3. **Strict Security Rule**: NEVER hardcode or commit API keys, passwords, tokens, PII, or wallet seeds. `.env` and `data/` are gitignored.

---

## 2. Live Production & Repository Map
- **Official Portal**: `https://nopcore.ai/`
- **Live Protocol Hub & Multi-Model Arena**: `https://nop.network/`
- **Standard MCP Server (JSON-RPC 2.0)**: `https://nop.network/mcp`
- **Standard A2A Agent Card**: `https://nop.network/.well-known/agent.json`
- **GitHub Repository**: `https://github.com/opdasheng/nop-protocol`
- **Local Python Core (`nop_core/`)**: Zero-dependency Python 3.9+ reference runtime (`models.py`, `intent.py`, `registry.py`, `router.py`, `settlement.py`, `memory.py`, `adapters.py`, `verifier.py`, `tracer.py`, `engine.py`, `server.py`, `web/index.html`).
- **Cloudflare Edge Worker (`cloudflare-worker/`)**: Production Workers + APAC D1 (`nop-protocol-db`) + Cloudflare Workers AI (4 live model families: `Meta Llama 3.3 70B`, `Alibaba Qwen 2.5 Coder 32B`, `Mistral Small 3.1 24B`, `Meta Llama 4 Scout 17B`).

---

## 3. Mandatory Verification Commands Before Finishing Any Change
Always run these and verify 100% pass with zero warnings:
```bash
python3 -W error::ResourceWarning -m unittest discover -s tests -v
python3 demo.py
```
If modifying `nop_core/web/index.html` or `cloudflare-worker/src/*.js`, also verify JavaScript syntax with `node --check`.

---

## 4. Current Focus (V0.5)
- Keep code clean, zero-bloat, and aligned with the 7 compounding Agent primitives (Context Engineering, Tool Design, Orchestrator-Subagent, Golden Evals, Filesystem/ACID State, MCP, Sandbox).
- Priority upgrades: real external node onboarding, real `x402` USDC / fiat clearing rail adapters, and hardening Node #0 (`TikTok Hook & Attention Engine`) into a directly monetizable tool.

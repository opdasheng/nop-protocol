/**
 * NOP Protocol V0.2 Edge Runtime (Protocol ID: NOP-0x00)
 * Powered by Cloudflare Workers + Cloudflare D1 (ACID SQLite) + Web Crypto AP2 Mandates.
 *
 * Deployed on: https://nop.network & https://nopcore.ai
 * Standards aligned: A2A (/.well-known/agent.json), MCP, UCP/ACP, AP2, x402/MPP.
 */

import { PORTAL_HTML } from "./portal.js";
import { UI_HTML } from "./ui.js";

const PROTOCOL_ID = "NOP-0x00";
const PROTOCOL_VERSION = "0.2.0";
const DEFAULT_CALLER_ID = "agent_qisheng_01";
const TREASURY_ACCOUNT = "nop_treasury";
const PROTOCOL_FEE_RATE = 0.01;

const INTENT_RULES = [
  {
    action: "QUERY_AND_PURCHASE",
    context: "Agentic_Commerce",
    caps: ["commerce", "ucp", "acp", "checkout"],
    keywords: ["买", "购买", "下单", "采购", "货源", "进货", "buy", "purchase", "procure", "checkout", "shop", "ucp", "acp"],
  },
  {
    action: "DEEP_REASONING",
    context: "Analysis_And_Architecture",
    caps: ["reasoning", "code", "architecture"],
    keywords: ["推理", "架构", "代码", "算法", "审计", "分析", "reason", "architect", "debug", "audit", "math"],
  },
  {
    action: "CONTENT_AND_HOOK",
    context: "Attention_Distribution",
    caps: ["content", "hook", "video_script"],
    keywords: ["爆款", "视频", "钩子", "文案", "脚本", "矩阵", "tiktok", "hook", "viral", "script", "video"],
  },
  {
    action: "TRANSLATE_AND_LOCALIZE",
    context: "Cross_Border_Ops",
    caps: ["translation", "localization"],
    keywords: ["翻译", "本地化", "出海", "阿拉伯", "英语", "translate", "localize", "multilingual"],
  },
  {
    action: "SEARCH_AND_VERIFY",
    context: "Real_Time_Intelligence",
    caps: ["search", "verification"],
    keywords: ["搜索", "查证", "趋势", "热点", "情报", "search", "verify", "trend", "radar"],
  },
];

const REFUSAL_MARKERS = [
  "error:",
  "failed to execute",
  "i cannot fulfill",
  "traceback (most recent call last)",
];

function corsHeaders(contentType = "application/json; charset=utf-8", extra = {}) {
  return {
    "Content-Type": contentType,
    "X-NOP-Protocol": PROTOCOL_ID,
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization, X-PAYMENT, X-NOP-Protocol",
    "Access-Control-Expose-Headers": "X-PAYMENT-REQUIRED, X-NOP-Protocol",
    ...extra,
  };
}

function jsonResp(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data, null, 2), {
    status,
    headers: corsHeaders("application/json; charset=utf-8", extraHeaders),
  });
}

function shortId(prefix) {
  return `${prefix}_${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
}

function round6(num) {
  return Math.round(Number(num) * 1e6) / 1e6;
}

function canonicalMandatePayload(m) {
  return JSON.stringify({
    agent_id: m.agent_id,
    allowed_actions: [...(m.allowed_actions || ["*"])].sort(),
    currency: m.currency || "NC",
    expires_at: Math.round(Number(m.expires_at) * 1000) / 1000,
    mandate_id: m.mandate_id,
    max_amount: round6(m.max_amount),
    principal_id: m.principal_id,
  });
}

async function importHmacKey(secret) {
  const enc = new TextEncoder();
  return crypto.subtle.importKey(
    "raw",
    enc.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign", "verify"]
  );
}

function bytesToHex(buffer) {
  return [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function hexToBytes(hex) {
  if (!hex || hex.length % 2 !== 0 || !/^[0-9a-fA-F]+$/.test(hex)) return null;
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) {
    out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

async function sha256Hex(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return bytesToHex(digest);
}

async function signMandate(mandate, secret) {
  const key = await importHmacKey(secret);
  const sig = await crypto.subtle.sign(
    "HMAC",
    key,
    new TextEncoder().encode(canonicalMandatePayload(mandate))
  );
  return bytesToHex(sig);
}

async function verifyMandate(mandate, sourceAgentId, action, requestedValue, currency, secret) {
  const nowSec = Date.now() / 1000;
  if (nowSec > Number(mandate.expires_at)) {
    throw new Error("AP2 mandate expired.");
  }
  const sigBytes = hexToBytes(mandate.signature || "");
  if (!sigBytes) {
    throw new Error("AP2 mandate signature malformed.");
  }
  const key = await importHmacKey(secret);
  const valid = await crypto.subtle.verify(
    "HMAC",
    key,
    sigBytes,
    new TextEncoder().encode(canonicalMandatePayload(mandate))
  );
  if (!valid) {
    throw new Error("AP2 mandate cryptographic signature invalid.");
  }
  if (mandate.agent_id !== sourceAgentId) {
    throw new Error(`Mandate bound to '${mandate.agent_id}', not '${sourceAgentId}'.`);
  }
  if ((mandate.currency || "NC") !== currency) {
    throw new Error(`Mandate currency mismatch.`);
  }
  if (requestedValue > Number(mandate.max_amount)) {
    throw new Error(
      `Requested value ${requestedValue} exceeds AP2 mandate limit ${mandate.max_amount}.`
    );
  }
  const allowed = mandate.allowed_actions || ["*"];
  if (!allowed.includes("*") && !allowed.includes(action)) {
    throw new Error(`Action '${action}' not permitted by AP2 mandate.`);
  }
}

function normalizeIntent(rawInput, opts = {}) {
  const lowered = String(rawInput || "").toLowerCase();
  let action = "GENERAL_TASK";
  let context = "Universal_Agent_Network";
  let caps = ["general"];
  for (const rule of INTENT_RULES) {
    if (rule.keywords.some((kw) => lowered.includes(kw))) {
      action = rule.action;
      context = rule.context;
      caps = [...rule.caps];
      break;
    }
  }
  const c = opts.constraints || {};
  return {
    action: opts.action || action,
    context: opts.context || context,
    goal: opts.goal || `Fulfill:${opts.action || action}`,
    raw_input: String(rawInput || "").trim(),
    required_capabilities: opts.required_capabilities || caps,
    constraints: {
      max_cost: Number(c.max_cost ?? 0.05),
      currency: String(c.currency || "NC"),
      max_latency_ms: Number(c.max_latency_ms ?? 3000),
      min_accuracy: Number(c.min_accuracy ?? 0.85),
      allowed_rails: c.allowed_rails || ["nop-credit", "x402", "mpp"],
    },
  };
}

function computeNopScore(card, maxCost, maxLatencyMs) {
  const speedNorm = Math.max(0, Math.min(1, 1 - card.avg_latency_ms / Math.max(1, maxLatencyMs)));
  const costNorm = Math.max(0, Math.min(1, 1 - card.unit_cost / Math.max(1e-6, maxCost)));
  return (
    Math.round(
      (0.5 * card.accuracy_score +
        0.2 * card.reliability_score +
        0.15 * speedNorm +
        0.15 * costNorm) *
        1e4
    ) / 1e4
  );
}

function rowToAgentCard(row) {
  return {
    agent_id: row.agent_id,
    name: row.name,
    description: row.description,
    endpoint: row.endpoint,
    protocol: row.protocol,
    capabilities: JSON.parse(row.capabilities_json),
    payment_rails: JSON.parse(row.payment_rails_json),
    unit_cost: Number(row.unit_cost),
    currency: row.currency,
    accuracy_score: Number(row.accuracy_score),
    avg_latency_ms: Number(row.avg_latency_ms),
    reliability_score: Number(row.reliability_score),
    total_calls: Number(row.total_calls),
    successful_calls: Number(row.successful_calls),
  };
}

function toWellKnownCard(c) {
  return {
    id: c.agent_id,
    name: c.name,
    description: c.description,
    url: c.endpoint,
    version: PROTOCOL_VERSION,
    protocol: c.protocol,
    skills: c.capabilities.map((cap) => ({ id: cap, name: cap })),
    extensions: {
      nop: {
        protocol_id: PROTOCOL_ID,
        unit_cost: c.unit_cost,
        currency: c.currency,
        payment_rails: c.payment_rails,
        accuracy_score: Math.round(c.accuracy_score * 10000) / 10000,
        avg_latency_ms: c.avg_latency_ms,
        reliability_score: Math.round(c.reliability_score * 10000) / 10000,
      },
    },
  };
}

async function recallMemories(db, ownerId, query, topK = 3) {
  const { results } = await db
    .prepare("SELECT * FROM memories WHERE owner_id = ? ORDER BY importance DESC, updated_at DESC LIMIT 100")
    .bind(ownerId)
    .all();
  if (!results || results.length === 0) return [];

  const qLower = String(query || "").toLowerCase();
  const qTokens = new Set(
    qLower.replace(/[，,]/g, " ").split(/\s+/).filter((t) => t.length >= 2)
  );
  const qChars = new Set([...qLower].filter((ch) => !/\s/.test(ch)));

  const scored = results.map((row) => {
    const tags = JSON.parse(row.tags_json || "[]");
    const hay = `${row.category} ${row.content} ${tags.join(" ")}`.toLowerCase();
    let tokenHits = 0;
    for (const tok of qTokens) if (hay.includes(tok)) tokenHits += 1;
    let tagHits = 0;
    for (const tag of tags) if (tag && qLower.includes(tag)) tagHits += 2;
    const hChars = new Set([...hay].filter((ch) => !/\s/.test(ch)));
    let overlap = 0;
    for (const ch of qChars) if (hChars.has(ch)) overlap += 1;
    const overlapRatio = overlap / Math.max(1, Math.min(qChars.size, 20));
    const score = Number(row.importance) * 0.45 + Math.min(1, overlapRatio) * 0.25 + (tokenHits + tagHits) * 0.3;
    return {
      score,
      mem: {
        memory_id: row.memory_id,
        category: row.category,
        content: row.content,
        tags,
        importance: Number(row.importance),
        recall_count: Number(row.recall_count) + 1,
      },
    };
  });

  scored.sort((a, b) => b.score - a.score);
  const selected = scored.slice(0, topK).map((x) => x.mem);
  const now = Date.now() / 1000;
  if (selected.length > 0) {
    await db.batch(
      selected.map((m) =>
        db
          .prepare("UPDATE memories SET recall_count = recall_count + 1, updated_at = ? WHERE memory_id = ?")
          .bind(now, m.memory_id)
      )
    );
  }
  return selected;
}

async function executeTargetNode(card, intent, recalledMemories, env) {
  const t0 = Date.now();
  const endpoint = card.endpoint;

  // Support live external OpenAI-compatible / Anthropic / Gemini / HTTP A2A endpoints when secrets are set
  if (endpoint.startsWith("openai://")) {
    const apiKey = env.OPENAI_API_KEY;
    if (!apiKey) {
      return { status: "FAILED", output: "ERROR: OPENAI_API_KEY secret not set on Worker", quality_score: 0.0, latency_ms: 1 };
    }
    const model = endpoint.slice("openai://".length);
    const base = (env.OPENAI_BASE_URL || "https://api.openai.com/v1").replace(/\/$/, "");
    const resp = await fetch(`${base}/chat/completions`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${apiKey}` },
      body: JSON.stringify({
        model,
        messages: [
          {
            role: "system",
            content: `NOP Node (${PROTOCOL_ID}) | Action=${intent.action} | Memories=${JSON.stringify(recalledMemories)}`,
          },
          { role: "user", content: intent.raw_input },
        ],
      }),
    });
    const data = await resp.json();
    const text = data?.choices?.[0]?.message?.content || "ERROR: empty model response";
    return { status: resp.ok ? "SUCCESS" : "FAILED", output: text, quality_score: resp.ok ? 0.94 : 0.0, latency_ms: Date.now() - t0 };
  }

  if (endpoint.startsWith("https://") || endpoint.startsWith("http://")) {
    const resp = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-NOP-Protocol": PROTOCOL_ID },
      body: JSON.stringify({ intent, recalled_memories: recalledMemories }),
    });
    const data = await resp.json();
    return {
      status: data.status || (resp.ok ? "SUCCESS" : "FAILED"),
      output: data.output || JSON.stringify(data).slice(0, 300),
      quality_score: Number(data.quality_score ?? (resp.ok ? 0.92 : 0.0)),
      latency_ms: Date.now() - t0,
    };
  }

  if (endpoint === "local://flaky-cheap") {
    return {
      status: "SUCCESS",
      output: "ERROR: truncated hallucinated response with missing required fields",
      quality_score: 0.42,
      latency_ms: 2450,
    };
  }

  const memNote = recalledMemories.length ? ` | 载入真我记忆芯片 ${recalledMemories.length} 条` : "";
  let out;
  if (intent.action === "QUERY_AND_PURCHASE") {
    out = `[${card.name} · ${card.protocol}] 已完成 UCP/ACP 跨目录比价与验厂清单：目标「${intent.raw_input.slice(0, 60)}」-> 推荐 3 家源头供应商（单价在预算内，支持 AP2 授权托管下单）${memNote}。`;
  } else if (intent.action === "CONTENT_AND_HOOK") {
    out = `[${card.name} · ${card.protocol}] 已针对「${intent.raw_input.slice(0, 60)}」生成 3 条 2 秒停滑钩子：(1) 反常识痛点开场 (2) 实拍前后对比 (3) 价格锚点冲击，已匹配多语种分发节奏${memNote}。`;
  } else if (intent.action === "DEEP_REASONING") {
    out = `[${card.name} · ${card.protocol}] 已完成架构与边界审计：「${intent.raw_input.slice(0, 60)}」-> 关键风险已标出：并发幂等、状态落盘与失败回滚闭环${memNote}。`;
  } else {
    out = `[${card.name} · ${card.protocol}] 已完成 ${intent.action} 任务交付：「${intent.raw_input.slice(0, 80)}」${memNote}。`;
  }

  return {
    status: "SUCCESS",
    output: out,
    quality_score: Math.min(0.99, Math.max(0.88, card.accuracy_score)),
    latency_ms: card.avg_latency_ms,
  };
}

async function logTrace(db, event, frameId, payload) {
  const ts = Date.now() / 1000;
  console.log(JSON.stringify({ ts, event, frame_id: frameId, payload }));
  await db
    .prepare("INSERT INTO traces (ts, event, frame_id, payload_json) VALUES (?, ?, ?, ?)")
    .bind(ts, event, frameId, JSON.stringify(payload))
    .run();
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const path = url.pathname;
    const method = request.method.toUpperCase();
    const publicBase = `${url.protocol}//${url.host}`;
    const db = env.NOP_DB;
    const mandateSecret = env.NOP_MANDATE_SECRET;

    if (method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders() });
    }

    try {
      if (method === "GET") {
        if (path === "/" || path === "/index.html") {
          const page = url.hostname === "nopcore.ai" ? PORTAL_HTML : UI_HTML;
          return new Response(page, {
            status: 200,
            headers: corsHeaders("text/html; charset=utf-8"),
          });
        }

        if (path === "/robots.txt") {
          return new Response("User-agent: *\nAllow: /\nAllow: /.well-known/agent.json\n", {
            status: 200,
            headers: corsHeaders("text/plain; charset=utf-8"),
          });
        }

        if (path === "/health") {
          return jsonResp({
            status: "AWAKEN",
            protocol_id: PROTOCOL_ID,
            version: PROTOCOL_VERSION,
            runtime: "cloudflare-workers+d1",
            public_url: publicBase,
          });
        }

        if (path === "/.well-known/agent.json") {
          const cnt = await db.prepare("SELECT COUNT(*) as c FROM agents").first();
          return jsonResp({
            id: "nop_router_hub",
            name: "NOP AI Universal Router, Memory & Escrow Hub",
            description:
              "Neutral intent routing, portable cross-model memory chip (ZHENWO), AP2 mandate guard, and verifiable escrow clearing over A2A/MCP/UCP-ACP/x402.",
            url: publicBase,
            version: PROTOCOL_VERSION,
            protocol: "a2a/1.0",
            capabilities: {
              intent_encapsulation: `${publicBase}/v1/intent/encapsulate`,
              dynamic_routing: `${publicBase}/v1/router/dispatch`,
              escrow_settlement: `${publicBase}/v1/settlement/commit`,
              voyage: `${publicBase}/v1/voyage`,
              memory_chip: `${publicBase}/v1/memory`,
            },
            extensions: {
              nop: {
                protocol_id: PROTOCOL_ID,
                protocol_fee_rate: PROTOCOL_FEE_RATE,
                supported_rails: ["nop-credit", "x402", "mpp"],
                registered_nodes: Number(cnt?.c || 0),
                edge_runtime: "cloudflare-workers-d1",
              },
            },
          });
        }

        if (path === "/v1/status") {
          const [caller, treasury, nodesCnt, memCnt] = await Promise.all([
            db.prepare("SELECT balance FROM accounts WHERE account_id = ?").bind(DEFAULT_CALLER_ID).first(),
            db.prepare("SELECT balance FROM accounts WHERE account_id = ?").bind(TREASURY_ACCOUNT).first(),
            db.prepare("SELECT COUNT(*) as c FROM agents").first(),
            db.prepare("SELECT COUNT(*) as c FROM memories WHERE owner_id = ?").bind(DEFAULT_CALLER_ID).first(),
          ]);
          return jsonResp({
            status: "AWAKEN",
            protocol_id: PROTOCOL_ID,
            version: PROTOCOL_VERSION,
            runtime: "cloudflare-workers+d1",
            public_url: publicBase,
            default_caller_id: DEFAULT_CALLER_ID,
            default_caller_balance: round6(caller?.balance || 0),
            treasury_balance: round6(treasury?.balance || 0),
            registered_nodes: Number(nodesCnt?.c || 0),
            founder_memory_count: Number(memCnt?.c || 0),
            fee_rate: PROTOCOL_FEE_RATE,
            live_providers: {
              openai_compatible: Boolean(env.OPENAI_API_KEY),
              anthropic: Boolean(env.ANTHROPIC_API_KEY),
              gemini: Boolean(env.GEMINI_API_KEY),
            },
          });
        }

        if (path === "/v1/agents") {
          const { results } = await db.prepare("SELECT * FROM agents ORDER BY agent_id").all();
          const agents = (results || []).map((r) => toWellKnownCard(rowToAgentCard(r)));
          return jsonResp({ agents, count: agents.length });
        }

        if (path === "/v1/ledger") {
          const [accs, recs] = await Promise.all([
            db.prepare("SELECT account_id, balance, currency FROM accounts ORDER BY account_id").all(),
            db.prepare("SELECT * FROM receipts ORDER BY cleared_at DESC LIMIT 20").all(),
          ]);
          return jsonResp({
            accounts: accs.results || [],
            recent_receipts: recs.results || [],
          });
        }

        if (path === "/v1/traces") {
          const { results } = await db
            .prepare("SELECT ts, event, frame_id, payload_json FROM traces ORDER BY id DESC LIMIT 60")
            .all();
          const traces = (results || [])
            .reverse()
            .map((r) => ({ ts: r.ts, event: r.event, frame_id: r.frame_id, payload: JSON.parse(r.payload_json) }));
          return jsonResp({ traces });
        }

        if (path === "/v1/memory") {
          const owner = url.searchParams.get("owner_id") || DEFAULT_CALLER_ID;
          const { results } = await db
            .prepare("SELECT * FROM memories WHERE owner_id = ? ORDER BY importance DESC, updated_at DESC LIMIT 100")
            .bind(owner)
            .all();
          const memories = (results || []).map((r) => ({
            memory_id: r.memory_id,
            owner_id: r.owner_id,
            category: r.category,
            content: r.content,
            tags: JSON.parse(r.tags_json || "[]"),
            importance: Number(r.importance),
            recall_count: Number(r.recall_count),
            created_at: r.created_at,
            updated_at: r.updated_at,
          }));
          return jsonResp({ owner_id: owner, memories, count: memories.length });
        }

        if (path === "/v1/memory/export") {
          const owner = url.searchParams.get("owner_id") || DEFAULT_CALLER_ID;
          const { results } = await db
            .prepare("SELECT * FROM memories WHERE owner_id = ? ORDER BY importance DESC")
            .bind(owner)
            .all();
          const memories = (results || []).map((r) => ({
            memory_id: r.memory_id,
            owner_id: r.owner_id,
            category: r.category,
            content: r.content,
            tags: JSON.parse(r.tags_json || "[]"),
            importance: Number(r.importance),
            recall_count: Number(r.recall_count),
            created_at: r.created_at,
            updated_at: r.updated_at,
          }));
          return jsonResp({
            chip_format: "nop-memory-chip/v0.1",
            owner_id: owner,
            exported_at: Date.now() / 1000,
            count: memories.length,
            memories,
          });
        }

        return jsonResp({ error: `Unknown GET endpoint: ${path}` }, 404);
      }

      if (method === "POST") {
        const body = await request.json().catch(() => ({}));

        if (path === "/v1/agents/register") {
          if (!body.agent_id || !body.name || !body.endpoint) {
            return jsonResp({ error: "agent_id, name, and endpoint are required." }, 400);
          }
          const caps = Array.isArray(body.capabilities) ? body.capabilities : ["general"];
          const rails = Array.isArray(body.payment_rails) ? body.payment_rails : ["nop-credit", "x402"];
          await db
            .prepare(
              `INSERT INTO agents (
                agent_id, name, description, endpoint, protocol, capabilities_json, payment_rails_json,
                unit_cost, currency, accuracy_score, avg_latency_ms, reliability_score, total_calls, successful_calls
              ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0)
              ON CONFLICT(agent_id) DO UPDATE SET
                name=excluded.name, description=excluded.description, endpoint=excluded.endpoint,
                protocol=excluded.protocol, capabilities_json=excluded.capabilities_json,
                payment_rails_json=excluded.payment_rails_json, unit_cost=excluded.unit_cost`
            )
            .bind(
              body.agent_id,
              body.name,
              body.description || "",
              body.endpoint,
              body.protocol || "a2a/1.0",
              JSON.stringify(caps),
              JSON.stringify(rails),
              Number(body.unit_cost ?? 0.005),
              body.currency || "NC",
              Number(body.accuracy_score ?? 0.9),
              Number(body.avg_latency_ms ?? 600),
              Number(body.reliability_score ?? 0.95)
            )
            .run();
          const row = await db.prepare("SELECT * FROM agents WHERE agent_id = ?").bind(body.agent_id).first();
          return jsonResp({ registered: toWellKnownCard(rowToAgentCard(row)) }, 201);
        }

        if (path === "/v1/accounts/deposit") {
          const accountId = body.account_id || DEFAULT_CALLER_ID;
          const amount = Number(body.amount || 0);
          if (amount <= 0) return jsonResp({ error: "amount must be positive." }, 400);
          const now = Date.now() / 1000;
          await db
            .prepare(
              `INSERT INTO accounts (account_id, balance, currency, updated_at)
               VALUES (?, ?, 'NC', ?)
               ON CONFLICT(account_id) DO UPDATE SET balance = ROUND(balance + excluded.balance, 6), updated_at = excluded.updated_at`
            )
            .bind(accountId, round6(amount), now)
            .run();
          const row = await db.prepare("SELECT balance FROM accounts WHERE account_id = ?").bind(accountId).first();
          return jsonResp({ account_id: accountId, balance: round6(row.balance) });
        }

        if (path === "/v1/memory") {
          const content = String(body.content || "").trim();
          if (!content) return jsonResp({ error: "content cannot be empty." }, 400);
          const mid = shortId("mem");
          const now = Date.now() / 1000;
          const owner = body.owner_id || DEFAULT_CALLER_ID;
          const tags = Array.isArray(body.tags) ? body.tags.map((t) => String(t).trim().toLowerCase()).filter(Boolean) : [];
          await db
            .prepare(
              `INSERT INTO memories (memory_id, owner_id, category, content, tags_json, importance, recall_count, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)`
            )
            .bind(mid, owner, body.category || "preference", content, JSON.stringify(tags), Number(body.importance ?? 0.85), now, now)
            .run();
          return jsonResp({ memory: { memory_id: mid, owner_id: owner, content, tags } }, 201);
        }

        if (path === "/v1/memory/delete") {
          const res = await db.prepare("DELETE FROM memories WHERE memory_id = ?").bind(body.memory_id).run();
          return jsonResp({ deleted: (res.meta?.changes || 0) > 0, memory_id: body.memory_id });
        }

        if (path === "/v1/memory/import") {
          const chip = body.chip || {};
          if (chip.chip_format !== "nop-memory-chip/v0.1") {
            return jsonResp({ error: "Unsupported memory chip format." }, 400);
          }
          const owner = body.target_owner_id || chip.owner_id || DEFAULT_CALLER_ID;
          const now = Date.now() / 1000;
          const mems = Array.isArray(chip.memories) ? chip.memories : [];
          if (mems.length > 0) {
            await db.batch(
              mems.map((m) =>
                db
                  .prepare(
                    `INSERT INTO memories (memory_id, owner_id, category, content, tags_json, importance, recall_count, created_at, updated_at)
                     VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                     ON CONFLICT(memory_id) DO UPDATE SET content=excluded.content, category=excluded.category, tags_json=excluded.tags_json, updated_at=excluded.updated_at`
                  )
                  .bind(
                    m.memory_id || shortId("mem"),
                    owner,
                    m.category || "imported",
                    String(m.content || "").trim(),
                    JSON.stringify(m.tags || []),
                    Number(m.importance ?? 0.8),
                    now,
                    now
                  )
              )
            );
          }
          return jsonResp({ imported: mems.length });
        }

        if (path === "/v1/mandates/issue") {
          if (!mandateSecret) {
            return jsonResp({ error: "NOP_MANDATE_SECRET not configured." }, 500);
          }
          const mandate = {
            mandate_id: shortId("mnd"),
            principal_id: body.principal_id || "human_qisheng",
            agent_id: body.agent_id || DEFAULT_CALLER_ID,
            max_amount: round6(body.max_amount ?? 0.05),
            currency: body.currency || "NC",
            expires_at: Date.now() / 1000 + Number(body.ttl_seconds ?? 3600),
            allowed_actions: body.allowed_actions || ["*"],
            signature: "",
          };
          mandate.signature = await signMandate(mandate, mandateSecret);
          return jsonResp({ mandate }, 201);
        }

        if (path === "/v1/voyage") {
          if (!mandateSecret) {
            return jsonResp({ error: "NOP_MANDATE_SECRET not configured." }, 500);
          }
          const xPayment = request.headers.get("X-PAYMENT");
          let valueAttached = Number(body.value_attached ?? 0);
          if (valueAttached <= 0 && !xPayment) {
            const accepts = [
              { scheme: "escrow-exact", rail: "nop-credit", min_amount: 0.001, currency: "NC", pay_to: "nop_escrow_hub" },
              { scheme: "exact", rail: "x402", asset: "USDC", min_amount: 0.001 },
            ];
            return jsonResp(
              { error: "Payment Required", protocol: "x402+nop-0x00", accepts },
              402,
              { "X-PAYMENT-REQUIRED": JSON.stringify(accepts) }
            );
          }
          if (valueAttached <= 0 && xPayment) {
            const parsedPay = JSON.parse(xPayment);
            valueAttached = Number(parsedPay.amount ?? 0.01);
          }

          const sourceAgentId = body.source_agent_id || DEFAULT_CALLER_ID;
          const paymentRail = body.payment_rail || "nop-credit";
          const frameId = shortId("nop");
          const intent = normalizeIntent(body.raw_input, {
            action: body.action,
            context: body.context,
            goal: body.goal,
            constraints: body.constraints,
            required_capabilities: body.required_capabilities,
          });

          if (valueAttached > intent.constraints.max_cost) {
            return jsonResp(
              { error: `value_attached (${valueAttached}) exceeds max_cost (${intent.constraints.max_cost}).`, code: "INVALID_REQUEST_OR_ROUTE" },
              400
            );
          }

          // AP2 Mandate signing/verification
          let mandate = body.mandate || null;
          if (!mandate && body.mandate_max_amount !== undefined && body.mandate_max_amount !== null) {
            mandate = {
              mandate_id: shortId("mnd"),
              principal_id: "human_qisheng",
              agent_id: sourceAgentId,
              max_amount: round6(body.mandate_max_amount),
              currency: intent.constraints.currency,
              expires_at: Date.now() / 1000 + 3600,
              allowed_actions: ["*"],
              signature: "",
            };
            mandate.signature = await signMandate(mandate, mandateSecret);
          }
          if (mandate) {
            try {
              await verifyMandate(mandate, sourceAgentId, intent.action, valueAttached, intent.constraints.currency, mandateSecret);
            } catch (err) {
              return jsonResp({ error: err.message, code: "AP2_MANDATE_REJECTED" }, 403);
            }
          }

          // Portable ZHENWO Memory Chip recall
          const recalledMemories =
            body.use_memory !== false ? await recallMemories(db, sourceAgentId, intent.raw_input, 3) : [];

          // NOP-DNS Agent selection
          const { results: agentRows } = await db.prepare("SELECT * FROM agents ORDER BY agent_id").all();
          const allCards = (agentRows || []).map(rowToAgentCard);
          let selected = null;
          let ranked = [];

          if (body.preferred_agent_id) {
            selected = allCards.find((c) => c.agent_id === body.preferred_agent_id);
            if (!selected) return jsonResp({ error: `Preferred agent '${body.preferred_agent_id}' not found.`, code: "INVALID_REQUEST_OR_ROUTE" }, 400);
            if (selected.unit_cost > valueAttached) return jsonResp({ error: "Preferred agent unit_cost exceeds value_attached.", code: "INVALID_REQUEST_OR_ROUTE" }, 400);
            ranked = [{ agent_id: selected.agent_id, nop_score: computeNopScore(selected, intent.constraints.max_cost, intent.constraints.max_latency_ms), unit_cost: selected.unit_cost }];
          } else {
            const reqCaps = new Set(intent.required_capabilities);
            const eligible = [];
            for (const c of allCards) {
              const hasCap = c.capabilities.some((cap) => reqCaps.has(cap));
              if (!hasCap) continue;
              if (!c.payment_rails.includes(paymentRail)) continue;
              if (c.unit_cost > valueAttached || c.unit_cost > intent.constraints.max_cost) continue;
              if (c.accuracy_score < intent.constraints.min_accuracy) continue;
              if (c.avg_latency_ms > intent.constraints.max_latency_ms) continue;
              eligible.push({ score: computeNopScore(c, intent.constraints.max_cost, intent.constraints.max_latency_ms), card: c });
            }
            if (eligible.length === 0) {
              return jsonResp({ error: "No eligible A2A/MCP agent matched constraints.", code: "INVALID_REQUEST_OR_ROUTE" }, 400);
            }
            eligible.sort((a, b) => b.score - a.score);
            selected = eligible[0].card;
            ranked = eligible.map((x) => ({ agent_id: x.card.agent_id, nop_score: x.score, unit_cost: x.card.unit_cost }));
          }

          // Guarded Atomic Escrow Lock in Cloudflare D1
          const escrowId = shortId("esc");
          const amount = round6(selected.unit_cost);
          const now = Date.now() / 1000;
          const debit = await db
            .prepare("UPDATE accounts SET balance = ROUND(balance - ?, 6), updated_at = ? WHERE account_id = ? AND balance + 1e-9 >= ?")
            .bind(amount, now, sourceAgentId, amount)
            .run();
          if ((debit.meta?.changes || 0) === 0) {
            return jsonResp({ error: `Insufficient balance for '${sourceAgentId}' (need ${amount} NC).`, code: "PAYMENT_OR_ESCROW_ERROR" }, 402);
          }
          await db
            .prepare(
              `INSERT INTO escrows (escrow_id, frame_id, source_agent_id, target_agent_id, amount, currency, payment_rail, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'LOCKED', ?)`
            )
            .bind(escrowId, frameId, sourceAgentId, selected.agent_id, amount, selected.currency, paymentRail, now)
            .run();

          // Execute node + verify ExecutionProof deterministically
          const execRes = await executeTargetNode(selected, intent, recalledMemories, env);
          const outText = String(execRes.output || "").trim();
          const loweredOut = outText.toLowerCase();
          const hasErr = REFUSAL_MARKERS.some((m) => loweredOut.includes(m));
          const withinSla = Number(execRes.latency_ms) <= intent.constraints.max_latency_ms;
          const verified = execRes.status === "SUCCESS" && outText.length >= 12 && !hasErr && withinSla;
          const qualityScore = Math.round(Math.max(0, Math.min(1, verified ? Number(execRes.quality_score) : Math.min(Number(execRes.quality_score), 0.45))) * 10000) / 10000;
          const outputHash = await sha256Hex(`${frameId}|${selected.agent_id}|${outText}`);

          const proof = {
            frame_id: frameId,
            target_agent_id: selected.agent_id,
            status: execRes.status,
            output_summary: outText,
            output_hash: outputHash,
            latency_ms: Number(execRes.latency_ms),
            quality_score: qualityScore,
            verified,
            timestamp: Date.now() / 1000,
          };

          // Atomic Commit or 100% Auto-Refund
          const passed = proof.status === "SUCCESS" && proof.verified && proof.quality_score >= intent.constraints.min_accuracy;
          const receiptId = shortId("rcp");
          const clearTime = Date.now() / 1000;
          const protocolFee = passed ? round6(amount * PROTOCOL_FEE_RATE) : 0.0;
          const netToTarget = passed ? round6(amount - protocolFee) : 0.0;
          const finalStatus = passed ? "SETTLED" : "REFUNDED";

          const alpha = 0.25;
          const newAcc = Math.round(((1 - alpha) * selected.accuracy_score + alpha * qualityScore) * 10000) / 10000;
          const newRel = Math.round(((1 - alpha) * selected.reliability_score + alpha * (passed ? 1 : 0)) * 10000) / 10000;
          const newLat = Math.round((1 - alpha) * selected.avg_latency_ms + alpha * Math.max(1, proof.latency_ms));

          const settlementStmts = [
            db.prepare("UPDATE escrows SET status = ?, settled_at = ? WHERE escrow_id = ?").bind(finalStatus, clearTime, escrowId),
            db
              .prepare(
                `INSERT INTO receipts (
                  receipt_id, frame_id, escrow_id, source_agent_id, target_agent_id,
                  gross_amount, protocol_fee, net_to_target, currency, payment_rail, status, proof_hash, cleared_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
              )
              .bind(receiptId, frameId, escrowId, sourceAgentId, selected.agent_id, amount, protocolFee, netToTarget, selected.currency, paymentRail, finalStatus, outputHash, clearTime),
            db
              .prepare(
                `UPDATE agents SET accuracy_score = ?, avg_latency_ms = ?, reliability_score = ?,
                 total_calls = total_calls + 1, successful_calls = successful_calls + ? WHERE agent_id = ?`
              )
              .bind(newAcc, newLat, newRel, passed ? 1 : 0, selected.agent_id),
          ];

          if (passed) {
            settlementStmts.push(
              db
                .prepare(
                  `INSERT INTO accounts (account_id, balance, currency, updated_at) VALUES (?, ?, ?, ?)
                   ON CONFLICT(account_id) DO UPDATE SET balance = ROUND(balance + excluded.balance, 6), updated_at = excluded.updated_at`
                )
                .bind(selected.agent_id, netToTarget, selected.currency, clearTime),
              db
                .prepare("UPDATE accounts SET balance = ROUND(balance + ?, 6), updated_at = ? WHERE account_id = ?")
                .bind(protocolFee, clearTime, TREASURY_ACCOUNT)
            );
          } else {
            settlementStmts.push(
              db
                .prepare("UPDATE accounts SET balance = ROUND(balance + ?, 6), updated_at = ? WHERE account_id = ?")
                .bind(amount, clearTime, sourceAgentId)
            );
          }

          await db.batch(settlementStmts);

          if (body.remember_outcome && passed) {
            ctx.waitUntil(
              db
                .prepare(
                  `INSERT INTO memories (memory_id, owner_id, category, content, tags_json, importance, recall_count, created_at, updated_at)
                   VALUES (?, ?, 'episode', ?, ?, 0.7, 0, ?, ?)`
                )
                .bind(
                  shortId("mem"),
                  sourceAgentId,
                  `已成功执行 ${intent.action}（节点 ${selected.agent_id}）：${intent.raw_input.slice(0, 60)} -> 质量分 ${qualityScore}`,
                  JSON.stringify([intent.action.toLowerCase(), selected.agent_id]),
                  clearTime,
                  clearTime
                )
                .run()
            );
          }

          ctx.waitUntil(
            logTrace(db, `SETTLEMENT_${finalStatus}`, frameId, {
              receipt_id: receiptId,
              target_agent_id: selected.agent_id,
              gross_amount: amount,
              protocol_fee: protocolFee,
              net_to_target: netToTarget,
              quality_score: qualityScore,
            })
          );

          return jsonResp({
            frame: {
              header: { frame_id: frameId, protocol_id: PROTOCOL_ID, protocol_version: PROTOCOL_VERSION, created_at: now },
              agent_identity: { source_agent_id: sourceAgentId, target_agent_id: selected.agent_id },
              task_instruction: intent,
              data_payload: { recalled_memories: recalledMemories },
              value_allocation: { value_attached: valueAttached, payment_rail: paymentRail, escrow_id: escrowId, mandate },
              execution_proof: proof,
              settlement_receipt: {
                receipt_id: receiptId,
                frame_id: frameId,
                escrow_id: escrowId,
                source_agent_id: sourceAgentId,
                target_agent_id: selected.agent_id,
                gross_amount: amount,
                protocol_fee: protocolFee,
                net_to_target: netToTarget,
                currency: selected.currency,
                payment_rail: paymentRail,
                status: finalStatus,
                proof_hash: outputHash,
                cleared_at: clearTime,
              },
            },
            routing: {
              selected_agent_id: selected.agent_id,
              selected_agent_name: selected.name,
              protocol: selected.protocol,
              endpoint: selected.endpoint,
              unit_cost: selected.unit_cost,
              nop_score: ranked[0].nop_score,
              ranked_candidates: ranked,
            },
          });
        }

        return jsonResp({ error: `Unknown POST endpoint: ${path}` }, 404);
      }

      return jsonResp({ error: `Method not allowed: ${method}` }, 405);
    } catch (err) {
      console.error(JSON.stringify({ event: "UNHANDLED_ERROR", path, message: err?.message || String(err) }));
      return jsonResp({ error: err?.message || "Internal error", code: "INTERNAL_ERROR" }, 500);
    }
  },
};

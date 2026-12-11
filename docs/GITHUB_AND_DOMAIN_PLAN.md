# NOP AI · GitHub 开源仓库与域名接管上线方案

> 目标：把 `/Users/adasheng/.gemini/antigravity/scratch/nop-ai` 推送到官方 GitHub，并把真实可访问的 NOP 协议枢纽与指挥台绑定到 **`nop.network`** 与 **`nopcore.ai`**。

---

## 一、域名职责分工（一页看懂）

| 域名 | 上线定位 | 绑定路径与效果 |
|---|---|---|
| `nop.network` | **协议主枢纽与公网 A2A 入口** | `https://nop.network/.well-known/agent.json` 对外广播标准 A2A 名片；`/v1/*` 接待全球外部 Agent 调用与 `x402` 握手 |
| `nopcore.ai` | **NOP Command Center 指挥台与运行时** | 直接打开暗金指挥台，用于你本人操作、投资人演示与真我记忆芯片管理 |
| `nopcore.com` | 开发者文档与 GitHub 入口 | 指向 GitHub 仓库或文档站 |
| `nopai.com` | 品牌主站名片 | 指向品牌介绍页或跳转到 `nop.network` |

---

## 二、GitHub 接管上线（3 分钟完成）

> 本仓库已准备好 Apache-2.0 `LICENSE`、防密钥泄漏 `.gitignore` 和 GitHub Actions 自动评测 `.github/workflows/ci.yml`。

1. 在 GitHub 建议创建组织 `nop-ai`（或直接用你个人账号），新建公开仓库 `nop-protocol`（先不要勾选自动生成 README/License，保持空仓）。
2. 在你的 Mac 终端授权一次 GitHub（或安装 `gh` 后 `gh auth login`），再绑定远端推送：
   ```bash
   cd /Users/adasheng/.gemini/antigravity/scratch/nop-ai
   git remote add origin https://github.com/<你的用户名或组织>/nop-protocol.git
   git branch -M main
   git push -u origin main
   ```
3. 推送后 30 秒内，GitHub Actions 会自动跑通全部黄金测试集并在仓库首页点亮绿色 CI 徽章。

---

## 三、域名解析与云端托管（推荐两条零运维路线）

### 路线 A（最推荐 · Cloudflare DNS + Fly.io 香港节点 / Render 免费起步）
- **为什么推荐 Cloudflare 接管 DNS**：免费 SSL、全球抗攻击、Antigravity 有官方 **Cloudflare 插件**——你安装并登录授权后，我可以直接帮你管理全部域名解析记录、重定向规则和边缘网关。
- **后端托管（支持持久 SQLite 实账）**：
  - **零成本演示**：Render 直接导入 GitHub 仓库，自动识别根目录 `render.yaml`，2 分钟生成公网 HTTPS 地址，再到 Cloudflare 添加 `CNAME` 指向该地址即可点亮 `https://nop.network`。
  - **正式持久化香港节点**：Fly.io 识别根目录 `fly.toml`（已配 `hkg` 香港区 + `/data` 持久化磁盘），在 Cloudflare 添加 `A / AAAA` 或 `CNAME` 记录即可绑定 `nop.network` 与 `nopcore.ai`。

### 路线 B（Vercel 托管前端与边缘路由）
- 如果你也想接入 **Vercel** 做 `nopai.com` 品牌官网与文档站，安装官方 **Vercel 插件**并登录授权后，我可以直接从 GitHub 帮你自动发布并绑定自定义域名。

---

## 四、上线后环境变量安全清单

云端控制台（Render / Fly.io）只需设置：
- `NOP_PUBLIC_URL=https://nop.network`
- `NOP_MANDATE_SECRET=<高熵随机字符串>`
- 按需填入 `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY`（**绝不写入 Git 代码**）

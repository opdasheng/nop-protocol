# NOP AI 实战工具箱、工程原语与商业洞察库（Toolkit & Insights）

> 完整归档自：`/Users/adasheng/Desktop/X -github重要.xlsx`（12 个工作表）与《AI 流量基础设施公司.xlsx》。
> 按与 NOP 主线的相关性分层索引：**底层 Agent 工程** → **A2A 支付空白区** → **商业护城河与心法** → **AI 流量/内容生产副线武器库** → **开源情报雷达**。

---

## 一、底层 Agent 工程与复利原语（直接指导 NOP V0.1）

### 1. 《Agent 生存指南》（来自 `github` 表）
> **核心反直觉结论**：在每天都有“10x 新框架”的 AI 时代，最稀缺的能力不是盲目学习，而是**不学习——过滤掉 99% 的噪声，把注意力死死钉在会复利的底层原语上**。

- **过滤 99% 噪声的 5 个问题**：
  1. 两年后它还重要吗？
  2. 有你尊敬的人在生产环境写过诚实的事后复盘吗？
  3. 它是否强制你抛弃现有的 tracing / 重试 / 认证体系？
  4. 跳过它 6 个月会怎样？
  5. 你能量化它对你的 Agent 的真实帮助吗？
  *(结论：各类 wrapper、CLI 套壳、Devin-for-X 两年后基本消失；真正长期存在的是：**协议、内存模式、沙箱机制**。)*

- **7 个终身复利原语（变化速度比新框架慢 100 倍）**：
  1. **上下文工程**（Context Engineering，而非提示词工程）
  2. **工具设计**（Tool Design）
  3. **Orchestrator-Subagent 模式**
  4. **评估体系 + 黄金数据集**（Evals + Golden Dataset）
  5. **文件系统状态 + Think-Act-Observe 循环**
  6. **MCP 协议**（工具标准化接入）
  7. **沙箱作为原语**（Sandbox）

- **2026 生产级“最无聊”技术选型原则**：
  - 编排：LangGraph | 协议：MCP | 可观测与评估：Langfuse / LangSmith | 沙箱：E2B / Browserbase | 模型：可随时替换（当前性价比基准如 Claude Sonnet 系列）。
  - **四条工程原则**：模型可换、工具 MCP 化、沙箱必开、评估从 Day 1 就有。
  - **坚决跳过清单**（理由统一：*Demo 好看，生产不行*）：AutoGen、CrewAI、Semantic Kernel、DSPy、天真的并行多 Agent、通用 Agent 应用商店、空泛的自主 Agent Pitch。

- **6 步行动手册**：
  1. 选 **1 个**业务真正在意的可量化结果。
  2. Day 1 先搭 tracing + 评估 + 黄金数据集。
  3. 单 Agent 循环起步，**3–7 个好工具足够**。
  4. 用真实失败案例不断喂养回归测试集。
  5. 只由真实失败模式驱动增加架构复杂度。
  6. 每周只花 30 分钟读 3 个高质量信源。

- **Boris（Claude Code 创造者）两条铁律**：
  - `if people try to do a thing and you get it easier ✅; if you get people to do a different thing ❌`
  - **永远基于模型 6 个月后的样子去开发。**

### 2. Vibe Coding 与 Claude Code 工程实践（来自 `vibe coding` 表）
- **语音驱动 Plan Mode 启动流**：Claude Code 按 `Shift-Tab` 开启 `Plan Mode` → 用 iPhone 语音备忘录连续口述 10 分钟以上完整想法 → **MacWhisper** 转录 → 粘贴给 AI 并让它不断反问直至需求彻底对齐，再动手写代码。
- **深度工程参考**（`@HiTw93`：`https://x.com/HiTw93/status/2032091246588518683`）：Claude Code 底层机制、上下文退化与治理、Skills 与 Hooks 设计、Subagents 正确边界、Prompt Caching 架构影响、如何写一份真正管用的 `CLAUDE.md` / `GEMINI.md`。
- **Agentic AI vs 传统 AI 辨析**：传统 AI 被动等分步指令；Agentic AI 接收单一高层目标后自主完成「目标理解 → 子任务拆解 → 工具调用 → 信息补全 → 自我反思 → 成品交付」。

---

## 二、2026 A2A 支付与行业协议版图（已填补 `A2A支付` 空白区）

> 经 2026 年底最新行业事实核验，底层通信与支付管道已形成清晰四层标准。NOP 的正确策略不是闭门另起炉灶，而是**原生兼容这四层标准，向上占据“中立路由 + 可验证结果托管 + 跨协议清算”的枢纽位**：

| 层级 | 2026 主流开放标准 | 大白话作用 | NOP 的关系 |
|---|---|---|---|
| 通信与工具层 | **MCP** (Anthropic) / **A2A** (Google → Linux Foundation) | 电话线 + Agent 名片（`Agent Card`） | 原生兼容，直接读取标准 Agent Card 接入外部节点 |
| 商业购物层 | **UCP** (Google+Shopify) / **ACP** (OpenAI+Stripe) | 商品菜单 + 购物车结账标准（且分裂成两大阵营） | 不重造购物车，做跨 UCP/ACP 的中立撮合路由 |
| 授权证明层 | **AP2** (Google → FIDO 联盟) | 人类签名的“报销授权书”（Mandate），限定 Agent 预算上限 | 直接在 `NOP-Frame` 中校验签名授权与止损上限 |
| 机器微支付层 | **x402** (HTTP 402 + 稳定币，Linux Foundation) / **MPP** (Stripe + Tempo) | 机器秒级扣款的“POS 机 / 刷卡通道” | 作为 NOP 结算层的底层支付轨道，NOP 在其上提供**按结果验货再放款的 Escrow 托管与 NOP-Score 路由** |

---

## 三、商业认知、护城河与产品心法（来自 `思考` & `Sheet3`）

### 1. 垂直深知识图谱护城河：AI 命理出海案例（`思考` 表）
- **商业数据**：
  - **FateTell**：5 人团队用八字出海，单份报告 `$39.9`，复购率 `38.7%`，`70%` 来自订阅。
  - **Starla**：借 TikTok 传播，峰值日收入 `$12.4 万`，总营收超 `$250 万`。
  - **Astrotalk**：2025 财年营收超 10 亿人民币（+85% YoY）。
  - **人生 K 线图**：八字量化 K 线单条浏览 323 万；全球占星 App 估值约 `$56.9 亿`（2030 预计 `$117 亿`），出海毛利差约 7 倍。
- **真正壁垒（为什么 90% 套壳活不过 3 个月）**：
  - 直接问 ChatGPT 只会得到“正确的废话”且排盘频繁出错（如未做真太阳时校正、误判巳丑半三合、截看大运）。
  - **高复购的本质是“真的准且可溯源”**：该案例作者逐字校对 17 部公版古籍 + 撰写 9 篇 15 万字当代名家方法论笔记 + 构建 **44MB LightRAG 知识图谱（45,895 实体、108,184 关系）**，打包成一键 Claude Code Skill，采用**四家流派并行投票（Ensemble Voting：徐乐吾 / 梁湘润 / 袁树珊 / 韦千里）+ 八字/紫微双系统交叉验证 + 禁止蒙猜/禁止反推铁律**。
- **创始人备注线索**：`问真 产品app`、`Real me`（与《思考》中 `真我 / RealMe` 产品构想呼应）。

### 2. 押注“物理神庙”与顺势而为：Leopold Aschenbrenner（`思考` 表）
- 24 岁前 OpenAI 研究员撰写 165 页宣言《态势感知：未来 10 年》（`https://situational-awareness.ai/`），获 Jane Street、Nat Friedman、Collison 兄弟等支持，创立对冲基金 **Situational Awareness LP**，管理规模迅速突破 **200 亿美元**。
- **底层逻辑**：*“如果超级智能注定到来，无论哪家 AI 巨头最终夺冠，人类都必须在物理世界中为其建造神庙”*——重仓电力（Vistra）、芯片互联（Intel / Broadcom）、算力托管（Core Scientific）。
- **对 NOP 的启发**：**押注不可逆的底层基础设施（不赌单一模型胜负），同时锤炼顶级叙事能力（“叙事即财富”）**。

### 3. 长期主义、JTBD 与本分（`Sheet3` 保险长文）
- **浮存金与复利**：巴菲特爱保险不是因为“赔得少”，而是先收钱、30 年复利。
- **时代错位**：*“这个时代把‘30 年的承诺’，做成了‘30 天的生意’。”* 卖方按月考核、产品 3 年一换、买方 10 分钟签字。
- **JTBD（奶昔理论）**：99% 的人雇佣保险是为了“今晚睡得着觉”（焦虑替代品），而非真正“防止家庭被尾部风险一次性击穿”。做产品必须看清用户**真实雇佣你的任务**。
- **三条做人做事底线**：
  1. **本分** = *“敢不敢卖给自己亲妈？”* 敢，在做事；不敢，在演戏。
  2. **抓尾部大风险，不卷细碎小便宜**。
  3. **慢三天**：匆忙是所有错误之母，重大签约/决策前强制冷静三天。

### 4. 结果前置的冷启动变现打法（`Sheet3`）
- **Google Maps + Claude + Lovable + Higgsfield 本地商家外联流（$10k/周方法论）**：
  - 筛选标准：Google Maps 细分品类排第 5 名之后、经营 5 年以上、评价扎实（<50 条）但无网站或网站陈旧的线下商家。
  - **交付前置**：先用 Claude 出诊断与简报 → Lovable 5 分钟做真实可访问落地页预览 → Higgsfield 把截图生成 10 秒 9:16 竖屏电影感演示视频 → 直接把成品预览发给老板。
  - **外联铁律**：**绝对不要提 AI、Claude、Lovable 等工具词**——客户只关心结果，不关心你的技术栈；把“要不要立项”变成“要不要买眼前这个成品”。
- **低成本互动视觉变现**：笔记本 + 80 元摄像头 + 免费 TouchDesigner（`http://derivative.ca`）+ MediaPipe 插件（`http://github.com/torinmb/mediapipe-touchdesigner`）+ Claude Code 写 Python 脚本，实现双手 21 关键点 3D 实时交互艺术（活动定制 $5k–$15k / Gumroad 预设变现）。
- **备忘词条**：`AI agent Starchild`。

---

## 四、AI 流量基础设施与内容生产武器库（副线 / 现金流储备）

> 来源：《AI 流量基础设施公司.xlsx》+ `X -github重要.xlsx`（`内容生产平台`、`切片`、`AI 短剧开源`、`自动化`、`提示词`、`仿真人视频专用`、`Sheet1`）。
> **定位原则**：这是奇圣已有深厚实战积淀（TikTok 矩阵、200 台手机、达人分发、MCN）的领域，随时可抽调用于快速现金流造血或作为 NOP 的首个内部测试场景，但切忌让重资产手机云反客为主。

### 1. 注意力基础设施趋势（Doublespeed.ai / Fastlane AI / AttentionOS）
- **核心判断**：AI 已导致“内容生成过剩”，未来稀缺的是**分发网络、账号资产（信任年龄/行为真实性/设备纯度）与注意力图谱（Attention Graph）**——趋势从 `AI Content → AI Distribution → AI Attention` 迁移。
- **对标案例**：
  - **Doublespeed.ai**（`https://doublespeed.ai/`，入选 a16z Speedrun）：三层结构——内容自动化（1 video, 100 ways）+ 美国真机手机农场（对抗设备/陀螺仪/SIM 风控）+ Agentic Social Accounts（带固定人设自主刷 feed/点赞/养号/评论）。*风险提示*：平台强反制（真人认证、社交图谱检测、行为指纹）与欧美虚假身份合规风险。
  - **Fastlane AI**（`https://app.usefastlane.ai/onboarding`）：输入网址自动生成品牌专属超真实 AI 网红视频军团。
  - **Topview API**（`https://docs.topview.ai/docs/getting-started`）：视频生成与营销自动化 API。
  - 飞书内容平台文档：`https://udu133ckhp.feishu.cn/docx/PsNzdmSSEozmjlxsW65cYe5nnRe`
  - 创始人灵感备忘：*“人设关系图谱可以学 soul？”*
- **务实切入建议（来自《AI 流量基础设施公司》）**：先别重资产碰底层手机云，优先做轻量级 **AI Content Brain / AttentionOS**（热点雷达 → 爆款拆解 → Hook 引擎 → 多版本多语言改写 → 分发辅助）。

### 2. 低成本视频切片、短剧与社媒自动化工具
- **直播长视频语义切片**（`切片` 表）：`视频 → FFmpeg 抽音频 → Whisper 转录 → Claude Code 语义切割`，1.5 小时视频 10 分钟完成、成本 < ¥1（开源包 `video-chapter-splitter.zip`）。信条：*“人负责创意，AI 负责执行，系统负责持续运转。”*
- **AI 短剧开源工具**：
  - `https://github.com/Forget-C/Jellyfish`：一站式竖屏 AI 短剧生产（剧本 → 分镜 → 角色/场景/道具一致性 → 生成 → 剪辑导出）。
  - `https://github.com/eternityspring/shuohao-skills`：短剧 Agent Skills（人物圣经、大纲、艺术圣经、剧本、故事板）。
  - `https://github.com/harry0703/MoneyPrinterTurbo`：主题/关键词一键生成高清短视频。
- **发布与增长技能包**：
  - `https://github.com/chengyi-ai/douyin-image-post-scheduler`：抖音图文定时发布自动化（断点续传、校验标题标签；小红书保留草稿防风控）。
  - `https://github.com/dontbesilent2025/dbskill`（V2.3）：Claude Code 技能包，含 75 条小红书标题公式（12 类心理触发器）、`/dbs` 自动路由及 4,176 条 JSONL 知识原子。
  - 抖音视觉参考：`https://www.douyin.com/video/7635460824442690929`

### 3. 提示词资产与超仿真人视频管线（`提示词` & `仿真人视频专用`）
- **Instagram 增长 7 套系统提示词**：打破常规架构师 / 2秒钩子 / 无声无脸倍增器 / 算法改写 / 滚动留存逐行拆解 / 多渠道原生复用 / 无形权威建立者。
- **GPT-Image-2 提示词仓库**：
  - `https://github.com/Anil-matcha/Awesome-GPT-Image-2-API-Prompts`
  - `https://github.com/ZeroLu/awesome-gpt-image`
  - `https://github.com/YouMind-OpenLab/awesome-gpt-image-2`
  - `https://github.com/EvoLinkAI/awesome-gpt-image-2-API-and-Prompts`
  - `https://github.com/freestylefly/awesome-gpt-image-2`（可视化站 `https://gpt-image2.canghe.ai/`）
- **超仿真人 / ASMR / 武侠动作视频工业化管线**：
  - **工具链**：`Nano Banana 2` + `GPT Image 2`（Adobe Firefly）→ `Seedance 2.0`（Dreamina）→ `Topaz Labs Starlight Precise 2.5` 放大 → `CapCut` 剪辑缝合。
  - **一致性核心方法**：先出 **16:9 角色设定总表（Character Reference Sheet）**——包含正面全身、特写、左右侧脸、3/4、背面、手部/美甲特写、5 表情条、精确 Hex 色卡与明确的 `Do not` 负面约束；再出 Color Direction Guide 与 8 格/12 格 Previs 分镜，最后逐镜头喂给 Seedance（原表保留了完整的 Luna/樱花手办开箱与武侠《降龙十八掌》中英文提示词模板）。

---

## 五、开源工具与情报雷达索引（来自 `github` 表）

| 项目 / 链接 | 核心用途 |
|---|---|
| `https://github.com/Thysrael/Horizon` | AI 科技与行业前沿情报雷达（消除 24 小时信息差） |
| `https://github.com/sansan0/TrendRadar` | 多平台热点趋势监控（支持 MCP 接入） |
| `https://styles.refero.design/` | 2,000+ 顶级产品 UI `DESIGN.md` 规范库（解决 AI 前端土味） |
| `https://github.com/virattt/dexter` | 开源金融研究版 Claude Code（财报与低估标的挖掘） |
| `https://github.com/abus-aikorea/voice-pro` | 100% 本地免费：YouTube 下载 → 去人声 → 转录 → 100+ 语言翻译 → 克隆原声自动配音（<2 分钟） |
| `https://github.com/OpenBMB/VoxCPM` | 开源语音合成模型 |
| `https://btcdca.me/` | BTC 定投参考工具 |
| `https://x.com/Radha_AI/status/2051533736760820026?s=20` | Claude 1 小时自动化构建全课程参考 |
| `https://x.com/Ryorugg/status/2095907124756812180?s=20` | 网站制作参考 |

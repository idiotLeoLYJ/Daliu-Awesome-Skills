<img src="./avatar.jpg" align="left" width="96" height="96" alt="Daliu 头像">

# Daliu Awesome Skills

中文优先的 Agent Skill 合集 · Maintained by **[Daliu](https://github.com/idiotLeoLYJ)**

<br clear="left">

覆盖 Vibe Coding 产品开发、skill 创作、深度学习与实用工具四类工作。所有 skill 采用标准 `SKILL.md` 格式，同一份内容在 Claude Code、Codex、OpenClaw 三个平台通用，遵循 [Agent Skills](https://agentskills.io) 开放标准。

![platforms](https://img.shields.io/badge/Claude_Code_·_Codex_·_OpenClaw-supported-2ea44f?style=flat-square)
![skills](https://img.shields.io/badge/skills-10-informational?style=flat-square)
![lang](https://img.shields.io/badge/中文优先-blue?style=flat-square)
![standard](https://img.shields.io/badge/Agent_Skills-standard-8957e5?style=flat-square)

---

## 内容一览

| 套件 | 用途 | 包含 skill |
|---|---|---|
| [**十步学习法 · ten-step-learning**](#ten-step-learning) | 五视角 STORM × 费曼闭环的端到端学习流水线，只给一个主题，产出可留存的单文件学习 HTML | 1 |
| [**齐码 · qima**](#qima) | 专用于 Vibe Coding，接管从想法到「高级审美、能跑的产品」的整条链路 | 6 |
| [**skill-creator-cn**](#skill-creator-cn) | 引导式 skill 创作工具，覆盖创建、改进、验证、安装全流程 | 1 |
| [**视频下载 · video-downloader**](#video-downloader) | 按分享链接下载抖音 / 快手 / 小红书 / B站视频，支持从浏览器读取登录 cookie | 1 |
| [**WorkBuddy 积分托管 · workbuddy-credits**](#workbuddy-credits) | 查询积分、每日签到与 Buddy 旅行奖励，支持本机自动领取、可选通知和后台检查（beta） | 1 |

安装方式见「[安装](#安装)」，各套件触发词见对应章节。

---

## 十步学习法 · ten-step-learning

<a id="ten-step-learning"></a>

把大刘《用 Claude / Codex / Workbuddy 10 倍速学习任何知识》里的「十步法」做成一次性可执行的 skill：**用户只给一个主题，skill 就从头到尾自动跑完十步，产出一个非常详细、DESIGN 合规的单文件学习 HTML**。方法融合斯坦福 **STORM**（检索增强的多视角调研）与 Rahul「一条路径、一次测试、一次压缩、一个反馈循环」，收敛为「学习 → 深化 → 记忆 → 回顾」的完整闭环。

### 核心理念：闭环 + 逐环交接

十步不是十段独立内容，而是一条线——**前一步的产物是后一步的输入**，逐环消费、严禁跳序、严禁凭空生成。

```
① 五视角 STORM → ② 矛盾图谱 → ③ 综合简报 → ④ 同行评审自检 → ⑤ 资源筛选
      → ⑥ 学习阶梯 → ⑦ 2 小时核心 20% → ⑧ 考到崩溃 → ⑨ 费曼循环 → ⑩ 一页速查表
```

| 步 | 名称 | 产出（原始产物） |
|:-:|---|---|
| 1 | 五视角 STORM | 5 位专家各自的立场 / 最强证据 / 独有洞察 |
| 2 | 矛盾图谱 | 冲突对、最强 / 最弱证据、化解关键、共识、盲区 |
| 3 | 综合简报 | 一段话总结 + 5 关键发现（带可靠性）+ 隐藏关联 + 行动建议 |
| 4 | 同行评审自检 | 5 发现逐个打分、最没把握项、缺的第 6 视角、教授评分 |
| 5 | 资源筛选 | 5 个真实资源（为何强 / 怎么用 / 花多久）+ 被高估的坑 + 一周路径 |
| 6 | 学习阶梯 | 5 级难度，每级 8 要素（该懂什么 / 掌握长相 / 练习 / 常见错 / 自测题） |
| 7 | 2 小时核心 20% | 核心 20% 概念 + 10 次课 + 每课复习题 + 最终小项目 |
| 8 | 考到崩溃 | 题库：10 题分级 + 参考答案 + 评分标准 + 5 道终极挑战 |
| 9 | 费曼循环 | 分层费曼讲解：大白话讲透 + 拆解困惑点 + 一句话精确定义 |
| 10 | 一页速查表 | 一句定义 + 要点 + 真实例子 + 易错点 + 上场清单 + 快问快答 |

### 关键设计

- **开场只问两问**（当前水平 + 目标深度、角色 / 使用场景），凝成一句「学习画像」贯穿全程；之后**全自动零打断**。
- **按需真实联网**：第 1 步（五视角取证）与第 5 步（真实资源筛选）通过仓库的 `web-access` skill 联网检索，证据与资源必须真实可溯源、非虚构；其余步靠模型推理做教学结构化。
- **每步三栏语义**：HTML 侧边栏 12 项（总览 + 十步 + 收尾闭环），每步展示【输入 = 提示词 / 输出 = 原始产物 / 学习结果 = 提炼结论】，三者互不重复。
- **交付形态**：当前工作目录下一个自包含的 `<主题>-十步学习.html`（不另存 markdown）。

**触发方式**：

```
用十步学习法学 X
帮我系统学一下 X / 十倍速学 X
用 STORM 学 X
把 X 从零学到能和专业人士对谈
给我做一份 X 的完整学习资料 / 学习闭环 / 学习 HTML
```

**不适用**：只是问一个具体事实 / 一句话就能答的问题（直接回答即可）；要做的是 PPT / 竞品报告 / 正式文档等特定产物（交给对应 skill）。

详细说明见 [SKILL.md](./plugins/ten-step-learning/skills/ten-step-learning/SKILL.md)。

> 前置依赖：联网检索经仓库 `web-access` skill 完成（本仓库约定：所有联网操作必须走 web-access），需一并具备。

---

## 齐码 · qima

<a id="qima"></a>

专用于 Vibe Coding 的一套 skill，目标是接管「从一个想法，到一个高级审美、能跑的产品」的整条链路，无论使用者是否具备编程基础。它针对 Vibe Coding 中一批常被跳过的问题：想法价值不确定、需求不清晰、技术栈不固定、设计不专业、审美不高级、实现不规范。

### 核心理念：对齐

当前 Vibe Coding 的常见做法是把需求整体交给 AI 生成，结果往往是反复返工、推倒重来。原因不在生成能力——**代码生成早已不是瓶颈**；真正缺失的是清晰的思路、专业的审美、稳健的技术架构，以及贯穿每一环的纪律。

本套件的核心是**对齐**，本质上是软件工程中的契约式设计（Design by Contract）：在动手之前，把「做什么、谁对谁负责」定义到不留歧义。落到工程上就是一条规则——**每个 skill 的入口必定是上一个 skill 的产物**。六个 skill 各自独立，但都带有向下一阶段的确定式交接，从而保证每一环遵循一致规范、逐环对齐。

```
┌──────┐   ┌─────────────┐   ┌──────────────┐   ┌────────┐   ┌───────────┐   ┌───────────┐
│ idea │ → │ interaction │ → │ architecture │ → │ design │ → │ prototype │ → │ implement │
└──────┘   └─────────────┘   └──────────────┘   └────────┘   └───────────┘   └───────────┘
```

| # | skill | 产出 | 职责 |
|:-:|---|---|---|
| 1 | [`vibe-idea`](./plugins/qima/skills/vibe-idea/SKILL.md) | `idea.md` | 以产品评估标准澄清并逼问想法（痛点真实性、目标用户、使用场景与频率、MVP 边界、成功指标），并从流变重构、成本坍缩、人即环境、可验证黑盒四个视角评估其颠覆性，收敛为立得住的立项定义 |
| 2 | [`vibe-interaction`](./plugins/qima/skills/vibe-interaction/SKILL.md) | `interaction.md` | 将每个页面与可交互元素的行为定义到零歧义：用呈现方式分类法（11 类）为每个元素标注唯一行为，配元素规格表（触发条件、门控、多状态）与页面四态（加载 / 空 / 出错 / 无权限） |
| 3 | [`vibe-architecture`](./plugins/qima/skills/vibe-architecture/SKILL.md) | `architecture.md` | 依交互文档的数据需求反推数据模型、表结构与前后端接口，在固定技术基线上派生技术骨架（含行级安全规则）；技术栈提供默认值，亦可调整 |
| 4 | [`vibe-design`](./plugins/qima/skills/vibe-design/SKILL.md) | `design.md` | 承接用户提供的视觉来源（DESIGN.md），固化为含色系、字体、组件、布局的标准视觉准则，作为下游唯一视觉真相；不生成、不替用户发明审美 |
| 5 | [`vibe-prototype`](./plugins/qima/skills/vibe-prototype/SKILL.md) | `prototypes/` | 依 design.md 与 interaction.md 为每个页面（含弹窗、子页面）生成发送给 Stitch 的提示词，产出原型并与交互文档双向对齐，使原型与最终实现一致 |
| 6 | [`vibe-implement`](./plugins/qima/skills/vibe-implement/SKILL.md) | 代码 | 将已对齐的四份产物落成代码，通过贯穿上下文的核对流程做到「不多不少」——代码不出现文档外的内容，文档中的每个交互都逐条落地核销，即实现 = 设计 |

### 关键设计

- **零歧义交互（vibe-interaction）** 是全套件最核心的一环。传统 Vibe Coding 通常只覆盖核心页面，而忽略按钮、链接、弹窗、抽屉、确认框等占据交互主体的元素。呈现方式分类法要求每个可交互元素在 navigate / modal / confirm / drawer / popover / bottomsheet / toast / inline-expand / inline-edit / newtab / download 中标注且只标注一种，从源头消除「点击后是弹窗还是跳转」的歧义。
- **视觉不由 AI 发明（vibe-design）**。AI 难以稳定遵循一整套设计风格，且倾向输出趋同的默认样式。本 skill 沿用 Claude Design 的方法：由用户选定一个认可的视觉来源（如从 [styles.refero.design](https://styles.refero.design) 获取的 DESIGN.md），将其结构化为规范，后续所有页面据此实现。
- **实现即设计（vibe-implement）**。实现阶段引入 Harness Engineering 方法与始终在上下文中的核对流程，将目标从「实现约等于设计」收紧为「实现等于设计」。

### 为何作为一个套件统一安装

六个 skill 通过彼此的名称互相反触发与移交——例如在实现阶段发现交互未定义清楚时，`vibe-implement` 会移交回 `vibe-interaction`。仅当全部安装时该移交才成立，因此打包为一个套件一次装齐。

### 触发方式

自然语言描述即可，套件会路由到对应阶段：

```
我有个想法，想做个 XX             → vibe-idea
把每个按钮点了之后如何跳转理清楚     → vibe-interaction
按交互文档设计数据库与接口          → vibe-architecture
将设计稿整理成设计系统             → vibe-design
接入 Stitch，为每个页面生成原型     → vibe-prototype
文档齐备，开始实现 / 部署          → vibe-implement
```

### 前置依赖

- 第 1、6 阶段会调用 [superpowers](https://github.com/obra/superpowers) 系列 skill（brainstorming、writing-plans、test-driven-development 等），需一并安装；
- 第 5 阶段 `vibe-prototype` 需先配置 Stitch MCP，并使用 Google Stitch 生成原型；
- 第 3、6 阶段的技术基线固定为 Next.js（App Router）+ 腾讯云开发 CloudBase + shadcn/ui，部署经 CloudBase MCP；skill 的职责是在该基线之上做项目级适配，而非每次重新选型。

---

## skill-creator-cn

<a id="skill-creator-cn"></a>

引导式 skill 创作工具，中文优先，可依用户表达自动调整表达深度。创建 skill 的主要难点在于需求定义（输出形态、触发时机、边界不清）与工具门槛（frontmatter、评测等术语）。本 skill 聚焦需求定义阶段：通过一次一问的对话收敛需求，产出可用的 `SKILL.md`，并给出安装与触发自测指引。

- **适用场景**：将重复性工作自动化（无需技术背景）；把已有流程或一段对话固化为可复用 skill；诊断并改进无法正确触发的已有 skill。
- **不适用**：一次性任务（直接对话即可，无需 skill）；一次生成一整套 skill（本工具每次聚焦一个）。
- **与官方 skill-creator 的关系**：复用其评测、打包、描述优化后端，重写中文需求挖掘前端并按用户水平分层。

**触发方式**：

```
帮我做个 skill
我想做个 skill 但不知道从哪开始
把这个流程存成一个 skill
照这份文档做一个 skill
我的 skill 无法被触发，帮我排查
```

详细说明见 [SKILL.md](./plugins/skill-creator-cn/skills/skill-creator-cn/SKILL.md) 与 [完整讲解](./plugins/skill-creator-cn/skills/skill-creator-cn/README.md)。

> 跨平台限制：「description 触发优化」依赖 Claude Code 的 `claude -p`，仅在 Claude Code 上可用；其余核心能力三平台一致。

---

## 视频下载 · video-downloader

<a id="video-downloader"></a>

注意：该Skill来源于https://skillhub.cn/skills/user_75d9d007/download-video-v2，仅做学习研究用，无任何商业目的。

按分享链接把抖音、快手、小红书、B站视频存到本地。基于 `yt-dlp`，公开视频通常可直接下；遇到反爬或需要登录时，从已登录的浏览器自动读取 cookie，不必再手动找 cookie 文件。

支持的链接形态：

| 平台 | 链接示例 |
|---|---|
| 抖音 | `v.douyin.com` / `www.douyin.com` |
| 快手 | `v.kuaishou.com` / `www.kuaishou.com` |
| 小红书 | `xhslink.com` / `www.xiaohongshu.com` |
| 哔哩哔哩 | `www.bilibili.com/video/BVxxxx` / `b23.tv` |

短链或完整链接均可，分享文案里夹着 URL 也能识别。默认输出到 `./downloads`。

**触发方式**：

```
下载这个视频
帮我保存这个抖音 / 快手 / 小红书 / B站链接
把这个视频存到本地
```

详细用法见 [SKILL.md](./plugins/video-downloader/skills/video-downloader/SKILL.md)。

> 前置依赖：Python 3，并在 skill 目录执行 `pip install -r requirements.txt`（`yt-dlp`、`requests`、`curl_cffi`、`imageio-ffmpeg`）。使用 `--cookies-from-browser` 时请先关闭对应浏览器，避免 cookie 数据库被锁定。

---

## WorkBuddy 积分托管 · workbuddy-credits

<a id="workbuddy-credits"></a>

查询 WorkBuddy 积分，领取签到与旅行奖励，按需开启本机自动领取和结果通知。查询支持 JSON 与本地 HTML 报告。

### 核心能力

| 场景 | 行为 |
|---|---|
| 查积分与活动 | 查看可用余额、签到记录、成长概况与旅行状态，缺失字段标为未知 |
| 手动领取 | 只签到、只处理旅行，或执行一轮签到与旅行领奖、派遣 |
| 自动领取 | 默认每 30 分钟检查一次，支持 macOS LaunchAgent / Windows 当前用户计划任务 |
| 后台管理 | 准备配置、检查运行状态、修复路径与运行副本、关闭自动领取 |
| 可选通知 | 为领取结果配置企业微信、钉钉、飞书、邮件等渠道，默认关闭 |

**触发方式**：

```text
WorkBuddy 还剩多少积分，只查询不要领取
帮我签到并领取 Buddy 旅行奖励
帮我开启自动领取积分，每 30 分钟检查一次
检查后台为什么没运行
关闭 WorkBuddy 自动领取
```

详细说明见 [SKILL.md](./plugins/workbuddy-credits/skills/workbuddy-credits/SKILL.md)，首次授权与排障见 [本地使用说明](./plugins/workbuddy-credits/skills/workbuddy-credits/references/usage.md)。

> 前置依赖：Python 3.10+，基础功能仅用标准库。使用加密登录态还需本人已有的密钥，以及 Node.js 或 Python `cryptography`。授权、配置与日志默认保存在 `~/.workbuddy/credits-autopilot`，不写入 skill 包。Linux 可手动执行，内置系统调度仅支持 macOS / Windows；后台运行需电脑开机、清醒、联网且用户已登录。

> 当前为 **0.1.0 beta**。安装后先执行 `doctor`；启用后台后用 `service status` 检查实际运行结果。接口异常见 [接口排障](./plugins/workbuddy-credits/skills/workbuddy-credits/references/protocol.md)。

---

## 安装

<a id="安装"></a>

**方式一 · Claude Code 插件市场**

```text
/plugin marketplace add idiotLeoLYJ/Daliu-Awesome-Skills
/plugin install ten-step-learning@daliu-awesome-skills
/plugin install qima@daliu-awesome-skills
/plugin install skill-creator-cn@daliu-awesome-skills
/plugin install video-downloader@daliu-awesome-skills
/plugin install workbuddy-credits@daliu-awesome-skills
/reload-plugins
```

**方式二 · 一行脚本**（跨平台，自动检测 claude / codex / openclaw）

```bash
# 安装全部
curl -fsSL https://raw.githubusercontent.com/idiotLeoLYJ/Daliu-Awesome-Skills/main/install.sh | bash

# 仅安装指定套件
curl -fsSL .../install.sh | bash -s -- --plugin ten-step-learning
curl -fsSL .../install.sh | bash -s -- --plugin qima
curl -fsSL .../install.sh | bash -s -- --claude --plugin skill-creator-cn
curl -fsSL .../install.sh | bash -s -- --plugin video-downloader
curl -fsSL .../install.sh | bash -s -- --plugin workbuddy-credits
```

`--plugin qima` 会自动展开安装其内含的 6 个 skill；平台参数 `--claude / --codex / --openclaw / --all` 缺省时按本机已安装的 agent 自动决定。

**方式三 · 手动**：将 `plugins/<套件>/skills/` 下的每个 skill 目录复制到对应平台的 skills 目录。

---

## 仓库结构与新增套件

```
Daliu-Awesome-Skills/
├── .claude-plugin/marketplace.json     # 插件市场入口，登记全部套件
├── install.sh                          # 跨平台安装器，自动发现 plugins/ 下所有套件
├── plugins/
│   ├── qima/                           # 齐码 · Vibe Coding 流水线（含 6 个 skill）
│   │   ├── .claude-plugin/plugin.json
│   │   └── skills/{vibe-idea, vibe-interaction, vibe-architecture,
│   │               vibe-design, vibe-prototype, vibe-implement}/
│   ├── skill-creator-cn/               # 单 skill 套件
│   │   ├── .claude-plugin/plugin.json
│   │   └── skills/skill-creator-cn/
│   ├── ten-step-learning/              # 单 skill 套件 · 十步学习法
│   │   ├── .claude-plugin/plugin.json
│   │   └── skills/ten-step-learning/   # SKILL.md + assets/ + references/
│   ├── video-downloader/               # 单 skill 套件 · 抖音/快手/小红书/B站下载
│   │   ├── .claude-plugin/plugin.json
│   │   └── skills/video-downloader/    # SKILL.md + downloader.py + requirements.txt
│   └── workbuddy-credits/              # 单 skill 套件 · WorkBuddy 积分托管（beta）
│       ├── .claude-plugin/plugin.json
│       └── skills/workbuddy-credits/   # SKILL.md + scripts/ + references/ + agents/ + tests/
└── README.md
```

**新增套件**：① 在 `plugins/<套件名>/skills/<skill名>/` 放置 `SKILL.md`；② 补充 `plugins/<套件名>/.claude-plugin/plugin.json`；③ 在 `marketplace.json` 的 `plugins` 数组中登记一条。`install.sh` 会自动发现，无需修改脚本。

---

## License

- **skill-creator-cn** — [Apache-2.0](./plugins/skill-creator-cn/skills/skill-creator-cn/LICENSE.txt)，基于 Anthropic 官方 skill-creator 增强。
- **齐码 · qima（Vibe Coding 流水线）** — 随本仓库开源。
- **十步学习法 · ten-step-learning**、**视频下载 · video-downloader** — 随本仓库开源。

问题与建议欢迎通过 Issue / Discussion 反馈。

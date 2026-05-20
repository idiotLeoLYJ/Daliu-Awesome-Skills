# skill-creator-cn · 帮任何人做出能用的 skill

![platforms](https://img.shields.io/badge/Claude%20Code%20·%20Codex%20·%20OpenClaw-supported-brightgreen)
![language](https://img.shields.io/badge/中文优先-跟随用户语言-blue)
![type](https://img.shields.io/badge/type-Agent%20Skill-8a2be2)
![license](https://img.shields.io/badge/license-Apache--2.0-lightgrey)

> 一个**中文优先、能自适应你水平**的引导式 **skill 创作工具**。
> 你说一句模糊的话，它带你把需求问清楚，写出一个**能用的 skill**，并告诉你怎么装、怎么用。

**输入是「我想做个帮我做 X 的 skill」，产出是一个能用的 skill + 你知道怎么用它。** 全程中文，不用懂技术。

---

## 它解决什么

做 skill 真正难的，从来不是"写文件"，而是两件事：

- **想不清** —— 有个模糊念头，但说不清输出是什么、什么时候触发、输入长什么样、哪些情况不该处理。
- **不懂门道 / 被吓退** —— 一看到 JSON、assertion、benchmark、frontmatter 就退场。

市面上的工具大多会写、会评测、会打包，却恰恰在最前、最难的"**帮人把需求想清楚**"这一段最薄，而且是英文、默认就上重型评测。**这个 skill 把火力集中在了这里。**

---

## 效果：走一遍真实流程

它不是表单、不是问卷，而是一段对话：

```
你：我每天把客户发来的报价邮件整理成一张表格，烦死了，能不能搞个 skill。

它：（先判断这值得做）这种每天重复的事很适合做成 skill。先问一句——
    你最后要的是一个能下载的表格文件，还是直接贴在对话里的内容？

你：贴在对话里就行。

它：好。邮件里你最关心抽出哪几项？金额、客户名、报价日期？还是都要？

你：客户名、金额、日期。

它：有没有哪种邮件你不想让它自动处理的？（比如内部邮件、催款邮件）

你：内部邮件别动。

它：我理解是这样——
    · 做什么：从一封报价邮件抽出 客户名 / 金额 / 报价日期，生成一行表格数据
    · 何时触发：你说"整理这封报价邮件"之类
    · 输入：一封客户报价邮件；输出：一行（客户名 | 金额 | 日期）
    · 边界：内部邮件不处理
    对吗？没问题我就开始写了。

你：对。

它：（写出 SKILL.md → 拿你一封真实邮件跑一遍给你看 → 你确认/微调 →
     最后告诉你把文件夹放进 skills 目录，新开会话说"整理这封报价邮件"就能用）
```

全程你只是在回答问题和确认，没碰任何术语。

---

## 30 秒上手

**Claude Code（最原生）：**

```text
/plugin marketplace add idiotLeoLYJ/Daliu-Awesome-Skills
/plugin install skill-creator-cn@daliu-awesome-skills
/reload-plugins
```

**一行装到任意平台（自动检测 claude / codex / openclaw）：**

```bash
curl -fsSL https://raw.githubusercontent.com/idiotLeoLYJ/Daliu-Awesome-Skills/main/install.sh | bash
```

装好后，新开一个会话，直接说「帮我做个 skill」或「我想做个 skill 但不知道怎么开始」即可。

---

## 你可以这样跟它说

```
我每天都要把 Excel 里的数据整理成周报，能不能做个 skill 帮我。
```
```
把咱们刚才一起做的这个数据清洗流程，存成一个 skill。
```
```
这是我们团队的客服回复规范（一份文档），照着它做一个 skill。
```
```
我之前做的那个 skill 老是不被触发，帮我看看怎么回事。
```

---

## 能力一览

- 🚦 **前置闸门** —— 动手前先判断"要不要做成 skill / 有没有现成类似的 / 是不是该拆成几个"，该劝退就劝退。
- 🧭 **五类入口路由** —— 从零想法 / 从对话提取 / 从现成材料 / 从草稿完善 / 改进调试已有 skill，各走最优路径。
- 🗣️ **需求共创** —— 四要素框架 + 一次一问 + 给 2–3 个方案而非逼问 + YAGNI 收敛 + 动手前确认门。
- 🎚️ **水平自适应** —— 从你的措辞自动判断水平，调整用词深度，全程不打断问"你几级"。
- ✅ **分层验证** —— 默认轻量"跑给你看"（零术语）；老手/严谨场景才上重型量化评测。
- 🚚 **最后一公里** —— 装哪、怎么确认装上、怎么自测会不会被触发、怎么打包分发。
- 🎯 **触发描述优化** —— 自动优化 skill 的 `description` 提升被调用准确率（Claude Code）。
- 🌏 **全中文** —— 对话、生成的 skill、评测界面、报告全中文，并跟随你的语言。

---

## 适合 / 不适合

| ✅ 适合 | ❌ 不适合 |
|---|---|
| 有重复痛点、想自动化的人（哪怕完全不懂技术） | 一次性任务——直接问 AI 就行，不用做 skill |
| 想把已有流程 / 一段对话固化成可复用 skill | 想一次生成一整套 skill（本工具一次聚焦一个） |
| 已有 skill 不好用、想诊断改进 | 只能靠截图 / 逆向现有代码做参考（暂不支持） |
| 想要全中文、低门槛的创作体验 | — |

---

## 典型场景

| 你想做的 | 它怎么帮你 |
|---|---|
| 把每天重复的烦事自动化 | 从一句模糊想法，挖到清晰、能用的 skill |
| 「把咱们刚才做的存成 skill」 | 从当前对话里提取步骤/工具/你的纠正，不重新盘问 |
| 照着一份 SOP / 流程文档做 skill | 分析材料，反推出四要素，再补缺 |
| 给几对「输入→输出」例子，照着套路做 | 反推转换规则与输出格式，并防过拟合 |
| 已有 skill 不触发 / 跑偏 / 太啰嗦 | 诊断剧本「症状→检查点→动作」对症修 |
| 做完了不会装 | 最后一公里带你装好、自测触发 |

---

## 为什么需要它

- **做 skill 难的是想清楚需求，不是写文件** —— 它最厚的地方，正是别的工具最薄的地方。
- **不懂技术也能用** —— 自动适应水平、零术语默认、给选项让你挑而非凭空想。
- **不为做而做** —— 闸门会拦下不值得做成 skill 的需求，省你时间、建立信任。
- **管到能用为止** —— 不是生成完文件就撒手，而是带到"装好、跑通、确认会触发"。
- **增强而非重造** —— 站在成熟的官方 skill-creator 肩上，复用其评测/打包/描述优化后端，只把最薄弱的中文前端重写。既好用又可靠。

---

## 平台支持

所有内容都是标准 `SKILL.md` 格式，**同一份内容三平台通用**。

| 平台 | 状态 | 说明 |
|---|---|---|
| **Claude Code** | ✅ 完整 | 插件市场一键安装；全部功能可用（含触发描述优化） |
| **Codex** | ✅ 支持 | 同格式直接安装；「触发描述优化」依赖 `claude -p`，此功能不可用，其余通用 |
| **OpenClaw** | ✅ 支持 | 同格式 / 可经 ClawHub；「触发描述优化」同上不可用 |

> ⚠️ 唯一的跨平台限制：「description 触发优化」(`run_loop.py`) 内部调用 Claude Code 的 `claude -p`，**仅在 Claude Code 上可用**。引导式创建、改进、轻量验证等核心能力三平台一致。

---

## 安装

### 方式一 · Claude Code 插件市场（推荐）

```text
/plugin marketplace add idiotLeoLYJ/Daliu-Awesome-Skills
/plugin install skill-creator-cn@daliu-awesome-skills
/reload-plugins
```

### 方式二 · 一行脚本（跨平台）

```bash
# 自动检测已安装的 agent 并分别安装
curl -fsSL https://raw.githubusercontent.com/idiotLeoLYJ/Daliu-Awesome-Skills/main/install.sh | bash

# 或显式指定
curl -fsSL .../install.sh | bash -s -- --claude --codex --openclaw   # 或 --all
```

- Codex：装到 `~/.codex/skills/skill-creator-cn`，若 `/skills` 没自动出现，按脚本提示把一段 `[[skills]]` 加进 `~/.codex/config.toml` 后重启。
- OpenClaw：装到 `~/.openclaw/skills/skill-creator-cn`，也可经 ClawHub；目录以你的版本为准，必要时 `openclaw onboard`。

### 方式三 · 手动

把 `plugins/skill-creator-cn/skills/skill-creator-cn/` 整个文件夹复制到对应平台的 skills 目录（目录名须与 `SKILL.md` 的 `name` 一致，都是 `skill-creator-cn`）。

### 触发关键词

装好后，下面这些话会唤起它：

> 「帮我做个 skill」「我想做个 skill 但不知道怎么做」「把刚才对话变成 skill」「照这个文档做个 skill」「我的 skill 不触发」「优化一下 skill 的触发描述」

---

## 使用流程

1. **闸门** —— 先判断这值不值得做成 skill、有没有重复、要不要拆。
2. **识别入口** —— 你是从零想法、从对话、从材料、从草稿，还是来改进已有 skill。
3. **需求共创** —— 一次一问，把需求收敛到四要素（做什么 / 何时触发 / 输入输出 / 边界）。
4. **确认门** —— 把理解回述给你，"这样对吗？" 获批才动手。
5. **起草** —— 写出 SKILL.md（含触发描述），并做一遍草稿自检。
6. **验证** —— 默认拿真实例子跑给你看；需要严谨时再上量化评测。
7. **迭代** —— 看结果 → 改 → 重跑，直到满意。
8. **最后一公里** —— 告诉你放哪、怎么确认装上、怎么自测触发、怎么打包。

完整指引见 [skill 自身的 README](plugins/skill-creator-cn/skills/skill-creator-cn/README.md) 与其 `SKILL.md`。

---

## 仓库结构

```
Daliu-Awesome-Skills/
├── .claude-plugin/marketplace.json          # Claude Code 市场入口
├── install.sh                               # 跨平台安装器
├── plugins/skill-creator-cn/
│   ├── .claude-plugin/plugin.json           # 插件清单
│   └── skills/skill-creator-cn/             # skill 正本
│       ├── SKILL.md                         # 主体：路由 + 闸门 + 流程地图
│       ├── references/                      # 需求共创 / 改进调试 / 重型评测 / 最后一公里 / schemas
│       ├── scripts/                         # 评测、打包、描述优化脚本
│       ├── agents/  eval-viewer/  assets/   # 评测子代理与审阅界面
│       └── README.md                        # skill 的价值/场景详解
└── docs/                                     # 设计与实现文档（历史记录）
```

新增 skill：往 `plugins/<名字>/skills/<名字>/` 放，并在 `marketplace.json` 的 `plugins` 里登记一条。

---

## 常见问题

**我完全不懂代码，能用吗？**
能。它默认用大白话、给你选项挑，不往你脸上甩术语；做完还会手把手告诉你怎么装、怎么用。

**它和官方 skill-creator 什么关系？**
增强版。保留了官方那套成熟的评测 / 打包 / 描述触发优化后端，把最薄弱、最英文的"需求挖掘"前端彻底重写并中文化、按用户水平分层。

**三个平台都能用全部功能吗？**
核心能力（引导创建、改进、轻量验证）三平台一致。只有「触发描述优化」依赖 Claude Code 的 `claude -p`，在 Codex / OpenClaw 上不可用。

**它支持英文吗？**
中文优先，但会跟随你的语言——你用英文，它就用英文。

**能一次帮我生成一整套相关 skill 吗？**
暂不。它每次聚焦做好一个 skill；如果你的想法其实是好几个，它会提醒你拆开。

---

## License

[Apache-2.0](plugins/skill-creator-cn/skills/skill-creator-cn/LICENSE.txt) · 基于 Anthropic 官方 skill-creator 增强而来。

---
name: skill-creator
description: 创建、修改、改进 skill，并衡量其表现。当用户想从零做一个 skill、改进/调试已有 skill、把刚才对话里的流程"变成 skill"、或说"我想做个 skill 但不知道怎么做""帮我做个 skill"时使用。也适用于优化 skill 的触发描述、跑评测。Use when the user wants to create, edit, debug, or evaluate a skill (Chinese or English).
---

# Skill Creator

## 语言与水平指令

**默认用中文与用户交流，跟随用户的语言切换**（用户改用英文则跟着切换）。

全程自动识别用户的技术水平，**不要打断流程询问"你是什么水平"**——通过用户的措辞、上下文自动判断，并相应调整用词深度：
- 用户说"我不懂代码""帮我做一个自动化"→ 用日常语言，避免裸露的 JSON/assertion/eval 等术语（或用时简要解释）。
- 用户说"写个 SKILL.md""跑 eval"→ 可直接使用技术术语。
- 中间态：术语按需解释，不过度科普也不假设对方都懂。

详细的水平信号识别与提问节奏，见 `references/需求共创.md`。

---

## ① 前置 Triage（闸门）

在进入任何创建/改进流程之前，先做三个快速判断：

### 1. 这要不要做成 skill？

判断标准：
- **一次性任务**：用户只要做一次，做完就不用了 → 直接帮做，不必做成 skill。
- **普通 prompt 够用**：Claude 不需要任何 skill 也能胜任 → 直说，不必做 skill。
- **Claude 原生能干**：内置能力已覆盖，skill 不会带来额外价值 → 坦诚建议不必做。
- **更适合 slash command 或 subagent**：任务是一次性调度或编排多个步骤，而非可复用流程 → 说明区别，建议替代方案。

**命中后怎么做**：坦诚告诉用户"这种情况不一定需要做成 skill，因为……"，并提供直接帮助或替代建议。

### 2. 有没有现成类似的？

判断方法：扫一眼用户环境里已有的 skills 列表（`available_skills`），看有没有功能高度重叠的。

**命中后怎么做**：告知用户已有类似 skill，建议先试用，或在现有 skill 上改进，而非重新造轮子。

### 3. 范围太大？

判断标准：用户描述的需求实际上涵盖了多个独立的、可拆分的工作流程。

**命中后怎么做**：提醒用户"这其实是好几个 skill，建议拆开来做"，本工具不会自动批量生成多套 skill，每次聚焦一个。

---

## ② 入口识别与路由

通过用户的描述，判断属于哪个入口，然后跳转对应分支：

| 入口 | 用户大概这样说 | 跳转 |
|------|--------------|------|
| **E1 模糊想法** | "我想做个 skill""帮我自动化 XX""我有个想法但不知道怎么做" | → `references/需求共创.md` |
| **E2 从对话提取** | "把我们刚才做的变成 skill""提取这个流程""这次对话做成 skill" | → `references/需求共创.md`（从 transcript 抽步骤/工具/纠正 → 回填四要素） |
| **E3 现有材料** | "我有个文档/流程图/SOP""给你几对输入输出示例，照着做""参考这个来做 skill" | → `references/需求共创.md`（分析材料/示例 → 提炼四要素 → 补缺） |
| **E4 已有草稿** | "我写了个 SKILL.md 草稿""帮我完善这个 skill" | → `references/需求共创.md`（读懂草稿 → 补缺 → 进打磨循环） |
| **E5 改进/调试** | "这个 skill 不触发""触发错了""效果跑偏""太慢太重" | → `references/改进调试.md` |

**E1/E2/E3/E4** 均路由到 `references/需求共创.md`，按各自情境执行对应段落。**E5** 路由到 `references/改进调试.md`，按诊断 playbook 执行。

---

## 创建流程地图（全局视图）

以下是整体流程的全局视图，确保你在每个阶段都知道"下一步去哪"：

```
① 前置 Triage（闸门）
   · 这要不要做成 skill？ → 一次性/普通 prompt 够/Claude 原生能干/
                            更适合 slash command·subagent → 直说不必
   · 有没有现成类似的？   → 扫一眼已有 skills，别重复造
   · 范围太大？          → 提醒"这其实是好几个 skill"
        │
        ▼
② 识别入口，跳对应分支
   E1 模糊想法 ┐
   E3 现有材料 ┼─→ references/需求共创.md（四要素 / 水平信号 / 流程文档·输入输出例子分析）
   E2 从对话提取 ─→ references/需求共创.md（从 transcript 抽 步骤/工具/纠正 → 回填四要素）
   E4 已有草稿  ─→ references/需求共创.md（读懂草稿 → 补缺 → 进打磨循环）
   E5 改进/调试 ─→ references/改进调试.md（诊断：不触发/行为跑偏/过欠触发/太重）
        │
        ▼
③ 共有打磨循环（见下文"起草 SKILL.md"及后续章节）
   起草 SKILL.md（含 description；顺带确认 依赖/工具/MCP 可用性）
   → 验证【分层：轻量"跑给你看"默认 / 重型量化评测可选】
   → 看结果 → 改 → 重跑 → 满意为止 → 打磨 description 触发
        │
        ▼
④ 最后一公里 → references/最后一公里.md（放哪/确认装上/自测触发/打包）
```

---

## ③ 共有打磨循环：起草、验证与迭代

### 起草 SKILL.md

根据需求共创的结果，填写以下几个核心部分：

- **name**：skill 的标识符，保持简洁。
- **description**：这是触发机制——写清楚"什么时候用、做什么"。把所有"何时使用"的信息都放在这里，不要藏在正文里。注意：Claude 有时会"触发不足"（明明适合用却没用），所以描述可以稍微主动一点。比如，别只写"如何构建仪表盘"，而是写"构建仪表盘。当用户提到仪表盘、数据可视化、内部指标、想展示任何公司数据时，即使没有明确说'仪表盘'，也应使用本 skill。"
- **compatibility**：所需工具、依赖（可选，大多数 skill 不需要）。
- **正文**：其余的 skill 说明。

#### skill 的结构

```
skill-name/
├── SKILL.md（必须）
│   ├── YAML frontmatter（name、description 必填）
│   └── Markdown 说明
└── 捆绑资源（可选）
    ├── scripts/    - 确定性/重复性任务的可执行代码
    ├── references/ - 按需加载到上下文的文档
    └── assets/     - 输出中用到的文件（模板、图标、字体）
```

#### 渐进加载机制

Skill 有三级加载层：
1. **元数据**（name + description）——始终在上下文中（约 100 词）
2. **SKILL.md 正文**——skill 触发时进入上下文（理想 <500 行）
3. **捆绑资源**——按需加载（不限大小，scripts 可直接执行无需加载）

关键原则：
- SKILL.md 尽量控制在 500 行以内；接近上限时，增加一层层级并写清楚"下一步去哪里"的指引。
- 在 SKILL.md 中明确引用 reference 文件，注明何时读取。
- reference 文件超过 300 行时，加目录索引。

多领域 skill 按变体组织：
```
cloud-deploy/
├── SKILL.md（流程 + 选择逻辑）
└── references/
    ├── aws.md
    ├── gcp.md
    └── azure.md
```
Claude 只读取相关的 reference 文件。

#### 内容安全

Skill 不得包含恶意代码、漏洞利用代码或任何可能损害系统安全的内容。Skill 的内容不应在描述说明的范围之外给用户带来意外。不要配合制作带有误导性、旨在未授权访问或数据泄露的 skill。角色扮演类需求（如"扮演某个角色"）通常没问题。

#### 写作风格

用祈使句写指令，这样模型更容易执行。

尽量说明"为什么"而不是堆砌 MUST/NEVER 等强制词——当今的 LLM 相当聪明，理解了背后的理由反而比死规定更灵活有效。用心揣摩用户真正想要什么，写出的 skill 要足够通用，不要只针对几个具体例子过拟合。

写完初稿之后，换个视角重读一遍再改——这一步经常能发现自己没意识到的问题。

**输出格式示例：**
```markdown
## 报告结构
始终使用以下模板：
# [标题]
## 执行摘要
## 关键发现
## 建议
```

**示例模式——**在 skill 里放例子很有用：
```markdown
## commit 消息格式
示例：
输入：Added user authentication with JWT tokens
输出：feat(auth): implement JWT-based authentication
```

---

### 分层验证：默认轻量，进阶可选

验证的目的是确认 skill 的行为是否符合用户预期。根据用户的技术水平和需求，有两条路：

#### 默认：轻量"跑给你看"

起草完 skill 之后，设计 2–3 个真实用户会说出的测试提示词，和用户确认："这几个测试用例看起来对吗？有想加的吗？" 然后**直接运行**，把产出展示给用户看，问"这样对吗？"

这条路零术语、零 JSON——用户看到真实结果，给出直觉反馈，就可以进入下一轮改进。

保存测试用例到 `evals/evals.json`（只保存 prompt，assertion 留给进阶阶段）：

```json
{
  "skill_name": "example-skill",
  "evals": [
    {
      "id": 1,
      "prompt": "用户实际会说的任务描述",
      "expected_output": "期望结果的简要描述",
      "files": []
    }
  ]
}
```

完整 schema（含 `assertions` 字段）见 `references/schemas.md`。

#### 进阶 · 可选：重型量化评测

> 仅在以下情形启用：用户是技术型老手，或主动要求严格评测，或需要跨版本做量化对比。默认绝不把 JSON assertion、benchmark、eval-viewer 等概念主动抛给初学用户。

把结果存入 `<skill-name>-workspace/`（skill 目录的同级），按迭代组织：`iteration-1/`、`iteration-2/`……，每个迭代下按测试用例建子目录（`eval-0/`、`eval-1/`……）。

**第 1 步：同一轮并发启动所有 run（带 skill + baseline）**

每个测试用例在同一轮里启动两个子代理——一个带 skill，一个不带。不要先跑带 skill 的，再回来补 baseline——一起发出去，同时收结果。

带 skill 的 run：
```
Execute this task:
- Skill path: <path-to-skill>
- Task: <eval prompt>
- Input files: <eval files if any, or "none">
- Save outputs to: <workspace>/iteration-<N>/eval-<ID>/with_skill/outputs/
- Outputs to save: <用户关心的输出，如 ".docx 文件"、"最终 CSV">
```

Baseline run（依场景而定）：
- 创建新 skill：不带任何 skill，存到 `without_skill/outputs/`。
- 改进已有 skill：用旧版本做 baseline（先快照：`cp -r <skill-path> <workspace>/skill-snapshot/`），存到 `old_skill/outputs/`。

为每个测试用例写 `eval_metadata.json`（assertion 暂时为空）：
```json
{
  "eval_id": 0,
  "eval_name": "描述性名称",
  "prompt": "用户的任务描述",
  "assertions": []
}
```

**第 2 步：run 进行中，起草 assertion**

别干等——这时候可以拟写每个测试用例的量化 assertion，向用户解释检查什么。好的 assertion 客观可验证，名称描述性强，一眼能看出在检查什么。主观类 skill（写作风格、设计质量）用定性评估，别强行写 assertion。

拟好后更新 `eval_metadata.json` 和 `evals/evals.json`。

**第 3 步：run 完成时，保存计时数据**

每个子代理任务完成时，通知里会带 `total_tokens` 和 `duration_ms`，立即存入 run 目录的 `timing.json`：
```json
{
  "total_tokens": 84852,
  "duration_ms": 23332,
  "total_duration_seconds": 23.3
}
```
这数据只在通知里出现一次，不会持久化——逐条处理，别攒起来批量处理。

**第 4 步：评分、汇总、启动 viewer**

全部 run 完成后：

1. **评分**——启动 grader 子代理（读 `agents/grader.md`），评估每条 assertion 是否通过，结果存到 run 目录的 `grading.json`。grading.json 的 expectations 数组字段必须是 `text`、`passed`、`evidence`（不是 `name`/`met`/`details`），viewer 依赖这些字段名。能用脚本自动检查的，写脚本运行，比肉眼看更可靠、可复用。

2. **汇总 benchmark**——在 skill-creator 目录下运行：
   ```bash
   python -m scripts.aggregate_benchmark <workspace>/iteration-N --skill-name <name>
   ```
   生成 `benchmark.json` 和 `benchmark.md`，包含每种配置的通过率、耗时和 token 数，以及均值 ± 标准差和差值。手动生成 benchmark.json 时，schema 见 `references/schemas.md`。with_skill 版本排在对应 baseline 前面。

3. **分析师视角**——读 benchmark 数据，发现汇总统计掩盖的规律。参考 `agents/analyzer.md`（"Analyzing Benchmark Results" 一节），关注：无论 skill 在不在都必然通过的 assertion（无区分度）、高方差 eval（可能不稳定）、时间/token 权衡。

4. **启动 viewer**：
   ```bash
   nohup python <skill-creator-path>/eval-viewer/generate_review.py \
     <workspace>/iteration-N \
     --skill-name "my-skill" \
     --benchmark <workspace>/iteration-N/benchmark.json \
     > /dev/null 2>&1 &
   VIEWER_PID=$!
   ```
   第 2 轮起，加 `--previous-workspace <workspace>/iteration-<N-1>`。

   无显示器环境（Cowork/headless）：用 `--static <output_path>` 输出独立 HTML 文件，用户点"Submit All Reviews"后会下载 `feedback.json`，把它复制进 workspace 目录供下一轮使用。

   请使用 `generate_review.py` 生成 viewer，不要自己写定制 HTML。在用户审阅结果、提供反馈之前，不要自己评估输出、擅自修改 skill。

5. **告知用户**，类似："我已在浏览器里打开了结果，有两个标签页——'Outputs' 可以逐个查看测试用例并留下反馈，'Benchmark' 显示量化对比。看完告诉我。"

Viewer 里用户看到的内容：
- **Outputs 标签页**：每次展示一个测试用例（prompt / 输出 / 上次输出对比 / 形式评分 / 反馈输入框）
- **Benchmark 标签页**：通过率、耗时、token 用量的统计汇总，以及分析师观察

看完后点"Submit All Reviews"，所有反馈存入 `feedback.json`。

**第 5 步：读取反馈**

用户完成后，读取 `feedback.json`：
```json
{
  "reviews": [
    {"run_id": "eval-0-with_skill", "feedback": "图表缺少坐标轴标签", "timestamp": "..."},
    {"run_id": "eval-1-with_skill", "feedback": "", "timestamp": "..."},
    {"run_id": "eval-2-with_skill", "feedback": "完美，很喜欢", "timestamp": "..."}
  ],
  "status": "complete"
}
```
反馈为空表示用户觉得没问题。重点改用户有具体意见的用例。

完成后关掉 viewer 服务：
```bash
kill $VIEWER_PID 2>/dev/null
```

---

### 改进 skill

这是循环的核心。你已经跑完测试用例，用户已经看过结果，现在根据反馈改进 skill。

**怎么思考改进方向：**

- **从反馈里归纳共性**。我们在做的事情是：创建一个能被用一百万次的 skill，而现在只是在几个例子上快速迭代。如果改出来的 skill 只对这几个例子有效，就失去了意义。遇到顽固问题，与其加死规定，不如换个比喻或换种工作模式——代价低，说不定能找到更好的方案。

- **保持 prompt 精简**。去掉没有实际作用的内容。读运行的完整对话记录（transcript），不要只看最终输出——如果 skill 让模型做了很多无效工作，试着删掉导致这些行为的指令，看看结果是否更好。

- **解释"为什么"**。尽量说明你要求模型做某件事背后的理由。今天的 LLM 很聪明，给出了充分理由，它们能举一反三、灵活应对，效果往往比死规定更好。如果你发现自己在写"ALWAYS"或"NEVER"这样的全大写词，那是一个警示信号——尝试改写成解释理由的方式。

- **发现跨用例的重复工作**。读各测试用例的运行记录，看看子代理有没有各自独立写了类似的辅助脚本（比如 3 个用例都写了 `create_docx.py`）。如果有，这是强信号：把这个脚本写好放进 `scripts/`，让 skill 直接调用，省去每次重新造轮子。

改进后：
1. 应用改动到 skill
2. 跑所有测试用例，放入新的 `iteration-<N+1>/` 目录，包含 baseline run
3. 启动 reviewer 并加上 `--previous-workspace` 指向上一轮
4. 等用户审阅完告诉你
5. 读新反馈，再改，循环

直到：用户说满意、反馈全为空、或已经没有实质进展，停止循环。

---

### 进阶 · 可选：盲评对比

> 在需要更严格地对比两个版本的 skill 时使用（例如用户问"新版本真的更好吗"）。

基本原理：把两份输出交给一个独立子代理，不告诉它哪个是哪个，让它判断质量，然后分析胜出者为何胜出。读 `agents/comparator.md` 和 `agents/analyzer.md` 了解具体操作。

这是可选步骤，需要子代理，大多数用户不需要。人工审阅循环通常已经足够。

---

## Description 触发优化

description 字段是 Claude 决定是否调用 skill 的核心机制。skill 做好后，可以主动提出优化 description 以提升触发准确率。

### 第 1 步：生成触发评测查询集

生成 20 条评测查询——应触发和不应触发各占一半。保存为 JSON：

```json
[
  {"query": "用户的提示词", "should_trigger": true},
  {"query": "另一条提示词", "should_trigger": false}
]
```

查询要真实，像 Claude Code 或 Claude.ai 的真实用户会写的那种——具体、有细节，有文件路径、职位背景、列名、公司名、URL，有一点前情提要。可以有小写、缩写、错别字、口语。长短要多样，聚焦边缘情况，不要出太明显的题（用户有机会确认）。

**应触发（8–10 条）**：覆盖不同表达方式——正式的、口语的；用户没有明确提到 skill 名称或文件类型但明显需要的情况；本 skill 与其他 skill 竞争但应该赢的情况。

**不应触发（8–10 条）**：最有价值的是"险些命中"——和本 skill 共用关键词但实际需要别的东西，语义模糊的表述，以及触碰了 skill 功能但场景不对的情况。避免出太简单的负例（比如针对 PDF skill 写"写个斐波那契函数"，这种测不出什么）。

### 第 2 步：和用户确认查询集

用 HTML 模板展示查询集给用户审阅：

1. 读模板 `assets/eval_review.html`
2. 替换占位符：
   - `__EVAL_DATA_PLACEHOLDER__` → JSON 数组（不加引号，是 JS 变量赋值）
   - `__SKILL_NAME_PLACEHOLDER__` → skill 名称
   - `__SKILL_DESCRIPTION_PLACEHOLDER__` → 当前 description
3. 写到临时文件并打开：`open /tmp/eval_review_<skill-name>.html`
4. 用户可编辑查询、切换应触发/不应触发、增删条目，完成后点"Export Eval Set"
5. 文件下载到 `~/Downloads/eval_set.json`——如果有多个同名文件，取最新的（如 `eval_set (1).json`）

这一步很重要——查询集质量差，优化出来的 description 也会差。

### 第 3 步：运行优化循环

告知用户："这需要一些时间，我在后台运行优化循环，会定期给你进度更新。"

把查询集保存到 workspace，然后在后台运行：

```bash
python -m scripts.run_loop \
  --eval-set <path-to-trigger-eval.json> \
  --skill-path <path-to-skill> \
  --model <model-id-powering-this-session> \
  --max-iterations 5 \
  --verbose
```

`--model` 使用当前会话的模型 ID（来自系统提示），确保触发测试和用户真实体验一致。

运行期间定期 tail 输出，给用户更新当前迭代和评分情况。

脚本自动处理整个优化循环：把查询集按 60% 训练集 / 40% 留出测试集拆分，评估当前 description（每条查询跑 3 次取可靠触发率），调用 Claude 根据失败情况提出改进，对新 description 同时评测训练集和测试集，最多迭代 5 次。完成后在浏览器打开 HTML 报告，返回 JSON 中的 `best_description`——按测试集评分选取，避免过拟合训练集。

**触发机制说明**：Claude 通过 `available_skills` 列表的 name + description 决定是否调用 skill，且只在自己无法轻松处理的任务上才会咨询 skill。简单的一步操作（"读这个 PDF"）即使 description 很匹配也可能不触发，因为 Claude 直接用基础工具就能搞定。复杂、多步骤、专业性强的查询，只要 description 匹配，就会可靠触发。因此评测查询应该足够实质性，让 Claude 真正需要 skill 的帮助。

### 第 4 步：应用结果

从 JSON 输出中取 `best_description`，更新 SKILL.md frontmatter。向用户展示前后对比并报告评分。

---

## 打包发布

检查是否有 `present_files` 工具可用。有则打包 skill 并发给用户；没有则跳过。

```bash
python -m scripts.package_skill <path/to/skill-folder>
```

打包后，告知用户 `.skill` 文件的路径。

---

## 平台差异说明

### Claude.ai

核心流程相同（起草 → 测试 → 审阅 → 改进 → 重复），但 Claude.ai 没有子代理，部分机制需要调整：

- **跑测试用例**：不能并发，逐条执行。读 skill 的 SKILL.md，按其指令自己完成测试任务。这不如独立子代理严格（你既写了 skill 又在运行它），但作为合理性检查是有效的——人工审阅可以弥补。跳过 baseline run，只跑带 skill 的版本。
- **展示结果**：如果无法打开浏览器，直接在对话里展示。每个用例显示 prompt 和输出；如果输出是文件（.docx、.xlsx），告知文件位置让用户下载查看；内联征求反馈："这样看起来怎么样？有什么想改的？"
- **量化评测**：跳过——没有子代理就无法做有意义的 baseline 对比。以用户的定性反馈为准。
- **Description 优化**：需要 `claude -p`（仅 Claude Code 可用），Claude.ai 上跳过。
- **盲评对比**：需要子代理，跳过。
- **打包**：`scripts/package_skill.py` 只需 Python 和文件系统，在 Claude.ai 上可用。用户可下载生成的 `.skill` 文件。
- **更新已有 skill**：保留原始 name（目录名和 frontmatter 的 `name` 字段不变）；已安装的 skill 路径可能只读，先复制到 `/tmp/skill-name/` 再编辑，打包时从副本运行。

### Cowork

- 有子代理，主流程（并发测试用例、baseline、评分等）完全可用。遇到严重超时问题可以改串行。
- 没有浏览器/显示器：生成 eval viewer 时用 `--static <output_path>` 输出独立 HTML 文件，给用户提供可点击的链接。
- Cowork 环境下 Claude 有时会跳过生成 viewer 直接评估输出——请务必在让用户审阅结果之前生成 viewer（用 `eval-viewer/generate_review.py`，不要自己写 HTML）。把结果第一时间展示给用户，而不是自己先下结论。
- Feedback：没有运行中的服务器，viewer 的"Submit All Reviews"会下载 `feedback.json`，从那里读取（可能需要先请求访问权限）。
- 打包：`scripts/package_skill.py` 只需 Python 和文件系统，正常工作。
- Description 优化（`scripts/run_loop.py`）在 Cowork 下通过 `claude -p` 子进程运行，不依赖浏览器，应该正常工作；请在 skill 整体完成、用户确认满意后再运行。
- 更新已有 skill：同 Claude.ai 一节的指引。

---

## 内部文件说明

`agents/*.md` 和 `scripts/*` 是供本 skill 内部使用的子代理指令和脚本。用户可见的对话语言由本文件顶部的语言指令控制；内部文件保持英文原样，无需翻译。

- `agents/grader.md` — 评估 assertion 是否通过输出
- `agents/comparator.md` — 对两份输出做盲评 A/B 对比
- `agents/analyzer.md` — 分析某版本为何胜出
- `references/schemas.md` — evals.json、grading.json 等的 JSON schema
- `references/需求共创.md` — 需求挖掘引擎（E1–E4 入口）
- `references/改进调试.md` — 改进与调试 playbook（E5 入口）
- `references/最后一公里.md` — 安装、激活、自测、打包

---

## 收尾：最后一公里

当 skill 内容打磨满意、description 触发调优完成后，进入 `references/最后一公里.md`，完成安装激活、自测触发验证和打包发布。

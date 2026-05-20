# Daliu-Awesome-Skills

中文优先的 agent skill 市场，目前收录：

- **[skill-creator-cn](plugins/skill-creator-cn/skills/skill-creator-cn/README.md)** —— 中文优先、能自适应用户水平的引导式 **skill 创作工具**：你说一句模糊的话，它带你把需求问清楚、写出一个能用的 skill，并告诉你怎么装、怎么用。

所有 skill 都是标准 `SKILL.md` 格式，**同一份内容可装到 Claude Code / Codex / OpenClaw 三个平台**。

---

## 安装

> 远程安装在仓库 **push 到 GitHub 之后**才生效。下面命令里的 `idiotLeoLYJ/Daliu-Awesome-Skills` 按你的实际仓库改。

### Claude Code（最原生的一键）

当作插件市场来装：

```text
/plugin marketplace add idiotLeoLYJ/Daliu-Awesome-Skills
/plugin install skill-creator-cn@daliu-awesome-skills
/reload-plugins
```

或者用下面的脚本装到用户级（`~/.claude/skills/`），所有项目可用。

### 一行脚本（自动检测三平台）

```bash
curl -fsSL https://raw.githubusercontent.com/idiotLeoLYJ/Daliu-Awesome-Skills/main/install.sh | bash
```

不带参数会自动检测你装了 `claude` / `codex` / `openclaw` 中的哪些并分别安装。也可显式指定：

```bash
curl -fsSL .../install.sh | bash -s -- --claude --codex --openclaw   # 或 --all
```

### Codex

```bash
curl -fsSL .../install.sh | bash -s -- --codex
```

脚本会把 skill 装到 `~/.codex/skills/skill-creator-cn`。若 `/skills` 里没自动出现，按脚本提示把一段 `[[skills]]` 配置加到 `~/.codex/config.toml` 后重启 Codex。

### OpenClaw

```bash
curl -fsSL .../install.sh | bash -s -- --openclaw
```

装到 `~/.openclaw/skills/skill-creator-cn`；也可经 ClawHub 安装。具体 skills 目录以你的 OpenClaw 版本为准，必要时跑 `openclaw onboard` 重新登记。

### 手动安装

把 `plugins/skill-creator-cn/skills/skill-creator-cn/` 整个文件夹复制到对应平台的 skills 目录即可（目录名须与 `SKILL.md` 里的 `name` 一致，都是 `skill-creator-cn`）。

---

## 一个跨平台限制（务实说明）

**引导式创建 / 改进 / 轻量验证等核心能力，三平台通用。** 但其中一个进阶功能——「description 触发优化」(`run_loop.py`)——内部调用 Claude Code 的 `claude -p`，**仅在 Claude Code 上可用**；在 Codex / OpenClaw 上这一步会跳过，不影响其余流程。

---

## 仓库结构

```
Daliu-Awesome-Skills/
├── .claude-plugin/marketplace.json          # Claude Code 市场入口
├── install.sh                               # 跨平台安装器
├── plugins/skill-creator-cn/
│   ├── .claude-plugin/plugin.json           # 插件清单
│   └── skills/skill-creator-cn/             # skill 正本（SKILL.md / references / scripts）
└── docs/                                     # 设计与实现文档（历史记录）
```

新增 skill：往 `plugins/<名字>/skills/<名字>/` 放，并在 `.claude-plugin/marketplace.json` 的 `plugins` 里登记一条。

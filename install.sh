#!/usr/bin/env bash
# skill-creator-cn 跨平台安装器
# 用法：
#   curl -fsSL https://raw.githubusercontent.com/idiotLeoLYJ/Daliu-Awesome-Skills/main/install.sh | bash
#   curl -fsSL .../install.sh | bash -s -- --claude --codex --openclaw
#   ./install.sh --all
# 不带参数时：自动检测已安装的 agent（claude / codex / openclaw）并装到对应位置。
set -euo pipefail

REPO_URL="https://github.com/idiotLeoLYJ/Daliu-Awesome-Skills.git"
SKILL="skill-creator-cn"
SKILL_SUBPATH="plugins/${SKILL}/skills/${SKILL}"

c_green() { printf '\033[32m%s\033[0m\n' "$*"; }
c_yellow() { printf '\033[33m%s\033[0m\n' "$*"; }
c_bold() { printf '\033[1m%s\033[0m\n' "$*"; }

# ---- 解析参数 ----
WANT_CLAUDE=0; WANT_CODEX=0; WANT_OPENCLAW=0; EXPLICIT=0
for arg in "$@"; do
  case "$arg" in
    --claude)   WANT_CLAUDE=1; EXPLICIT=1 ;;
    --codex)    WANT_CODEX=1; EXPLICIT=1 ;;
    --openclaw) WANT_OPENCLAW=1; EXPLICIT=1 ;;
    --all)      WANT_CLAUDE=1; WANT_CODEX=1; WANT_OPENCLAW=1; EXPLICIT=1 ;;
    -h|--help)
      grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) c_yellow "未知参数：$arg（忽略）" ;;
  esac
done

# 不带参数：自动检测装了哪些 agent
if [ "$EXPLICIT" -eq 0 ]; then
  command -v claude   >/dev/null 2>&1 && WANT_CLAUDE=1
  command -v codex    >/dev/null 2>&1 && WANT_CODEX=1
  command -v openclaw >/dev/null 2>&1 && WANT_OPENCLAW=1
  if [ "$WANT_CLAUDE$WANT_CODEX$WANT_OPENCLAW" = "000" ]; then
    c_yellow "未检测到 claude / codex / openclaw。请用参数显式指定，例如：bash install.sh --claude"
    exit 1
  fi
fi

# ---- 取得 skill 源 ----
TMP_CLONE=""
cleanup() { [ -n "$TMP_CLONE" ] && rm -rf "$TMP_CLONE"; }
trap cleanup EXIT

if [ -d "$SKILL_SUBPATH" ]; then
  SRC="$(cd "$SKILL_SUBPATH" && pwd)"
  c_green "使用本地仓库中的 skill：$SRC"
else
  c_green "从 GitHub 拉取 skill ……"
  TMP_CLONE="$(mktemp -d)"
  git clone --depth 1 "$REPO_URL" "$TMP_CLONE/repo" >/dev/null 2>&1
  SRC="$TMP_CLONE/repo/$SKILL_SUBPATH"
fi

if [ ! -f "$SRC/SKILL.md" ]; then
  c_yellow "错误：在 $SRC 找不到 SKILL.md，安装中止。"; exit 1
fi

install_to() { # $1=目标父目录
  local dest_parent="$1" dest="$1/$SKILL"
  mkdir -p "$dest_parent"
  rm -rf "$dest"
  cp -R "$SRC" "$dest"
  # 不分发评测工作区与编译产物
  rm -rf "$dest/scripts/__pycache__" "$dest"/*-workspace 2>/dev/null || true
  echo "$dest"
}

c_bold "==== 安装 $SKILL ===="

if [ "$WANT_CLAUDE" -eq 1 ]; then
  d="$(install_to "$HOME/.claude/skills")"
  c_green "✅ Claude Code：已装到 $d"
  echo "   用法：新开一个会话即可（用户级，所有项目可用）。或用插件市场：/plugin marketplace add idiotLeoLYJ/Daliu-Awesome-Skills 然后 /plugin install ${SKILL}@daliu-awesome-skills"
fi

if [ "$WANT_CODEX" -eq 1 ]; then
  d="$(install_to "$HOME/.codex/skills")"
  c_green "✅ Codex：已装到 $d"
  echo "   若 /skills 里没自动出现，把下面这段加到 ~/.codex/config.toml 后重启 Codex："
  echo "       [[skills]]"
  echo "       path = \"$d\""
  echo "       enabled = true"
fi

if [ "$WANT_OPENCLAW" -eq 1 ]; then
  d="$(install_to "$HOME/.openclaw/skills")"
  c_green "✅ OpenClaw：已装到 $d"
  echo "   OpenClaw 也可经 ClawHub 安装；本地 skills 目录以你的 OpenClaw 版本为准，必要时跑 'openclaw onboard' 重新登记。"
fi

c_bold "==== 完成 ===="
c_yellow "提示：'描述触发优化'(run_loop.py) 依赖 Claude Code 的 'claude -p'，仅在 Claude Code 上可用；引导式创建等核心能力三平台通用。"

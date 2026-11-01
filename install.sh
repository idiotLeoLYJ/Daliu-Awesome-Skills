#!/usr/bin/env bash
# Daliu-Awesome-Skills 跨平台安装器
# 用法：
#   curl -fsSL https://raw.githubusercontent.com/idiotLeoLYJ/Daliu-Awesome-Skills/main/install.sh | bash
#   curl -fsSL .../install.sh | bash -s -- --claude --codex --openclaw
#   ./install.sh --all                       # 所有 agent + 所有 skill
#   ./install.sh --plugin qima               # 只装 Vibe Coding 流水线（6 个 skill）
#   ./install.sh --claude --plugin skill-creator-cn
#   ./install.sh --plugin video-downloader
#   ./install.sh --plugin workbuddy-credits
#
# 平台参数（可组合，缺省时自动检测已安装的 claude / codex / openclaw）：
#   --claude   --codex   --openclaw   --all
# 套件参数（可多次；缺省 = 全部）：
#   --plugin <名字>   其中 <名字> ∈ { qima, skill-creator-cn, ten-step-learning, video-downloader, workbuddy-credits, all }
set -euo pipefail

REPO_URL="https://github.com/idiotLeoLYJ/Daliu-Awesome-Skills.git"

c_green()  { printf '\033[32m%s\033[0m\n' "$*"; }
c_yellow() { printf '\033[33m%s\033[0m\n' "$*"; }
c_bold()   { printf '\033[1m%s\033[0m\n' "$*"; }

# ---- 解析参数 ----
WANT_CLAUDE=0; WANT_CODEX=0; WANT_OPENCLAW=0; EXPLICIT=0
PLUGINS=()   # 空 = 全部
while [ "$#" -gt 0 ]; do
  case "$1" in
    --claude)   WANT_CLAUDE=1; EXPLICIT=1 ;;
    --codex)    WANT_CODEX=1; EXPLICIT=1 ;;
    --openclaw) WANT_OPENCLAW=1; EXPLICIT=1 ;;
    --all)      WANT_CLAUDE=1; WANT_CODEX=1; WANT_OPENCLAW=1; EXPLICIT=1 ;;
    --plugin)   shift; [ "$#" -gt 0 ] || { c_yellow "--plugin 后面要跟名字"; exit 1; }; PLUGINS+=("$1") ;;
    --plugin=*) PLUGINS+=("${1#--plugin=}") ;;
    -h|--help)  grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) c_yellow "未知参数：$1（忽略）" ;;
  esac
  shift
done

# 不带平台参数：自动检测装了哪些 agent
if [ "$EXPLICIT" -eq 0 ]; then
  command -v claude   >/dev/null 2>&1 && WANT_CLAUDE=1
  command -v codex    >/dev/null 2>&1 && WANT_CODEX=1
  command -v openclaw >/dev/null 2>&1 && WANT_OPENCLAW=1
  if [ "$WANT_CLAUDE$WANT_CODEX$WANT_OPENCLAW" = "000" ]; then
    c_yellow "未检测到 claude / codex / openclaw。请用参数显式指定，例如：bash install.sh --claude"
    exit 1
  fi
fi

# ---- 取得仓库源（本地优先，否则临时 clone）----
TMP_CLONE=""
cleanup() { [ -n "$TMP_CLONE" ] && rm -rf "$TMP_CLONE"; }
trap cleanup EXIT

if [ -d "plugins" ] && [ -f ".claude-plugin/marketplace.json" ]; then
  ROOT="$(pwd)"
  c_green "使用本地仓库：$ROOT"
else
  c_green "从 GitHub 拉取仓库 ……"
  TMP_CLONE="$(mktemp -d)"
  git clone --depth 1 "$REPO_URL" "$TMP_CLONE/repo" >/dev/null 2>&1
  ROOT="$TMP_CLONE/repo"
fi

# ---- 解析要安装的套件 ----
# 缺省或含 all -> 安装 plugins/ 下全部套件
resolve_plugins() {
  if [ "${#PLUGINS[@]}" -eq 0 ]; then
    for p in "$ROOT"/plugins/*/; do basename "$p"; done
    return
  fi
  for name in "${PLUGINS[@]}"; do
    if [ "$name" = "all" ]; then
      for p in "$ROOT"/plugins/*/; do basename "$p"; done
    else
      echo "$name"
    fi
  done | sort -u
}

# 把单个 skill 目录装进目标 skills 父目录
install_skill_to() { # $1=目标父目录  $2=skill 源目录
  local dest_parent="$1" src="$2" dest
  dest="$dest_parent/$(basename "$src")"
  mkdir -p "$dest_parent"
  rm -rf "$dest"
  cp -R "$src" "$dest"
  # 不分发评测工作区与编译产物
  rm -rf "$dest/scripts/__pycache__" "$dest"/*-workspace 2>/dev/null || true
  echo "$dest"
}

# 把一个套件（含 1..N 个 skill）装进目标父目录
install_plugin_to() { # $1=目标父目录  $2=套件名
  local dest_parent="$1" plugin="$2" skills_dir="$ROOT/plugins/$2/skills" n=0
  if [ ! -d "$skills_dir" ]; then
    c_yellow "  找不到套件 ${plugin}（${skills_dir} 不存在），跳过"; return
  fi
  for s in "$skills_dir"/*/; do
    [ -f "$s/SKILL.md" ] || continue
    install_skill_to "$dest_parent" "${s%/}" >/dev/null
    c_green "    · $(basename "$s")"
    n=$((n+1))
  done
  echo "  ✅ ${plugin}（${n} 个 skill）"
}

SELECTED=()
while IFS= read -r line; do [ -n "$line" ] && SELECTED+=("$line"); done < <(resolve_plugins)
c_bold "==== 将安装套件：${SELECTED[*]} ===="

install_all_to() { # $1=目标父目录
  local dest_parent="$1"
  for plugin in "${SELECTED[@]}"; do
    install_plugin_to "$dest_parent" "$plugin"
  done
}

if [ "$WANT_CLAUDE" -eq 1 ]; then
  c_bold "-- Claude Code → ~/.claude/skills --"
  install_all_to "$HOME/.claude/skills"
  echo "   用法：新开一个会话即可（用户级，所有项目可用）。"
  echo "   或用插件市场：/plugin marketplace add idiotLeoLYJ/Daliu-Awesome-Skills"
  echo "                 /plugin install qima@daliu-awesome-skills   （或 skill-creator-cn@…）"
fi

if [ "$WANT_CODEX" -eq 1 ]; then
  c_bold "-- Codex → ~/.codex/skills --"
  install_all_to "$HOME/.codex/skills"
  echo "   若 /skills 里没自动出现，把每个 skill 目录按下面格式登记进 ~/.codex/config.toml 后重启 Codex："
  echo "       [[skills]]"
  echo "       path = \"$HOME/.codex/skills/<skill 名>\""
  echo "       enabled = true"
fi

if [ "$WANT_OPENCLAW" -eq 1 ]; then
  c_bold "-- OpenClaw → ~/.openclaw/skills --"
  install_all_to "$HOME/.openclaw/skills"
  echo "   OpenClaw 也可经 ClawHub 安装；本地 skills 目录以你的 OpenClaw 版本为准，必要时跑 'openclaw onboard' 重新登记。"
fi

c_bold "==== 完成 ===="
c_yellow "提示：qima 是一条流水线，6 个 skill 请整套安装才能正确互相交接；skill-creator-cn 的『描述触发优化』依赖 Claude Code 的 'claude -p'，仅在 Claude Code 上可用。"

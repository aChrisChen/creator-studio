#!/usr/bin/env bash
# Creator Studio 安装 / 更新脚本（macOS）
#
#   ./setup.sh            第一次安装（换电脑后也用这个）
#   ./setup.sh update     把 video-use 更新到最新版
#   ./setup.sh rollback   退回到上一次更新前的版本
#
set -euo pipefail

REPO_URL="https://github.com/browser-use/video-use.git"
STUDIO_DIR="$(cd "$(dirname "$0")" && pwd)"
VU_DIR="$STUDIO_DIR/tools/video-use"                 # video-use 真文件
SKILL_LINK="$STUDIO_DIR/.claude/skills/video-use"    # 给 Claude Code 的快捷方式
PREV_FILE="$STUDIO_DIR/tools/.video-use-previous"    # 记录更新前的版本，用于回退

say()  { printf '\n\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\n\033[31m%s\033[0m\n' "$*"; exit 1; }

need_brew_pkg() {  # 缺什么用 Homebrew 装什么
  local cmd="$1" pkg="$2"
  if ! command -v "$cmd" >/dev/null 2>&1; then
    command -v brew >/dev/null 2>&1 || fail "没找到 Homebrew，请先安装：https://brew.sh"
    say "安装 $pkg ..."
    brew install "$pkg"
  fi
}

install_deps() {
  command -v git >/dev/null 2>&1 || fail "没找到 git，请先运行：xcode-select --install"
  need_brew_pkg ffmpeg ffmpeg
  need_brew_pkg uv uv
  need_brew_pkg node node      # 做动画用（HyperFrames / Remotion）
  local node_major; node_major="$(node -v | sed 's/^v//; s/\..*//')"
  if (( node_major < 22 )); then
    say "Node.js 版本是 $(node -v)，HyperFrames 需要 22 或以上，正在升级 ..."
    brew upgrade node || fail "Node.js 升级失败，请手动运行：brew upgrade node"
  fi
}

sync_python() {
  say "安装 video-use 的 Python 依赖 ..."
  (cd "$VU_DIR" && uv sync)
}

make_link() {
  mkdir -p "$(dirname "$SKILL_LINK")"
  ln -sfn "../../tools/video-use" "$SKILL_LINK"   # 相对路径，换电脑 clone 下来也能用
}

download_asr_model() {
  say "下载本地中文语音模型（第一次约 1GB，之后走缓存）..."
  (cd "$STUDIO_DIR" && uv run tools/zh_asr.py --download-only)
}

cmd_install() {
  say "1/6 检查依赖（git、ffmpeg、uv、Node.js）"; install_deps
  say "2/6 初始化 Git 仓库"
  if [[ -d "$STUDIO_DIR/.git" ]]; then echo "已经是 Git 仓库，跳过。"
  else git -C "$STUDIO_DIR" init -q && echo "已创建。"; fi
  say "3/6 下载 video-use 到 tools/video-use"
  if [[ -d "$VU_DIR/.git" ]]; then echo "已经存在（要更新请用 ./setup.sh update）"
  else mkdir -p "$STUDIO_DIR/tools" && git clone "$REPO_URL" "$VU_DIR"; fi
  say "4/6 安装依赖"; sync_python
  say "5/6 建快捷方式 .claude/skills/video-use"; make_link
  mkdir -p "$STUDIO_DIR/videos"
  say "6/6 准备本地中文转写模型"; download_asr_model
  say "完成。第一次使用：
  1. 在 videos/ 下建一个文件夹，比如 videos/2026-12-08-QKV/，把原片放进去
  2. 在终端里进入那个文件夹，运行 claude
  3. 说：剪成抖音口播
  4. 确认它给的方案，成片在 edit/final.mp4
转写用的是本地中文模型，不需要 ElevenLabs，也不用绑定信用卡。"
}

cmd_update() {
  [[ -d "$VU_DIR/.git" ]] || fail "还没安装，请先运行 ./setup.sh"
  git -C "$VU_DIR" rev-parse HEAD > "$PREV_FILE"
  say "更新前的版本：$(cut -c1-8 "$PREV_FILE")"
  git -C "$VU_DIR" pull --ff-only || fail "更新失败。如果改过 tools/video-use 里的文件，先撤销那些改动。"
  say "更新后的版本：$(git -C "$VU_DIR" rev-parse --short HEAD)"
  sync_python; make_link
  say "更新完成。如果新版有问题，运行 ./setup.sh rollback 退回。"
}

cmd_rollback() {
  [[ -f "$PREV_FILE" ]] || fail "没有可以退回的版本记录。"
  local prev; prev="$(cat "$PREV_FILE")"
  git -C "$VU_DIR" reset --hard --quiet "$prev"
  sync_python
  say "已退回到 ${prev:0:8}。下次运行 ./setup.sh update 会重新更新到最新版。"
}

[[ "$(uname)" == "Darwin" ]] || fail "这个脚本只支持 macOS。"
case "${1:-install}" in
  install)  cmd_install ;;
  update)   cmd_update ;;
  rollback) cmd_rollback ;;
  *) fail "用法：./setup.sh [install|update|rollback]" ;;
esac

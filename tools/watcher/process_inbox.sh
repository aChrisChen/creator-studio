#!/bin/bash
# 由 launchd 在 inbox/ 有变化时调用：把 inbox 里的视频逐个移到 videos/ 下的新文件夹，
# 再用 Claude Code 的非交互模式（claude -p）按自动模式剪辑。也可以手动运行：bash tools/watcher/process_inbox.sh
set -uo pipefail

STUDIO="$(cd "$(dirname "$0")/../.." && pwd)"
INBOX="$STUDIO/inbox"
LOGDIR="$STUDIO/tools/watcher/logs"
LOCK="$STUDIO/tools/watcher/.running"
# launchd 启动时 PATH 很短，把常见安装位置补上
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$HOME/.claude/local:/usr/bin:/bin:$PATH"
mkdir -p "$LOGDIR" "$INBOX"

notify() { osascript -e "display notification \"$2\" with title \"$1\"" >/dev/null 2>&1 || true; }

# 同一时间只跑一份（mkdir 是原子操作）
mkdir "$LOCK" 2>/dev/null || exit 0
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

VU_PY="$STUDIO/tools/video-use/.venv/bin/python"
ALLOWED=(
  "Read" "Write" "Edit" "Glob" "Grep" "Skill"
  "Bash(ffmpeg:*)" "Bash(ffprobe:*)" "Bash(uv run:*)" "Bash(python3:*)" "Bash($VU_PY:*)"
  "Bash(mkdir:*)" "Bash(mv:*)" "Bash(cp:*)" "Bash(ls:*)" "Bash(cat:*)" "Bash(head:*)" "Bash(tail:*)"
)

while :; do
  f="$(find "$INBOX" -maxdepth 1 -type f \( -iname '*.mov' -o -iname '*.mp4' -o -iname '*.m4v' \) | sort | head -1)"
  [ -z "$f" ] && break

  # 等文件拷完：连续 5 秒大小不变
  prev=-1; size="$(stat -f%z "$f")"
  while [ "$prev" != "$size" ]; do sleep 5; prev="$size"; size="$(stat -f%z "$f" 2>/dev/null || echo gone)"; done
  [ -f "$f" ] || continue

  name="$(basename "$f")"; stem="${name%.*}"
  dir="$STUDIO/videos/$(date +%Y%m%d-%H%M)-$stem"
  mkdir -p "$dir" && mv "$f" "$dir/" || { notify "Creator Studio" "没法移动 $name，看日志"; break; }
  log="$LOGDIR/$(date +%Y%m%d-%H%M%S)-$stem.log"

  notify "Creator Studio" "开始剪辑：$name"
  echo "== $(date) 开始：$dir" >> "$log"
  ( cd "$dir" && claude -p "$(cat "$STUDIO/tools/watcher/auto_prompt.md")" \
      --permission-mode acceptEdits --allowedTools "${ALLOWED[@]}" ) >> "$log" 2>&1
  echo "== $(date) 结束" >> "$log"

  if [ -f "$dir/edit/final.mp4" ]; then
    notify "Creator Studio" "剪好了：$(basename "$dir")"
  else
    notify "Creator Studio" "没剪完：$(basename "$dir")，看 tools/watcher/logs"
  fi
done

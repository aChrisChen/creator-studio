#!/bin/bash
# 由 launchd 在 inbox/ 有变化时调用：把 inbox 里的视频（或装着多段原片的文件夹）逐个移到 videos/ 下的新文件夹，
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

# inbox 里的每一项是一条视频：
#   单个视频文件 → 一条视频
#   一个文件夹   → 一条视频，里面的多段原片一起剪，文件夹名当主题

count_videos() { find "$1" -maxdepth 1 -type f \( -iname '*.mov' -o -iname '*.mp4' -o -iname '*.m4v' \) | wc -l | tr -d ' '; }
size_of() { du -sk "$1" 2>/dev/null | cut -f1 || echo gone; }

while :; do
  item="$(find "$INBOX" -mindepth 1 -maxdepth 1 ! -name '.*' \( -type d -o -iname '*.mov' -o -iname '*.mp4' -o -iname '*.m4v' \) | sort | head -1)"
  [ -z "$item" ] && break

  # 等拷完：连续 10 秒大小不变；文件夹要等到里面至少有一段视频（最多等 2 分钟）
  waited=0; prev=-1; size="$(size_of "$item")"
  while [ "$prev" != "$size" ] || { [ -d "$item" ] && [ "$(count_videos "$item")" = 0 ] && [ $waited -lt 120 ]; }; do
    sleep 10; waited=$((waited + 10)); prev="$size"; size="$(size_of "$item")"
  done
  [ -e "$item" ] || continue
  if [ -d "$item" ] && [ "$(count_videos "$item")" = 0 ]; then
    notify "Creator Studio" "$(basename "$item") 里没有视频，先跳过"; break
  fi

  name="$(basename "$item")"; stem="${name%.*}"; [ -d "$item" ] && stem="$name"
  dir="$STUDIO/videos/$(date +%Y%m%d-%H%M)-$stem"
  if [ -d "$item" ]; then
    mv "$item" "$dir" || { notify "Creator Studio" "没法移动 $name，看日志"; break; }
  else
    mkdir -p "$dir" && mv "$item" "$dir/" || { notify "Creator Studio" "没法移动 $name，看日志"; break; }
  fi
  log="$LOGDIR/$(date +%Y%m%d-%H%M%S)-$stem.log"

  notify "Creator Studio" "开始剪辑：$name"
  bash "$STUDIO/tools/watcher/status.sh" "正在剪：$(basename "$dir")"
  echo "== $(date) 开始：$dir" >> "$log"
  ( cd "$dir" && claude -p "$(cat "$STUDIO/tools/watcher/auto_prompt.md")" \
      --permission-mode acceptEdits --allowedTools "${ALLOWED[@]}" ) >> "$log" 2>&1
  echo "== $(date) 结束" >> "$log"

  if [ -f "$dir/final.mp4" ]; then
    notify "Creator Studio" "剪好了：$(basename "$dir")"
    bash "$STUDIO/tools/watcher/status.sh" "剪好了：$(basename "$dir")"
  else
    notify "Creator Studio" "没剪完：$(basename "$dir")，看 tools/watcher/logs"
    bash "$STUDIO/tools/watcher/status.sh" "没剪完：$(basename "$dir")，看 tools/watcher/logs"
  fi
done

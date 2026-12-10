#!/bin/bash
# 生成 inbox/README.md，在最上面写明自动模式的状态。
#   bash tools/watcher/status.sh                 只刷新
#   bash tools/watcher/status.sh "正在剪：xxx"   同时记下最近一次活动
# install.sh 开启/暂停时、process_inbox.sh 开始/结束剪辑时都会调用它。
STUDIO="$(cd "$(dirname "$0")/../.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.creatorstudio.inbox.plist"
LAST="$STUDIO/tools/watcher/logs/last_activity.txt"
mkdir -p "$STUDIO/tools/watcher/logs" "$STUDIO/inbox"
[ -n "${1:-}" ] && echo "$1（$(date '+%Y-%m-%d %H:%M')）" > "$LAST"

if [ -f "$PLIST" ]; then
  mode="**自动模式：已开启。** 放进来的视频会直接剪，不等确认。暂停：\`bash tools/watcher/install.sh uninstall\`"
else
  mode="**自动模式：已暂停。** 放进来的东西不会被处理，请用手动模式。开启：\`bash tools/watcher/install.sh\`"
fi
status="> $mode"
[ -f "$LAST" ] && status="$status
>
> 最近一次：$(cat "$LAST")"

python3 - "$STUDIO" "$status" <<'PY'
import sys, pathlib
studio, status = sys.argv[1], sys.argv[2]
tpl = pathlib.Path(studio, "tools/watcher/inbox_README.md").read_text(encoding="utf-8")
pathlib.Path(studio, "inbox/README.md").write_text(tpl.replace("{{STATUS}}", status), encoding="utf-8")
PY

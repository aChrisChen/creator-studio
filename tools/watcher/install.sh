#!/bin/bash
# 安装 / 卸载 inbox 自动剪辑（macOS launchd）。
#   bash tools/watcher/install.sh            安装：之后把视频放进 inbox/ 就会自动开始剪
#   bash tools/watcher/install.sh uninstall  暂停（卸载）
# 两种操作都会更新 inbox/README.md 最上面的状态。
set -euo pipefail

STUDIO="$(cd "$(dirname "$0")/../.." && pwd)"
LABEL="com.creatorstudio.inbox"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DOMAIN="gui/$(id -u)"

if [[ "${1:-}" == "uninstall" ]]; then
  launchctl bootout "$DOMAIN" "$PLIST" 2>/dev/null || true
  rm -f "$PLIST"
  bash "$STUDIO/tools/watcher/status.sh" "自动模式已暂停"
  echo "已暂停。inbox 不再自动处理（inbox/README.md 已更新状态）。"
  exit 0
fi

command -v claude >/dev/null 2>&1 || { echo "没找到 claude 命令，请先安装 Claude Code 并登录。"; exit 1; }
mkdir -p "$STUDIO/inbox" "$STUDIO/tools/watcher/logs" "$HOME/Library/LaunchAgents"

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$STUDIO/tools/watcher/process_inbox.sh</string></array>
  <key>WatchPaths</key><array><string>$STUDIO/inbox</string></array>
  <key>StandardOutPath</key><string>$STUDIO/tools/watcher/logs/launchd.log</string>
  <key>StandardErrorPath</key><string>$STUDIO/tools/watcher/logs/launchd.log</string>
</dict>
</plist>
EOF

launchctl bootout "$DOMAIN" "$PLIST" 2>/dev/null || true
bash "$STUDIO/tools/watcher/status.sh" "自动模式已开启"
launchctl bootstrap "$DOMAIN" "$PLIST"
echo "已安装。把视频放进 $STUDIO/inbox/ 就会自动剪辑，开始和结束时会弹系统通知。"
echo "日志在 tools/watcher/logs/。卸载：bash tools/watcher/install.sh uninstall"

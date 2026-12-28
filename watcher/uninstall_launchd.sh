#!/usr/bin/env bash
set -euo pipefail

PLIST_NAME="com.dede.iulm-watcher.plist"
DEST_PLIST="${HOME}/Library/LaunchAgents/${PLIST_NAME}"
GUI_DOMAIN="gui/$(id -u)"

launchctl bootout "${GUI_DOMAIN}/com.dede.iulm-watcher" >/dev/null 2>&1 || true
if [[ -f "${DEST_PLIST}" ]]; then
  rm -f "${DEST_PLIST}"
  echo "Rimosso LaunchAgent: ${DEST_PLIST}"
else
  echo "LaunchAgent non trovato in ${DEST_PLIST}"
fi

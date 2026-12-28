#!/usr/bin/env bash
set -euo pipefail

PLIST_NAME="com.dede.iulm-watcher.plist"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_PLIST="${SCRIPT_DIR}/${PLIST_NAME}"
DEST_DIR="${HOME}/Library/LaunchAgents"
DEST_PLIST="${DEST_DIR}/${PLIST_NAME}"
GUI_DOMAIN="gui/$(id -u)"

mkdir -p "${DEST_DIR}" "${SCRIPT_DIR}/logs" "${SCRIPT_DIR}/state"
cp "${SRC_PLIST}" "${DEST_PLIST}"

launchctl bootout "${GUI_DOMAIN}/com.dede.iulm-watcher" >/dev/null 2>&1 || true
launchctl bootstrap "${GUI_DOMAIN}" "${DEST_PLIST}"

echo "Installato LaunchAgent: ${DEST_PLIST}"
launchctl list | grep com.dede.iulm-watcher || echo "Attenzione: verifica con launchctl list"

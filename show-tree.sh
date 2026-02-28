#!/bin/bash
# Launcher for AeroSpace Tree Viewer
# Opens a new floating Ghostty window with the tree visualization

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Kill any previous tree viewer instances
pkill -f "ghostty.*AeroSpace Tree" 2>/dev/null
sleep 0.2

open -na Ghostty.app --args \
    --title="🌳 AeroSpace Tree" \
    --window-height=40 \
    --window-width=90 \
    --quit-after-last-window-closed=true \
    --confirm-close-surface=false \
    --window-save-state=never \
    --command="$SCRIPT_DIR/run-tree.sh"

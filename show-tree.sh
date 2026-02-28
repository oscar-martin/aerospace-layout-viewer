#!/bin/bash
# Launcher for AeroSpace Tree Viewer
# Opens a new floating terminal window with the tree visualization.
#
# Supported terminals (auto-detected in order):
#   - Ghostty
#   - iTerm2
#   - Terminal.app (macOS built-in)
#
# Override auto-detection:
#   1. CLI flag:    ./show-tree.sh --terminal iterm
#   2. Config file: echo "terminal=iterm" > ~/.config/aerospace-tree.conf
#
# Priority: CLI flag > config file > auto-detect

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
RUNNER="$SCRIPT_DIR/run-tree.sh"
TITLE="🌳 AeroSpace Tree"
CONFIG_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/aerospace-tree.conf"

# ── Parse arguments ────────────────────────────────────────────────────────────

TERMINAL_OVERRIDE=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --terminal|-t)
            TERMINAL_OVERRIDE="$2"
            shift 2
            ;;
        --terminal=*)
            TERMINAL_OVERRIDE="${1#*=}"
            shift
            ;;
        --help|-h)
            echo "Usage: show-tree.sh [--terminal <ghostty|iterm|terminal>]"
            echo ""
            echo "Options:"
            echo "  -t, --terminal   Terminal to use (ghostty, iterm, terminal)"
            echo ""
            echo "Config: $CONFIG_FILE"
            echo "  Set 'terminal=<value>' to persist your choice."
            exit 0
            ;;
        *)
            echo "Unknown option: $1 (use --help for usage)"
            exit 1
            ;;
    esac
done

# ── Terminal detection ─────────────────────────────────────────────────────────

read_config() {
    if [ -f "$CONFIG_FILE" ]; then
        grep -m1 '^terminal=' "$CONFIG_FILE" 2>/dev/null | cut -d= -f2 | tr -d ' '
    fi
}

detect_terminal() {
    # 1. CLI flag
    if [ -n "$TERMINAL_OVERRIDE" ]; then
        echo "$TERMINAL_OVERRIDE"
        return
    fi

    # 2. Config file
    local from_config
    from_config="$(read_config)"
    if [ -n "$from_config" ]; then
        echo "$from_config"
        return
    fi

    # 3. Auto-detect: prefer Ghostty, then iTerm2, then Terminal.app
    if [ -d "/Applications/Ghostty.app" ]; then
        echo "ghostty"
    elif [ -d "/Applications/iTerm.app" ]; then
        echo "iterm"
    else
        echo "terminal"
    fi
}

TERMINAL="$(detect_terminal)"

# ── Launchers ──────────────────────────────────────────────────────────────────

launch_ghostty() {
    pkill -f "ghostty.*AeroSpace Tree" 2>/dev/null || true
    sleep 0.2

    open -na Ghostty.app --args \
        --title="$TITLE" \
        --window-height=40 \
        --window-width=90 \
        --quit-after-last-window-closed=true \
        --confirm-close-surface=false \
        --window-save-state=never \
        --command="$RUNNER"
}

launch_iterm() {
    osascript <<EOF
tell application "iTerm"
    activate
    set newWindow to (create window with default profile command "$RUNNER")
    tell current session of newWindow
        set name to "$TITLE"
        set columns to 90
        set rows to 40
    end tell
end tell
EOF
}

launch_terminal() {
    osascript <<EOF
tell application "Terminal"
    activate
    set newTab to do script "$RUNNER"
    set custom title of newTab to "$TITLE"
    set number of columns of newTab to 90
    set number of rows of newTab to 40
end tell
EOF
}

# ── Main ───────────────────────────────────────────────────────────────────────

case "$TERMINAL" in
    ghostty)
        launch_ghostty
        ;;
    iterm|iterm2)
        launch_iterm
        ;;
    terminal|terminal.app)
        launch_terminal
        ;;
    *)
        echo "Unknown terminal: $TERMINAL"
        echo "Supported values: ghostty, iterm, terminal"
        echo "See --help for usage."
        exit 1
        ;;
esac

#!/bin/bash
# Inner script that runs inside the Ghostty popup
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
clear
python3 "$SCRIPT_DIR/aerospace-tree.py"
echo
read -n1 -s

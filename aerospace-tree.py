#!/usr/bin/env python3
"""
AeroSpace Layout Tree Viewer
Reconstructs and visualizes the tiling tree for the focused workspace.
"""

import subprocess
import json
import sys
import os

# ── AeroSpace queries ──────────────────────────────────────────────────────────

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
    return r.stdout.strip()


def get_focused_workspace():
    return run(["aerospace", "list-workspaces", "--focused"])


def get_focused_window_id():
    out = run(["aerospace", "list-windows", "--focused", "--format", "%{window-id}"])
    return int(out) if out else None


def get_workspace_windows(ws):
    """Get windows for a workspace with id, app, title, layout."""
    out = run([
        "aerospace", "list-windows", "--workspace", ws,
        "--format", "%{window-id}|%{app-name}|%{window-title}|%{window-layout}"
    ])
    windows = []
    for line in out.strip().splitlines():
        if not line:
            continue
        parts = line.split("|", 3)
        title = parts[2]
        # Skip the tree viewer's own window
        if "AeroSpace Tree" in title:
            continue
        windows.append({
            "id": int(parts[0]),
            "app": parts[1],
            "title": title,
            "layout": parts[3],  # h_tiles, v_tiles, accordion, floating
        })
    return windows


def get_window_bounds():
    """Get window positions and sizes via CGWindowList (fast, uses window IDs)."""
    swift_code = r'''
    import CoreGraphics
    let options: CGWindowListOption = [.optionOnScreenOnly, .excludeDesktopElements]
    guard let infoList = CGWindowListCopyWindowInfo(options, kCGNullWindowID) as? [[String: Any]] else { exit(1) }
    for info in infoList {
        guard let layer = info["kCGWindowLayer"] as? Int, layer == 0,
              let bounds = info["kCGWindowBounds"] as? [String: Any],
              let num = info["kCGWindowNumber"] as? Int
        else { continue }
        let x = Int(bounds["X"] as? Double ?? 0)
        let y = Int(bounds["Y"] as? Double ?? 0)
        let w = Int(bounds["Width"] as? Double ?? 0)
        let h = Int(bounds["Height"] as? Double ?? 0)
        print("\(num)|||\(x)|||\(y)|||\(w)|||\(h)")
    }
    '''
    result = subprocess.run(["swift", "-e", swift_code], capture_output=True, text=True, timeout=10)
    bounds = {}
    for line in result.stdout.strip().splitlines():
        parts = line.split("|||")
        if len(parts) >= 5:
            try:
                wid = int(parts[0])
                x, y, w, h = int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4])
                bounds[wid] = {"x": x, "y": y, "w": w, "h": h}
            except ValueError:
                continue
    return bounds


def match_bounds(windows, bounds):
    """Match aerospace windows with their macOS bounds by window ID."""
    for win in windows:
        if win["id"] in bounds:
            win.update(bounds[win["id"]])
    return [w for w in windows if "x" in w]


# ── Tree reconstruction ───────────────────────────────────────────────────────

TOLERANCE = 10  # pixels tolerance for alignment detection


def close_enough(a, b):
    return abs(a - b) <= TOLERANCE


class TreeNode:
    def __init__(self, split=None, children=None, window=None):
        self.split = split          # "h" (side-by-side) or "v" (stacked)
        self.children = children or []
        self.window = window        # leaf node: window dict

    def is_leaf(self):
        return self.window is not None


def build_tree(windows):
    """Recursively reconstruct the tiling tree from window positions."""
    if not windows:
        return None
    if len(windows) == 1:
        return TreeNode(window=windows[0])

    # Try horizontal split (windows arranged side-by-side, same Y extent)
    h_groups = try_split_horizontal(windows)
    if h_groups and len(h_groups) > 1:
        children = [build_tree(group) for group in h_groups]
        return TreeNode(split="h", children=[c for c in children if c])

    # Try vertical split (windows stacked, same X extent)
    v_groups = try_split_vertical(windows)
    if v_groups and len(v_groups) > 1:
        children = [build_tree(group) for group in v_groups]
        return TreeNode(split="v", children=[c for c in children if c])

    # Fallback: treat as horizontal tiles (flat list)
    sorted_wins = sorted(windows, key=lambda w: (w["x"], w["y"]))
    return TreeNode(
        split="h",
        children=[TreeNode(window=w) for w in sorted_wins]
    )


def try_split_horizontal(windows):
    """Try to split windows into horizontal groups (side-by-side columns)."""
    # Sort by x position
    sorted_wins = sorted(windows, key=lambda w: w["x"])

    # Find distinct x-start positions (column boundaries)
    groups = []
    current_group = [sorted_wins[0]]
    for w in sorted_wins[1:]:
        # If this window starts at roughly the same x as current group, add to group
        if close_enough(w["x"], current_group[0]["x"]):
            current_group.append(w)
        else:
            # Check that the previous group ends before this one starts
            max_right = max(cw["x"] + cw["w"] for cw in current_group)
            if w["x"] >= max_right - TOLERANCE:
                groups.append(current_group)
                current_group = [w]
            else:
                current_group.append(w)
    groups.append(current_group)

    if len(groups) > 1:
        return groups
    return None


def try_split_vertical(windows):
    """Try to split windows into vertical groups (stacked rows)."""
    sorted_wins = sorted(windows, key=lambda w: w["y"])

    groups = []
    current_group = [sorted_wins[0]]
    for w in sorted_wins[1:]:
        if close_enough(w["y"], current_group[0]["y"]):
            current_group.append(w)
        else:
            max_bottom = max(cw["y"] + cw["h"] for cw in current_group)
            if w["y"] >= max_bottom - TOLERANCE:
                groups.append(current_group)
                current_group = [w]
            else:
                current_group.append(w)
    groups.append(current_group)

    if len(groups) > 1:
        return groups
    return None


# ── ASCII rendering ───────────────────────────────────────────────────────────

COLORS = {
    "reset":    "\033[0m",
    "bold":     "\033[1m",
    "dim":      "\033[2m",
    "red":      "\033[31m",
    "green":    "\033[32m",
    "yellow":   "\033[33m",
    "blue":     "\033[34m",
    "magenta":  "\033[35m",
    "cyan":     "\033[36m",
    "white":    "\033[37m",
    "bg_green": "\033[42m",
    "bg_blue":  "\033[44m",
}


def c(color, text):
    return f"{COLORS.get(color, '')}{text}{COLORS['reset']}"


def render_tree(node, focused_id=None, prefix="", is_last=True, is_root=True):
    """Render the tree as a colored ASCII art string."""
    lines = []

    if is_root:
        connector = ""
    else:
        connector = "└── " if is_last else "├── "

    if node.is_leaf():
        w = node.window
        is_focused = w["id"] == focused_id if focused_id else False
        # Window label
        app_short = w["app"][:15]
        title_short = w["title"][:40]
        layout_icon = {
            "h_tiles": "⬌",
            "v_tiles": "⬍",
            "accordion": "≡",
            "floating": "◇",
        }.get(w["layout"], "?")

        if is_focused:
            label = c("bold", c("green", f"● {app_short}")) + c("dim", f" — {title_short}") + f" {c('yellow', layout_icon)}" + c("bg_green", c("bold", " ◀ FOCUSED "))
        else:
            label = c("cyan", f"○ {app_short}") + c("dim", f" — {title_short}") + f" {c('yellow', layout_icon)}"

        if "x" in w:
            pos = c("dim", f" [{w['x']},{w['y']} {w['w']}×{w['h']}]")
            label += pos

        lines.append(f"{prefix}{connector}{label}")
    else:
        # Container node
        split_label = {
            "h": c("bold", c("blue", "⬌ H-SPLIT")),
            "v": c("bold", c("magenta", "⬍ V-SPLIT")),
        }.get(node.split, c("red", "? UNKNOWN"))

        child_count = c("dim", f"({len(node.children)} children)")
        lines.append(f"{prefix}{connector}{split_label} {child_count}")

        child_prefix = prefix + ("    " if is_last or is_root else "│   ")
        for i, child in enumerate(node.children):
            is_last_child = (i == len(node.children) - 1)
            lines.extend(render_tree(child, focused_id, child_prefix, is_last_child, is_root=False))

    return lines


def render_workspace_header(ws, monitor_info, window_count):
    """Render workspace header."""
    lines = []
    lines.append("")
    lines.append(c("bold", "╔══════════════════════════════════════════════════════════════╗"))
    lines.append(c("bold", f"║  🌳 AeroSpace Tree Viewer                                   ║"))
    lines.append(c("bold", "╚══════════════════════════════════════════════════════════════╝"))
    lines.append("")
    lines.append(f"  Workspace: {c('bold', c('yellow', ws))}    Windows: {c('bold', str(window_count))}    Monitor: {c('dim', monitor_info)}")
    lines.append(f"  {c('dim', '─' * 60)}")
    lines.append("")
    return lines


def render_legend():
    lines = []
    lines.append("")
    lines.append(f"  {c('dim', '─' * 60)}")
    lines.append(f"  {c('dim', 'Legend:')} {c('blue', '⬌ H-SPLIT')}=horizontal  {c('magenta', '⬍ V-SPLIT')}=vertical")
    lines.append(f"  {c('dim', '        ')} {c('yellow', '⬌')}=h_tiles  {c('yellow', '⬍')}=v_tiles  {c('yellow', '≡')}=accordion  {c('yellow', '◇')}=floating")
    lines.append(f"  {c('dim', '        ')} {c('green', '●')}=focused  {c('cyan', '○')}=unfocused")
    lines.append("")
    lines.append(f"  {c('dim', 'Press any key to close...')}")
    lines.append("")
    return lines


# ── Workspace mini-map (box layout) ──────────────────────────────────────────

def render_minimap(windows, focused_id, map_width=60, map_height=16):
    """Render a proportional minimap of window positions."""
    if not windows or not any("x" in w for w in windows):
        return []

    positioned = [w for w in windows if "x" in w]
    min_x = min(w["x"] for w in positioned)
    min_y = min(w["y"] for w in positioned)
    max_x = max(w["x"] + w["w"] for w in positioned)
    max_y = max(w["y"] + w["h"] for w in positioned)

    total_w = max_x - min_x or 1
    total_h = max_y - min_y or 1

    lines = []
    lines.append(f"  {c('dim', 'Layout minimap:')}")
    lines.append("")

    # Create a character grid
    grid = [[" " for _ in range(map_width)] for _ in range(map_height)]
    color_grid = [[None for _ in range(map_width)] for _ in range(map_height)]

    win_colors = ["cyan", "yellow", "green", "magenta", "blue", "red", "white"]

    # Sort: draw larger windows first, floating/smaller windows on top
    draw_order = sorted(range(len(positioned)), key=lambda i: (
        positioned[i].get("layout") == "floating",  # floating windows last (on top)
        -(positioned[i]["w"] * positioned[i]["h"]),  # larger windows first
    ))

    for idx in draw_order:
        w = positioned[idx]
        # Scale to grid
        gx = int((w["x"] - min_x) / total_w * (map_width - 1))
        gy = int((w["y"] - min_y) / total_h * (map_height - 1))
        gw = max(2, int(w["w"] / total_w * (map_width - 1)))
        gh = max(1, int(w["h"] / total_h * (map_height - 1)))

        gx = min(gx, map_width - 3)
        gy = min(gy, map_height - 2)
        gw = min(gw, map_width - gx)
        gh = min(gh, map_height - gy)

        is_focused = w["id"] == focused_id
        col = "green" if is_focused else win_colors[idx % len(win_colors)]

        # Clear interior first (so overlapping windows don't bleed through)
        for y in range(gy + 1, min(gy + gh - 1, map_height)):
            for x in range(gx + 1, min(gx + gw - 1, map_width)):
                grid[y][x] = " "
                color_grid[y][x] = None

        # Draw border
        for x in range(gx, min(gx + gw, map_width)):
            if gy < map_height:
                grid[gy][x] = "─"
                color_grid[gy][x] = col
            if gy + gh - 1 < map_height:
                grid[gy + gh - 1][x] = "─"
                color_grid[gy + gh - 1][x] = col
        for y in range(gy, min(gy + gh, map_height)):
            if gx < map_width:
                grid[y][gx] = "│"
                color_grid[y][gx] = col
            if gx + gw - 1 < map_width:
                grid[y][gx + gw - 1] = "│"
                color_grid[y][gx + gw - 1] = col

        # Corners
        if gy < map_height and gx < map_width:
            grid[gy][gx] = "┌"
            color_grid[gy][gx] = col
        if gy < map_height and gx + gw - 1 < map_width:
            grid[gy][gx + gw - 1] = "┐"
            color_grid[gy][gx + gw - 1] = col
        if gy + gh - 1 < map_height and gx < map_width:
            grid[gy + gh - 1][gx] = "└"
            color_grid[gy + gh - 1][gx] = col
        if gy + gh - 1 < map_height and gx + gw - 1 < map_width:
            grid[gy + gh - 1][gx + gw - 1] = "┘"
            color_grid[gy + gh - 1][gx + gw - 1] = col

        # Label inside: window title on top line, app name below
        max_label_len = gw - 2
        title_label = w["title"][:max_label_len] if max_label_len > 3 else (w["title"][:max_label_len] if max_label_len > 0 else "")
        app_label = w["app"][:max_label_len] if max_label_len > 3 else (w["app"][:max_label_len] if max_label_len > 0 else "")
        label_x = gx + 1

        # Place title at vertical center (or one above center if room for app below)
        if gh >= 4:
            title_y = gy + gh // 2 - 1
            app_y = gy + gh // 2
        else:
            title_y = gy + gh // 2
            app_y = title_y + 1 if title_y + 1 < gy + gh - 1 else -1

        right_edge = min(gx + gw - 1, map_width - 1)
        if title_y < map_height and title_y > gy:
            for ci, ch in enumerate(title_label):
                if label_x + ci > gx and label_x + ci < right_edge:
                    grid[title_y][label_x + ci] = ch
                    color_grid[title_y][label_x + ci] = "bold" if is_focused else col

        if app_y > 0 and app_y < map_height and app_y > gy and app_y < gy + gh - 1:
            for ci, ch in enumerate(app_label):
                if label_x + ci > gx and label_x + ci < right_edge:
                    grid[app_y][label_x + ci] = ch
                    color_grid[app_y][label_x + ci] = "dim"

    for row_idx in range(map_height):
        row_str = "  "
        for col_idx in range(map_width):
            ch = grid[row_idx][col_idx]
            col = color_grid[row_idx][col_idx]
            if col:
                row_str += c(col, ch)
            else:
                row_str += ch
        lines.append(row_str)

    lines.append("")
    return lines


# ── Main ──────────────────────────────────────────────────────────────────────

def render_single_workspace(ws, bounds, focused_id=None):
    """Render a single workspace tree. Returns list of output lines."""
    windows = get_workspace_windows(ws)
    if not windows:
        return [f"  {c('dim', f'Workspace {ws}: (empty)')}"]

    windows = match_bounds(windows, bounds)
    if not windows:
        return [f"  {c('dim', f'Workspace {ws}: (no position data)')}"]

    monitor_info = run(["aerospace", "list-monitors", "--focused", "--format", "%{monitor-name}"])

    tree = build_tree(windows)

    output = []
    output.extend(render_workspace_header(ws, monitor_info, len(windows)))

    if tree:
        tree_lines = render_tree(tree, focused_id)
        for line in tree_lines:
            output.append(f"  {line}")

    output.extend(render_minimap(windows, focused_id))
    return output


def main():
    import argparse
    parser = argparse.ArgumentParser(description="AeroSpace Layout Tree Viewer")
    parser.add_argument("workspace", nargs="?", default=None, help="Workspace to show (default: focused)")
    parser.add_argument("--all", action="store_true", help="Show all workspaces with windows")
    args = parser.parse_args()

    focused_id = get_focused_window_id()
    bounds = get_window_bounds()

    output = []

    if args.all:
        workspaces = run(["aerospace", "list-workspaces", "--all"]).splitlines()
        focused_ws = get_focused_workspace()
        for ws in workspaces:
            windows = get_workspace_windows(ws)
            if windows:
                ws_label = f"{ws} ◀" if ws == focused_ws else ws
                output.extend(render_single_workspace(ws, bounds, focused_id))
        output.extend(render_legend())
    else:
        ws = args.workspace or get_focused_workspace()
        output.extend(render_single_workspace(ws, bounds, focused_id))
        output.extend(render_legend())

    print("\n".join(output))


if __name__ == "__main__":
    main()

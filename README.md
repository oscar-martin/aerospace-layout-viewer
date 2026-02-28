# 🌳 AeroSpace Tree Viewer

A terminal-based visualization tool for [AeroSpace](https://github.com/nikitabobko/AeroSpace) tiling window manager on macOS. It displays your workspace layout as an ASCII tree and a proportional minimap, making it easy to understand your window arrangement at a glance.

![Example output](https://img.shields.io/badge/macOS-only-blue)
![Python 3](https://img.shields.io/badge/python-3.8+-green)

## Features

- **Tree view** — Reconstructs and displays the tiling tree hierarchy (H-SPLIT / V-SPLIT containers and leaf windows)
- **Layout minimap** — Proportional ASCII box diagram showing actual window positions and sizes
- **Accordion support** — Groups `h_accordion` / `v_accordion` windows into a single stacked visual with shadow layers
- **Floating windows** — Correctly renders floating windows on top of tiled windows
- **Focused window indicator** — Highlights the currently focused window in the tree and minimap
- **Layout icons** — Shows the layout mode for each window (`⬌` h_tiles, `⬍` v_tiles, `≡⬌` h_accordion, `≡⬍` v_accordion, `◇` floating)
- **Multi-workspace** — View any workspace by name, or all workspaces at once with `--all`
- **Popup launcher** — Opens the viewer in a floating terminal window (auto-detects Ghostty, iTerm2, or Terminal.app)

## Prerequisites

- **macOS** (uses CoreGraphics for window position detection)
- **[AeroSpace](https://github.com/nikitabobko/AeroSpace)** window manager installed and running
- **Python 3.8+**
- **Swift** runtime (included with macOS / Xcode Command Line Tools)
- A terminal emulator for the popup launcher (optional) — supports [Ghostty](https://ghostty.org/), [iTerm2](https://iterm2.com/), and Terminal.app

## Installation

```bash
git clone https://github.com/yourusername/aerospace-layout-viewer.git
cd aerospace-layout-viewer
```

No dependencies to install — the tool uses only Python standard library and the macOS Swift runtime.

## Usage

### View the focused workspace

```bash
python3 aerospace-tree.py
```

### View a specific workspace

```bash
python3 aerospace-tree.py 2
python3 aerospace-tree.py 4
```

### View all workspaces with windows

```bash
python3 aerospace-tree.py --all
```

### Popup launcher

Opens the tree viewer in a floating terminal window — useful as a keyboard shortcut target:

```bash
./show-tree.sh
```

The launcher auto-detects your terminal in this order: **Ghostty → iTerm2 → Terminal.app**.

Override auto-detection with a CLI flag:

```bash
./show-tree.sh --terminal iterm
./show-tree.sh -t terminal
```

Or persist your choice in a config file:

```bash
mkdir -p ~/.config
echo "terminal=iterm" > ~/.config/aerospace-tree.conf
```

Priority: **CLI flag → config file → auto-detect**.

You can bind it in your AeroSpace config:

```toml
[key-binding]
alt-t = "exec-and-forget /path/to/aerospace-layout-viewer/show-tree.sh"
```

## Example Output

```
╔══════════════════════════════════════════════════════════════╗
║  🌳 AeroSpace Tree Viewer                                    ║
╚══════════════════════════════════════════════════════════════╝

  Workspace: 3    Windows: 4    Monitor: BenQ GW2765
  ────────────────────────────────────────────────────────────

  ⬌ H-SPLIT (3 children)
      ├── ⬍ V-SPLIT (2 children)
      │   ├── ○ Ghostty — vim ⬍
      │   └── ○ Ghostty — vim ⬍
      ├── ○ Brave Browser — Chapter 5: Plugin Basics ⬌
      └── ● Ghostty — project-terminal ⬌ ◀ FOCUSED

  Layout minimap:

  ┌─────────────────┐┌─────────────────┐ ┌─────────────────┐
  │vim              ││                 │ │                 │
  │Ghostty          ││                 │ │                 │
  │                 ││                 │ │                 │
  └─────────────────┘│Chapter 5: Plugi │ │project-terminal │
  ┌─────────────────┐│Brave Browser    │ │Ghostty          │
  │vim              ││                 │ │                 │
  │Ghostty          ││                 │ │                 │
  └─────────────────┘└─────────────────┘ └─────────────────┘
```

### Accordion windows

Accordion groups are rendered as a single stacked box with shadow layers:

```
  ┌─────────────────────────────────────────────────────────┐
  │≡ 3 stacked                                              │┐
  │User@devhost: ~/dev/project                              ││┐
  │User@devhost: ~/dev/project                              │││
  │…/dev/project                                            │││
  └─────────────────────────────────────────────────────────┘││
   └─────────────────────────────────────────────────────────┘│
    └─────────────────────────────────────────────────────────┘
```

## Legend

| Symbol      | Meaning                    |
| ----------- | -------------------------- |
| `⬌ H-SPLIT` | Horizontal split container |
| `⬍ V-SPLIT` | Vertical split container   |
| `⬌`         | h_tiles layout             |
| `⬍`         | v_tiles layout             |
| `≡⬌`        | h_accordion layout         |
| `≡⬍`        | v_accordion layout         |
| `◇`         | floating layout            |
| `●`         | focused window             |
| `○`         | unfocused window           |

## How It Works

1. Queries AeroSpace via `aerospace list-windows` and `aerospace list-monitors` for window metadata (app name, title, layout mode)
2. Retrieves actual window positions using macOS `CGWindowListCopyWindowInfo` via Swift — this provides pixel-accurate bounds matched by window ID
3. Reconstructs the tiling tree by analyzing window positions (detecting horizontal/vertical splits)
4. Renders both an indented tree view and a proportional ASCII minimap

## License

[MIT](LICENSE)

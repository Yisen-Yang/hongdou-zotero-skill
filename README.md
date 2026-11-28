# Hongdou Research Assistant

A [WorkBuddy](https://www.workbuddy.cn/) skill for managing **Hongdou (红豆智能文献管理)**, a Chinese reference manager built on the Zotero codebase. It gives an AI agent full control of your literature library — search, read, organize, annotate, import/export, and structured literature notes — through Hongdou's built-in MCP server.

## Why this skill

Hongdou ships an embedded MCP server exposing **88 tools** (as of v1.3.7, core version 10.0.7) at `http://127.0.0.1:18500/mcp`. Unlike generic Zotero integrations, it supports **write operations natively** and adds Chinese academic search channels, cloud sync, and a research assistant. This skill wraps that server in a zero-dependency Python client so any WorkBuddy session can drive it.

## Features

| Area | What it can do |
|---|---|
| Search | Keyword, advanced field queries, tags, citation keys, semantic search, collection browsing |
| Read | Metadata, attachments, notes, annotations, PDF full text with page positions, PDF outline |
| Write | Edit items, batch tags, collections, move items, notes, relations, trash/delete |
| Import | DOI, URL, ISBN, BibTeX, online academic search (CNKI, EPO, etc.), PDF recognition |
| Export | BibTeX, formatted bibliography via local CSL styles, citation counts |
| Organize | Find/merge duplicates, mark distinct items, preview & apply metadata updates |
| Notes | Two-pass literature reading workflow with a 7-section structured note template |

## Installation

Copy this folder into either location, then restart the WorkBuddy session:

- **User scope**: `~/.workbuddy/skills/hongdou-research/`
- **Project scope**: `<project>/.workbuddy/skills/hongdou-research/`

No third-party Python packages are required — the scripts use only the standard library.

## Quick start

```bash
# Check connection and write permission
python scripts/hongdou_mcp.py status

# Quick keyword search
python scripts/hongdou_mcp.py quick "sarcopenia" --limit 10

# List tools by category
python scripts/hongdou_mcp.py discover --category 检索

# Call any tool
python scripts/hongdou_mcp.py call hongdou_get_statistics
```

In a WorkBuddy session, just ask in natural language, e.g. *"find papers in my library on frailty and fractures"* or *"export the sarcopenia collection to BibTeX"*.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `HONGDOU_MCP_URL` | `http://127.0.0.1:18500/mcp` | Override the MCP endpoint |
| `HONGDOU_DB` | `D:\Hongdou\zotero.sqlite` | Override the SQLite path for offline read-only mode |

**Enabling write access** — Hongdou disables the local API by default:

1. Fully quit Hongdou (verify no `hongdou.exe` remains — the app writes its prefs back on exit and will overwrite changes made while running).
2. Append to `%APPDATA%\Hongdou\红豆智能文献管理\Profiles\*\prefs.js`:
   ```
   user_pref("extensions.zotero.httpServer.localAPI.enabled", true);
   ```
3. Restart Hongdou and confirm `permissions.writeEnabled: true` via `hongdou_mcp.py status`.

See [`references/installation.md`](references/installation.md) for details.

## Offline fallback

While Hongdou is running it locks `zotero.sqlite`. `scripts/hongdou_offline.py` copies the database plus WAL/SHM into a temporary directory and queries the copy — read-only, never touching the original:

```bash
python scripts/hongdou_offline.py stats
python scripts/hongdou_offline.py search "fracture" --limit 20
python scripts/hongdou_offline.py export --format ris
```

## Contents

- `SKILL.md` — triggers, prerequisites, workflows, troubleshooting
- `scripts/hongdou_mcp.py` — zero-dependency MCP client (`discover`, `call`, `quick`, `status`, `raw`)
- `scripts/hongdou_offline.py` — SQLite snapshot read-only bridge (9 commands)
- `references/tools_full.json` — full JSON Schema for all 88 tools
- `references/tools_cheatsheet.md` — tool quick reference by category
- `references/note_workflow.md` / `note_template.md` — two-pass reading workflow and 7-section note template
- `references/installation.md` — installation, environment adaptation, API setup

## License

MIT. The MCP server itself is part of Hongdou (proprietary); this skill only talks to its documented local interface.

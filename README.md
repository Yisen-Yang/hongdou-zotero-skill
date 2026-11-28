# hongdou-zotero-skill

[![version](https://img.shields.io/badge/version-1.1.0-blue)](https://github.com/Yisen-Yang/hongdou-zotero-skill)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![python](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org/)
[![deps](https://img.shields.io/badge/dependencies-none-brightgreen)](scripts)

English | [中文](README_zh.md)

A [WorkBuddy](https://www.workbuddy.cn/) skill for managing reference libraries built on the Zotero codebase — both **Hongdou (红豆智能文献管理)** and **standard Zotero**. It gives an AI agent search, read, organize, annotate, import/export, and structured literature-note workflows through a single zero-dependency Python client.

## Two backends, one skill

| Library | Backend | Requirements | Capabilities |
|---|---|---|---|
| **Hongdou** v1.3.7+ | Built-in MCP at `http://127.0.0.1:18500/mcp`, 88 `hongdou_*` tools | None (zero dependency) | Full read/write, annotations, Chinese academic search, cloud sync |
| **Standard Zotero** 7/8/10 | Read-only SQLite snapshot bridge; `zotero-cli` for writes | SQLite: none. Writes: `pip install zotero-mcp-server` | Read/export always; read/write via CLI |

The client auto-detects the backend and normalizes tool names: `search_items`, `hongdou_search_items`, and `zotero_search_items` all resolve to whatever the connected endpoint actually supports.

> Hongdou's MCP server is its own feature — standard Zotero has no built-in MCP. Standard Zotero 10+ has a read/write local API used by `zotero-cli`; see [`references/zotero_cli.md`](references/zotero_cli.md).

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

```bash
git clone https://github.com/Yisen-Yang/hongdou-zotero-skill.git
```

Copy the repository folder into either skill location, then restart the WorkBuddy session:

- **User scope**: `~/.workbuddy/skills/hongdou-zotero-skill/`
- **Project scope**: `<project>/.workbuddy/skills/hongdou-zotero-skill/`

No third-party Python packages are required — the scripts use only the standard library. Python 3.8+ is recommended.

## Quick start

```bash
# Detect backend (Hongdou vs Zotero-compatible MCP)
python scripts/hongdou_mcp.py detect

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
| `ZOTERO_MCP_URL` | — | Override MCP endpoint (takes priority) |
| `HONGDOU_MCP_URL` | `http://127.0.0.1:18500/mcp` | Override MCP endpoint (legacy name) |
| `HONGDOU_DB` / `ZOTERO_DB` | auto-detect | Override SQLite path for offline read-only mode |

Database auto-detection order: environment variable → Hongdou `prefs.js` dataDir → Zotero `prefs.js` dataDir → `~/Zotero/zotero.sqlite`.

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
python scripts/hongdou_offline.py locate
python scripts/hongdou_offline.py stats
python scripts/hongdou_offline.py search "fracture" --limit 20
python scripts/hongdou_offline.py export --format ris
```

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Cannot connect to port 18500 | Hongdou not running / standard Zotero has no MCP | Start Hongdou, or use the offline bridge / `zotero-cli` |
| `403 Local API is not enabled` | Local API switch off | Follow the three steps above |
| `database is locked` | Hongdou is running | Use the offline bridge; never connect directly |
| Write rejected | `writeEnabled: false` or local confirmation pending | Check `status`; confirm in the Hongdou window |
| Semantic search returns nothing | Index not built | `hongdou_get_semantic_index_status` then `hongdou_manage_semantic_index` |

## Contents

- `SKILL.md` — triggers, prerequisites, workflows, troubleshooting
- `scripts/hongdou_mcp.py` — zero-dependency MCP client (`detect`, `discover`, `call`, `quick`, `status`, `raw`)
- `scripts/hongdou_offline.py` — Hongdou/Zotero SQLite snapshot read-only bridge (10 commands)
- `references/zotero_cli.md` — standard Zotero read/write setup via `zotero-cli`
- `references/tools_full.json` — full JSON Schema for all 88 Hongdou tools
- `references/tools_cheatsheet.md` — tool quick reference by category
- `references/note_workflow.md` / `note_template.md` — two-pass reading workflow and 7-section note template
- `references/installation.md` — installation, environment adaptation, API setup

## Changelog

### 1.1.0
- Auto-detect backend (Hongdou MCP vs Zotero-compatible MCP)
- Normalize tool names across `hongdou_` / `zotero_` / short forms
- Offline SQLite bridge auto-locates Hongdou and Zotero libraries
- Add `references/zotero_cli.md` for standard Zotero read/write

### 1.0.0
- Initial release: zero-dependency MCP client for Hongdou's 88-tool server
- Offline read-only fallback, literature-note workflow, Chinese/English docs

## Contributing

Issues and pull requests are welcome at <https://github.com/Yisen-Yang/hongdou-zotero-skill>. When reporting a connection problem, include the output of `hongdou_mcp.py detect` and your Hongdou/Zotero version.

## License

MIT. The MCP server itself is part of Hongdou (proprietary); this skill only talks to its documented local interface.

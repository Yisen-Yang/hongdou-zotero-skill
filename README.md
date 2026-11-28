# hongdou-zotero-skill

[![version](https://img.shields.io/badge/version-1.2.0-blue)](https://github.com/Yisen-Yang/hongdou-zotero-skill)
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
# Step 1: self-check — decides ONLINE / API_ONLY / OFFLINE / DEGRADED in one call
python scripts/doctor.py --text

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
| `ZOTERO_MCP_URL` | `http://127.0.0.1:18500/mcp` | Override MCP endpoint (takes priority) |
| `HONGDOU_MCP_URL` | — | Override MCP endpoint (legacy name) |
| `ZOTERO_API_URL` | tries `:18500`, then `:23119` | Override local HTTP API base |
| `ZOTERO_API_KEY` | — | Local API key (or `authorize --save` → `~/.zotero_api_key`) |
| `HONGDOU_DB` / `ZOTERO_DB` | auto-detect | Override SQLite path for offline read-only mode |

Database auto-detection order: environment variable → Hongdou `prefs.js` dataDir → Zotero `prefs.js` dataDir → `~/Zotero/zotero.sqlite` (Windows, macOS and Linux all probed). When an env var is set explicitly, only that endpoint is probed — no silent fallback to the default port.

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
python scripts/hongdou_offline.py candidates      # list every candidate path + existence
python scripts/hongdou_offline.py locate
python scripts/hongdou_offline.py stats
python scripts/hongdou_offline.py search "fracture" --limit 20
python scripts/hongdou_offline.py export --format ris
```

## Local HTTP API (second channel)

When MCP is down but Hongdou/Zotero is still running, use the local API. Writes re-read `version` and send `If-Unmodified-Since-Version`, so they never hit 428:

```bash
python scripts/zotero_api.py ping
python scripts/zotero_api.py collections
python scripts/zotero_api.py items --limit 20 --q keyword
python scripts/zotero_api.py authorize --save            # persistent key (choose "Always allow")
python scripts/zotero_api.py patch ITEMKEY --json '{"collections":["COLLKEY"]}'
```

## When no library exists on the machine

No Hongdou/Zotero installed, installed under another user profile, or never launched — all three channels fail at once. This skill **does not dump tracebacks and never passes 0 off as data**:

- `doctor.py` returns `mode=DEGRADED` plus next steps;
- data scripts emit `{"status":"NO_LIBRARY","searched":[...],"nextSteps":[...]}` and exit 3;
- the assistant follows [`references/degraded_mode.md`](references/degraded_mode.md): diagnosis + runnable commands for the user's own machine + immediately usable artefacts (empty table shells, full call parameters, verified styleIDs) + a re-run checklist.

Counts are written as "not retrieved", never `0`; unexecuted writes are labelled "not executed" with the reason.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `mode=DEGRADED` | all three channels down | Follow `references/degraded_mode.md`; report counts as "not retrieved" |
| Cannot connect to port 18500 | Hongdou not running / standard Zotero has no MCP | Start Hongdou, or use local API / offline bridge / `zotero-cli` |
| Cannot connect, HTTP `502` | a proxy or gateway took the request; nothing local is listening | Do not retry the same endpoint; run `doctor.py --text` |
| `403 Local API is not enabled` | Local API switch off | Follow the three steps above |
| `412` / `428` | item version moved | `zotero_api.py patch` re-reads version; just re-run |
| `database is locked` | Hongdou is running | Use the offline bridge; never connect directly |
| Write rejected | `writeEnabled: false` or local confirmation pending | Check `status`; confirm in the Hongdou window |
| Semantic search returns nothing | Index not built | `hongdou_get_semantic_index_status` then `hongdou_manage_semantic_index` |

## Contents

- `SKILL.md` — triggers, three-state self-check, channel ladder, output rules, troubleshooting
- `scripts/doctor.py` — three-channel self-check and mode decision
- `scripts/hongdou_mcp.py` — zero-dependency MCP client (`detect`, `discover`, `call`, `quick`, `status`, `raw`)
- `scripts/zotero_api.py` — local HTTP API channel (reads + version-safe writes)
- `scripts/hongdou_offline.py` — Hongdou/Zotero SQLite snapshot read-only bridge (11 commands)
- `references/degraded_mode.md` — no-backend delivery protocol (four-part deliverable, count rules, task templates)
- `references/citation_styles.md` — verified CSL styleIDs
- `references/zotero_cli.md` — standard Zotero read/write setup via `zotero-cli`
- `references/tools_full.json` — full JSON Schema for all 88 Hongdou tools
- `references/tools_cheatsheet.md` — tool quick reference by category
- `references/note_workflow.md` / `note_template.md` — two-pass reading workflow and 7-section note template
- `references/installation.md` — installation, environment adaptation, API setup

## Changelog

### 1.2.0
- New `doctor.py`: decides `ONLINE` / `API_ONLY` / `OFFLINE` / `DEGRADED` in one call, never raises a traceback
- New `zotero_api.py`: local HTTP API channel with automatic `If-Unmodified-Since-Version`
- New `references/degraded_mode.md`: delivery protocol when all channels are down (diagnosis + commands + artefacts + re-run list); counts must never be reported as 0
- New `references/citation_styles.md`: 25 verified styleIDs plus 3 known-bad slugs
- All scripts now emit structured errors (`status` + `nextSteps` + semantic exit codes) instead of tracebacks
- Database lookup covers Windows/macOS/Linux; `prefs.js` unescaping no longer corrupts non-ASCII paths
- Explicitly set environment variables are probed alone — no silent fallback to the default port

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

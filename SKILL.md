---
name: hongdou-zotero-skill
display_name: 红豆 / Zotero 文献研究助手
display_name_en: Hongdou & Zotero Research Assistant
description: "管理红豆智能文献管理（Hongdou）或原版 Zotero 文献库：检索、读取、批量整理、PDF 批注、在线检索、导入导出、文献笔记整理与两遍法拆解。当用户提到红豆、Zotero、文献库、我的文献、查文献、整理文献、导入 DOI、导出 BibTeX、生成参考文献、查重合并、读 PDF、做文献笔记时使用。触发词：红豆、Zotero、文献管理、查文献、整理文献库、导入文献、导出 bibtex、生成参考文献、文献笔记、精读论文。"
description_zh: "管理红豆智能文献管理（Hongdou）或原版 Zotero 文献库：检索、读取、批量整理、PDF 批注、在线检索、导入导出、文献笔记整理与两遍法拆解。"
description_en: "Manage Hongdou or standard Zotero libraries: search, read, organize, annotate, import/export, and literature-note workflows."
version: 1.1.0
author: "Yisen Yang"
examples_zh:
- "查一下我文献库里关于衰弱和骨折的文献"
- "把肌少症分类下的文献导出成 BibTeX"
- "用两遍法帮我精读这篇 PDF 并生成结构化笔记"
examples_en:
- "Find papers in my library on frailty and fractures"
- "Export the sarcopenia collection to BibTeX"
- "Read this PDF with the two-pass method and write a structured note"
agent_created: true
---

# 红豆 / Zotero 文献研究助手

## 概述

本 skill 管理两类 Zotero 内核文献库：

- **红豆智能文献管理**（v1.3.7+）：内置 MCP Server，`http://127.0.0.1:18500/mcp`，88 个 `hongdou_*` 工具，原生支持读写。零依赖客户端直连，能力最全。
- **原版 Zotero 7/8/10**：无内置 MCP。只读用零依赖 SQLite 桥接；读写用 `zotero-cli`（需安装 `zotero-mcp-server`），详见 `references/zotero_cli.md`。

工具名统一归一化：短名（`search_items`）、红豆名（`hongdou_search_items`）、Zotero 名（`zotero_search_items`）三者等价，脚本按端点实际工具表自动映射。

## 前置检查（每次会话首次使用）

1. 运行 `python scripts/hongdou_mcp.py detect` 探测后端，返回 `product` 与工具前缀。
2. 若为红豆：`python scripts/hongdou_mcp.py status` 查 `permissions.writeEnabled`；`localConfirmationRequired: true` 时敏感操作会在红豆窗口弹确认，需提示用户。
3. 若连接失败：原版 Zotero 走 `references/zotero_cli.md`；只读需求直接用 `hongdou_offline.py`。

端点可由 `ZOTERO_MCP_URL` 或 `HONGDOU_MCP_URL` 覆盖（前者优先）。

## 调用约定

所有工具经统一客户端调用：

```bash
python scripts/hongdou_mcp.py detect                          # 探测后端
python scripts/hongdou_mcp.py discover --category 检索       # 按类别列工具
python scripts/hongdou_mcp.py call <工具名> --arg key=value   # 调用任意工具
python scripts/hongdou_mcp.py quick "关键词" --limit 10       # 快速检索
python scripts/hongdou_mcp.py status                          # 服务状态
```

`--arg` 的值会尝试解析为 JSON 字面量（数字、布尔、数组、对象），失败则按字符串；复杂参数用 `--json '{"k":v}'`。完整参数 schema 见 `references/tools_full.json`，速查表见 `references/tools_cheatsheet.md`。**调用前先查速查表确认参数名，不要猜。**

## 核心工作流

### 1. 检索与读取

- 关键词检索：`hongdou_search_items`（query + limit）；字段组合用 `hongdou_advanced_search`；标签用 `hongdou_search_by_tag`；引用键用 `hongdou_search_by_citekey`。
- 语义检索：`hongdou_search_semantic`（按意义找文献，返回可回查证据；查询向量可能联网并消耗额度，用前告知用户）。
- 读单篇：`hongdou_get_item`（元数据+标签）；附件 `hongdou_get_attachments`；笔记 `hongdou_get_notes`；批注 `hongdou_get_annotations`。
- 分类浏览：`hongdou_get_collections` → `hongdou_get_collection_items`。
- 当前选中：用户说"这篇/选中的文献"时，用 `hongdou_get_ui_focus` 被动读取，不要操作窗口。

### 2. 写入与整理

写前确认 `writeEnabled`。**批量或删除操作先预览、后执行，并向用户报告条目数与影响范围。**

- 改条目：`hongdou_update_item`；批量标签 `hongdou_batch_update_tags`；分类增删 `hongdou_manage_collections`；移动 `hongdou_move_items`。
- 笔记：`hongdou_create_note` / `hongdou_update_note`，支持 Markdown。
- 查重合并：`hongdou_find_duplicates`（先预览）→ `hongdou_merge_duplicates`（确认后执行）；明确不是重复的用 `hongdou_mark_distinct_items`。
- 删除：`hongdou_delete_item` 移入回收站；永久删除默认关闭。
- 关联条目：`hongdou_add_item_relation` / `hongdou_remove_item_relation`（双向）。

### 3. 导入与导出

- 按标识导入：`hongdou_add_by_doi` / `hongdou_add_by_url` / `hongdou_add_by_isbn` / `hongdou_add_by_bibtex`。
- 在线检索：`hongdou_online_search_capabilities` 查渠道 → `hongdou_online_search_v2` 检索；返回 `awaiting_user` 时引导用户在红豆窗口完成登录，再用 `hongdou_online_search_task` 按 taskId 取结果，**不要重复发起检索**。
- 导出：`hongdou_export_to_bibtex`；参考文献表 `hongdou_format_bibliography`（用本机已装 CSL，先查 `hongdou_get_citation_styles`）。
- 被引次数：`hongdou_get_citation_counts`；仅 `status=ok` 时 count 可信（含真实的 0）。

### 4. PDF 与批注

- 读全文：`hongdou_read_pdf`（页码范围）或 `hongdou_get_document_text`（保留真实定位，支持一 PDF 多位置）。
- 文内检索：`hongdou_search_document_text` 只在指定 PDF 内找字面词；未命中不代表全文没有。
- 批注：`hongdou_get_annotations` / `hongdou_search_annotations` / `hongdou_create_annotation`（高亮、下划线、区域、便签）。
- 结构：`hongdou_get_pdf_outline` 取目录；`hongdou_extract_pdf_metadata` 取元数据。

### 5. 文献笔记整理（两遍法）

用户要求"整理文献/精读/生成文献笔记"时，按 `references/note_workflow.md` 执行：先识别综述 vs 研究论文，再走"摘要+引言快读 → 全文精读"，产出 7 段结构化笔记，并写回红豆笔记或导出 Markdown。模板见 `references/note_template.md`。

## 离线回退（MCP 不可用时）

红豆运行时独占 sqlite，直连会报 `database is locked`。用 `scripts/hongdou_offline.py` 复制主库 + WAL + SHM 到临时目录后只读查询，不碰原库：

```bash
python scripts/hongdou_offline.py locate            # 确认定位到哪个库
python scripts/hongdou_offline.py stats
python scripts/hongdou_offline.py search "关键词" --limit 20
python scripts/hongdou_offline.py collections
python scripts/hongdou_offline.py collection "分类名"
python scripts/hongdou_offline.py recent 20
python scripts/hongdou_offline.py detail <itemID>
python scripts/hongdou_offline.py notes <itemID>
python scripts/hongdou_offline.py tags --limit 30
python scripts/hongdou_offline.py export --format csv|ris
```

自动定位优先级：环境变量 `HONGDOU_DB` / `ZOTERO_DB` → 红豆 prefs.js 的 dataDir → Zotero prefs.js → `~/Zotero/zotero.sqlite`。此模式**只读**，且不覆盖在线检索、批注、同步等能力。原版 Zotero 需要读写时用 `zotero-cli`，见 `references/zotero_cli.md`。

## 故障排查

| 症状 | 原因 | 处理 |
|---|---|---|
| 连不上 18500 | 红豆未启动 / 原版 Zotero 无内置 MCP | 红豆：启动后重试；原版 Zotero：走 `references/zotero_cli.md` 或离线脚本 |
| `/api/*` 返回 403 Local API is not enabled | 本地 API 开关关闭 | 见下方开启步骤 |
| 数据库 locked | 红豆运行中 | 用离线回退脚本，勿直连 |
| 写入被拒 | writeEnabled=false 或需本地确认 | 查 status；提示用户在红豆窗口确认 |
| 在线检索 awaiting_user | 渠道需登录/验证 | 引导用户在红豆完成验证，再按 taskId 取结果 |
| 语义检索无结果 | 索引未建 | `hongdou_get_semantic_index_status` 查状态，`hongdou_manage_semantic_index` 建索引 |
| 导入后多出空分类（名为 `62` 或整条路径） | `hongdou_add_by_doi` 的 `collections` 只做**名称精确匹配**，找不到同名就**新建**，不解析路径也不接受 ID | 导入时**不要传 `collections`**；入库后用下方「归入分类」的可靠路径处理，再删掉误建的空分类 |
| 导入后多出「名为路径的重复分类」 | `hongdou_manage_collections` 也只做名称匹配，传路径会失败或误建 | 见下方「归入分类」 |
| `AMBIGUOUS_COLLECTION` | 多个分类重名（如两处「论文引用」） | MCP 无解（schema 不暴露 collectionID），改走本地 API 写 `collections` key |
| `manage_collections` 返回 success 但 `collectionsAdded:0` | 高风险操作需本机弹窗确认，未确认则空操作 | 提示用户在红豆窗口点确认，再复查 `collections` |

### 归入分类（可靠路径）

MCP 两个工具的分类参数都只认**分类名**，重名时无解，因此重名场景一律走本地 API：

1. 取持久 key：`POST /api/local/authorize`，body `{"appName":"WorkBuddy"}`，**请用户在弹窗选「始终允许」**（`remember:true` 才会持久；选「允许」是一次性 key，首次请求即被消费）。
2. 读条目版本号：`GET /api/users/0/items/<itemKey>` → `version`。
3. 写分类：`PATCH /api/users/0/items/<itemKey>`，body `{"collections":["<collectionKey>"]}`，**必须带** `If-Unmodified-Since-Version: <version>`，否则 428。
4. Header 需 `Zotero-API-Version: 3` + `Zotero-Server-ID: <从 /api/ 响应头取>` + `Zotero-API-Key: <key>`。

`collections` 是**覆盖**语义，不是追加。分类用 key（`hongdou_get_collections` 返回的 `key` 字段），不是数字 ID。

开启本地 API（仅在需要写或 API 访问时）：编辑 `%APPDATA%\Hongdou\红豆智能文献管理\Profiles\*\prefs.js`，加入 `user_pref("extensions.zotero.httpServer.localAPI.enabled", true);`。**必须先完全退出红豆再改**（退出时红豆会写回配置覆盖修改），改完重启验证 `hongdou_get_status` 的 `writeEnabled`。

## 资源

- `scripts/hongdou_mcp.py` — MCP 客户端（零依赖，detect/discover/call/quick/status/raw）
- `scripts/hongdou_offline.py` — 红豆/Zotero SQLite 副本只读桥接（10 个命令）
- `references/zotero_cli.md` — 原版 Zotero 读写接入（zotero-cli）
- `references/tools_full.json` — 红豆 88 个工具的完整 JSON Schema
- `references/tools_cheatsheet.md` — 工具速查（按类别，含关键参数）
- `references/note_workflow.md` — 文献笔记两遍法流程
- `references/note_template.md` — 7 段结构化笔记模板
- `references/installation.md` — 安装、环境适配与本地 API 开启步骤

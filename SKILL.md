---
name: hongdou-zotero-skill
display_name: 红豆 / Zotero 文献研究助手
display_name_en: Hongdou & Zotero Research Assistant
description: "管理红豆智能文献管理（Hongdou）或原版 Zotero 文献库：检索、读取、批量整理、PDF 批注、在线检索、导入导出、文献笔记整理与两遍法拆解。内置环境自检与无后端降级方案。当用户提到红豆、Zotero、文献库、我的文献、查文献、整理文献、导入 DOI、导出 BibTeX、生成参考文献、查重合并、读 PDF、做文献笔记时使用。触发词：红豆、Zotero、文献管理、查文献、整理文献库、导入文献、导出 bibtex、生成参考文献、文献笔记、精读论文。"
description_zh: "管理红豆智能文献管理（Hongdou）或原版 Zotero 文献库：检索、读取、批量整理、PDF 批注、在线检索、导入导出、文献笔记整理与两遍法拆解。内置环境自检与无后端降级方案。"
description_en: "Manage Hongdou or standard Zotero libraries: search, read, organize, annotate, import/export, and literature-note workflows, with built-in self-check and graceful no-backend fallback."
version: 1.2.0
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

- **红豆智能文献管理**（v1.3.7+）：内置 MCP Server，`http://127.0.0.1:18500/mcp`，88 个 `hongdou_*` 工具，原生支持读写。
- **原版 Zotero 7/8/10**：无内置 MCP。读用本地 HTTP API（23119）或 SQLite 副本；写用本地 API 或 `zotero-cli`（`references/zotero_cli.md`）。

工具名统一归一化：短名（`search_items`）、红豆名（`hongdou_search_items`）、Zotero 名（`zotero_search_items`）三者等价。

## 第一步：环境自检（每次会话必须先做，只跑一次）

```bash
python scripts/doctor.py --quiet     # 只回 mode，最省 token
python scripts/doctor.py --text      # 要看三通道细节时用
```

命令里的 `scripts/...` 是相对**本技能目录**的路径：先 `cd` 到技能目录，或用绝对路径调用。Windows 上 `python` 不可用时换 `py -3`，macOS/Linux 换 `python3`。

按 `mode` 决定后续动作，**不要跳过这一步**：

| mode | 含义 | 做什么 |
|---|---|---|
| `ONLINE` | MCP 可用 | 走 MCP，能力最全；写前查 `status` 的 `writeEnabled` |
| `API_ONLY` | 仅本地 HTTP API | 读用 `zotero_api.py`；写先 `authorize` 取 key |
| `OFFLINE` | 仅本地数据库可读 | 只读任务直接做（报数、列表、导出）；写任务需启动程序 |
| `DEGRADED` | 三通道全断 | **立即转 `references/degraded_mode.md` 交付**，禁止报任何真实条数 |

自检脚本永不抛 traceback，连不上时输出结构化 JSON 与 `nextSteps`，退出码 0。

## 通道阶梯（四层，都是"统一客户端"的一部分）

按顺序降级，**不允许用未经封装的 `curl`/`netstat`/`find` 自行摸索**——诊断由 `doctor.py` 负责，取数由下列脚本负责：

1. **MCP**（首选）`scripts/hongdou_mcp.py`
   ```bash
   python scripts/hongdou_mcp.py detect                          # 探测后端
   python scripts/hongdou_mcp.py discover --category 检索        # 按类别列工具
   python scripts/hongdou_mcp.py call <工具名> --arg key=value   # 调用任意工具
   python scripts/hongdou_mcp.py quick "关键词" --limit 10
   python scripts/hongdou_mcp.py status
   ```
   `--arg` 值按 JSON 字面量解析，复杂参数用 `--json '{"k":v}'`。参数名先查 `references/tools_cheatsheet.md`，**不要猜**。
2. **本地 HTTP API** `scripts/zotero_api.py`（MCP 挂了但程序在跑时）
   ```bash
   python scripts/zotero_api.py ping
   python scripts/zotero_api.py collections
   python scripts/zotero_api.py items --limit 20 --q 关键词
   python scripts/zotero_api.py authorize --save        # 写操作前取持久 key（弹窗选「始终允许」）
   python scripts/zotero_api.py patch ITEMKEY --json '{"collections":["COLLKEY"]}'
   ```
   写自动带 `If-Unmodified-Since-Version`（每次都重取 version），不会踩 428。
3. **离线 SQLite 副本** `scripts/hongdou_offline.py`（只读，见下节）
4. **DEGRADED 交付**（三条都断）→ `references/degraded_mode.md`

端点覆盖：`ZOTERO_MCP_URL`（MCP）、`ZOTERO_API_URL`（HTTP API）、`HONGDOU_DB` / `ZOTERO_DB`（数据库路径）。显式设置时**只探测该值**，不会静默回落到默认端口。

**工具清单不依赖 `discover`**：`references/tools_full.json`（88 个工具的完整 schema）与 `references/tools_cheatsheet.md`（按类别含关键参数）是静态副本，MCP 断线时照样能查到工具名和参数——不要在断线时靠猜或靠回忆拼参数。

## 输出与事实规则（硬性）

1. **未取数不等于 0**。任何数量、清单、分类名没取到时写「未取数」/「—（未取数）」，绝不写 `0`、`无`、`空`。
2. **不编造**条目、DOI、分类、条数、摘要内容。取不到就说取不到，并给可执行方案。
3. **报数必须来自本次调用**。用户问"多少篇"时，先真正取数再回答；取不到就说明原因和恢复路径。
4. **样式依据**：库可读时先 `hongdou_get_citation_styles`；不可读时用 `references/citation_styles.md` 的已核验 styleID，并注明来源。
5. **写操作先预览后执行**，报告条目数与影响范围；未执行必须写"未执行"及原因。

## 核心工作流

### 1. 检索与读取

- 关键词 `hongdou_search_items`；字段组合 `hongdou_advanced_search`；标签 `hongdou_search_by_tag`；引用键 `hongdou_search_by_citekey`。
- 语义检索 `hongdou_search_semantic`（可能联网消耗额度，用前告知）。
- 读单篇 `hongdou_get_item`；附件 `hongdou_get_attachments`；笔记 `hongdou_get_notes`；批注 `hongdou_get_annotations`。
- 分类浏览 `hongdou_get_collections` → `hongdou_get_collection_items`。
- 用户说"这篇/选中的文献"时用 `hongdou_get_ui_focus` 被动读取，不操作窗口。

### 2. 写入与整理

写前确认 `writeEnabled`；`localConfirmationRequired: true` 时操作会在红豆窗口弹确认，需提示用户。

- 改条目 `hongdou_update_item`；批量标签 `hongdou_batch_update_tags`；分类 `hongdou_manage_collections`；移动 `hongdou_move_items`。
- 笔记 `hongdou_create_note` / `hongdou_update_note`（支持 Markdown）。
- 查重 `hongdou_find_duplicates`（先预览）→ `hongdou_merge_duplicates`（确认后执行）；不是重复用 `hongdou_mark_distinct_items`。
- 删除 `hongdou_delete_item`（移入回收站）；永久删除默认关闭。
- 关联 `hongdou_add_item_relation` / `hongdou_remove_item_relation`（双向）。

### 3. 导入与导出

- 按标识导入：`hongdou_add_by_doi` / `add_by_url` / `add_by_isbn` / `add_by_bibtex`。
- 在线检索：`hongdou_online_search_capabilities` → `hongdou_online_search_v2`；返回 `awaiting_user` 时引导用户在红豆窗口完成登录，再用 `hongdou_online_search_task` 按 taskId 取结果，**不要重复发起**。
- 导出 `hongdou_export_to_bibtex`；参考文献表 `hongdou_format_bibliography`。
- 被引次数 `hongdou_get_citation_counts`，仅 `status=ok` 时 count 可信（含真实 0）。

### 4. PDF 与批注

- 全文 `hongdou_read_pdf`（页码范围）/ `hongdou_get_document_text`（保留定位）。
- 文内检索 `hongdou_search_document_text` 只找字面词；未命中不代表全文没有。
- 批注 `hongdou_get_annotations` / `search_annotations` / `create_annotation`；目录 `hongdou_get_pdf_outline`；元数据 `hongdou_extract_pdf_metadata`。

### 5. 文献笔记（两遍法）

用户要求"整理文献/精读/生成笔记"时按 `references/note_workflow.md`：判定综述 vs 研究论文 → "摘要+引言快读 → 全文精读" → 7 段结构化笔记 → 写回红豆或导出。模板 `references/note_template.md`。

## 离线回退（只读）

红豆运行时独占 sqlite，直连报 `database is locked`；脚本复制主库 + WAL + SHM 到临时目录后查询，不碰原库：

```bash
python scripts/hongdou_offline.py candidates          # 列出所有候选路径与存在性（诊断）
python scripts/hongdou_offline.py locate
python scripts/hongdou_offline.py stats               # totalItems + topCollections
python scripts/hongdou_offline.py collections
python scripts/hongdou_offline.py collection "分类名" --limit 50
python scripts/hongdou_offline.py search "关键词" --limit 20
python scripts/hongdou_offline.py recent 20
python scripts/hongdou_offline.py detail <itemID>
python scripts/hongdou_offline.py notes <itemID>
python scripts/hongdou_offline.py tags --limit 30
python scripts/hongdou_offline.py export --format csv|ris
```

自动定位：`HONGDOU_DB`/`ZOTERO_DB` → 红豆/Zotero prefs.js 的 dataDir（Windows/macOS/Linux 三平台）→ `~/Zotero` 等默认位置。找不到库时输出 `{"status":"NO_LIBRARY","searched":[...],"nextSteps":[...]}`，退出码 3，不抛 traceback。此模式只读，不覆盖在线检索、批注、同步。

## 故障排查

| 症状 | 原因 | 处理 |
|---|---|---|
| `mode=DEGRADED` | 三条通道全断 | 按 `references/degraded_mode.md` 交付四件套，数量写「未取数」 |
| 连不上 18500（拒绝连接） | 红豆未启动 / 原版 Zotero 无内置 MCP | 启动红豆后重跑 `doctor.py`；原版 Zotero 用 `zotero_api.py` |
| 连不上且返回 **502** | 请求被代理/网关接管，本地无服务 | 别重试同一端点；`doctor.py` 看三通道，改走本机其他通道 |
| `/api/*` 返回 403 Local API is not enabled | 本地 API 开关关闭 | 见下方开启步骤 |
| `AUTH_OR_VERSION` / 412 / 428 | key 缺失或版本已变 | `authorize --save` 取 key；`patch` 会自动重取 version，直接重跑 |
| 数据库 locked | 红豆运行中 | 用 `hongdou_offline.py`，勿直连 |
| 写入被拒 | `writeEnabled=false` 或需本地确认 | 查 `status`；提示用户在红豆窗口确认 |
| 在线检索 `awaiting_user` | 渠道需登录/验证 | 引导用户在红豆完成验证，再按 taskId 取结果 |
| 语义检索无结果 | 索引未建 | `hongdou_get_semantic_index_status` → `hongdou_manage_semantic_index` |
| 导入后多出空分类（名为 `62` 或整条路径） | `add_by_doi` 的 `collections` 只做名称精确匹配，找不到就新建 | 导入**不要传** `collections`；入库后用下方「归入分类」 |
| `AMBIGUOUS_COLLECTION` | 多个分类重名 | MCP 不暴露 collectionID，改走本地 API 写 `collections` |
| `manage_collections` 返回成功但 `collectionsAdded:0` | 高风险操作弹窗未确认 | 提示用户确认后复查 |

### 归入分类（可靠路径）

MCP 的分类参数只认**名称**，重名无解（如两处「论文引用」），重名场景一律走本地 API：

1. 取 key：`python scripts/zotero_api.py authorize --save`，弹窗选「始终允许」（选「允许」是一次性 key，首次请求即失效）。
2. 写分类：`python scripts/zotero_api.py patch <itemKey> --json '{"collections":["<collectionKey>"]}'`。
3. `collections` 是**覆盖**语义，传完整目标列表；用 collection `key`，不是数字 ID。

开启本地 API：编辑 `%APPDATA%\Hongdou\红豆智能文献管理\Profiles\*\prefs.js`（macOS 为 `~/Library/Application Support/Hongdou/Profiles/`），加入 `user_pref("extensions.zotero.httpServer.localAPI.enabled", true);`。**先完全退出红豆再改**（退出时会写回配置覆盖修改），改完重启用 `doctor.py` 验证。

## 资源

- `scripts/doctor.py` — 三通道自检与 mode 判定（12 项诊断，永不 traceback）
- `scripts/hongdou_mcp.py` — MCP 客户端（detect/discover/call/quick/status/raw）
- `scripts/zotero_api.py` — 本地 HTTP API 通道（读 + 带版本保护的写）
- `scripts/hongdou_offline.py` — SQLite 副本只读桥接（11 个命令，含 candidates 诊断）
- `references/degraded_mode.md` — **无后端交付协议**（四件套、数量口径、六类任务模板）
- `references/citation_styles.md` — 已核验 CSL styleID 表（含 3 个常见拼错坑）
- `references/zotero_cli.md` — 原版 Zotero 读写接入（zotero-cli）
- `references/tools_full.json` — 88 个工具的完整 JSON Schema
- `references/tools_cheatsheet.md` — 工具速查（按类别，含关键参数）
- `references/note_workflow.md` / `note_template.md` — 两遍法流程与 7 段模板
- `references/installation.md` — 安装、环境适配与本地 API 开启

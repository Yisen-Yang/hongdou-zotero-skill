# hongdou-zotero-skill

[![version](https://img.shields.io/badge/version-1.2.0-blue)](https://github.com/Yisen-Yang/hongdou-zotero-skill)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![python](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org/)
[![deps](https://img.shields.io/badge/dependencies-none-brightgreen)](scripts)

[English](README.md) | 中文

一个 [WorkBuddy](https://www.workbuddy.cn/) 技能，用于管理基于 Zotero 内核的文献库——同时支持**红豆智能文献管理**和**原版 Zotero**。它让 AI 助手完成检索、读取、整理、批注、导入导出，以及结构化的文献笔记工作流，全部通过一套零依赖的 Python 客户端实现。

## 两套后端，一个技能

| 文献库 | 后端 | 依赖 | 能力 |
|---|---|---|---|
| **红豆** v1.3.7+ | 内置 MCP，地址 `http://127.0.0.1:18500/mcp`，88 个 `hongdou_*` 工具 | 无（零依赖） | 完整读写、批注、中文学术检索、云同步 |
| **原版 Zotero** 7/8/10 | 只读 SQLite 快照桥接；写作用 `zotero-cli` | 只读：无。写入：需 `pip install zotero-mcp-server` | 始终可读可导出；通过 CLI 可读写 |

客户端自动探测后端并归一化工具名：`search_items`、`hongdou_search_items`、`zotero_search_items` 三种写法都会映射到当前端点实际支持的工具。

> 红豆的 MCP Server 是它自身的功能，原版 Zotero 没有内置 MCP。原版 Zotero 10+ 提供可读写的本地 API，`zotero-cli` 走的就是这条路径，详见 [`references/zotero_cli.md`](references/zotero_cli.md)。

## 功能

| 领域 | 能力 |
|---|---|
| 检索 | 关键词、字段组合查询、标签、引用键、语义检索、分类浏览 |
| 读取 | 元数据、附件、笔记、批注、PDF 全文（含页码定位）、PDF 目录 |
| 写入 | 编辑条目、批量标签、分类增删、移动条目、笔记、关联关系、移入回收站/删除 |
| 导入 | DOI、URL、ISBN、BibTeX、在线学术检索（知网、EPO 等）、PDF 识别 |
| 导出 | BibTeX、基于本机 CSL 样式的格式化参考文献、被引次数 |
| 整理 | 查找/合并重复项、标记非重复项、预览并应用元数据更新 |
| 笔记 | 两遍文献阅读法 + 7 段结构化笔记模板 |

## 安装

```bash
git clone https://github.com/Yisen-Yang/hongdou-zotero-skill.git
```

把仓库目录复制到以下任一技能目录，然后重启 WorkBuddy 会话：

- **用户级**：`~/.workbuddy/skills/hongdou-zotero-skill/`
- **项目级**：`<项目>/.workbuddy/skills/hongdou-zotero-skill/`

无需安装任何第三方 Python 包——脚本只用标准库，建议 Python 3.8+。

## 快速开始

```bash
# 第一步：环境自检，一条命令判定可用通道（ONLINE / API_ONLY / OFFLINE / DEGRADED）
python scripts/doctor.py --text

# 探测后端（红豆 vs 兼容 Zotero 的 MCP）
python scripts/hongdou_mcp.py detect

# 检查连接与写权限
python scripts/hongdou_mcp.py status

# 关键词检索
python scripts/hongdou_mcp.py quick "sarcopenia" --limit 10

# 按类别列出工具
python scripts/hongdou_mcp.py discover --category 检索

# 调用任意工具
python scripts/hongdou_mcp.py call hongdou_get_statistics
```

在 WorkBuddy 会话里直接用自然语言提问即可，例如"查一下我库里关于衰弱和骨折的文献"或"把肌少症分类导出成 BibTeX"。

## 配置

| 环境变量 | 默认值 | 用途 |
|---|---|---|
| `ZOTERO_MCP_URL` | `http://127.0.0.1:18500/mcp` | 覆盖 MCP 端点（优先） |
| `HONGDOU_MCP_URL` | — | 覆盖 MCP 端点（旧名） |
| `ZOTERO_API_URL` | 先试 `:18500`，再试 `:23119` | 覆盖本地 HTTP API 根地址 |
| `ZOTERO_API_KEY` | — | 本地 API key（也可 `authorize --save` 落到 `~/.zotero_api_key`） |
| `HONGDOU_DB` / `ZOTERO_DB` | 自动探测 | 覆盖离线只读模式的 SQLite 路径 |

数据库自动探测顺序：环境变量 → 红豆 `prefs.js` 的 dataDir → Zotero `prefs.js` 的 dataDir → `~/Zotero/zotero.sqlite`（Windows / macOS / Linux 三平台均尝试）。显式设置环境变量时只探测该值，不会静默回落到默认端口。

**开启写权限**——红豆默认关闭本地 API：

1. 完全退出红豆（确认无 `hongdou.exe` 残留——退出时红豆会写回配置，覆盖运行中做的修改）。
2. 在 `%APPDATA%\Hongdou\红豆智能文献管理\Profiles\*\prefs.js` 末尾追加：
   ```
   user_pref("extensions.zotero.httpServer.localAPI.enabled", true);
   ```
3. 重启红豆，通过 `hongdou_mcp.py status` 确认 `permissions.writeEnabled: true`。

详见 [`references/installation.md`](references/installation.md)。

## 离线回退

红豆运行时会独占 `zotero.sqlite`。`scripts/hongdou_offline.py` 把数据库连同 WAL/SHM 复制到临时目录后查询——只读，绝不触碰原库：

```bash
python scripts/hongdou_offline.py candidates      # 列出所有候选路径与存在性
python scripts/hongdou_offline.py locate
python scripts/hongdou_offline.py stats
python scripts/hongdou_offline.py search "fracture" --limit 20
python scripts/hongdou_offline.py export --format ris
```

## 本地 HTTP API（第二通道）

MCP 不可用但红豆/Zotero 仍在运行时，走本地 API。写操作自动重取 `version` 并带 `If-Unmodified-Since-Version`，不会踩 428：

```bash
python scripts/zotero_api.py ping
python scripts/zotero_api.py collections
python scripts/zotero_api.py items --limit 20 --q 关键词
python scripts/zotero_api.py authorize --save            # 取持久 key（弹窗选「始终允许」）
python scripts/zotero_api.py patch ITEMKEY --json '{"collections":["COLLKEY"]}'
```

## 机器上没有文献库时

如果本机没装红豆/Zotero，或装在别的用户目录、程序从未启动过，三条通道会同时失效。这个技能**不会抛 traceback，也不会拿 0 冒充数据**：

- `doctor.py` 返回 `mode=DEGRADED`，并给出下一步；
- 取数脚本输出 `{"status":"NO_LIBRARY","searched":[...],"nextSteps":[...]}`，退出码 3；
- 助手按 [`references/degraded_mode.md`](references/degraded_mode.md) 交付四件套：诊断 + 用户侧可执行命令 + 可直接用的结构（空表模板、完整调用参数、已核验 styleID）+ 恢复后的复跑清单。

数量一律写「未取数」，不写 `0`；未执行的写操作标「未执行」并给原因。

## 故障排查

| 症状 | 原因 | 处理 |
|---|---|---|
| `mode=DEGRADED` | 三条通道全断 | 按 `references/degraded_mode.md` 交付，数量写「未取数」 |
| 连不上 18500 端口 | 红豆未启动 / 原版 Zotero 无内置 MCP | 启动红豆，或改用本地 API / 离线桥接 / `zotero-cli` |
| 连不上且返回 `502` | 请求被代理或网关接管，本地无服务 | 不要重试同一端点；`doctor.py --text` 看三通道 |
| `403 Local API is not enabled` | 本地 API 开关关闭 | 按上面三步开启 |
| `412` / `428` | 条目版本已变 | `zotero_api.py patch` 会重取 version，直接重跑 |
| `database is locked` | 红豆正在运行 | 用离线桥接，勿直连 |
| 写入被拒 | `writeEnabled: false` 或等待本地确认 | 查 `status`；在红豆窗口点确认 |
| 语义检索无结果 | 索引未建 | 先 `hongdou_get_semantic_index_status`，再 `hongdou_manage_semantic_index` |

## 目录结构

- `SKILL.md` — 触发词、三态自检、通道阶梯、输出规则、故障排查
- `scripts/doctor.py` — 三通道自检与 mode 判定
- `scripts/hongdou_mcp.py` — 零依赖 MCP 客户端（`detect`/`discover`/`call`/`quick`/`status`/`raw`）
- `scripts/zotero_api.py` — 本地 HTTP API 通道（读 + 带版本保护的写）
- `scripts/hongdou_offline.py` — 红豆/Zotero SQLite 快照只读桥接（11 个命令）
- `references/degraded_mode.md` — 无后端交付协议（四件套 + 数量口径 + 六类任务模板）
- `references/citation_styles.md` — 已核验 CSL styleID 表
- `references/zotero_cli.md` — 原版 Zotero 通过 `zotero-cli` 读写
- `references/tools_full.json` — 红豆 88 个工具的完整 JSON Schema
- `references/tools_cheatsheet.md` — 按类别整理的工具速查表
- `references/note_workflow.md` / `note_template.md` — 两遍阅读法与 7 段笔记模板
- `references/installation.md` — 安装、环境适配、API 开启步骤

## 变更记录

### 1.2.0
- 新增 `doctor.py`：一条命令判定 `ONLINE` / `API_ONLY` / `OFFLINE` / `DEGRADED`，永不抛 traceback
- 新增 `zotero_api.py`：本地 HTTP API 通道，写自动带 `If-Unmodified-Since-Version`
- 新增 `references/degraded_mode.md`：三通道全断时的交付协议（诊断 + 命令 + 结构 + 复跑），数量口径禁止用 0 冒充
- 新增 `references/citation_styles.md`：25 个已核验 styleID，标注 3 个常见拼错坑
- 所有脚本改为结构化错误输出（`status` + `nextSteps` + 语义化退出码），不再打印 traceback
- 数据库定位支持 Windows / macOS / Linux，`prefs.js` 转义解析不再破坏中文路径
- 显式设置环境变量时只探测该端点，不再静默回落到默认端口

### 1.1.0
- 自动探测后端（红豆 MCP vs 兼容 Zotero 的 MCP）
- 工具名归一化：`hongdou_` / `zotero_` / 短名三种写法等价
- 离线 SQLite 桥接自动定位红豆与原版 Zotero 库
- 新增 `references/zotero_cli.md`，支持原版 Zotero 读写

### 1.0.0
- 首个版本：红豆 88 工具 MCP 服务的零依赖客户端
- 离线只读回退、文献笔记工作流、中英文文档

## 参与贡献

欢迎在 <https://github.com/Yisen-Yang/hongdou-zotero-skill> 提交 issue 和 PR。报告连接问题时请附上 `hongdou_mcp.py detect` 的输出，以及你的红豆/Zotero 版本号。

## 许可证

MIT。MCP Server 本身属于红豆（专有软件），本技能仅通过其公开的本地接口通信。

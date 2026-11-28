# 原版 Zotero 接入（zotero-cli）

原版 Zotero 7/8 **没有内置 MCP Server**。红豆的内置 MCP（`hongdou_*` 88 工具）是红豆自己的功能，原版 Zotero 用不了。因此本 skill 对原版 Zotero 提供两条路径：

| 需求 | 路径 |
|---|---|
| 只读检索、统计、导出 | `scripts/hongdou_offline.py`（零依赖，立即可用） |
| 读写、批注、PDF 定位、语义检索 | `zotero-cli`（需安装 `zotero-mcp-server`） |

## 第一步：探测

```bash
python scripts/hongdou_mcp.py detect
```

- 返回 `product: 红豆` → 走 SKILL.md 主流程，88 工具全可用。
- 连接失败 → 说明当前没有内置 MCP 端点，按本文档走 zotero-cli。

## 第二步：只读路径（零依赖）

```bash
python scripts/hongdou_offline.py locate     # 确认定位到哪个库
python scripts/hongdou_offline.py stats
python scripts/hongdou_offline.py search "关键词"
python scripts/hongdou_offline.py export --format ris
```

默认自动探测：环境变量 `HONGDOU_DB` / `ZOTERO_DB` → 红豆 prefs.js → Zotero prefs.js → `~/Zotero/zotero.sqlite`。

## 第三步：安装 zotero-cli（需要读写时）

```bash
python -m pip install zotero-mcp-server
zotero-cli config                          # 查看解析后的配置
```

> 国内网络若卡在官方源，可先试清华源；若官方源必须，耐心等或换网络。安装后所有命令加 `--json` 读输出。

## 第四步：连接模式

| 模式 | 条件 | 读 | 写 |
|---|---|---|---|
| Local | `ZOTERO_LOCAL=true`，sqlite 可读 | ✓ | ✗ |
| Local + write（Zotero 10+） | 本地 API 已开，运行 `zotero-mcp authorize-local` 并在弹窗点 Always Allow | ✓ | ✓ |
| Hybrid（旧版 Zotero） | Local + `ZOTERO_API_KEY` + `ZOTERO_LIBRARY_ID` | ✓ | ✓（走 Web API） |
| Web | `ZOTERO_API_KEY` + `ZOTERO_LIBRARY_ID` | ✓ | ✓ |

验证读访问：`zotero-cli --json get recent --limit 1`（`ok: true` 即通，空库也算）。

## 常用命令对照

| 能力 | 红豆 MCP | zotero-cli |
|---|---|---|
| 检索 | `hongdou_search_items` | `zotero-cli --json search "词" --limit 10` |
| 读元数据 | `hongdou_get_item` | `zotero-cli --json get metadata KEY` |
| 子项/附件 | `hongdou_get_attachments` | `zotero-cli --json get children KEY` |
| 最近条目 | `hongdou_list_items` | `zotero-cli --json get recent --limit N` |
| 加标签 | `hongdou_batch_update_tags` | `zotero-cli --json batch --item-keys K1,K2 --add-tags tag` |
| DOI 导入 | `hongdou_add_by_doi` | `zotero-cli --json add doi 10.xxxx -c "分类"` |
| PDF 定位 | `hongdou_search_document_text` | `zotero-cli --json read KEY --find "词"` |
| PDF 页面图 | `hongdou_read_pdf` | `zotero-cli --json read KEY --start-page 4 --format image` |
| 批注预览 | `hongdou_create_annotation` | `zotero-cli --json annotations batch --file plan.jsonl --dry-run` |
| 导出参考文献 | `hongdou_format_bibliography` | `zotero-cli --json export bibliography KEY` |

**条目 key 是通用货币**：几乎所有操作都是"先查 key，再对 key 操作"。

## 注意事项

- 空结果不能直接说"没有相关文献"，先确认读访问正常；语义检索还要确认索引已建（`zotero-cli db status`）。
- `"deleted": true` 的条目在回收站，不算在有效库里。
- 批注删除是永久性的，操作前必须确认。
- 库可能同步到 zotero.org，写入会传播到其他设备。
- 写被拒时报错会说明修复方式（`zotero-mcp authorize-local` 或 Web API 凭证），照做即可，不要循环重试授权弹窗。

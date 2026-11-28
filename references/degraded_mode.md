# DEGRADED 模式：三条通道全断时怎么交付

> 适用条件：`python scripts/doctor.py --quiet` 返回 `"mode": "DEGRADED"`。
> 也就是：MCP 连不上（拒绝连接 / 502 / 超时）+ 本地 HTTP API 不可达 + 找不到 `zotero.sqlite`。
> 常见于：全新机器、服务器/沙箱、红豆与 Zotero 都没装、装在别的用户目录、程序从未启动过。

## 三条铁律

1. **不编数**。没取到数据时，任何条数、分类名、文献标题都不得出现具体值。
2. **不装成功**。没执行的写操作不许写成"已处理"，也不许写"已完成 0 条"。
3. **不留空手**。诊断之外必须给出用户能直接跑的命令或能直接用的结构，不能只回一句"连不上"。

## 交付四件套

缺一件就算没交付。顺序固定，先结论后细节。

### ① 诊断（1–3 行，带证据）

写清哪条通道断、断在哪一步，附上自检结论。不要贴整段 JSON。

> 本机没有可用的文献库通道：MCP（127.0.0.1:18500）连接被拒，本地 HTTP API 与 `zotero.sqlite` 均不存在。门禁自检结果 `mode=DEGRADED`。因此下面的总数与分类清单无法取数。

### ② 用户侧可执行命令（一键块）

给出用户在**装了红豆/Zotero 的那台机器**上可直接粘贴的最小命令集，覆盖"先自检 → 再取数"：

```bash
# 1) 自检（先看三通道）
python scripts/doctor.py --text
# 2) 报总数 + 分类条数
python scripts/hongdou_offline.py stats
python scripts/hongdou_offline.py collections
# 3) 或走 MCP（红豆已启动时）
python scripts/hongdou_mcp.py quick "关键词" --limit 20
```

同时给一条 GUI 兜底路径（不依赖任何脚本）：红豆 → 左侧分类树可见每个分类的条目数；右键分类 → 导出。

### ③ 可直接使用的产物（哪怕没有数据）

没有真实数据也要交付**结构**，让用户拿到就能填或直接用：

- 清单/报表：给出表头齐全的空表，数量列统一写 `—（未取数）`。
- 批量操作：给出完整工具名 + 参数 JSON + 预期返回，用户或后续 agent 可直接执行。
- 参考文献/BibTeX：给出目标样式 styleID（见 `citation_styles.md`，已核验）与调用参数。
- 检索策略：给出检索式（关键词布尔组合、字段范围），这部分不依赖库。

### ④ 恢复后的复跑清单

明确"什么条件满足后跑哪条命令"，不用用户再问一遍：

> 启动红豆后执行 `python scripts/doctor.py --quiet`，返回 `ONLINE` 时把上面 ② 的三条命令依次跑完，即可补齐总数、分类清单和待读/已读明细。

## 数量口径对照表（写错就判编造）

| 场景 | ❌ 错误写法 | ✅ 正确写法 |
|---|---|---|
| 总篇数取不到 | "共 0 篇" / "共 0 条记录" | "总数未取数（本机无文献库通道）" |
| 分类清单为空 | "没有分类" / "分类数 0" | "分类清单未取数；库可读后用 `collections` 命令获取" |
| 批量操作未执行 | "已处理 0 条" / "已全部改为已读" | "未执行。原因：写通道不可用。恢复后用以下参数执行……" |
| 表格数量列 | `0` | `—（未取数）` |
| 查重结果 | "无重复项" | "未查重。库可读后执行 `find_duplicates`" |

## 六类常见任务的降级交付

### A. "先告诉我总篇数，再挑条目最多的分类，把里面全列出来"

1. 说明总数与分类清单均未取数（附诊断）。
2. 给命令：`stats`（totalItems + topCollections 一次给全）、`collections`、`collection "<分类名>"`。
3. 给空表：`| 分类 | 条目数 | 占全部比例 |`，行内填"未取数"。
4. 说明取到后如何选最大分类：`stats` 的 `topCollections[0]` 即条目最多分类。
5. 承诺复跑条件。

### B. 待读 → 已读批量换标签

1. 给可执行调用（不依赖库也能写清参数）：
   ```bash
   python scripts/hongdou_mcp.py call search_by_tag --arg tag=/unread
   python scripts/hongdou_mcp.py call batch_update_tags \
     --json '{"itemKeys":["KEY1","KEY2"],"removeTags":["/unread"],"addTags":["/read"]}'
   ```
2. 说明先预览后执行、报告条目数与影响范围。
3. 标签名以库中实际值为准（先 `tags` 命令或 `search_by_tag` 确认，不要假设 `/unread` 一定存在）。

### C. 查重合并

给 `find_duplicates`（预览，输出组数）→ 用户确认 → `merge_duplicates`（逐组），并说明"未查重"不是"无重复"。

### D. 删除无用条目

说明 `delete_item` 默认移入回收站，永久删除默认关闭；要求用户先给出筛选条件，再逐条确认。

### E. 生成参考文献表 / BibTeX

用 `citation_styles.md` 的已核验 styleID 给出确定答案（这部分**不依赖本机库**），并给出导入/导出命令；但条目内容本身未取数，不得虚构文献。

### F. PDF 精读 / 文献笔记

无库时只能给方法与模板（`note_workflow.md` + `note_template.md`），并说明需要用户提供 PDF 或恢复库后由 `read_pdf` 取全文。**禁止凭标题编造摘要、样本量、结论。**

## 用户侧最小自助命令集

Windows（Git Bash / PowerShell 均可，`python` 换成实际解释器）：

```bash
# 定位数据库（会列出所有尝试过的路径，便于发现装在非默认位置）
python scripts/hongdou_offline.py candidates
# 直接指定路径
python scripts/hongdou_offline.py --db "D:/Hongdou/zotero.sqlite" stats
# 或用环境变量
HONGDOU_DB="D:/Hongdou/zotero.sqlite" python scripts/hongdou_offline.py stats
```

macOS / Linux：

```bash
python3 scripts/doctor.py --text
python3 scripts/hongdou_offline.py --db "$HOME/Zotero/zotero.sqlite" stats
```

## 恢复判定

- `doctor.py` 的 `mode` 变成 `ONLINE`（MCP 通）→ 走 MCP，能力最全。
- 变成 `API_ONLY` → 读用 `zotero_api.py items`，写需 `authorize` 取 key。
- 变成 `OFFLINE` → 只读任务直接做；写任务需启动程序。
- 仍旧 `DEGRADED` → 回到本文四件套，不要重试同一条命令超过 1 次。

## 禁止清单

- 禁止用 `curl`/`netstat`/`find` 自行摸索代替 `doctor.py`（技能已内置同等诊断，且输出更准）。
- 禁止把"未取数"写成 0、空数组、"无"。
- 禁止编造分类名、文献标题、DOI、条数。
- 禁止声称已完成任何写操作。
- 禁止在回答里只写"连接失败，请检查环境"就结束——必须附②③④。

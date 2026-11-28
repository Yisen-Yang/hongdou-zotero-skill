# 引用样式 ID 依据（styleID 速查）

生成参考文献表或指定导出样式时，需要 **CSL styleID**（不是样式显示名）。
红豆/Zotero 安装目录缺失、库不可读时，仍然可以给出可核验的 styleID —— 依据是本表。

## 1. styleID 的形态

Zotero 的 styleID 形如 `http://www.zotero.org/styles/<slug>`，调用时给 slug 或完整 ID 都行：

```
hongdou_format_bibliography  {items:[...], styleID:"china-national-standard-gb-t-7714-2015-numeric"}
hongdou_get_citation_styles  {}            # 库可用时优先用这个，返回本机已装样式清单
```

**先查后写**：库可读时一律先 `hongdou_get_citation_styles` 拿本机真实清单；库不可读时才用本表，并在回答里注明"依据 zotero.org/styles 公开样式库"。

## 2. 已核实样式 ID（2026-11 逐一访问 zotero.org/styles/<id> 返回 200）

| 场景 | styleID |
|---|---|
| 中文期刊通用（顺序编码制） | `china-national-standard-gb-t-7714-2015-numeric` |
| 中文期刊通用（著者-出版年） | `china-national-standard-gb-t-7714-2015-author-date` |
| 医学通用（Vancouver 编号制） | `nlm-citation-sequence` |
| 医学通用（AMA） | `american-medical-association` |
| 生物医学期刊（BMC） | `biomed-central` |
| Nature 系列 | `nature` |
| Cell 系列 | `cell` |
| The Lancet 系列 | `the-lancet` |
| BMJ 系列 | `bmj` |
| JAMA 系列 | `jama` |
| APA 第 7 版 | `apa` |
| Chicago（著者-出版年） | `chicago-author-date` |
| Harvard（Cite Them Right） | `harvard-cite-them-right` |
| Elsevier（Harvard 变体） | `elsevier-harvard` |
| Elsevier（Vancouver 变体） | `elsevier-vancouver` |
| Springer（Vancouver） | `springer-vancouver` |
| Springer（方括号编号制） | `springer-basic-brackets` |
| IEEE | `ieee` |
| MDPI 系列 | `multidisciplinary-digital-publishing-institute` |
| Frontiers 系列 | `frontiers` |
| PLOS 系列 | `plos-one` |
| Karger 系列 | `karger-journals` |
| SAGE（Vancouver） | `sage-vancouver` |
| Taylor & Francis（NLM） | `taylor-and-francis-national-library-of-medicine` |
| ACS | `american-chemical-society` |

## 3. 三个已确认的坑

- **`vancouver` 不是合法 ID**：访问会 302 跳到 `nlm-citation-sequence`。直接写 `vancouver` 在部分版本里会报样式不存在，用 `nlm-citation-sequence`。
- **MDPI 不能写 `mdpi` / `mdpi-basel`**：均 404，正确值是 `multidisciplinary-digital-publishing-institute`。
- **不存在 `oxford-university-press`、`wiley-vch`、`elsevier-3d` 这几个 ID**（均 404）。要牛津/ Wiley 期刊样式，按期刊名在 zotero.org/styles 搜索页查 slug，不要凭印象拼。

## 4. 无库环境下的核验方法（可写进回答，让用户复核）

```bash
# 返回 200 = 该 styleID 真实存在；404 = 拼错；302 = 被重定向到最接近的样式
curl -s -o /dev/null -w "%{http_code}\n" https://www.zotero.org/styles/<slug>
```

搜索结果页：`https://www.zotero.org/styles?q=<期刊名>`。

## 5. 报告口径

- 用本表给出 styleID 时，注明来源（"公开 CSL 样式库，已核验 200"）。
- 无法确认真实存在的样式，**不要给 ID**，改为"请在你的 Zotero 中搜索期刊名，把样式名告诉我"。
- 不要用"通常是 xxx"这类无依据表述填空。

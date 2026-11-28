# 文献笔记两遍法工作流

把红豆库里的一篇文献转成结构化精读笔记。核心是"先判断类型 → 快读 → 精读 → 输出"，不依赖第三方插件。

## Step 1 — 定位与类型识别

1. 用户说"这篇/选中的"：用 `hongdou_get_ui_focus` 被动读取当前标签页；否则用 `hongdou_search_items` 定位。
2. `hongdou_get_item` 读完整元数据，`hongdou_get_attachments` 找 PDF。
3. 判断综述 vs 研究论文（命中即停）：
   - 条目类型/ publicationType 字段含 review
   - 标题关键词：review、survey、progress、advances、perspective、state of art、meta-analysis
   - 期刊：Annual Review、Nature Reviews、Progress in … 系列
   - 篇幅 ≥ 30 页且参考文献过百 → 综述；3 页内的 Commentary/Perspective → 评述

## Step 2 — 快读（摘要 + 引言）

读 `abstract` 与引言，产出四要素：

- 一句话概括（这篇到底做了什么）
- 研究问题（要解决什么）
- 核心贡献/结论（一句话）
- 类型确认（综述 / 研究论文 / 评述）

摘要缺失时，用 `hongdou_read_pdf` 读首页抽取 Abstract 段；中文摘要由模型翻译，写进笔记，**不写回数据库**避免乱码。

## Step 3 — 精读（全文 + 定位）

1. `hongdou_get_document_text` 分页读正文，保留页码与位置，关键结论必须能回查到页。
2. 判断是否补充材料（SI）：开头出现 Supporting/Supplementary Information 即为 SI，按 SI 处理并标注"主文待补充"，不套正文结构。
3. `hongdou_get_annotations` 读用户已有批注，原样整合进对应章节，不丢已有思考。
4. `hongdou_get_pdf_outline` 取目录辅助理解结构。

## Step 4 — 输出 7 段结构化笔记

研究论文按 7 段：研究背景 → 研究问题 → 方法与代表性课题组 → 核心结论 → 创新点 → 优点与局限 → 未来方向。

综述映射为：领域全景 → 核心概念框架 → 分类体系/方法论 → 关键进展脉络 → 对读者的启示 → 覆盖盲区 → 未来挑战。

模板见 `note_template.md`。笔记用中文书写，术语保留英文原词。

## Step 5 — 写回或导出

- 写回红豆：用 `hongdou_create_note`（新笔记）或 `hongdou_update_note`（更新已有），支持 Markdown。
- 导出 Markdown：写入用户指定目录，文件名建议 `第一作者姓氏小写+年份`（如 `chen2022`），同年同姓加 a/b/c。
- 双链：若同时维护 Obsidian vault，用 `[[citekey]]` 互链并更新索引页；citekey 从 BetterBibTeX 字段或 Extra 中的 Citation Key 取，可用 `hongdou_search_by_citekey` 反查。

## 质量检查清单

- [ ] 一句话概括准确，不是标题复述
- [ ] 每个核心结论有 PDF 页码可回查
- [ ] 用户已有批注已整合，未被覆盖
- [ ] 综述/研究论文类型判断正确，7 段映射无误
- [ ] SI 已标注，未当正文拆解
- [ ] 中文摘要为翻译，未写回数据库

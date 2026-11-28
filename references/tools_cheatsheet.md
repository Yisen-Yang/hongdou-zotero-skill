# 红豆 MCP 工具速查（88 个）

完整机器可读 schema 见 `references/tools_full.json`。调用方式：`python scripts/hongdou_mcp.py call <工具名> --arg key=value`。

## 检索

| 工具 | 说明 | 关键参数 |
|---|---|---|
| `hongdou_search_items` | 在文献库中搜索条目，支持标题、作者、年份、标签等多种条件 | libraryID, itemIDs, query, conditions, limit, cursor |
| `hongdou_advanced_search` | 使用多个条件进行高级搜索，支持标题、作者、年份、DOI、标签等字段的组合查询 | title, creator, year, yearFrom, yearTo, doi |
| `hongdou_search_by_tag` | 按标签搜索文献，支持包含和排除逻辑。可以组合多个标签进行 AND 或 OR 搜索。 | tags, anyTags, excludeTags, itemType, limit, cursor |
| `hongdou_search_by_citekey` | 通过 BetterBibTeX 引用键或 Extra 字段中的 Citation Key 搜索文献 | citekey |
| `hongdou_list_items` | 无关键词分页浏览指定库或分类，按本地 ID 稳定排序 | libraryID, collectionID, itemType, includeChildren, itemIDs, limit |
| `hongdou_search_semantic` | 语义/Best Match 检索，返回可回查的原文证据；查询向量可能联网并消耗额度 | query, libraryID, parentItemID, mode, includeText, limit |
| `hongdou_get_collection_items` | 获取指定分类中的所有条目 | collectionID, libraryID, parentID, collectionName, recursive, limit |
| `hongdou_search_collections` | 按名称搜索文献分类 | libraryID, query, exactMatch, limit, cursor |

## 读取

| 工具 | 说明 | 关键参数 |
|---|---|---|
| `hongdou_get_item` | 获取指定文献的完整信息，包括元数据、标签、笔记等 | includeEmptyFields, includeRetractionStatus, itemID |
| `hongdou_get_attachments` | 获取文献的所有附件（PDF、网页快照等） | itemID, limit, cursor |
| `hongdou_get_notes` | 获取文献的所有笔记 | itemID, limit, cursor |
| `hongdou_get_annotations` | 获取文献的所有 PDF 注释，包括高亮、评论、下划线等。支持按附件 ID 或条目 ID 查询。 | itemID, attachmentID, includeImages |
| `hongdou_get_statistics` | 获取文献库的统计信息，包括文献数量、类型分布、标签统计等 |  |
| `hongdou_get_collections` | 获取文献库的分类结构 | recursive |
| `hongdou_get_item_related` | 获取文献条目的所有关联条目（related items） | itemID, limit, cursor |
| `hongdou_get_pdf_outline` | 提取 PDF 文件的目录结构（Table of Contents），包括章节标题和页码 | attachmentID |

## 全文

| 工具 | 说明 | 关键参数 |
|---|---|---|
| `hongdou_read_pdf` | 提取 PDF 文件的文本内容，支持指定页码范围或最大页数 | attachmentID, maxPages |
| `hongdou_get_document_text` | 分页读取原文与真实定位。PDF evidence 视图保留页边表头和可还原的表格行列位置；positions 可一次读取同一 PDF 的多个位置。PDF 页码从 | attachmentID, mode, view, startCharacter, startPage, maxPages |
| `hongdou_search_document_text` | 只在指定 PDF 附件内查找原文字面关键词（大小写不敏感，多个词为 OR）。返回有定位的有限片段及邻近读取位置；未命中不证明全文没有相关事实。不会搜索文献库或外 | attachmentID, queries, startPage, maxPages, maxResults, maxCharacters |
| `hongdou_extract_pdf_metadata` | 提取 PDF 文件的元数据，包括页数、标题、作者、创建日期等信息 | attachmentID |

## 写入

| 工具 | 说明 | 关键参数 |
|---|---|---|
| `hongdou_create_note` | 为文献添加笔记，或在文献库/分类中创建独立研究笔记（支持 Markdown 格式） | itemID, libraryID, collectionID, content, tags, requestId |
| `hongdou_update_note` | 修改现有笔记的内容 | expectedDateModified, expectedContentHash, noteID, content, requestId |
| `hongdou_update_item` | 更新文献条目的元数据，包括标题、摘要、标签、作者等字段 | expectedDateModified, fields, creators, itemID, title, abstractNote |
| `hongdou_create_collection` | 创建新的文献分类（文件夹）。支持创建子分类。 | libraryID, name, parentName, parentID, requestId |
| `hongdou_delete_collection` | 删除文献分类。注意：分类中的条目不会被删除，只是从分类中移除。 | collectionID, libraryID, parentID, collectionName, deleteSubcollections, requestId |
| `hongdou_manage_collections` | 批量添加或移除条目到分类中 | itemIDs, addToCollections, removeFromCollections, requestId, confirmationToken |
| `hongdou_move_items` | 移动到分类，仅移除指定来源分类，保留其他分类并记录撤销 | itemIDs, sourceCollectionID, targetCollectionID, confirmationToken |
| `hongdou_batch_update_tags` | 批量添加、移除或替换多个条目的标签 | itemIDs, addTags, removeTags, replaceTags, requestId, confirmationToken |
| `hongdou_delete_item` | 删除文献条目（放入回收站） | itemID, permanent, requestId, confirmationToken |
| `hongdou_add_item_relation` | 在两个文献条目之间创建关联关系（双向） | itemID, relatedItemID, bidirectional, requestId |
| `hongdou_remove_item_relation` | 删除两个文献条目之间的关联关系 | itemID, relatedItemID, bidirectional, requestId |

## 导入

| 工具 | 说明 | 关键参数 |
|---|---|---|
| `hongdou_add_by_doi` | 通过 DOI 自动导入文献，包括元数据获取和开放获取 PDF 下载。支持多个 DOI 同时导入。 | doi, dois, collections, tags, attachPDF, requestId |
| `hongdou_add_by_url` | 通过 URL 导入网页文章或文献，自动识别元数据并将网页保存为 PDF | url, collections, tags, requestId |
| `hongdou_add_by_isbn` | 通过 ISBN 导入图书信息 | isbn, collections, tags, requestId |
| `hongdou_add_by_bibtex` | 通过 BibTeX 格式批量导入文献条目。支持 BibTeX 字符串或文件路径。 | bibtex, filePath, collections, tags, requestId |
| `hongdou_import_item` | 将在线搜索结果或元数据导入到文献库 | metadata, recordIds, sourceRecords, searchBatches, collectionID, tags |
| `hongdou_import_file` | 按分析结果导入文件，返回可查询/取消的任务，文件变化时拒绝执行 | analysisID, libraryID, collectionID, importAttachments, importNotes, importFolders |
| `hongdou_analyze_import` | 分析 mcp-files 目录中的 RIS、EndNote ENL/ENLX/文本或 BibTeX，不保存文献 | filePath, format |
| `hongdou_add_attachment` | 从 mcp-files 目录复制或链接附件，不移动源文件 | filePath, parentItemID, libraryID, collectionID, mode |

## 导出

| 工具 | 说明 | 关键参数 |
|---|---|---|
| `hongdou_export_to_bibtex` | 将文献条目导出为 BibTeX 格式 | itemIDs, collectionID, useBetterBibTeX, exportToFile, filePath, requestId |
| `hongdou_format_bibliography` | 用红豆现有 CSL 引擎为 1–100 篇本地文献生成参考文献表，返回 text 或 html。省略 styleID 时沿用详情面板默认样式；显式指定的样式必须 | itemIDs, styleID, locale, format |
| `hongdou_get_citation_styles` | 查询本机已安装且可见的 CSL 引用样式。可按名称或样式 ID 搜索，返回是否支持参考文献表、默认样式及语言；不下载或修改样式。支持 limit/cursor  | query, hasBibliography, limit, cursor |

## 整理

| 工具 | 说明 | 关键参数 |
|---|---|---|
| `hongdou_find_duplicates` | 根据标识符、标题、作者和出版信息识别重复文献，与侧栏共用判重规则，可包含待确认候选 | searchBy, includeReview, minGroupSize, limit, cursor |
| `hongdou_merge_duplicates` | 合并重复的文献条目。保留主条目，将其他条目的附件、笔记、标签合并到主条目，然后删除重复项。 | masterItemID, duplicateItemIDs, dryRun, requestId, confirmationToken |
| `hongdou_mark_distinct_items` | 标记或撤销指定文献对的“不是重复项”，不清空整库排除记录 | itemIDs, distinct |
| `hongdou_preview_metadata_update` | 联网生成仅补空字段和缺失作者的元数据计划，不修改文献 | itemIDs |
| `hongdou_apply_metadata_update` | 应用已审阅的服务端元数据计划；并发变更会拒绝应用 | planIDs, confirmationToken |

## 在线

| 工具 | 说明 | 关键参数 |
|---|---|---|
| `hongdou_online_search_v2` | 使用 QueryIntent 检索一个或多个渠道，返回逐渠道计划、完整记录和错误。status 为 awaiting_user 时，请引导用户在红豆窗口中完成登 | intent |
| `hongdou_online_search_capabilities` | 获取在线检索渠道、路由、字段、过滤器、排序、资源类型和分页能力的稳定 ID。 | providers |
| `hongdou_online_search_continue` | 使用 continuation 继续指定渠道的分页。需要用户登录或验证时，按返回的 taskId 和 nextTool 获取恢复后的该页结果；taskId 不是 | continuation |
| `hongdou_online_search_task` | 按 taskId 查询或取消在线检索任务。action=status 读取当前进度或保留的结果，不重复执行检索。等待用户时，请引导用户在红豆完成登录或验证，遵循 | taskId, action |
| `hongdou_fetch_metadata` | 按标识符查询文献元数据。status 为 awaiting_user 时，请引导用户在红豆窗口中完成登录或验证，再通过 hongdou_online_searc | identifier, identifierType |
| `hongdou_get_citation_counts` | 查询本地文献的学术被引次数，支持 1–20 个条目。返回来源、来源链接和查询时间；仅 status=ok 时有 count（包括真实的 0）。未找到、元数据不足 | itemIDs, force |
| `hongdou_get_provider_status` | 发现渠道就绪与会话状态；默认仅本地标记，verify 才调用渠道账号校验 | providers, verify |

## 系统

| 工具 | 说明 | 关键参数 |
|---|---|---|
| `hongdou_get_status` | 读取 MCP 服务状态、已注册工具名、读写权限、队列、文献库和本地登录标记。用于会话开始时发现实际可用能力；登录标记不代表远端会话已经验证。不刷新凭据，不返回令 |  |
| `hongdou_get_system_info` | 获取 Hongdou 系统信息，包括版本、平台、内存使用等 |  |
| `hongdou_get_user_info` | 获取当前用户信息，包括用户名、用户 ID、账户类型等 |  |
| `hongdou_get_data_directory` | 获取 Hongdou 数据目录信息，包括路径、大小、文件数量等 |  |
| `hongdou_get_sync_status` | 获取云同步状态，包括最后同步时间、同步进度、错误信息等 |  |
| `hongdou_trigger_sync` | 手动触发云同步 | libraries, requestId, confirmationToken |
| `hongdou_get_task` | 读取通用长任务状态、进度和分页结果 | taskId, limit, cursor |
| `hongdou_cancel_task` | 取消通用长任务的后续处理，已保存的数据保留 | taskId |
| `hongdou_get_ui_focus` | 被动读取最近主窗口当前标签页及选中文献，供“当前这篇”或“选中的文献”使用。阅读器标签页返回父文献；libraryIDs/collections 是左侧文献库树 | limit |

## 其他

- `hongdou_online_search`: 检索一个学术渠道。新调用优先使用渠道能力与 V2 检索工具。status 为 awaiting_user 时，请告知用户在红豆窗口中完成登录或验证，再用 taskId 调用 hongdou_onlin
- `hongdou_patent_publication`: 查看 USPTO 申请案卷的公开和授权版本；指定版本后返回可供 hongdou_import_item 导入的 SourceRecord。不会直接导入。
- `hongdou_get_user_preferences`: 获取用户偏好设置
- `hongdou_set_user_preference`: 设置用户偏好（仅限安全的设置项）
- `hongdou_get_sync_conflicts`: 获取同步冲突列表
- `hongdou_search_annotations`: 在所有 PDF 注释和评论中搜索关键词
- `hongdou_create_annotation`: 在 PDF 附件上创建新的高亮注释
- `hongdou_list_item_types`: 发现本地文献类型；笔记、附件和批注使用各自专用写入接口
- `hongdou_get_item_type_fields`: 发现文献类型的字段与作者角色，字段不受面板隐藏状态影响
- `hongdou_get_semantic_index_status`: 读取本地语义索引状态，不自动启用或上传文献
- `hongdou_manage_semantic_index`: 显式管理语义索引，预览启用、上传、清空或重建的影响后启动任务
- `hongdou_recognize_documents`: 识别顶层 PDF/EPUB，创建父文献并重新挂载附件，返回任务
- `hongdou_import_pdf_annotations`: 导入 PDF 内嵌批注（含 NoteExpress），复用原生去重与真实位置，返回任务
- `hongdou_open_provider_session`: 显式打开渠道原生登录/续期界面，返回任务；close 关闭隔离渠道会话
- `hongdou_fetch_patent_document`: 为已入库专利补取 PDF/XML/阅读副本，验证公开版本并保存附件，返回任务
- `hongdou_get_account_status`: 区分资料库、UC 会话和 CARSI 状态；默认只读本地，verify 才联网
- `hongdou_open_account_settings`: 打开原生账号、CARSI 或权益设置，由用户在红豆完成交互
- `hongdou_get_entitlements`: 读取权益与额度摘要，未知额度为 null；refresh 才联网刷新
- `hongdou_get_service_status`: 检查 embedding、检索、朗读和写作的本地配置，不调用生成或消耗试听额度
- `hongdou_get_obsidian_status`: 读取 Obsidian provider、插件版本和登记 vault 摘要，不发放配对凭据
- `hongdou_prepare_obsidian_connection`: 打开原生配对设置，模型只接收连接编号，不接收密钥或授权口令
- `hongdou_update_obsidian_plugin`: 更新登记 vault 中的受管插件，校验内置包并在失败时回滚
- `hongdou_get_livesync_status`: 独立 LiveSync 状态与空间摘要，与文献库同步分别报告；refresh 才联网
- `hongdou_list_livesync_devices`: 分页列出独立 LiveSync 设备，不返回设备凭据
- `hongdou_revoke_livesync_device`: 撤销当前账号下指定独立 LiveSync 设备，预览设备归属及断连影响
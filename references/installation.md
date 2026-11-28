# 安装与环境适配

## 支持的库

| 库 | 只读 | 读写 | 依赖 |
|---|---|---|---|
| 红豆智能文献管理 v1.3.7+ | 内置 MCP 或离线脚本 | 内置 MCP（需开本地 API） | 无 |
| 原版 Zotero 7/8/10 | 离线脚本 | zotero-cli（Zotero 10+ 本地 API 授权，或 Web API） | 读写需 `pip install zotero-mcp-server` |

先用 `python scripts/hongdou_mcp.py detect` 判断当前后端。原版 Zotero 的完整接入见 `zotero_cli.md`。

## 安装

将本 skill 目录放到以下任一位置：

- 用户级：`~/.workbuddy/skills/hongdou-zotero-skill/`（所有项目可用）
- 项目级：`<项目>/.workbuddy/skills/hongdou-zotero-skill/`（仅该项目）

重启 WorkBuddy 会话后生效。脚本只用 Python 标准库，无需 pip 安装依赖。

## 环境探测（首次使用必做）

1. 确认红豆已启动，托盘/任务管理器有 `hongdou.exe`。
2. 运行 `python scripts/hongdou_mcp.py status`。
3. 若报连接失败，依次确认：
   - 红豆版本 ≥ 1.3.7（内置 MCP Server）
   - 设置 → 高级 → 允许其他应用通信（对应 `extensions.zotero.httpServer.enabled`，红豆默认 true）
   - 端口：默认 18500；若改过，用环境变量 `HONGDOU_MCP_URL` 覆盖
4. 检查 `permissions.writeEnabled`；若为 false，按 SKILL.md「故障排查」开启本地 API。

## 不同机器适配

- 文献库数据目录：读 `prefs.js` 的 `extensions.zotero.dataDir`；离线脚本自动探测（环境变量 → 红豆 prefs → Zotero prefs → `~/Zotero`），**不要硬编码路径**。
- MCP 端点：`ZOTERO_MCP_URL`（优先）或 `HONGDOU_MCP_URL` 覆盖，默认 `http://127.0.0.1:18500/mcp`。
- 工具名：支持 `search_items` / `hongdou_search_items` / `zotero_search_items` 三种写法，脚本自动归一化。
- profile 路径：`%APPDATA%\Hongdou\红豆智能文献管理\Profiles\*\prefs.js`（目录中文名在 Git Bash 下显示为乱码，属正常编码问题，用通配符定位）。
- 工具数量：不同红豆版本工具数可能不是 88，以 `discover` 实际结果为准；重新生成 schema：`python scripts/hongdou_mcp.py discover --all > references/tools_full.json`。

## 开启本地 API（写权限）

1. **完全退出红豆**（任务管理器确认无 `hongdou.exe`；退出时红豆会写回 prefs 覆盖修改）。
2. 编辑 `prefs.js` 追加：
   ```
   user_pref("extensions.zotero.httpServer.localAPI.enabled", true);
   ```
3. 重启红豆，运行 `python scripts/hongdou_mcp.py status` 确认 `writeEnabled: true`。
4. 写入时若红豆弹确认框，需用户在窗口点确认（`localConfirmationRequired: true`）。

## 已知限制

- 永久删除默认关闭（`permanentDeleteEnabled: false`），删除走回收站。
- 语义检索索引可能需联网并消耗额度。
- 在线检索渠道（知网等）需用户在红豆内登录，skill 不能代登录。
- 离线脚本为只读，且不覆盖批注/同步/在线检索能力。

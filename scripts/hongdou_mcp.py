#!/usr/bin/env python3
"""文献管理 MCP 客户端（零第三方依赖，兼容红豆与原版 Zotero）。

后端自动探测：
  1. 红豆内置 MCP —— http://127.0.0.1:18500/mcp，工具前缀 hongdou_（88 个）
  2. 其他兼容 MCP 端点（工具前缀 zotero_）—— 用 Zotero_MCP_URL 指定
  3. 原版 Zotero 无内置 MCP，改用 zotero-cli，见 references/zotero_cli.md

工具名可写短名（search_items）、红豆名（hongdou_search_items）或
zotero 名（zotero_search_items），脚本按实际端点的工具表自动归一化。

用法：
  python hongdou_mcp.py detect                       # 探测后端与工具前缀
  python hongdou_mcp.py discover [--category 检索]
  python hongdou_mcp.py call <工具名> [--arg key=value ...] [--json '{"k":v}']
  python hongdou_mcp.py quick <关键词> [--limit N]
  python hongdou_mcp.py status
  python hongdou_mcp.py raw <JSON-RPC 请求体>

失败约定：后端连不上（含 502/超时/端口没开）不打印 traceback，改为输出
  {"status":"BACKEND_UNAVAILABLE", "endpoint":..., "nextSteps":[...]} 并以退出码 2 结束；
其他异常输出 {"status":"ERROR",...} 退出码 1。加 --debug（或 HONGDOU_DEBUG=1）才看堆栈。

环境变量（按优先级）：
  ZOTERO_MCP_URL    覆盖 MCP 端点（通用名）
  HONGDOU_MCP_URL   覆盖 MCP 端点（红豆专用名，兼容旧用法）
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_URL = "http://127.0.0.1:18500/mcp"
EXIT_ERROR = 1
EXIT_BACKEND_UNAVAILABLE = 2


class BackendUnavailable(RuntimeError):
    """后端不可用（连接失败、502、超时）。携带端点与 HTTP 状态便于诊断。"""

    def __init__(self, url, reason, http_status=None):
        self.url = url
        self.reason = reason
        self.http_status = http_status
        super().__init__(reason)
# 类别表用短名（不含前缀），运行时按端点实际前缀拼接
TOOL_CATEGORIES = {
    "检索": ["search_items", "advanced_search", "search_by_tag", "search_by_citekey",
             "list_items", "search_semantic", "get_collection_items", "search_collections"],
    "读取": ["get_item", "get_item_metadata", "get_attachments", "get_item_children",
             "get_notes", "get_annotations", "get_statistics", "get_collections",
             "get_item_related", "get_pdf_outline"],
    "全文": ["read_pdf", "read_pdf_pages", "get_document_text", "search_document_text",
             "extract_pdf_metadata", "get_page_layout"],
    "写入": ["create_note", "manage_note", "update_note", "update_item",
             "create_collection", "delete_collection", "manage_collections",
             "move_items", "batch_update_tags", "delete_item", "set_item_collections",
             "add_item_relation", "remove_item_relation"],
    "导入": ["add_item", "add_by_doi", "add_by_url", "add_by_isbn", "add_by_bibtex",
             "import_item", "import_file", "analyze_import", "add_attachment"],
    "导出": ["export_to_bibtex", "export_bibliography", "format_bibliography", "get_citation_styles"],
    "整理": ["find_duplicates", "merge_duplicates", "mark_distinct_items",
             "preview_metadata_update", "apply_metadata_update"],
    "在线": ["online_search", "online_search_v2", "online_search_capabilities",
             "online_search_continue", "online_search_task", "fetch_metadata",
             "get_citation_counts", "get_provider_status"],
    "系统": ["get_status", "get_system_info", "get_user_info", "get_user_preferences",
             "set_user_preference", "get_data_directory", "get_sync_status", "trigger_sync",
             "get_task", "cancel_task", "get_ui_focus", "write_capabilities"],
}


def endpoint():
    return os.environ.get("ZOTERO_MCP_URL") or os.environ.get("HONGDOU_MCP_URL") or DEFAULT_URL


def rpc(url, payload, timeout=60):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:300]
        except Exception:  # noqa: BLE001
            pass
        raise BackendUnavailable(url, f"HTTP {exc.code} {detail}".strip(), exc.code) from exc
    except urllib.error.URLError as exc:
        raise BackendUnavailable(url, f"连接失败：{getattr(exc, 'reason', exc)}") from exc
    except (TimeoutError, OSError) as exc:
        raise BackendUnavailable(url, f"连接超时或中断：{exc}") from exc
    raw = raw.strip()
    if raw.startswith("event:"):
        lines = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]
        raw = lines[-1] if lines else raw
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"MCP 返回非 JSON（端点可能是代理或非 MCP 服务）：{raw[:300]}") from exc


def probe():
    """探测端点，返回 (url, 工具名列表, 前缀)。"""
    url = endpoint()
    result = rpc(url, {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    tools = result.get("result", {}).get("tools", [])
    names = [t["name"] for t in tools]
    prefixes = {}
    for n in names:
        for p in ("hongdou_", "zotero_"):
            if n.startswith(p):
                prefixes[p] = prefixes.get(p, 0) + 1
    prefix = max(prefixes, key=prefixes.get) if prefixes else ""
    return url, names, prefix, prefixes


def resolve(name, names, prefix):
    """把任意写法归一化为端点实际工具名。"""
    if name in names:
        return name
    short = name
    for p in ("hongdou_", "zotero_"):
        if short.startswith(p):
            short = short[len(p):]
            break
    candidates = [f"{prefix}{short}", f"hongdou_{short}", f"zotero_{short}"]
    for c in candidates:
        if c in names:
            return c
    # 模糊匹配：忽略前缀后相同即可
    for n in names:
        bare = n.split("_", 1)[1] if "_" in n else n
        if bare == short:
            return n
    raise RuntimeError(f"端点不支持工具 {name}。相近工具："
                       + ", ".join(n for n in names if short[:6] in n)[:400])


def call_tool(name, args, timeout=60):
    url, names, prefix, _ = probe()
    actual = resolve(name, names, prefix)
    result = rpc(url, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": actual, "arguments": args}}, timeout=timeout)
    if "error" in result:
        raise RuntimeError(f"{actual} 调用失败：{result['error']}")
    body = result.get("result", {})
    parts = [p.get("text", "") for p in body.get("content", []) if p.get("type") == "text"]
    if not parts:
        return body
    text = "\n".join(parts)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def parse_kv(pairs):
    out = {}
    for pair in pairs or []:
        if "=" not in pair:
            raise ValueError(f"参数格式应为 key=value：{pair}")
        k, v = pair.split("=", 1)
        try:
            out[k] = json.loads(v)
        except json.JSONDecodeError:
            out[k] = v
    return out


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2) if not isinstance(obj, str) else obj)


def main():
    p = argparse.ArgumentParser(description="文献管理 MCP 客户端（红豆 / Zotero 兼容）")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("detect", help="探测后端、工具前缀与数量")

    d = sub.add_parser("discover", help="列出工具，可按类别过滤（短名输入）")
    d.add_argument("--category", help="类别名：检索/读取/全文/写入/导入/导出/整理/在线/系统")
    d.add_argument("--all", action="store_true", help="输出全部工具（含参数 schema）")

    c = sub.add_parser("call", help="调用任意工具（支持短名/红豆名/zotero 名）")
    c.add_argument("name")
    c.add_argument("--arg", action="append", dest="args", help="key=value，可重复")
    c.add_argument("--json", dest="json_args", help="完整参数 JSON 对象")
    c.add_argument("--timeout", type=int, default=60)

    q = sub.add_parser("quick", help="快速检索文献")
    q.add_argument("keyword")
    q.add_argument("--limit", type=int, default=10)

    sub.add_parser("status", help="查看服务状态与读写权限")
    r = sub.add_parser("raw", help="发送原始 JSON-RPC 请求")
    r.add_argument("payload")

    a = p.parse_args()

    if a.cmd == "detect":
        url, tools, prefix, counts = probe()
        emit({"endpoint": url, "prefix": prefix, "toolCount": len(tools),
              "prefixCounts": counts, "product": "红豆" if "hongdou_" in counts else
              ("Zotero 兼容 MCP" if "zotero_" in counts else "未知")})
        return

    if a.cmd == "discover":
        url, names, prefix, _ = probe()
        result = rpc(url, {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
        tools = result.get("result", {}).get("tools", [])
        if a.category:
            wanted = [f"{prefix}{s}" for s in TOOL_CATEGORIES.get(a.category, [])]
            tools = [t for t in tools if t["name"] in wanted or
                     t["name"].split("_", 1)[-1] in TOOL_CATEGORIES.get(a.category, [])]
        if a.all:
            emit(tools)
        else:
            for t in tools:
                desc = t.get("description", "").replace("\n", " ")[:100]
                print(f"{t['name']}: {desc}")
            print(f"[共 {len(tools)} 个工具，前缀 {prefix or '(无)'}]")
        return

    args = {}
    if a.cmd == "call":
        args = parse_kv(a.args)
        if a.json_args:
            args.update(json.loads(a.json_args))
        emit(call_tool(a.name, args, timeout=a.timeout))
    elif a.cmd == "quick":
        emit(call_tool("search_items", {"query": a.keyword, "limit": a.limit}))
    elif a.cmd == "status":
        emit(call_tool("get_status", {}))
    elif a.cmd == "raw":
        emit(rpc(endpoint(), json.loads(a.payload)))


if __name__ == "__main__":
    debug = "--debug" in sys.argv or bool(os.environ.get("HONGDOU_DEBUG"))
    if "--debug" in sys.argv:
        sys.argv.remove("--debug")
    try:
        main()
    except BackendUnavailable as exc:
        if debug:
            raise
        print(json.dumps({
            "status": "BACKEND_UNAVAILABLE",
            "endpoint": exc.url,
            "httpStatus": exc.http_status,
            "error": exc.reason,
            "diagnosis": (
                "502 通常说明请求被代理或网关接管，本地没有服务；端口没开则说明红豆/Zotero 未运行或 MCP 未启用。"
                if exc.http_status == 502 else
                "先确认红豆已启动且内置 MCP 开启（面板 → 设置 → MCP Server）。"
            ),
            "nextSteps": [
                "python scripts/doctor.py --text          # 一次看清 MCP / 本地 API / 离线库 三通道",
                "红豆：启动后重试；原版 Zotero 无内置 MCP → 用 zotero_api.py 或 hongdou_offline.py",
                "只读需求：python scripts/hongdou_offline.py stats",
                "全断时：按 references/degraded_mode.md 交付方案，不要报假条数",
            ],
            "note": "此结果不是「0 条文献」，而是「未取到数据」。",
        }, ensure_ascii=False, indent=2))
        sys.exit(EXIT_BACKEND_UNAVAILABLE)
    except Exception as exc:  # noqa: BLE001
        if debug:
            raise
        print(json.dumps({
            "status": "ERROR",
            "script": "hongdou_mcp.py",
            "error": f"{type(exc).__name__}: {exc}",
            "nextSteps": [
                "python scripts/doctor.py --text 确认通道状态",
                "工具名与参数先用 python scripts/hongdou_mcp.py discover --category 检索 核对",
                "加 --debug 重跑看堆栈",
            ],
        }, ensure_ascii=False, indent=2))
        sys.exit(EXIT_ERROR)

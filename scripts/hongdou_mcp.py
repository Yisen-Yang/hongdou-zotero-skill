#!/usr/bin/env python3
"""红豆智能文献管理 MCP 客户端（零第三方依赖）。

红豆内置 MCP Server（默认 http://127.0.0.1:18500/mcp），提供 88 个工具，
覆盖检索、读取、写入、批注、PDF、在线检索、同步等。本脚本封装 JSON-RPC
调用，供 WorkBuddy 以命令行方式使用。

用法：
  python hongdou_mcp.py discover [--category 检索]
  python hongdou_mcp.py call <工具名> [--arg key=value ...] [--json '{"k":v}']
  python hongdou_mcp.py quick <关键词> [--limit N]
  python hongdou_mcp.py status
  python hongdou_mcp.py raw <JSON-RPC 请求体>

环境变量：
  HONGDOU_MCP_URL   覆盖默认 MCP 端点
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_URL = "http://127.0.0.1:18500/mcp"
TOOL_CATEGORIES = {
    "检索": ["hongdou_search_items", "hongdou_advanced_search", "hongdou_search_by_tag",
             "hongdou_search_by_citekey", "hongdou_list_items", "hongdou_search_semantic",
             "hongdou_get_collection_items", "hongdou_search_collections"],
    "读取": ["hongdou_get_item", "hongdou_get_attachments", "hongdou_get_notes",
             "hongdou_get_annotations", "hongdou_get_statistics", "hongdou_get_collections",
             "hongdou_get_item_related", "hongdou_get_pdf_outline"],
    "全文": ["hongdou_read_pdf", "hongdou_get_document_text", "hongdou_search_document_text",
             "hongdou_extract_pdf_metadata"],
    "写入": ["hongdou_create_note", "hongdou_update_note", "hongdou_update_item",
             "hongdou_create_collection", "hongdou_delete_collection", "hongdou_manage_collections",
             "hongdou_move_items", "hongdou_batch_update_tags", "hongdou_delete_item",
             "hongdou_add_item_relation", "hongdou_remove_item_relation"],
    "导入": ["hongdou_add_by_doi", "hongdou_add_by_url", "hongdou_add_by_isbn",
             "hongdou_add_by_bibtex", "hongdou_import_item", "hongdou_import_file",
             "hongdou_analyze_import", "hongdou_add_attachment"],
    "导出": ["hongdou_export_to_bibtex", "hongdou_format_bibliography", "hongdou_get_citation_styles"],
    "整理": ["hongdou_find_duplicates", "hongdou_merge_duplicates", "hongdou_mark_distinct_items",
             "hongdou_preview_metadata_update", "hongdou_apply_metadata_update"],
    "在线": ["hongdou_online_search_v2", "hongdou_online_search_capabilities", "hongdou_online_search_continue",
             "hongdou_online_search_task", "hongdou_fetch_metadata", "hongdou_get_citation_counts",
             "hongdou_get_provider_status"],
    "系统": ["hongdou_get_status", "hongdou_get_system_info", "hongdou_get_user_info",
             "hongdou_get_data_directory", "hongdou_get_sync_status", "hongdou_trigger_sync",
             "hongdou_get_task", "hongdou_cancel_task", "hongdou_get_ui_focus"],
}


def endpoint():
    return os.environ.get("HONGDOU_MCP_URL", DEFAULT_URL)


def rpc(payload, timeout=60):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        endpoint(), data=data,
        headers={"Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"无法连接红豆 MCP（{endpoint()}）：{exc}。请确认红豆已启动，且设置→高级→"
            "「允许其他应用通信」与本地 API 已开启。"
        ) from exc
    raw = raw.strip()
    if raw.startswith("event:"):
        # SSE 格式：取最后一个 data: 行
        lines = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]
        raw = lines[-1] if lines else raw
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"MCP 返回非 JSON：{raw[:500]}") from exc


def call_tool(name, args, timeout=60):
    result = rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                  "params": {"name": name, "arguments": args}}, timeout=timeout)
    if "error" in result:
        raise RuntimeError(f"{name} 调用失败：{result['error']}")
    body = result.get("result", {})
    parts = [p.get("text", "") for p in body.get("content", []) if p.get("type") == "text"]
    if not parts:
        return body
    text = "\n".join(parts)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def list_tools():
    result = rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    return result.get("result", {}).get("tools", [])


def parse_kv(pairs):
    out = {}
    for pair in pairs or []:
        if "=" not in pair:
            raise ValueError(f"参数格式应为 key=value：{pair}")
        k, v = pair.split("=", 1)
        # 尝试解析 JSON 字面量（数字/布尔/数组/对象），失败按字符串
        try:
            out[k] = json.loads(v)
        except json.JSONDecodeError:
            out[k] = v
    return out


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2) if not isinstance(obj, str) else obj)


def main():
    p = argparse.ArgumentParser(description="红豆文献管理 MCP 客户端")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("discover", help="列出工具，可按类别过滤")
    d.add_argument("--category", help="类别名：检索/读取/全文/写入/导入/导出/整理/在线/系统")
    d.add_argument("--all", action="store_true", help="输出全部工具（含参数 schema）")

    c = sub.add_parser("call", help="调用任意工具")
    c.add_argument("name", help="工具名，如 hongdou_search_items")
    c.add_argument("--arg", action="append", dest="args", help="key=value，可重复")
    c.add_argument("--json", dest="json_args", help="完整参数 JSON 对象")
    c.add_argument("--timeout", type=int, default=60)

    q = sub.add_parser("quick", help="快速检索文献")
    q.add_argument("keyword")
    q.add_argument("--limit", type=int, default=10)

    sub.add_parser("status", help="查看服务状态与读写权限")
    r = sub.add_parser("raw", help="发送原始 JSON-RPC 请求")
    r.add_argument("payload", help="JSON-RPC 请求体")

    a = p.parse_args()
    if a.cmd == "discover":
        tools = list_tools()
        if a.category:
            wanted = TOOL_CATEGORIES.get(a.category, [])
            tools = [t for t in tools if t["name"] in wanted]
        if a.all:
            emit(tools)
        else:
            for t in tools:
                desc = t.get("description", "").replace("\n", " ")[:100]
                print(f"{t['name']}: {desc}")
            print(f"[共 {len(tools)} 个工具]")
    elif a.cmd == "call":
        args = parse_kv(a.args)
        if a.json_args:
            args.update(json.loads(a.json_args))
        emit(call_tool(a.name, args, timeout=a.timeout))
    elif a.cmd == "quick":
        emit(call_tool("hongdou_search_items", {"query": a.keyword, "limit": a.limit}))
    elif a.cmd == "status":
        emit(call_tool("hongdou_get_status", {}))
    elif a.cmd == "raw":
        emit(rpc(json.loads(a.payload)))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)

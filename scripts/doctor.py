#!/usr/bin/env python3
"""环境自检：一条命令判定当前可用的取数通道，任何情况下都不抛 traceback。

三通道按优先级探测：
  1. MCP           红豆内置 http://127.0.0.1:18500/mcp（或 ZOTERO_MCP_URL）
  2. HTTP API      红豆 / Zotero 本地 API http://127.0.0.1:18500 或 :23119（或 ZOTERO_API_URL）
  3. 离线库        复制 zotero.sqlite 只读查询（HONGDOU_DB / ZOTERO_DB 可指定）

mode 取值：
  ONLINE     MCP 可用（读写最全）
  API_ONLY   仅本地 HTTP API 可用（读可靠，写需 localAPI 开启）
  OFFLINE    仅本地数据库可读（只读，可报数/列表/导出）
  DEGRADED   三条通道全断 —— 禁止报任何真实条数，按 references/degraded_mode.md 交付方案

用法：
  python scripts/doctor.py              # 完整 JSON 报告
  python scripts/doctor.py --quiet      # 只输出 {"mode": "...", ...}
  python scripts/doctor.py --text       # 人类可读摘要
  python scripts/doctor.py --strict     # 非 ONLINE 时退出码 4（CI/批量场景）

退出码：0 自检完成（无论 mode）；1 脚本自身异常；4 --strict 下非 ONLINE。
"""
import argparse
import json
import os
import platform
import socket
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_NOT_ONLINE = 4

DEFAULT_MCP = "http://127.0.0.1:18500/mcp"
DEFAULT_API_BASES = ["http://127.0.0.1:18500", "http://127.0.0.1:23119"]


def mcp_candidates():
    """显式配置优先：设了环境变量就只探测它，避免"配错了却静默连到默认端口"。"""
    env = os.environ.get("ZOTERO_MCP_URL") or os.environ.get("HONGDOU_MCP_URL")
    if env:
        return [(env, "环境变量")]
    return [(DEFAULT_MCP, "红豆默认端口"),
            ("http://127.0.0.1:23119/mcp", "其他 MCP 常见端口")]


def api_candidates():
    env = os.environ.get("ZOTERO_API_URL") or os.environ.get("HONGDOU_API_URL")
    if env:
        return [(env.rstrip("/"), "环境变量")]
    return [(b, "默认端口") for b in DEFAULT_API_BASES]


def port_open(url, timeout=1.5):
    """仅做 TCP 连通性判断，不发送任何数据。"""
    try:
        rest = url.split("://", 1)[-1]
        hostport = rest.split("/", 1)[0]
        if hostport.startswith("["):  # IPv6
            host, port = hostport[1:].split("]")[0], int(hostport.rsplit(":", 1)[1])
        elif ":" in hostport:
            host, port = hostport.rsplit(":", 1)
            port = int(port)
        else:
            host, port = hostport, 80
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (OSError, ValueError):
        return False


def http_json(url, payload=None, headers=None, timeout=8, method=None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream",
                 **(headers or {})},
        method=method or ("POST" if data else "GET"),
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", "replace")
        return resp.status, dict(resp.headers), body


def probe_mcp(url):
    info = {"endpoint": url, "ok": False, "listening": port_open(url)}
    try:
        status, _, body = http_json(
            url, {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}, timeout=10)
        raw = body.strip()
        if raw.startswith("event:"):
            datas = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]
            raw = datas[-1] if datas else raw
        data = json.loads(raw)
        tools = data.get("result", {}).get("tools", [])
        names = [t.get("name", "") for t in tools]
        prefix = ""
        if any(n.startswith("hongdou_") for n in names):
            prefix = "hongdou_"
        elif any(n.startswith("zotero_") for n in names):
            prefix = "zotero_"
        info.update({
            "ok": bool(names), "httpStatus": status, "toolCount": len(names),
            "prefix": prefix,
            "product": "红豆" if prefix == "hongdou_" else ("Zotero 兼容 MCP" if prefix else "未知"),
        })
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:200] if exc.fp else ""
        info.update({"httpStatus": exc.code,
                     "message": f"HTTP {exc.code} {detail}".strip()})
    except urllib.error.URLError as exc:
        info["message"] = f"连接失败：{getattr(exc, 'reason', exc)}"
    except (json.JSONDecodeError, ValueError) as exc:
        info["message"] = f"返回非 JSON：{exc}"
    except Exception as exc:  # noqa: BLE001
        info["message"] = f"{type(exc).__name__}: {exc}"
    if not info["ok"] and info.get("listening"):
        info.setdefault("message", "端口有监听但 tools/list 未成功，可能是代理拦截或非 MCP 服务")
    return info


def probe_api(base):
    info = {"base": base, "ok": False, "listening": port_open(base)}
    try:
        status, headers, body = http_json(
            f"{base}/api/", headers={"Zotero-API-Version": "3"}, timeout=8)
        info.update({"ok": status == 200, "httpStatus": status,
                     "serverID": headers.get("Zotero-Server-ID", ""),
                     "apiVersion": headers.get("Zotero-API-Version", "")})
        if status == 200:
            try:
                info["body"] = json.loads(body)
            except json.JSONDecodeError:
                pass
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:200] if exc.fp else ""
        info.update({
            "httpStatus": exc.code,
            "message": f"HTTP {exc.code} {detail}".strip(),
            "localApiEnabled": False,
            "hint": ("本地 API 未开启：编辑 prefs.js 加入 "
                     'user_pref("extensions.zotero.httpServer.localAPI.enabled", true); '
                     "（必须先完全退出红豆/Zotero 再改）") if exc.code == 403 else "",
        })
    except urllib.error.URLError as exc:
        info["message"] = f"连接失败：{getattr(exc, 'reason', exc)}"
    except Exception as exc:  # noqa: BLE001
        info["message"] = f"{type(exc).__name__}: {exc}"
    return info


def probe_library():
    try:
        import hongdou_offline as off
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"离线模块加载失败：{exc}", "searched": []}
    try:
        db, source = off.locate_db()
        return {"ok": True, "path": str(db), "source": source,
                "size": db.stat().st_size, "searched": off.search_report()}
    except off.LibraryNotFound as exc:
        return {"ok": False, "message": "未找到 zotero.sqlite", "searched": exc.searched}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"{type(exc).__name__}: {exc}",
                "searched": off.search_report()}


def write_capability(mcp):
    """MCP 可用时问一次 writeEnabled；失败不影响结论。"""
    if not mcp.get("ok"):
        return None
    try:
        status, _, body = http_json(
            mcp["endpoint"],
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": f"{mcp['prefix']}get_status", "arguments": {}}},
            timeout=10)
        raw = body.strip()
        if raw.startswith("event:"):
            datas = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")]
            raw = datas[-1] if datas else raw
        data = json.loads(raw)
        content = data.get("result", {}).get("content", [])
        text = "".join(c.get("text", "") for c in content)
        parsed = json.loads(text) if text.strip().startswith("{") else {}
        perms = parsed.get("permissions") or {}
        return {
            "writeEnabled": bool(perms.get("writeEnabled")),
            "localConfirmationRequired": bool(parsed.get("localConfirmationRequired")),
            "appVersion": parsed.get("version") or parsed.get("appVersion"),
        }
    except Exception as exc:  # noqa: BLE001
        return {"unknown": True, "message": f"{type(exc).__name__}: {exc}"}


def decide(mcp, api, lib):
    if mcp.get("ok"):
        return "ONLINE"
    if api.get("ok"):
        return "API_ONLY"
    if lib.get("ok"):
        return "OFFLINE"
    return "DEGRADED"


NEXT_STEPS = {
    "ONLINE": [
        "python scripts/hongdou_mcp.py status      # 确认 writeEnabled 再写",
        "python scripts/hongdou_mcp.py quick \"关键词\"",
    ],
    "API_ONLY": [
        "读：python scripts/zotero_api.py items --limit 20",
        "写：先 python scripts/zotero_api.py authorize 取 key，再 patch（见 references/zotero_api.md）",
        "MCP 恢复后优先用 MCP（能力更全）",
    ],
    "OFFLINE": [
        "只读：python scripts/hongdou_offline.py stats / collections / collection \"分类名\"",
        "需要写：启动红豆后重跑 python scripts/doctor.py，改用 MCP 或本地 API",
    ],
    "DEGRADED": [
        "不要在回答里报任何真实条数或清单；数量一律写「未取数」",
        "按 references/degraded_mode.md 交付：诊断 + 用户侧可执行命令 + 空表结构 + 恢复后复跑清单",
        "如需引用样式依据，用 references/citation_styles.md 的已核实 styleID 表",
    ],
}


def main():
    p = argparse.ArgumentParser(description="红豆 / Zotero 环境自检")
    p.add_argument("--quiet", action="store_true", help="只输出 mode 与原因")
    p.add_argument("--text", action="store_true", help="人类可读摘要")
    p.add_argument("--strict", action="store_true", help="非 ONLINE 时退出码 4")
    args = p.parse_args()

    mcp_results = [probe_mcp(u) for u, _ in mcp_candidates()]
    mcp = next((r for r in mcp_results if r.get("ok")), mcp_results[0])
    api_results = [probe_api(b) for b, _ in api_candidates()]
    api = next((r for r in api_results if r.get("ok")),
               next((r for r in api_results if r.get("listening")), api_results[0]))
    lib = probe_library()
    mode = decide(mcp, api, lib)
    write = write_capability(mcp)

    if mode == "ONLINE":
        caps = {"read": ["items", "collections", "notes", "annotations", "pdf", "online-search"],
                "write": ["items", "tags", "collections", "notes", "import", "merge", "delete"]
                if (write or {}).get("writeEnabled") else []}
    elif mode == "API_ONLY":
        caps = {"read": ["items", "collections"], "write": ["items", "collections"]}
    elif mode == "OFFLINE":
        caps = {"read": ["items", "collections", "notes", "export"], "write": []}
    else:
        caps = {"read": [], "write": []}

    report = {
        "mode": mode,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "channels": {
            "mcp": mcp,
            "httpApi": api,
            "library": lib,
        },
        "capabilities": caps,
        "writePermission": write,
        "nextSteps": NEXT_STEPS[mode],
    }

    if args.quiet:
        print(json.dumps({"mode": mode,
                          "reason": {"ONLINE": "mcp_ok", "API_ONLY": "http_api_ok",
                                     "OFFLINE": "library_only",
                                     "DEGRADED": "no_channel"}[mode],
                          "next": NEXT_STEPS[mode][0]}, ensure_ascii=False, indent=2))
    elif args.text:
        print(f"mode = {mode}")
        print(f"MCP    : {'OK ' + str(mcp.get('toolCount')) + ' tools' if mcp.get('ok') else '不可用 —— ' + str(mcp.get('message', ''))}")
        print(f"HTTP API: {'OK ' + str(api.get('base')) if api.get('ok') else '不可用 —— ' + str(api.get('message', ''))}")
        print(f"离线库  : {'OK ' + str(lib.get('path')) if lib.get('ok') else '不可用 —— ' + str(lib.get('message', ''))}")
        print("下一步：")
        for s in NEXT_STEPS[mode]:
            print("  - " + s)
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))

    return EXIT_NOT_ONLINE if (args.strict and mode != "ONLINE") else EXIT_OK


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        if "--debug" in sys.argv or os.environ.get("HONGDOU_DEBUG"):
            raise
        print(json.dumps({
            "mode": "UNKNOWN",
            "status": "ERROR",
            "script": "doctor.py",
            "error": f"{type(exc).__name__}: {exc}",
            "nextSteps": ["加 --debug 重跑看堆栈", "确认 Python ≥ 3.8 且脚本目录完整"],
        }, ensure_ascii=False, indent=2))
        sys.exit(EXIT_ERROR)

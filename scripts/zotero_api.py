#!/usr/bin/env python3
"""本地 HTTP API 通道（红豆 / 原版 Zotero 通用，零依赖）。

MCP 不可用时的第二条通道。红豆的本地 API 与 MCP 同端口（18500）；
原版 Zotero 7+ 默认 23119。读操作只需 Zotero-API-Version: 3；
写操作还需 `Zotero-API-Key`（`authorize` 获取）与
`If-Unmodified-Since-Version`（先 GET 取 version，否则 428）。

用法：
  python zotero_api.py ping
  python zotero_api.py authorize [--app-name WorkBuddy] [--save]
  python zotero_api.py collections
  python zotero_api.py items [--limit 20] [--q 关键词] [--collection KEY] [--tag 标签]
  python zotero_api.py item <itemKey>
  python zotero_api.py patch <itemKey> --json '{"collections":["ABCD1234"]}'
  python zotero_api.py delete <itemKey>

环境变量：
  ZOTERO_API_URL    本地 API 根地址（默认先试 18500，再试 23119）
  ZOTERO_API_KEY    本地 API key（也可 --key 或 --key-file，默认 ~/.zotero_api_key）
  HONGDOU_API_KEY_FILE  自定义 key 文件路径

失败约定：不打印 traceback；输出 {"status":"...","nextSteps":[...]}，
连接失败退出码 2、鉴权/版本冲突退出码 5、其他错误退出码 1。
"""
import argparse
import json
import os
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

EXIT_ERROR = 1
EXIT_BACKEND_UNAVAILABLE = 2
EXIT_CONFLICT = 5
DEFAULT_BASES = ["http://127.0.0.1:18500", "http://127.0.0.1:23119"]


class ApiError(Exception):
    def __init__(self, status, message, http_status=None):
        self.status = status
        self.http_status = http_status
        super().__init__(message)


def base_urls():
    env = os.environ.get("ZOTERO_API_URL") or os.environ.get("HONGDOU_API_URL")
    return [env.rstrip("/")] if env else list(DEFAULT_BASES)


def key_file():
    return Path(os.environ.get("HONGDOU_API_KEY_FILE") or Path.home() / ".zotero_api_key")


def resolve_key(cli_key):
    if cli_key:
        return cli_key
    env = os.environ.get("ZOTERO_API_KEY")
    if env:
        return env
    f = key_file()
    if f.is_file():
        return f.read_text(encoding="utf-8").strip()
    return ""


def request(base, path, method="GET", body=None, key="", extra_headers=None, timeout=15):
    headers = {"Zotero-API-Version": "3", "Accept": "application/json"}
    if key:
        headers["Zotero-API-Key"] = key
    headers.update(extra_headers or {})
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    if data:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, dict(resp.headers), raw
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:300]
        except Exception:  # noqa: BLE001
            pass
        if exc.code in (401, 403, 412, 428):
            raise ApiError("AUTH_OR_VERSION", f"HTTP {exc.code} {detail}".strip(), exc.code) from exc
        raise ApiError("HTTP_ERROR", f"HTTP {exc.code} {detail}".strip(), exc.code) from exc
    except urllib.error.URLError as exc:
        raise ApiError("BACKEND_UNAVAILABLE", f"连接失败：{getattr(exc, 'reason', exc)}") from exc
    except (TimeoutError, OSError) as exc:
        raise ApiError("BACKEND_UNAVAILABLE", f"连接超时或中断：{exc}") from exc


def pick_base(cli_base=None):
    """返回 (base, server_id)。逐个候选探测 /api/，取第一个 200。"""
    bases = [cli_base.rstrip("/")] if cli_base else base_urls()
    errors = []
    for base in bases:
        try:
            status, headers, _ = request(base, "/api/")
            if status == 200:
                return base, headers.get("Zotero-Server-ID", "")
            errors.append(f"{base} -> HTTP {status}")
        except ApiError as exc:
            errors.append(f"{base} -> {exc.status} {exc}")
    raise ApiError("BACKEND_UNAVAILABLE",
                   "本地 HTTP API 不可达（" + "；".join(errors) + "）")


def json_out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def trim_item(it):
    data = it.get("data", {})
    return {
        "key": it.get("key") or data.get("key"),
        "version": it.get("version"),
        "type": data.get("itemType"),
        "title": data.get("title"),
        "date": data.get("date"),
        "DOI": data.get("DOI"),
        "publication": data.get("publicationTitle") or data.get("bookTitle") or "",
        "collections": data.get("collections", []),
        "tags": [t.get("tag") for t in data.get("tags", []) if isinstance(t, dict)],
    }


def cmd_ping(a):
    base, server_id = pick_base(a.base)
    status, headers, body = request(base, "/api/")
    out = {"status": "OK", "base": base, "serverID": server_id,
           "apiVersion": headers.get("Zotero-API-Version"),
           "body": json.loads(body) if body.strip().startswith("{") else body}
    json_out(out)


def cmd_authorize(a):
    base, server_id = pick_base(a.base)
    status, _, body = request(base, "/api/local/authorize", method="POST",
                             body={"appName": a.app_name})
    data = json.loads(body) if body.strip().startswith("{") else {}
    key = data.get("key") or data.get("apiKey") or ""
    saved = ""
    if a.save and key:
        f = key_file()
        f.write_text(key, encoding="utf-8")
        try:
            os.chmod(f, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
        saved = str(f)
    json_out({
        "status": "OK" if key else "NO_KEY",
        "base": base,
        "serverID": server_id,
        "remember": data.get("remember"),
        "keyPreview": (key[:4] + "…" + key[-2:]) if len(key) > 8 else "(过短)",
        "keyLength": len(key),
        "savedTo": saved,
        "note": ("持久 key 需要用户在红豆弹出窗口选「始终允许」；选「允许」是一次性 key，"
                 "首次请求即失效。key 只在本次输出中给出预览，完整值请用 --save 落盘。"),
    })


def cmd_collections(a):
    base, server_id = pick_base(a.base)
    status, _, body = request(base, "/api/users/0/collections?limit=100")
    data = json.loads(body)
    rows = [{"key": c["key"], "name": c["data"].get("name"),
             "parent": c["data"].get("parentCollection") or None,
             "items": c["meta"].get("numItems")} for c in data]
    json_out({"status": "OK", "count": len(rows), "collections": rows})


def cmd_items(a):
    base, server_id = pick_base(a.base)
    q = [f"limit={a.limit}", "itemType=-attachment"]
    if a.q:
        q.append("q=" + urllib.parse.quote(a.q))
    if a.collection:
        q.append("collection=" + a.collection)
    if a.tag:
        q.append("tag=" + urllib.parse.quote(a.tag))
    path = "/api/users/0/items?" + "&".join(q)
    status, headers, body = request(base, path)
    data = json.loads(body)
    json_out({"status": "OK", "base": base, "count": len(data),
              "totalResults": headers.get("Total-Results"),
              "items": [trim_item(i) for i in data]})


def cmd_item(a):
    base, server_id = pick_base(a.base)
    status, _, body = request(base, f"/api/users/0/items/{a.key}")
    data = json.loads(body)
    item = trim_item(data)
    item["version"] = data.get("version")
    item["raw"] = data.get("data", {})
    json_out({"status": "OK", "base": base, "item": item})


def cmd_patch(a):
    base, server_id = pick_base(a.base)
    key = resolve_key(a.key_arg)
    if not key:
        raise ApiError("NO_KEY", "写操作需要本地 API key")
    status, _, body = request(base, f"/api/users/0/items/{a.item_key}")
    version = json.loads(body).get("version")
    payload = json.loads(a.json) if a.json else {}
    for pair in a.arg or []:
        k, v = pair.split("=", 1)
        try:
            payload[k] = json.loads(v)
        except json.JSONDecodeError:
            payload[k] = v
    if not payload:
        raise ApiError("BAD_ARGS", "patch 需要 --json 或 --arg key=value")
    status, _, _ = request(
        base, f"/api/users/0/items/{a.item_key}", method="PATCH", body=payload, key=key,
        extra_headers={"If-Unmodified-Since-Version": str(version),
                       **({"Zotero-Server-ID": server_id} if server_id else {})})
    json_out({"status": "OK", "itemKey": a.item_key, "httpStatus": status,
              "appliedVersion": version, "payload": payload,
              "note": "collections 是覆盖语义，必须传完整目标分类 key 列表"})


def cmd_delete(a):
    base, server_id = pick_base(a.base)
    key = resolve_key(a.key_arg)
    if not key:
        raise ApiError("NO_KEY", "删除需要本地 API key")
    status, _, body = request(base, f"/api/users/0/items/{a.item_key}")
    version = json.loads(body).get("version")
    status, _, _ = request(
        base, f"/api/users/0/items/{a.item_key}", method="DELETE", key=key,
        extra_headers={"If-Unmodified-Since-Version": str(version),
                       **({"Zotero-Server-ID": server_id} if server_id else {})})
    json_out({"status": "OK", "itemKey": a.item_key, "httpStatus": status,
              "note": "默认移入回收站（Zotero API 语义），不是永久删除"})


def build_parser():
    p = argparse.ArgumentParser(description="红豆 / Zotero 本地 HTTP API 通道")
    p.add_argument("--base", help="本地 API 根地址，如 http://127.0.0.1:18500")
    p.add_argument("--key", dest="key_arg", help="本地 API key（建议用环境变量或 key 文件）")
    p.add_argument("--debug", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ping").set_defaults(func=cmd_ping)

    au = sub.add_parser("authorize", help="请求本地授权，拿 API key")
    au.add_argument("--app-name", default="WorkBuddy")
    au.add_argument("--save", action="store_true", help="把 key 写入 ~/.zotero_api_key")
    au.set_defaults(func=cmd_authorize)

    sub.add_parser("collections").set_defaults(func=cmd_collections)

    it = sub.add_parser("items", help="列条目（可检索/按分类/按标签）")
    it.add_argument("--limit", type=int, default=20)
    it.add_argument("--q", help="全文关键词")
    it.add_argument("--collection", help="分类 key")
    it.add_argument("--tag", help="标签名")
    it.set_defaults(func=cmd_items)

    sd = sub.add_parser("search", help="关键词检索（items --q 的简写）")
    sd.add_argument("q")
    sd.add_argument("--limit", type=int, default=20)
    sd.set_defaults(func=cmd_items, collection=None, tag=None)

    one = sub.add_parser("item", help="单条目详情（含 version）")
    one.add_argument("key")
    one.set_defaults(func=cmd_item)

    pt = sub.add_parser("patch", help="改条目（自动带 version 防 428）")
    pt.add_argument("item_key")
    pt.add_argument("--json", help="完整 JSON 对象")
    pt.add_argument("--arg", action="append", help="key=value，可重复")
    pt.set_defaults(func=cmd_patch)

    dl = sub.add_parser("delete", help="删除条目（移入回收站）")
    dl.add_argument("item_key")
    dl.set_defaults(func=cmd_delete)
    return p


def main():
    args = build_parser().parse_args()
    args.func(args)
    return 0


if __name__ == "__main__":
    debug = "--debug" in sys.argv or bool(os.environ.get("HONGDOU_DEBUG"))
    if "--debug" in sys.argv:
        sys.argv.remove("--debug")
    try:
        sys.exit(main())
    except ApiError as exc:
        if debug:
            raise
        code = {"BACKEND_UNAVAILABLE": EXIT_BACKEND_UNAVAILABLE,
                "AUTH_OR_VERSION": EXIT_CONFLICT}.get(exc.status, EXIT_ERROR)
        json_out({
            "status": exc.status,
            "httpStatus": exc.http_status,
            "error": str(exc),
            "nextSteps": {
                "BACKEND_UNAVAILABLE": [
                    "python scripts/doctor.py --text   # 确认端口与三条通道",
                    "红豆：设置里确认 httpServer.enabled；原版 Zotero：确认已启动",
                    "只读需求改走 python scripts/hongdou_offline.py stats",
                ],
                "AUTH_OR_VERSION": [
                    "先 python scripts/zotero_api.py authorize --save，弹窗选「始终允许」",
                    "403 且提示 Local API is not enabled：需在 prefs.js 打开 localAPI（先退出程序再改）",
                    "412/428：版本已变，重跑同一命令即可（本脚本每次都会重取 version）",
                ],
                "NO_KEY": ["python scripts/zotero_api.py authorize --save 获取持久 key"],
                "BAD_ARGS": ["patch 必须带 --json '{\"collections\":[\"KEY\"]}' 或 --arg key=value"],
            }.get(exc.status, ["python scripts/doctor.py --text 先做自检"]),
        })
        sys.exit(code)
    except Exception as exc:  # noqa: BLE001
        if debug:
            raise
        json_out({"status": "ERROR", "script": "zotero_api.py",
                  "error": f"{type(exc).__name__}: {exc}",
                  "nextSteps": ["python scripts/doctor.py --text", "加 --debug 看堆栈"]})
        sys.exit(EXIT_ERROR)

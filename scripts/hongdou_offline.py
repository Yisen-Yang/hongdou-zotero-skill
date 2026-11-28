#!/usr/bin/env python3
"""红豆 / 原版 Zotero 只读桥接（Zotero 内核通用）。

程序运行时独占 zotero.sqlite，本脚本复制主库 + WAL + SHM 到临时目录后查询，
不触碰原库。输出 JSON，便于 agent 解析。自动定位红豆与原版 Zotero 数据库。

设计约束（重要）：
  1. 找不到库时不抛 traceback。定位失败会输出
     {"status":"NO_LIBRARY","searched":[...],"nextSteps":[...]} 并以退出码 3 结束。
  2. 其他异常输出 {"status":"ERROR",...} 并以退出码 1 结束；加 --debug 才打印 traceback。
  3. locate 在没有库时也能正常返回（列出所有尝试过的路径），用于环境诊断。
  4. Windows / macOS / Linux 三平台都尝试定位。

用法：
  python hongdou_offline.py locate
  python hongdou_offline.py stats
  python hongdou_offline.py search <关键词> [--limit N]
  python hongdou_offline.py collections
  python hongdou_offline.py collection <分类名> [--limit N]
  python hongdou_offline.py recent [N]
  python hongdou_offline.py detail <itemID>
  python hongdou_offline.py notes <itemID> [--limit N]
  python hongdou_offline.py tags [--limit N]
  python hongdou_offline.py export [--format csv|ris] [--limit N]

全局选项：--db <zotero.sqlite 路径>   --debug
环境变量：HONGDOU_DB / ZOTERO_DB 指定数据库完整路径
"""
import argparse
import csv
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_NO_LIBRARY = 3


class LibraryNotFound(Exception):
    """所有候选路径都不存在。携带已尝试路径清单，便于诊断。"""

    def __init__(self, searched):
        self.searched = searched
        super().__init__("未找到 zotero.sqlite")


def _unescape_pref(raw):
    """只解 prefs.js 里真实出现的转义（\\\\、\\uXXXX、\\/），保留中文路径不损坏。"""
    if "\\" not in raw:
        return raw

    def repl(m):
        s = m.group(0)
        if s == "\\\\":
            return "\\"
        if s == "\\/":
            return "/"
        try:
            return chr(int(m.group(1), 16))
        except (TypeError, ValueError):
            return s

    return re.sub(r"\\\\|\\u([0-9a-fA-F]{4})|\\/", repl, raw)


def _data_dir_from_prefs(pref_file):
    """从 Zotero/红豆的 prefs.js 读取 extensions.zotero.dataDir。"""
    try:
        text = Path(pref_file).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    m = re.search(
        r'user_pref\(\s*["\']extensions\.zotero\.dataDir["\']\s*,\s*["\'](.+?)["\']\s*\)',
        text,
    )
    if not m:
        return None
    return Path(_unescape_pref(m.group(1)))


def profile_dirs():
    """列出可能存放 profiles 的目录（三平台）。只返回存在的目录。"""
    home = Path.home()
    dirs = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        dirs += [Path(appdata) / "Hongdou", Path(appdata) / "Zotero"]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        dirs += [Path(local) / "Hongdou", Path(local) / "Zotero"]
    dirs += [
        home / "Library" / "Application Support" / "Hongdou",
        home / "Library" / "Application Support" / "Zotero",
        home / ".hongdou",
        home / ".zotero",
        home / ".var" / "app" / "org.zotero.Zotero" / "data" / "zotero",
    ]
    return [d for d in dirs if d.is_dir()]


def candidate_paths():
    """返回 [(Path, 来源说明)] 候选清单，不判断存在性。"""
    out = []
    env = os.environ.get("HONGDOU_DB") or os.environ.get("ZOTERO_DB")
    if env:
        out.append((Path(env), "环境变量 HONGDOU_DB/ZOTERO_DB"))

    for base in profile_dirs():
        try:
            prefs = list(base.glob("**/prefs.js"))[:40]
        except OSError:
            prefs = []
        for pref in prefs:
            d = _data_dir_from_prefs(pref)
            if d:
                out.append((d / "zotero.sqlite", f"prefs.js ({base.name}/{pref.parent.name})"))

    home = Path.home()
    for rel, note in (
        ("Zotero", "默认位置 ~/Zotero"),
        ("Documents/Zotero", "默认位置 ~/Documents/Zotero"),
        ("hongdou", "默认位置 ~/hongdou"),
        ("Documents/hongdou", "默认位置 ~/Documents/hongdou"),
        ("Hongdou", "默认位置 ~/Hongdou"),
    ):
        out.append((home / rel / "zotero.sqlite", note))

    # 去重但保留顺序
    seen, uniq = set(), []
    for path, note in out:
        key = str(path).lower()
        if key not in seen:
            seen.add(key)
            uniq.append((path, note))
    return uniq


def search_report():
    """诊断用：所有候选路径 + 是否存在。"""
    return [
        {"path": str(p), "source": src, "exists": p.exists()}
        for p, src in candidate_paths()
    ]


def locate_db(explicit=None):
    """按优先级定位数据库，返回 (path, 来源)。找不到抛 LibraryNotFound。"""
    if explicit:
        p = Path(explicit).expanduser()
        if p.is_file():
            return p, "--db 参数"
        raise LibraryNotFound([{"path": str(p), "source": "--db 参数", "exists": False}])

    candidates = candidate_paths()
    for p, src in candidates:
        if p.is_file():
            return p, src
    raise LibraryNotFound(
        [{"path": str(p), "source": src, "exists": False} for p, src in candidates]
    )


def snapshot(db_path):
    """复制数据库及 WAL/SHM 到临时目录，返回可连接的副本路径。"""
    if not Path(db_path).is_file():
        raise LibraryNotFound([{"path": str(db_path), "source": "snapshot", "exists": False}])
    tmp = Path(tempfile.mkdtemp(prefix="hongdou_ro_"))
    for suffix in ("", "-wal", "-shm"):
        src = Path(str(db_path) + suffix)
        if src.exists():
            try:
                shutil.copy2(src, tmp / src.name)
            except OSError:
                pass
    return tmp / Path(db_path).name, tmp


def connect(copy_path):
    con = sqlite3.connect(str(copy_path))
    con.row_factory = sqlite3.Row
    return con


def field_id(cur, name):
    row = cur.execute("SELECT fieldID FROM fields WHERE fieldName=?", (name,)).fetchone()
    return row[0] if row else None


def item_field(cur, item_id, field):
    fid = field_id(cur, field)
    if fid is None:
        return ""
    row = cur.execute(
        "SELECT v.value FROM itemData d JOIN itemDataValues v ON d.valueID=v.valueID "
        "WHERE d.itemID=? AND d.fieldID=?",
        (item_id, fid),
    ).fetchone()
    return row[0] if row else ""


def creators(cur, item_id):
    rows = cur.execute(
        "SELECT c.firstName, c.lastName FROM itemCreators ic "
        "JOIN creators c ON ic.creatorID=c.creatorID WHERE ic.itemID=? "
        "ORDER BY ic.orderIndex",
        (item_id,),
    ).fetchall()
    return "; ".join(
        " ".join(p for p in (r["firstName"], r["lastName"]) if p).strip() for r in rows
    )


def tags_of(cur, item_id):
    rows = cur.execute(
        "SELECT t.name FROM itemTags it JOIN tags t ON it.tagID=t.tagID WHERE it.itemID=?",
        (item_id,),
    ).fetchall()
    return "; ".join(r["name"] for r in rows)


def type_name(cur, item_id):
    row = cur.execute(
        "SELECT it.typeName FROM items i JOIN itemTypes it ON i.itemTypeID=it.itemTypeID "
        "WHERE i.itemID=?",
        (item_id,),
    ).fetchone()
    return row[0] if row else ""


def base_item(cur, row, with_abstract=False):
    iid = row["itemID"]
    d = {
        "id": iid,
        "type": type_name(cur, iid),
        "title": item_field(cur, iid, "title"),
        "authors": creators(cur, iid),
        "date": item_field(cur, iid, "date"),
        "journal": item_field(cur, iid, "publicationTitle"),
        "doi": item_field(cur, iid, "DOI"),
        "tags": tags_of(cur, iid),
        "dateAdded": row["dateAdded"],
    }
    if with_abstract:
        d["abstract"] = item_field(cur, iid, "abstractNote")
    return d


TOP_TYPES = ("journalArticle", "preprint", "thesis", "document", "book", "bookSection",
             "conferencePaper", "patent", "webpage", "blogPost", "report")


def real_items(cur):
    ph = ",".join("?" * len(TOP_TYPES))
    return cur.execute(
        f"SELECT i.* FROM items i JOIN itemTypes it ON i.itemTypeID=it.itemTypeID "
        f"WHERE it.typeName IN ({ph}) ORDER BY i.dateAdded DESC",
        TOP_TYPES,
    ).fetchall()


def cmd_stats(cur, args):
    total = len(real_items(cur))
    by_type = dict(cur.execute(
        "SELECT it.typeName, count(*) FROM items i JOIN itemTypes it ON i.itemTypeID=it.itemTypeID "
        "GROUP BY it.typeName ORDER BY count(*) DESC"
    ).fetchall())
    top_col = [dict(name=r[0], count=r[1]) for r in cur.execute(
        "SELECT c.collectionName, count(ci.itemID) FROM collections c "
        "LEFT JOIN collectionItems ci ON c.collectionID=ci.collectionID "
        "GROUP BY c.collectionID ORDER BY count(ci.itemID) DESC LIMIT 15"
    ).fetchall()]
    print(json.dumps({"totalItems": total, "byType": by_type, "topCollections": top_col},
                     ensure_ascii=False, indent=2))


def cmd_search(cur, args):
    kw = args.keyword.lower()
    out = []
    for row in real_items(cur):
        iid = row["itemID"]
        hay = " ".join((item_field(cur, iid, "title"),
                        item_field(cur, iid, "abstractNote"),
                        creators(cur, iid))).lower()
        if kw in hay:
            out.append(base_item(cur, row))
            if len(out) >= args.limit:
                break
    print(json.dumps({"count": len(out), "items": out}, ensure_ascii=False, indent=2))


def cmd_collections(cur, args):
    rows = cur.execute(
        "SELECT c.collectionID, c.collectionName, count(ci.itemID) n FROM collections c "
        "LEFT JOIN collectionItems ci ON c.collectionID=ci.collectionID "
        "GROUP BY c.collectionID ORDER BY c.collectionName"
    ).fetchall()
    print(json.dumps([{"id": r[0], "name": r[1], "count": r[2]} for r in rows],
                     ensure_ascii=False, indent=2))


def cmd_collection(cur, args):
    rows = cur.execute(
        "SELECT collectionID, collectionName FROM collections WHERE collectionName LIKE ?",
        (f"%{args.name}%",),
    ).fetchall()
    if not rows:
        print(json.dumps({"status": "NOT_FOUND", "collection": args.name,
                          "hint": "分类名需与库中名称一致；先用 collections 命令列出全部分类"},
                         ensure_ascii=False))
        return
    if len(rows) > 1:
        print(json.dumps({"status": "AMBIGUOUS", "collection": args.name,
                          "matches": [{"id": r[0], "name": r[1]} for r in rows],
                          "hint": "多个分类名匹配，改用完整名称重试"},
                         ensure_ascii=False))
        return
    cid, cname = rows[0]
    items = cur.execute(
        "SELECT i.* FROM items i JOIN collectionItems ci ON i.itemID=ci.itemID "
        "WHERE ci.collectionID=? ORDER BY i.dateAdded DESC",
        (cid,),
    ).fetchall()
    out = [base_item(cur, r) for r in items[: args.limit]]
    print(json.dumps({"collection": cname, "total": len(items), "items": out},
                     ensure_ascii=False, indent=2))


def cmd_recent(cur, args):
    out = [base_item(cur, r) for r in real_items(cur)[: args.limit]]
    print(json.dumps({"count": len(out), "items": out}, ensure_ascii=False, indent=2))


def cmd_detail(cur, args):
    row = cur.execute("SELECT * FROM items WHERE itemID=?", (args.item_id,)).fetchone()
    if not row:
        print(json.dumps({"status": "NOT_FOUND", "itemID": args.item_id}, ensure_ascii=False))
        return
    d = base_item(cur, row, with_abstract=True)
    d["url"] = item_field(cur, args.item_id, "url")
    d["attachments"] = [dict(x) for x in cur.execute(
        "SELECT i.itemID, v.value AS title FROM items i "
        "JOIN itemData d ON i.itemID=d.itemID AND d.fieldID=(SELECT fieldID FROM fields WHERE fieldName='title') "
        "JOIN itemDataValues v ON d.valueID=v.valueID "
        "JOIN itemAttachments ia ON i.itemID=ia.itemID WHERE ia.parentItemID=?",
        (args.item_id,),
    ).fetchall()]
    print(json.dumps(d, ensure_ascii=False, indent=2))


def cmd_notes(cur, args):
    rows = cur.execute(
        "SELECT n.itemID, n.title, n.note, i.dateModified FROM itemNotes n "
        "JOIN items i ON n.itemID=i.itemID WHERE n.parentItemID=? "
        "ORDER BY i.dateModified DESC LIMIT ?",
        (args.item_id, args.limit),
    ).fetchall()
    print(json.dumps({"count": len(rows), "notes": [dict(x) for x in rows]},
                     ensure_ascii=False, indent=2))


def cmd_tags(cur, args):
    rows = cur.execute(
        "SELECT t.name, count(it.itemID) n FROM tags t JOIN itemTags it ON t.tagID=it.tagID "
        "GROUP BY t.tagID ORDER BY n DESC LIMIT ?",
        (args.limit,),
    ).fetchall()
    print(json.dumps([{"tag": r[0], "count": r[1]} for r in rows],
                     ensure_ascii=False, indent=2))


def cmd_export(cur, args):
    rows = real_items(cur)[: args.limit]
    if args.format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "type", "title", "authors", "date", "journal", "doi", "tags"])
        for r in rows:
            d = base_item(cur, r)
            w.writerow([d[k] for k in ("id", "type", "title", "authors", "date",
                                       "journal", "doi", "tags")])
        print(buf.getvalue())
    else:
        lines = []
        for r in rows:
            d = base_item(cur, r)
            lines.append(f"TY  - {d['type'].upper()}")
            lines.append(f"TI  - {d['title']}")
            lines.append(f"AU  - {d['authors']}")
            lines.append(f"PY  - {d['date']}")
            if d["journal"]:
                lines.append(f"JO  - {d['journal']}")
            if d["doi"]:
                lines.append(f"DO  - {d['doi']}")
            lines.append("ER  - ")
            lines.append("")
        print("\n".join(lines))


def build_parser():
    p = argparse.ArgumentParser(description="红豆 / Zotero 文献库只读桥接")
    p.add_argument("--db", help="指定 zotero.sqlite 完整路径")
    p.add_argument("--debug", action="store_true", help="出错时打印完整 traceback")
    sub = p.add_subparsers(dest="cmd", required=True)

    def cmd_locate(cur, args):
        print(json.dumps({"status": "OK", "path": str(DB_PATH), "source": DB_SOURCE,
                          "size": DB_PATH.stat().st_size}, ensure_ascii=False, indent=2))

    sub.add_parser("locate", help="显示定位到的数据库路径").set_defaults(func=cmd_locate,
                                                                    needs_db=True)
    sub.add_parser("stats", help="总览统计").set_defaults(func=cmd_stats, needs_db=True)
    s = sub.add_parser("search", help="关键词检索（标题/摘要/作者）")
    s.add_argument("keyword")
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(func=cmd_search, needs_db=True)
    sub.add_parser("collections", help="列出全部分类").set_defaults(func=cmd_collections,
                                                                needs_db=True)
    c = sub.add_parser("collection", help="按分类名列出文献")
    c.add_argument("name")
    c.add_argument("--limit", type=int, default=50)
    c.set_defaults(func=cmd_collection, needs_db=True)
    r = sub.add_parser("recent", help="最近文献")
    r.add_argument("limit", type=int, nargs="?", default=20)
    r.set_defaults(func=cmd_recent, needs_db=True)
    d = sub.add_parser("detail", help="条目详情（含摘要与附件）")
    d.add_argument("item_id", type=int)
    d.set_defaults(func=cmd_detail, needs_db=True)
    n = sub.add_parser("notes", help="条目下的笔记")
    n.add_argument("item_id", type=int)
    n.add_argument("--limit", type=int, default=20)
    n.set_defaults(func=cmd_notes, needs_db=True)
    t = sub.add_parser("tags", help="标签统计")
    t.add_argument("--limit", type=int, default=30)
    t.set_defaults(func=cmd_tags, needs_db=True)
    e = sub.add_parser("export", help="导出 CSV/RIS")
    e.add_argument("--format", choices=["csv", "ris"], default="csv")
    e.add_argument("--limit", type=int, default=10000)
    e.set_defaults(func=cmd_export, needs_db=True)
    sub.add_parser("candidates", help="列出全部候选数据库路径及其存在性（诊断用）").set_defaults(
        func=lambda cur, args: print(json.dumps(search_report(), ensure_ascii=False, indent=2)),
        needs_db=False)
    return p


DB_PATH = None
DB_SOURCE = None


def main():
    global DB_PATH, DB_SOURCE
    args = build_parser().parse_args()

    if not getattr(args, "needs_db", True):
        args.func(None, args)
        return EXIT_OK

    try:
        DB_PATH, DB_SOURCE = locate_db(args.db)
    except LibraryNotFound as exc:
        print(json.dumps({
            "status": "NO_LIBRARY",
            "error": "未找到 zotero.sqlite：本机没有可读的文献库，或库路径不在默认位置。",
            "searched": exc.searched,
            "nextSteps": [
                "若已安装红豆/Zotero：确认至少启动过一次，再运行 python scripts/doctor.py",
                "指定路径重试：python scripts/hongdou_offline.py --db \"<zotero.sqlite 完整路径>\" stats",
                "或用环境变量：HONGDOU_DB=<路径>（原版 Zotero 用 ZOTERO_DB）",
                "本机确实没有库时：改走 MCP（python scripts/hongdou_mcp.py detect）或按 references/degraded_mode.md 交付方案",
            ],
            "note": "此结果不是「0 篇文献」，而是「未取到数据」，报告中不得写成 0。",
        }, ensure_ascii=False, indent=2))
        return EXIT_NO_LIBRARY

    copy_path, tmp = snapshot(DB_PATH)
    try:
        con = connect(copy_path)
        try:
            args.func(con.cursor(), args)
        finally:
            con.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return EXIT_OK


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except LibraryNotFound as exc:
        print(json.dumps({"status": "NO_LIBRARY", "searched": exc.searched},
                         ensure_ascii=False, indent=2))
        sys.exit(EXIT_NO_LIBRARY)
    except Exception as exc:  # noqa: BLE001 —— 兜底，绝不让 traceback 打断 agent
        if "--debug" in sys.argv or os.environ.get("HONGDOU_DEBUG"):
            raise
        print(json.dumps({
            "status": "ERROR",
            "script": "hongdou_offline.py",
            "error": f"{type(exc).__name__}: {exc}",
            "nextSteps": [
                "先运行 python scripts/doctor.py 看三通道状态",
                "需要完整堆栈时加 --debug 重跑",
                "库文件损坏或版本过新时，改走 MCP 通道",
            ],
        }, ensure_ascii=False, indent=2))
        sys.exit(EXIT_ERROR)

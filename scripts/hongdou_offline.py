#!/usr/bin/env python3
"""红豆 / 原版 Zotero 只读桥接（Zotero 内核通用）。

程序运行时独占 zotero.sqlite，本脚本复制主库 + WAL + SHM 到临时目录后查询，
不触碰原库。输出 JSON，便于 agent 解析。自动定位红豆与原版 Zotero 数据库。

用法：
  python hongdou_bridge.py stats
  python hongdou_bridge.py search <关键词> [--limit N]
  python hongdou_bridge.py collections
  python hongdou_bridge.py collection <分类名> [--limit N]
  python hongdou_bridge.py recent [N]
  python hongdou_bridge.py detail <itemID>
  python hongdou_bridge.py notes <itemID> [--limit N]
  python hongdou_bridge.py tags [--limit N]
  python hongdou_bridge.py export [--format csv|ris] [--limit N]
"""
import argparse
import csv
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

def _data_dir_from_prefs(pref_file):
    """从 Zotero/红豆的 prefs.js 读取 extensions.zotero.dataDir。"""
    try:
        import re
        text = pref_file.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r'user_pref\(\s*["\']extensions\.zotero\.dataDir["\']\s*,\s*["\'](.+?)["\']\s*\)', text)
        if m:
            # Zotero 在 prefs 里用转义的 Windows 路径
            return Path(m.group(1).replace("\\\\", "\\"))
    except OSError:
        pass
    return None


def locate_db():
    """按优先级定位数据库：环境变量 → 红豆 prefs → 原版 Zotero 默认位置。"""
    env = os.environ.get("HONGDOU_DB") or os.environ.get("ZOTERO_DB")
    if env:
        p = Path(env)
        if p.exists():
            return p, "环境变量"
        raise FileNotFoundError(f"环境变量指定的数据库不存在: {p}")

    # 1) 红豆 profile 的 prefs.js（目录名含中文，用通配符）
    appdata = Path(os.environ.get("APPDATA", ""))
    if appdata.exists():
        for pref in appdata.glob("Hongdou/**/prefs.js"):
            d = _data_dir_from_prefs(pref)
            if d:
                candidate = d / "zotero.sqlite"
                if candidate.exists():
                    return candidate, f"红豆 prefs.js ({pref.parent.name})"

    # 2) 原版 Zotero profile 的 prefs.js
    if appdata.exists():
        for pref in appdata.glob("Zotero/**/prefs.js"):
            d = _data_dir_from_prefs(pref)
            if d:
                candidate = d / "zotero.sqlite"
                if candidate.exists():
                    return candidate, "Zotero prefs.js"

    # 3) 默认位置
    home = Path.home()
    for base in (home / "Zotero", home / "Documents" / "Zotero"):
        candidate = base / "zotero.sqlite"
        if candidate.exists():
            return candidate, f"默认位置 ({base.name})"

    raise FileNotFoundError(
        "未找到 zotero.sqlite。请用 HONGDOU_DB（或 ZOTERO_DB）环境变量指定完整路径。"
    )


DB_PATH, DB_SOURCE = locate_db()


def snapshot():
    """复制数据库及 WAL/SHM 到临时目录，返回可连接的副本路径。"""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"数据库不存在: {DB_PATH}")
    tmp = Path(tempfile.mkdtemp(prefix="hongdou_ro_"))
    for suffix in ("", "-wal", "-shm"):
        src = Path(str(DB_PATH) + suffix)
        if src.exists():
            shutil.copy2(src, tmp / src.name)
    return tmp / DB_PATH.name, tmp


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
    kw = args.keyword
    rows = real_items(cur)
    out = []
    for row in rows:
        iid = row["itemID"]
        title = item_field(cur, iid, "title")
        abstract = item_field(cur, iid, "abstractNote")
        au = creators(cur, iid)
        if kw.lower() in (title + " " + abstract + " " + au).lower():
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
    row = cur.execute(
        "SELECT collectionID FROM collections WHERE collectionName LIKE ?",
        (f"%{args.name}%",),
    ).fetchone()
    if not row:
        print(json.dumps({"error": "未找到分类", "name": args.name}, ensure_ascii=False))
        return
    cid = row[0]
    rows = cur.execute(
        "SELECT i.* FROM items i JOIN collectionItems ci ON i.itemID=ci.itemID "
        "WHERE ci.collectionID=? ORDER BY i.dateAdded DESC",
        (cid,),
    ).fetchall()
    out = [base_item(cur, r) for r in rows[: args.limit]]
    print(json.dumps({"collection": args.name, "total": len(rows), "items": out},
                     ensure_ascii=False, indent=2))


def cmd_recent(cur, args):
    out = [base_item(cur, r) for r in real_items(cur)[: args.limit]]
    print(json.dumps({"count": len(out), "items": out}, ensure_ascii=False, indent=2))


def cmd_detail(cur, args):
    row = cur.execute("SELECT * FROM items WHERE itemID=?", (args.item_id,)).fetchone()
    if not row:
        print(json.dumps({"error": "未找到条目"}, ensure_ascii=False))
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
            w.writerow([d[k] for k in ("id", "type", "title", "authors", "date", "journal", "doi", "tags")])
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


def main():
    p = argparse.ArgumentParser(description="红豆 / Zotero 文献库只读桥接")
    sub = p.add_subparsers(dest="cmd", required=True)

    def cmd_locate(cur, args):
        print(json.dumps({"path": str(DB_PATH), "source": DB_SOURCE,
                          "size": DB_PATH.stat().st_size}, ensure_ascii=False, indent=2))

    sub.add_parser("locate", help="显示自动定位到的数据库路径").set_defaults(func=cmd_locate)
    sub.add_parser("stats", help="总览统计").set_defaults(func=cmd_stats)
    s = sub.add_parser("search", help="关键词检索（标题/摘要/作者）")
    s.add_argument("keyword")
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(func=cmd_search)
    sub.add_parser("collections", help="列出全部分类").set_defaults(func=cmd_collections)
    c = sub.add_parser("collection", help="按分类名列出文献")
    c.add_argument("name")
    c.add_argument("--limit", type=int, default=50)
    c.set_defaults(func=cmd_collection)
    r = sub.add_parser("recent", help="最近文献")
    r.add_argument("limit", type=int, nargs="?", default=20)
    r.set_defaults(func=cmd_recent)
    d = sub.add_parser("detail", help="条目详情（含摘要与附件）")
    d.add_argument("item_id", type=int)
    d.set_defaults(func=cmd_detail)
    n = sub.add_parser("notes", help="条目下的笔记")
    n.add_argument("item_id", type=int)
    n.add_argument("--limit", type=int, default=20)
    n.set_defaults(func=cmd_notes)
    t = sub.add_parser("tags", help="标签统计")
    t.add_argument("--limit", type=int, default=30)
    t.set_defaults(func=cmd_tags)
    e = sub.add_parser("export", help="导出 CSV/RIS")
    e.add_argument("--format", choices=["csv", "ris"], default="csv")
    e.add_argument("--limit", type=int, default=10000)
    e.set_defaults(func=cmd_export)

    args = p.parse_args()
    copy_path, tmp = snapshot()
    try:
        con = connect(copy_path)
        try:
            args.func(con.cursor(), args)
        finally:
            con.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)

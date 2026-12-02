#!/usr/bin/env python3
"""Bounded, offline search over the local meme database (Python stdlib only)."""

import argparse
import json
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata

ROOT = Path(__file__).resolve().parent.parent
BODY_FIELDS = ("summary", "origin", "usage", "other")
FIELDS = ("title", "slug", "tags", "usage", "origin", "other", "summary", "aliases")


def normalize(value):
    return unicodedata.normalize("NFKC", value or "").strip().casefold()


def keywords(query):
    term = normalize(query).strip(" \t\r\n，。！？?!：:、\"'“”‘’「」『』")
    term = re.sub(r"^(?:请问一下|请问|帮我查一下|帮我查查|帮我查|查一下|解释一下)\s*", "", term)
    term = re.sub(r"(?:到底)?(?:是什么梗|是啥梗|什么意思|啥意思|是什么黑话|是什么缩写|是什么意思|的意思是什么|怎么接梗|怎么接)(?:啊|呀|呢|吗)?$", "", term)
    return term.strip(" \t\r\n，。！？?!：:、\"'“”‘’「」『』")


def aliases_for(row):
    return [normalize(x) for x in re.split(r"[,，;；\n]", row["aliases"] or "") if x.strip()]


def rank(row, raw, term, full_text=False, exact=False):
    title = normalize(row["title"])
    if exact:
        return (0, "exact_title") if title == raw else None
    candidates = {raw, term} - {""}
    aliases = aliases_for(row)
    if title and title in candidates:
        return 0, "exact_title"
    if any(alias in candidates for alias in aliases):
        return 1, "exact_alias"
    if normalize(row["slug"]) in candidates:
        return 2, "exact_slug"
    if len(title) >= 2 and title in raw:
        return 3, "title_in_query"
    if any(len(alias) >= 2 and alias in raw for alias in aliases):
        return 4, "alias_in_query"
    if len(term) >= 3 and term in title:
        return 5, "query_in_title"
    if len(term) >= 3 and any(term in alias for alias in aliases):
        return 6, "query_in_alias"
    if full_text and any(term in normalize(row[field]) for field in BODY_FIELDS + ("tags",)):
        return 7, "full_text"
    return None


def connect(path):
    if not path.is_file():
        raise FileNotFoundError("本地词库不存在，请先运行 scripts/download_database.py 完成初始化。")
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection


def search(connection, query, limit=3, max_chars=1000, full_text=False, exact=False):
    raw, term = normalize(query), keywords(query)
    if not term:
        raise ValueError("查询不能为空，也不能只有问梗句式。")
    hits = []
    for row in connection.execute("SELECT " + ", ".join(FIELDS) + " FROM memes"):
        match = rank(row, raw, term, full_text, exact)
        if match is not None:
            priority, kind = match
            length_order = -len(row["title"]) if priority in (3, 4) else len(row["title"])
            hits.append((priority, length_order, row["title"], kind, row))
    hits.sort(key=lambda hit: hit[:3])
    entries = []
    for _, _, _, kind, row in hits[:limit]:
        entry = {field: row[field] or "" for field in FIELDS}
        entry["match_type"] = kind
        truncated = []
        for field in BODY_FIELDS:
            if len(entry[field]) > max_chars:
                entry[field] = entry[field][:max_chars] + "…"
                truncated.append(field)
        entry["truncated_fields"] = truncated
        entries.append(entry)
    return {"query": query, "keyword": term, "found": bool(hits),
            "total_matches": len(hits), "returned": len(entries), "entries": entries}


def bounded_int(low, high):
    def parse(value):
        number = int(value)
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"应在 {low} 到 {high} 之间")
        return number
    return parse


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?")
    parser.add_argument("--limit", type=bounded_int(1, 10), default=3)
    parser.add_argument("--max-chars", type=bounded_int(100, 10000), default=1000)
    parser.add_argument("--exact", action="store_true", help="Match title only")
    parser.add_argument("--full-text", action="store_true", help="Also search body and tags")
    parser.add_argument("--stats", action="store_true")
    args = parser.parse_args()
    if not args.stats and (not args.query or not args.query.strip()):
        parser.error("请提供查询词，或使用 --stats")
    connection = None
    try:
        connection = connect(ROOT / "data" / "memes.db")
        meta = dict(connection.execute("SELECT key, value FROM meta"))
        info = {"source": meta.get("source", "cnmeme.wiki"),
                "built_at": meta.get("built_at"), "offline": True}
        if args.stats:
            result = {"database": info, "count": connection.execute("SELECT COUNT(*) FROM memes").fetchone()[0]}
        else:
            result = search(connection, args.query, args.limit, args.max_chars, args.full_text, args.exact)
            result["database"] = info
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (sqlite3.Error, OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    finally:
        if connection is not None:
            connection.close()


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Fetch a pinned third-party data snapshot; do not overwrite existing files."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM_COMMIT = "588ec315a3c231e38e59ee00a79316d8eea2b3cb"
URL = f"https://raw.githubusercontent.com/thawline/dsh-memewiki/{UPSTREAM_COMMIT}/data/memes.db"
EXPECTED_SHA256 = "747f11f45a6d2b3dabd591932594c18d5f872ce85129d4c6fc8a3f9d106f0e48"
EXPECTED_COUNT = 6792
MAX_BYTES = 64 * 1024 * 1024
REQUIRED_FIELDS = {"title", "slug", "tags", "usage", "origin", "other", "summary", "aliases"}


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify(path):
    if digest(path) != EXPECTED_SHA256:
        raise ValueError("词库 SHA-256 与固定快照不一致，未安装该文件。")
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        if connection.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("词库完整性检查失败。")
        fields = {row[1] for row in connection.execute("PRAGMA table_info(memes)")}
        if not REQUIRED_FIELDS <= fields:
            raise ValueError("词库表结构不符合查询器要求。")
        count = connection.execute("SELECT COUNT(*) FROM memes").fetchone()[0]
        if count != EXPECTED_COUNT:
            raise ValueError("词库条目数与固定快照不一致。")
        return {"count": count, "sha256": EXPECTED_SHA256}
    finally:
        connection.close()


def copy_bounded(source, target):
    count = 0
    while True:
        chunk = source.read(1024 * 1024)
        if not chunk:
            break
        count += len(chunk)
        if count > MAX_BYTES:
            raise ValueError("词库文件超过允许的大小。")
        target.write(chunk)


def install(target, source_file=None):
    target = Path(target).resolve()
    if target.exists():
        info = verify(target)
        return {"status": "already_present", "path": str(target), **info}
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".part", delete=False) as out:
            temporary = Path(out.name)
            if source_file is not None:
                with Path(source_file).open("rb") as source:
                    copy_bounded(source, out)
            else:
                request = Request(URL, headers={"User-Agent": "MemeWarehouse/1.0"})
                with urlopen(request, timeout=60) as response:
                    copy_bounded(response, out)
        info = verify(temporary)
        # Exclusive creation protects an existing file even if another process
        # created it while the download was running.
        created = False
        try:
            with temporary.open("rb") as source, target.open("xb") as out:
                created = True
                shutil.copyfileobj(source, out)
        except BaseException:
            if created:
                target.unlink(missing_ok=True)
            raise
        return {"status": "installed", "path": str(target), **info}
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-file", type=Path, help="Import the same pinned snapshot from a local file")
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "memes.db")
    args = parser.parse_args()
    try:
        result = install(args.output, args.source_file)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, sqlite3.Error, ValueError, URLError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Observable search and initialization behavior, with synthetic data only."""

import hashlib
import importlib.util
import io
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


searcher = load("search_memes")
downloader = load("download_database")


def make_fixture(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("CREATE TABLE memes(title,slug,tags,usage,origin,other,summary,aliases)")
    connection.executemany("INSERT INTO memes VALUES(?,?,?,?,?,?,?,?)", [
        ("测试长梗", "test-meme", "标签", "示例正文" * 100, "来源", "", "摘要", "别名, ALIAS"),
        ("长梗", "short-meme", "", "", "", "", "", ""),
    ])
    connection.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)")
    connection.commit()
    connection.close()


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "memes.db"
        make_fixture(self.path)
        self.connection = searcher.connect(self.path)
        self.addCleanup(self.connection.close)

    def search(self, query, **kwargs):
        return searcher.search(self.connection, query, **kwargs)

    def test_question_and_alias_and_slug(self):
        for query, kind in [("请问测试长梗是什么意思？", "exact_title"),
                            ("ＡＬＩＡＳ", "exact_alias"), ("test-meme", "exact_slug")]:
            with self.subTest(query=query):
                self.assertEqual(self.search(query)["entries"][0]["match_type"], kind)

    def test_sentence_prefers_longer_title(self):
        result = self.search("有人说测试长梗，是什么情况")
        self.assertEqual(result["entries"][0]["title"], "测试长梗")

    def test_reverse_contains_and_short_term(self):
        self.assertEqual(self.search("测试长")["entries"][0]["match_type"], "query_in_title")
        self.assertFalse(self.search("测试")["found"])
        self.assertTrue(self.search("长梗")["found"])
        self.assertFalse(self.search("测试长", exact=True)["found"])

    def test_full_text_is_opt_in_and_bounded(self):
        self.assertFalse(self.search("正文")["found"])
        entry = self.search("正文", full_text=True, limit=1, max_chars=100)["entries"][0]
        self.assertEqual(entry["match_type"], "full_text")
        self.assertLessEqual(len(entry["usage"]), 101)
        self.assertIn("usage", entry["truncated_fields"])

    def test_no_match_and_sql_like_input(self):
        self.assertFalse(self.search("不存在_987654321")["found"])
        self.assertFalse(self.search("x' OR 1=1 --")["found"])

    def test_empty_input_and_read_only(self):
        with self.assertRaises(ValueError):
            self.search("是什么梗？")
        with self.assertRaises(sqlite3.OperationalError):
            self.connection.execute("DELETE FROM memes")
        with self.assertRaises(FileNotFoundError):
            searcher.connect(self.path.parent / "absent.db")


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.source = self.root / "source.db"
        make_fixture(self.source)
        self.hash = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.patch_hash = patch.object(downloader, "EXPECTED_SHA256", self.hash)
        self.patch_count = patch.object(downloader, "EXPECTED_COUNT", 2)
        self.patch_hash.start()
        self.patch_count.start()
        self.addCleanup(self.patch_hash.stop)
        self.addCleanup(self.patch_count.stop)

    def test_import_and_repeat_preserve_file(self):
        target = self.root / "data" / "memes.db"
        self.assertEqual(downloader.install(target, self.source)["status"], "installed")
        self.assertEqual(downloader.install(target, self.source)["status"], "already_present")
        self.assertEqual(target.read_bytes(), self.source.read_bytes())

    def test_bad_hash_not_installed_and_temporary_cleaned(self):
        source = self.root / "bad.db"
        source.write_bytes(b"invalid")
        target = self.root / "data" / "memes.db"
        with self.assertRaises(ValueError):
            downloader.install(target, source)
        self.assertFalse(target.exists())
        self.assertEqual(list(target.parent.glob("*.part")), [])

    def test_existing_different_data_not_overwritten(self):
        target = self.root / "memes.db"
        target.write_bytes(b"my local data")
        with self.assertRaises(ValueError):
            downloader.install(target, self.source)
        self.assertEqual(target.read_bytes(), b"my local data")

    def test_schema_and_count_validated_after_hash(self):
        invalid = self.root / "invalid-schema.db"
        connection = sqlite3.connect(invalid)
        connection.execute("CREATE TABLE memes(title)")
        connection.close()
        with patch.object(downloader, "EXPECTED_SHA256", downloader.digest(invalid)):
            with self.assertRaisesRegex(ValueError, "表结构"):
                downloader.verify(invalid)
        with patch.object(downloader, "EXPECTED_COUNT", 3):
            with self.assertRaisesRegex(ValueError, "条目数"):
                downloader.verify(self.source)

    def test_download_uses_pinned_url_and_verifies_response(self):
        response = io.BytesIO(self.source.read_bytes())
        with patch.object(downloader, "urlopen", return_value=response) as mocked:
            result = downloader.install(self.root / "downloaded.db")
        request = mocked.call_args.args[0]
        self.assertIn(downloader.UPSTREAM_COMMIT, request.full_url)
        self.assertEqual(result["sha256"], self.hash)

    def test_size_limit(self):
        with patch.object(downloader, "MAX_BYTES", 2):
            with self.assertRaises(ValueError):
                downloader.copy_bounded(io.BytesIO(b"too large"), io.BytesIO())


if __name__ == "__main__":
    unittest.main()

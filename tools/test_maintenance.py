"""版本与清理命令在隔离的项目、用户缓存、临时目录中运行。"""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from test_install_integrity import install
import adflow_verify
from adflow import maintenance as m
from adflow.ops import writer


class Response(io.BytesIO):
    headers = {"ETag": '"abc"'}


def metadata(tag="v99.0.0", **extra):
    return Response(json.dumps(dict({"tag_name": tag, "prerelease": False, "draft": False}, **extra)).encode())


class Isolated(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "target"
        install(self.root)
        self.cache = self.home / "cache" / "ad-flow"
        self.staging = self.home / "temp"
        self.staging.mkdir()
        self.env = patch.dict(os.environ, XDG_CACHE_HOME=str(self.cache.parent),
                              ADFLOW_NO_UPDATE_CHECK="0", ADFLOW_UPDATE_REPO=m.REPO)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.tempdir = patch("tempfile.gettempdir", return_value=str(self.staging))
        self.tempdir.start()
        self.addCleanup(self.tempdir.stop)
        self.net = patch.object(m, "request", side_effect=AssertionError("禁止真实网络"))
        self.http = self.net.start()
        self.addCleanup(self.net.stop)

    def cli(self, *args, code=0):
        out = io.StringIO()
        with redirect_stdout(out):
            status = adflow_verify.main([str(self.root), "--json", *args])
        self.assertEqual(status, code, out.getvalue())
        return json.loads(out.getvalue())


class ReleaseTests(Isolated):
    def test_dropped_response_does_not_delay_or_overwrite_cache(self):
        unblock = threading.Event()

        def delayed(*args):
            unblock.wait(2)
            return metadata()

        self.http.side_effect = delayed
        try:
            with patch.object(m, "PROBE_TIMEOUT", 0.02):
                self.assertIn("超时", self.cli("--check-update")["update"]["error"])
        finally:
            unblock.set()
        data = self.cli("--check-update")["update"]
        self.assertTrue(data["cached"])
        self.assertFalse(data["available"])
        self.assertEqual(self.http.call_count, 1)

    def test_concurrent_and_corrupt_caches_do_not_break_checks(self):
        self.cache.mkdir(parents=True)
        with writer(self.cache):
            self.cli()
        self.http.assert_not_called()
        self.http.side_effect = [TimeoutError("backoff"), metadata()]
        self.cli("--check-update")
        path = self.cache / "update-check.json"
        info = json.loads(path.read_bytes())
        info.update(available=True, release_url="https://invalid.invalid/")
        path.write_text(json.dumps(info))
        self.assertTrue(self.cli("--check-update")["update"]["available"])
        self.assertEqual(self.http.call_count, 2)

    def test_refresh_cache_etag_and_numeric_version(self):
        self.http.side_effect = [metadata(), HTTPError("url", 304, "", {}, None), metadata("v1.0.0")]
        with patch.object(m.time, "time", return_value=100000) as clock:
            first = self.cli("--check-update")
            self.assertEqual(first["summary"]["codes"], {"UPDATE_AVAILABLE": {"ADVISORY": 1}})
            self.assertIn("releases/tag/v99.0.0", first["findings"][0]["msg"])
            self.assertGreater(m.version("1.10.0"), m.version("v1.9.0"))
            clock.return_value += 86399
            self.assertTrue(m.check_update(self.home / "other")["cached"])
            self.assertEqual(self.cli("--compact")["summary"]["advisories"], 1)
            self.assertEqual(self.http.call_count, 1)
            clock.return_value += 1
            self.assertTrue(self.cli("--check-update")["update"]["available"])
            self.assertEqual(self.http.call_args[0][1:], (3, '"abc"'))
            self.assertFalse(self.cli("--check-update", "--force")["update"]["available"])
            self.assertEqual(self.http.call_count, 3)

    def test_network_failure_cools_down_without_breaking_checks(self):
        self.http.side_effect = [metadata(), TimeoutError("timeout"), HTTPError("url", 429, "", {}, None)]
        self.cli("--check-update")
        result = self.cli("--check-update", "--force")["update"]
        self.assertIn("timeout", result["error"])
        self.assertEqual(result["latest_version"], "99.0.0")
        self.assertEqual(self.cli()["findings"], [])
        self.assertTrue(self.cli("--check-update")["update"]["cached"])
        self.assertIn("429", self.cli("--check-update", "--force")["update"]["error"])
        self.assertEqual(self.http.call_count, 3)

    def test_disabled_unwritable_and_scoped_commands_never_call_api(self):
        with patch.dict(os.environ, ADFLOW_NO_UPDATE_CHECK="1"):
            self.assertTrue(self.cli("--check-update", "--force")["update"]["disabled"])
            self.cli()
        self.cli("--mode", "init")
        self.cli("--ready")
        self.cli("--next-id", "task")
        self.cli("--topic", "Core", "--scope", "active")
        self.assertFalse(self.cache.exists())
        with patch.dict(os.environ, XDG_CACHE_HOME=str(self.root)):
            self.assertIn("error", self.cli("--check-update")["update"])
            self.assertFalse((self.root / "ad-flow").exists())
        self.cache.parent.write_text("file")
        self.assertIn("error", self.cli("--check-update")["update"])
        self.http.assert_not_called()

    def test_bad_responses_cache_corruption_and_repo_change(self):
        self.http.side_effect = [metadata(draft=True), metadata(prerelease=True), metadata("v1.0.0-rc"),
                                 Response(b"invalid"), metadata(), metadata("v1.0.0")]
        for _ in range(4):
            self.assertIn("error", self.cli("--check-update", "--force")["update"])
        (self.cache / "update-check.json").write_text("[]")
        self.assertTrue(self.cli("--check-update")["update"]["available"])
        with patch.dict(os.environ, ADFLOW_UPDATE_REPO="other/repo"):
            self.assertFalse(self.cli("--check-update")["update"]["cached"])
            self.assertIn("other/repo", self.http.call_args[0][0])

    def test_redirect_guard_and_error_exit(self):
        for url in ("http://api.github.com/", "https://github.com.example.org/", "https://github.com@evil.org/"):
            with self.assertRaises(ValueError):
                m.GitHubRedirect().redirect_request(None, None, 302, "", {}, url)
        self.http.side_effect = [metadata()]
        (self.root / "docs/devel/task/index.json").write_text("{")
        found = self.cli(code=4)
        self.assertIn("UPDATE_AVAILABLE", found["summary"]["codes"])
        self.assertGreater(found["summary"]["errors"], 0)

    def test_maintenance_is_exclusive(self):
        for args in ("--force", "--clean --mode init", "--clean --target invalid", "--target backup",
                     "--check-update --record", "--clean --plan --apply x", "--upgrade 2.0.0 --clean",
                     "--clean --plan --confirm-quote abcd", "--check-update --topic X", "--clean --batch a"):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                adflow_verify.main(args.split())
            self.assertEqual(caught.exception.code, 2)


class CleanupTests(Isolated):
    def setUp(self):
        super().setUp()
        self.local = self.root / "local"
        self.backup = self.root / "_adflow_backup" / "upgrade_snapshot"
        for path in (self.local, self.backup):
            path.mkdir(parents=True)
            (path / "data").write_bytes(b"abc")
        self.cache.mkdir(parents=True)
        self.entry = self.cache / "update-check.json"
        self.entry.write_text("{}")

    def test_cache_selection_and_locks(self):
        keep = self.cache / "unrelated"
        keep.write_text("keep")
        pool = self.root / "scripts/__pycache__"
        pool.mkdir(exist_ok=True)
        owned = pool / "adflow_verify.cpython-39.pyc"
        other = pool / "other.cpython-39.pyc"
        owned.touch()
        other.touch()
        dirs = [self.staging / ("adflow-upgrade-" + s * 8) for s in "abcd"]
        for item in dirs:
            item.mkdir(mode=0o700)
        for item in dirs[:2]:
            (item / m.MARKER).write_text(str(self.root))
        (dirs[2] / m.MARKER).write_text(str(self.home / "other"))
        with writer(dirs[1]):
            preview = self.cli("--clean", "--plan")["clean"]
            self.assertTrue(self.entry.exists())
            self.assertEqual(preview["files"], 3)
            self.cli("--clean")
            self.assertFalse(owned.exists() or self.entry.exists() or dirs[0].exists())
            self.assertEqual(self.cli("--clean")["clean"]["removed"], [])
        self.assertTrue(all(p.exists() for p in [other, keep, self.local, self.backup] + dirs[1:]))

    def test_protected_targets_require_fresh_combined_plan(self):
        args = ["--clean", "--target", "local,backup", "--target", "cache"]
        self.cli(*args, code=4)
        plan = self.cli(*args, "--plan")["clean"]
        self.assertEqual((plan["files"], plan["bytes"]), (3, 8))
        apply = ["--apply", plan["plan_id"]]
        with patch.object(sys.stdin, "isatty", return_value=False):
            self.cli(*args, *apply, code=4)
        self.cli(*args, *apply, "--confirm-quote", "已确认", code=4)
        quote = ["--confirm-quote", "确认删除本轮清单中的 local、备份与缓存"]
        self.cli("--clean", "--target", "local", *apply, *quote, code=4)
        (self.local / "data").write_bytes(b"xyz")
        self.cli(*args, *apply, *quote, code=4)
        self.assertTrue(self.entry.exists() and self.backup.exists())
        apply[1] = self.cli(*args, "--plan")["clean"]["plan_id"]
        data = self.cli(*args, *apply, *quote)["clean"]
        self.assertEqual(len(data["removed"]), len(plan["entries"]))
        self.assertFalse(self.local.exists() or self.backup.exists() or self.entry.exists())
        self.assertTrue((self.root / "docs/index.json").is_file())

    def test_links_and_journal_refuse_entire_operation(self):
        outside = self.home / "outside"
        outside.write_text("untouched")
        link = self.local / "unsafe"
        link.symlink_to(outside)
        self.cli("--clean", "--target", "local,cache", "--plan", code=4)
        self.assertTrue(self.entry.exists())
        link.unlink()
        (self.root / m.JOURNAL).write_text("{}")
        self.cli("--clean", code=4)
        self.assertTrue(self.entry.exists())
        self.assertEqual(outside.read_text(), "untouched")

    def test_tty_rechecks_after_confirmation_and_rejects_negation(self):
        args = ["--clean", "--target", "local"]
        plan = self.cli(*args, "--plan")["clean"]
        args.extend(["--apply", plan["plan_id"]])
        self.cli(*args, "--confirm-quote", "不要删除 local", code=4)

        def answer():
            (self.local / "data").write_bytes(b"new")
            return "local\n"

        with patch.object(sys.stdin, "isatty", return_value=True), redirect_stderr(io.StringIO()):
            with patch.object(sys.stdin, "readline", side_effect=answer):
                self.cli(*args, code=4)
        self.assertEqual((self.local / "data").read_bytes(), b"new")

    def test_cache_rejects_links_and_does_not_cross_project_boundary(self):
        self.entry.unlink()
        self.entry.symlink_to(self.local / "data")
        self.cli("--clean", code=4)
        self.assertEqual((self.local / "data").read_bytes(), b"abc")
        self.entry.unlink()
        self.entry.touch()
        self.cli("--clean")
        self.assertFalse(self.cache.exists())
        self.assertEqual(self.cli("--clean")["clean"]["removed"], [])

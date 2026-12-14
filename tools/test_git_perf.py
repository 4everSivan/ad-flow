#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T07 回归：next_id --no-merged 分支剪枝与 workspace porcelain=v2 边界单测。"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import adflow_verify as av  # noqa: E402
from adflow.query import next_id  # noqa: E402
from adflow.views import workspace  # noqa: E402


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=str(cwd), check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class GitPerfTests(unittest.TestCase):
    def _init_repo(self, root):
        _git(root, "init", "-q")
        _git(root, "config", "user.email", "test@adflow.local")
        _git(root, "config", "user.name", "Test")

    def test_next_id_skips_merged_branches_and_sees_unmerged(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_repo(root)
            (root / "docs/devel/task").mkdir(parents=True)
            (root / "docs/devel/task/T01.json").write_text("{}", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "init T01")

            # 创建已合入分支（含 T02），合入主干后应被 --no-merged HEAD 跳过
            _git(root, "checkout", "-q", "-b", "feat/merged")
            (root / "docs/devel/task/T02.json").write_text("{}", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "add T02")
            _git(root, "checkout", "-q", "-")
            _git(root, "merge", "-q", "--no-ff", "feat/merged", "-m", "merge T02")

            ctx = av.Ctx(root)
            nid, basis = next_id(ctx, "task")
            self.assertEqual(nid, "T03")
            self.assertEqual(basis["scanned"]["branches"], 0)

            # 创建未合入分支（含 T05），切回主干后应被发现且仅扫描该未合入分支
            _git(root, "checkout", "-q", "-b", "feat/unmerged")
            (root / "docs/devel/task/T05.json").write_text("{}", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "add T05")
            _git(root, "checkout", "-q", "-")

            ctx2 = av.Ctx(root)
            nid2, basis2 = next_id(ctx2, "task")
            self.assertEqual(nid2, "T06")
            self.assertEqual(basis2["max"], "T05")
            self.assertEqual(basis2["scanned"]["branches"], 1)

    def test_next_id_handles_unborn_head_and_non_git(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_repo(root)  # 空仓，无 HEAD
            (root / "docs/devel/change").mkdir(parents=True)
            (root / "docs/devel/change/C003.json").write_text("{}", encoding="utf-8")
            nid, _ = next_id(av.Ctx(root), "change")
            self.assertEqual(nid, "C004")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)  # 非 Git 目录
            (root / "docs/devel/change").mkdir(parents=True)
            (root / "docs/devel/change/C002.json").write_text("{}", encoding="utf-8")
            nid, basis = next_id(av.Ctx(root), "change")
            self.assertEqual(nid, "C003")
            self.assertEqual(basis["scanned"]["branches"], 0)

    def test_workspace_porcelain_v2_states_and_low_git_calls(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._init_repo(root)
            # 空仓（无提交）
            info_empty = workspace(av.Ctx(root))
            self.assertIsNone(info_empty["head"])
            self.assertIsNone(info_empty["snapshot"])

            (root / "a.txt").write_text("v1\n", encoding="utf-8")
            (root / "b.txt").write_text("v1\n", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "init")

            # staged + unstaged + untracked
            (root / "a.txt").write_text("v2\n", encoding="utf-8")
            _git(root, "add", "a.txt")
            (root / "b.txt").write_text("v2\n", encoding="utf-8")
            (root / "c.txt").write_text("new\n", encoding="utf-8")

            calls = []
            orig = subprocess.run

            def counted(cmd, *a, **kw):
                if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "git":
                    calls.append(cmd)
                return orig(cmd, *a, **kw)

            with mock.patch.object(subprocess, "run", side_effect=counted):
                info = workspace(av.Ctx(root))

            self.assertIsNotNone(info["head"])
            self.assertIsNotNone(info["branch"])
            self.assertEqual(info["staged"], ["a.txt"])
            self.assertEqual(info["unstaged"], ["b.txt"])
            self.assertEqual(info["untracked"], ["c.txt"])
            self.assertIsNotNone(info["snapshot"])
            self.assertLessEqual(len(calls), 3, "workspace() git 子进程数应 <= 3: %r" % calls)

            # detached HEAD
            _git(root, "checkout", "-q", "--detach", "HEAD")
            info_det = workspace(av.Ctx(root))
            self.assertIsNotNone(info_det["head"])
            self.assertIsNone(info_det["branch"])

    def test_workspace_subdirectory_project_relative_paths(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            self._init_repo(repo)
            sub = repo / "apps" / "svc"
            sub.mkdir(parents=True)
            (sub / "main.py").write_text("x = 1\n", encoding="utf-8")
            _git(repo, "add", ".")
            _git(repo, "commit", "-q", "-m", "init")

            (sub / "main.py").write_text("x = 2\n", encoding="utf-8")
            (sub / "extra.py").write_text("y = 1\n", encoding="utf-8")
            info = workspace(av.Ctx(sub))
            self.assertEqual(info["unstaged"], ["main.py"])
            self.assertEqual(info["untracked"], ["extra.py"])
            self.assertIsNotNone(info["snapshot"])


if __name__ == "__main__":
    unittest.main()

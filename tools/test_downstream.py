"""已发布版本的项目能否装上当前工作树：有内置升级器的由旧版自己执行，更早的由当前升级器执行。

C018 与 C027 的 precheck 指向本文件。
"""
from contextlib import redirect_stdout
import io
from pathlib import Path
import subprocess
import tempfile
import unittest

import check_downstream as cd
from adflow.upgrade import AGENTS, READMES
from test_install_integrity import install

OWN = "\n---\n\n## 附：项目既有约定\n\n- 本节 `%s` 由项目维护，  空格与标点原样保留。\n"


class DownstreamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        done = subprocess.run(["git", "describe", "--tags", "--abbrev=0"], cwd=str(cd.REPO), stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, universal_newlines=True)
        if done.returncode:
            raise unittest.SkipTest("没有发布标签；取回标签后启用")
        cls.tag = done.stdout.strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.old, self.root = Path(tmp.name) / "old", Path(tmp.name) / "project"
        self.old.mkdir()
        self.root.mkdir()

    def release(self, tag, like=None):
        self.assertTrue(cd.released(tag, self.old))
        install(self.root, self.old, like)
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.email=test@example.test", "-c", "user.name=Fixture", *args],
                                       cwd=str(self.root), universal_newlines=True)

    def check(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "project")
        out = io.StringIO()
        with redirect_stdout(out):
            code = cd.main([str(self.root)])
        self.assertEqual(self.git("status", "--porcelain"), "", "不得写入原项目")
        return code, out.getvalue()

    def add_own_sections(self):
        for rel in sorted(READMES | {AGENTS}):
            with (self.root / rel).open("a", encoding="utf-8") as out:
                out.write(OWN % rel)

    def test_released_upgrader_keeps_sections_added_at_the_end(self):
        self.release(self.tag)
        installed = sum(map(len, cd.own_lines(self.root, self.old, self.tag.lstrip("v")).values()))
        self.add_own_sections()
        code, text = self.check()
        self.assertEqual(code, 0, text)
        self.assertIn("旧版自带升级器", text)
        self.assertIn("项目自有内容 %d 行，丢失 0 行" % (installed + 3 * len(READMES | {AGENTS})), text)

    def upgrade_from(self, tag):
        """没有内置升级器的旧项目，从技能包用当前升级器升级；同时是一个带 workflow.yaml 的技能项目。"""
        self.release(tag, cd.REPO)
        self.add_own_sections()
        for name in ("SKILL.md", "workflow.yaml"):
            (self.root / name).write_text("skill: other\n", encoding="utf-8")
        code, text = self.check()
        self.assertEqual(code, 0, text)
        self.assertIn("（当前升级器）", text)
        self.assertRegex(text, r"丢失 0 行，复核 Exit 0")

    def test_patched_verifier_in_an_old_project_is_kept(self):
        self.release("v1.7.0", cd.REPO)
        with (self.root / "scripts/adflow_verify.py").open("a", encoding="utf-8") as out:
            out.write("# local patch\n")
        code, text = self.check()
        self.assertEqual(code, 1)
        self.assertIn("保留原件 scripts/adflow_verify.py。确认这些改动可以放弃后，用 v1.7.0 的同名文件还原再重试", text)

    def test_conflicting_rewrite_is_reported(self):
        self.release(self.tag)
        rel = "docs/README.md"
        before = (self.old / "templates/docs/README.md.tpl").read_text(encoding="utf-8").splitlines()
        after = set((cd.REPO / "templates/docs/README.md.tpl").read_text(encoding="utf-8").splitlines())
        changed = [line for line in before if line.strip() and line not in after and "created" not in line]
        if not changed:
            self.skipTest("本版未改动该文档")
        path = self.root / rel
        text = path.read_text(encoding="utf-8")
        self.assertIn(changed[0], text)
        path.write_text(text.replace(changed[0], "项目改写了这一段。"), encoding="utf-8")
        code, text = self.check()
        self.assertEqual(code, 1)
        self.assertIn("无法安全合并 " + rel, text)


# 每个没有升级清单的发布版各一例，分开执行以便并行。
for _tag in ("v1.4.0", "v1.5.0", "v1.6.0", "v1.7.0", "v1.8.0", "v1.8.1", "v1.9.0"):
    setattr(DownstreamTests, "test_upgrade_from_" + _tag.replace(".", "_"),
            lambda self, tag=_tag: self.upgrade_from(tag))


if __name__ == "__main__":
    unittest.main()

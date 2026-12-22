# -*- coding: utf-8 -*-
"""初始化文档中的快照步骤与可选 CI 模板：直接运行文档和模板里的原文，不另写一份实现。"""
import re
import subprocess
from pathlib import Path

from test_collaboration import CollaborationFixture, fixture

INIT = fixture.REPO / "references/09-initialization.md"
CI = fixture.REPO / "templates/ci/adflow.yml"


class SnapshotStepTests(CollaborationFixture):
    def script(self, *paths):
        text = INIT.read_text(encoding="utf-8")
        body = re.search(r"snapshot-begin -->\n```sh\n(.*?)```\n<!-- @adflow:snapshot-end", text, re.S).group(1)
        self.assertEqual(body.count("set -- docs README.md\n"), 1)
        return body.replace("set -- docs README.md\n", "set -- %s\n" % " ".join("'%s'" % p for p in paths))

    def run_script(self, *paths):
        return subprocess.run(["sh", "-c", self.script(*paths)], cwd=str(self.root),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)

    def prepare(self):
        self.write("README.md", "# 原项目\n")
        self.write("docs/guide/使用 说明.md", "正文\n")
        self.write("docs/index.html", "<h1>site</h1>\n")
        self.write(".gitignore", "node_modules\n/_adflow_backup/\n")
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-qm", "project")

    def test_tracked_documents_stay_in_place(self):
        self.prepare()
        before = self.snapshot()
        done = self.run_script("docs", "README.md")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(self.git("status", "--porcelain"), "")  # 无删除，快照被忽略
        after = self.snapshot()
        self.assertEqual({k: v for k, v in after.items() if not k.startswith("_adflow_backup/")}, before)
        copied = {k[len("_adflow_backup/original_docs/"):]: v for k, v in after.items()
                  if k.startswith("_adflow_backup/")}
        self.assertEqual(copied, {k: v for k, v in before.items() if k == "README.md" or k.startswith("docs/")})

    def test_existing_snapshot_is_never_overwritten(self):
        self.prepare()
        self.write("_adflow_backup/original_docs/README.md", "旧快照\n")
        before = self.snapshot()
        done = self.run_script("docs", "README.md")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("snapshot already exists: README.md", done.stdout)
        self.assertEqual(before, self.snapshot())


class CiTemplateTests(CollaborationFixture):
    def step(self):
        """取出模板中 run: 块的原文，按 GitHub 默认的 shell 选项执行。"""
        body = CI.read_text(encoding="utf-8").split("        run: |\n", 1)[1]
        script = "\n".join(line[10:] for line in body.splitlines())
        scripts = self.root / "scripts"
        if not scripts.exists():
            scripts.symlink_to(fixture.REPO / "scripts", target_is_directory=True)
        done = subprocess.run(["bash", "-e", "-c", script], cwd=str(self.root), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)
        return done.returncode, done.stdout

    def test_pass_warning_and_violation(self):
        self.create(("--design-topic", "Core", "--title", "排序", "--branch", "fix/a", "--card-version", "1.0.0"))
        code, output = self.step()
        self.assertEqual((code, "::warning::" in output), (0, False), output)
        card = self.read(self.change_path)
        self.write_json(self.change_path, dict(card, is_hotfix=True))  # 未闭环 Hotfix：Exit 6
        code, output = self.step()
        self.assertEqual((code, "::warning::" in output), (0, True), output)
        self.write_json(self.change_path, dict(card, status="closed"))  # 手改终态：Exit 4
        code, output = self.step()
        self.assertEqual((code, "::warning::" in output), (4, False), output)

    def test_history_and_scope(self):
        text = CI.read_text(encoding="utf-8")
        self.assertIn("fetch-depth: 0", text)
        self.assertIn("contents: read", text)
        self.assertIn('ADFLOW_NO_UPDATE_CHECK: "1"', text)
        workflow = (fixture.REPO / "workflow.yaml").read_text(encoding="utf-8")
        self.assertIn('template: "templates/ci/adflow.yml"', workflow)
        installed = re.findall(r"manifest-begin (?:install|required|upgrade).*?manifest-end", workflow, re.S)
        self.assertFalse([b for b in installed if "adflow.yml" in b], "可选资产不得进入 24 个治理文件")


del CollaborationFixture  # 只导入夹具，避免被重复发现

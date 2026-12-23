"""安装完整性与只读无副作用回归（P1-5、P2-1）。

一次性目标项目按 workflow.yaml 的真实安装映射生成；已安装命令在目标目录内以干净环境运行
（去掉 PYTHONPATH / PYTHONDONTWRITEBYTECODE / PYTHONPYCACHEPREFIX），不依赖源仓导入路径。
宿主解释器若默认把字节码写到项目外（如 macOS 自带 Python），用 -I 隔离以复现标准 CPython 行为。
"""
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import check_package
import test_scaffold as fixture
from test_collaboration import CollaborationFixture

REPO = fixture.REPO
TOOL = fixture.TOOL
sys.path.insert(0, str(REPO / "scripts"))
from adflow.audit import TOOL_ENTRYPOINTS  # noqa: E402
from adflow.core import TOOL_FILES  # noqa: E402
import adflow_verify  # noqa: E402

PLACEHOLDERS = {"MyProject": "Sample", "YYYY-MM-DD": "2026-12-15"}


def clean_env(shim=None):
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX")}
    if shim:
        env["PATH"] = str(shim) + os.pathsep + env.get("PATH", "")
    return env


def isolating_shim(directory):
    """包装脚本按 PATH 查找 python3；垫片以 -I 运行当前解释器，排除宿主的外部缓存默认值。"""
    directory.mkdir(parents=True, exist_ok=True)
    shim = directory / "python3"
    shim.write_text('#!/bin/sh\nexec "%s" -I "$@"\n' % sys.executable, encoding="utf-8")
    shim.chmod(0o755)
    return directory


def install(root, repo=REPO, like=None):
    """按 workflow.yaml 的安装映射逐字复制校验器文件（保留执行位），渲染治理模板的占位符。

    v1.10 之前的发布版没有映射清单，用 like 指定的新版映射定位，旧版没有的文件跳过。
    """
    blocks, problems = check_package.load_blocks(((like or repo) / "workflow.yaml").read_text(encoding="utf-8"))
    assert not problems, problems
    entries = [e for e in check_package.install_entries(blocks) if not like or (repo / e["source"]).is_file()]
    verifier = set(blocks["verifier-files"])
    for entry in entries:
        dest, source = root / entry["dest"], repo / entry["source"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        if entry["dest"] in verifier:
            shutil.copyfile(str(source), str(dest))
            dest.chmod(source.stat().st_mode & 0o777)
        else:
            text = source.read_text(encoding="utf-8")
            for old, new in PLACEHOLDERS.items():
                text = text.replace(old, new)
            dest.write_text(text, encoding="utf-8")
    return entries


class InstalledTarget(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / "target"
        self.entries = install(self.root)
        self.shim = isolating_shim(Path(self.tmp.name) / "shim")

    def run_installed(self, *args, direct=False):
        cmd = ([sys.executable, "-I", str(self.root / "scripts/adflow_verify.py")] if direct
               else [str(self.root / "scripts/adflow-verify")])
        result = subprocess.run(cmd + ["--json", *args], cwd=str(self.root), capture_output=True,
                                text=True, env=clean_env(self.shim))
        return result.returncode, result.stdout, result.stderr

    def run_external(self, *args):
        """可信外部校验：技能包源码校验器检查目标项目。"""
        result = subprocess.run([sys.executable, str(TOOL), str(self.root), "--json", *args],
                                capture_output=True, text=True)
        return result.returncode, json.loads(result.stdout)

    def findings(self, out, code):
        return sorted(f["path"] for f in json.loads(out)["findings"] if f["code"] == code)

    def protected(self):
        verifier = set(TOOL_FILES)
        return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*")
                if p.is_file() and str(p.relative_to(self.root)) not in verifier}


class InstallIntegrityTests(InstalledTarget):
    def test_installed_copy_runs_without_source_and_loads_target_modules(self):
        self.assertEqual(len(self.entries), 36)
        for args in (("--mode", "init"), (), ("--next-id", "change"), ("--topic", "Core", "--scope", "active"),
                     ("--board",)):
            code, out, err = self.run_installed(*args)
            self.assertEqual(code, 0, (args, out, err))
        code, out, err = self.run_installed("--mode", "init", direct=True)
        self.assertEqual(code, 0, err)
        probe = ("import json, sys; sys.path.insert(0, sys.argv[1]); import adflow_verify, adflow, "
                 "adflow.query, adflow.scaffold, adflow.views, adflow.ops; "
                 "print(json.dumps([m.__file__ for m in (adflow_verify, adflow, adflow.query, "
                 "adflow.scaffold, adflow.views, adflow.ops)]))")
        loaded = json.loads(subprocess.check_output([sys.executable, "-I", "-B", "-c", probe,
                                                     str(self.root / "scripts")], text=True))
        self.assertTrue(all(Path(p).resolve().is_relative_to(self.root) if hasattr(Path, "is_relative_to")
                            else str(Path(p).resolve()).startswith(str(self.root)) for p in loaded), loaded)
        self.assertEqual(self.run_external("--mode", "init")[0], 0)

    def damage(self, name):
        scripts = self.root / "scripts"
        if name == "package_version":
            path = scripts / "adflow/__init__.py"
            path.write_text(path.read_text(encoding="utf-8").replace(
                adflow_verify.VERSION, "1.8.1"), encoding="utf-8")
        elif name == "empty_scaffold":
            (scripts / "adflow/scaffold.py").write_text("", encoding="utf-8")
        elif name == "missing_query":
            (scripts / "adflow/query.py").unlink()
        elif name == "mixed_api":
            path = scripts / "adflow/views.py"
            path.write_text(path.read_text(encoding="utf-8").replace("def work_view(", "def board_view("),
                            encoding="utf-8")
        elif name == "mixed_bytes":
            path = scripts / "adflow/ops.py"
            path.write_text(path.read_text(encoding="utf-8") + "\n# older build\n", encoding="utf-8")
        elif name == "wrapper_mode":
            (scripts / "adflow-verify").chmod(0o644)

    def test_damaged_installations_fail_init_with_located_findings(self):
        cases = {
            "package_version": ("TOOL_VERSION_DRIFT", "scripts/adflow/__init__.py"),
            "empty_scaffold": ("TOOL_FILE_INVALID", "scripts/adflow/scaffold.py"),
            "missing_query": ("BASE_FILE_MISSING", "scripts/adflow/query.py"),
            "mixed_api": ("TOOL_FILE_INVALID", "scripts/adflow/views.py"),
            "wrapper_mode": ("TOOL_FILE_INVALID", "scripts/adflow-verify"),
        }
        for name, (code, path) in cases.items():
            with self.subTest(damage=name):
                self.setUp()
                self.damage(name)
                status, out, err = self.run_installed("--mode", "init", direct=True)
                self.assertEqual(status, 4, (out, err))
                self.assertIn(path, self.findings(out, code))
                status, data = self.run_external("--mode", "init")
                self.assertEqual(status, 4)
                self.assertTrue(any(f["path"] == path for f in data["findings"]), data["findings"])

    def test_lazy_module_damage_is_reported_without_traceback(self):
        for name, args, path in (("empty_scaffold", ("--scaffold", "new-card", "--plan"),
                                  "scripts/adflow/scaffold.py"),
                                 ("missing_query", ("--next-id", "change"), "scripts/adflow/query.py"),
                                 ("mixed_api", ("--board",), "scripts/adflow/views.py")):
            with self.subTest(damage=name):
                self.setUp()
                self.damage(name)
                status, out, err = self.run_installed(*args)
                self.assertEqual(status, 4, err)
                self.assertNotIn("Traceback", err)
                self.assertTrue(any(f["code"] == "TOOL_FILE_INVALID" and f["path"].endswith(path)
                                    for f in json.loads(out)["findings"]), out)

    def test_byte_level_mix_is_found_by_external_verifier(self):
        self.damage("mixed_bytes")
        # 同版本、同接口的混装只能对照来源发现；已安装副本日常运行不依赖源码目录。
        self.assertEqual(self.run_installed("--mode", "init")[0], 0)
        status, data = self.run_external("--mode", "init")
        self.assertEqual(status, 4)
        self.assertEqual([f["path"] for f in data["findings"] if f["code"] == "TOOL_FILE_INVALID"],
                         ["scripts/adflow/ops.py"])

    def test_external_verifier_reports_unstartable_installation(self):
        (self.root / "scripts/adflow/catalog.py").write_text("", encoding="utf-8")
        status, _, err = self.run_installed("--mode", "init")
        self.assertNotEqual(status, 0)
        self.assertIn("ImportError", err)
        status, data = self.run_external("--mode", "init")
        self.assertEqual(status, 4)
        paths = [f["path"] for f in data["findings"] if f["code"] == "TOOL_FILE_INVALID"]
        self.assertIn("scripts/adflow/catalog.py", paths)

    def test_entrypoint_map_covers_every_lazy_import(self):
        tree = ast.parse((REPO / "scripts/adflow_verify.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("adflow"):
                for alias in node.names:
                    self.assertIn(alias.name, TOOL_ENTRYPOINTS[node.module], (node.module, alias.name))
        # 包内函数级导入同样延迟到调用时才执行，须由 init 的导入检查覆盖。
        for path in sorted((REPO / "scripts/adflow").glob("*.py")):
            module = ast.parse(path.read_text(encoding="utf-8"))
            for func in ast.walk(module):
                if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for node in ast.walk(func):
                    if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
                        for alias in node.names:
                            self.assertIn(alias.name, TOOL_ENTRYPOINTS["adflow." + node.module],
                                          (path.name, node.module, alias.name))

    def test_preserving_upgrade_keeps_protected_content(self):
        old = "1.8.0"
        (self.root / "AGENTS.md").write_text(
            (self.root / "AGENTS.md").read_text(encoding="utf-8").replace(adflow_verify.VERSION, old)
            + "\n## 项目自定义规则 (Project Custom Rules)\n\n- 发布前由值班负责人复核。\n", encoding="utf-8")
        index = json.loads((self.root / "docs/index.json").read_text(encoding="utf-8"))
        index["adflow_version"] = old
        (self.root / "docs/index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
        coding = json.loads((self.root / "docs/standards/coding.json").read_text(encoding="utf-8"))
        coding["custom"] = {"rule": "保留项目自定义规范"}
        (self.root / "docs/standards/coding.json").write_text(json.dumps(coding, ensure_ascii=False),
                                                               encoding="utf-8")
        design = "docs/devel/design/01-核心.md"
        (self.root / design).write_text("**status**: baseline\n<!-- @topic: Core -->\n业务规则\n", encoding="utf-8")
        card = {"id": "C001", "status": "pending", "title": "已有卡",
                "target": {"design_doc": design, "design_topic": "Core"}}
        (self.root / "docs/devel/change/C001.json").write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
        ledger = json.loads((self.root / "docs/devel/change/index.json").read_text(encoding="utf-8"))
        ledger.setdefault("cards", {})["C001"] = {"status": "pending", "file": "docs/devel/change/C001.json",
                                                  "topic": "Core"}
        ledger.setdefault("topics", {})["Core"] = {"design_doc": design, "changes": ["C001"]}
        (self.root / "docs/devel/change/index.json").write_text(json.dumps(ledger, ensure_ascii=False),
                                                                 encoding="utf-8")
        hub = json.loads((self.root / "docs/devel/index.json").read_text(encoding="utf-8"))
        for sub in hub.get("subsystems", []):
            if sub.get("name") == "design":
                sub["designs"] = [{"file": design, "topic": "Core", "status": "baseline", "title": "核心"}]
        (self.root / "docs/devel/index.json").write_text(json.dumps(hub, ensure_ascii=False), encoding="utf-8")
        with (self.root / "docs/devel/todo/now.md").open("a", encoding="utf-8") as stream:
            stream.write("| 待排期的导出需求 |\n")
        (self.root / "local").mkdir()
        (self.root / "local/report.txt").write_text("运行数据", encoding="utf-8")
        snap = self.root / "_adflow_backup/upgrade_snapshot/20261201-0900"
        snap.mkdir(parents=True)
        (snap / "AGENTS.md").write_text("旧快照", encoding="utf-8")
        for rel in TOOL_FILES[:1] + ["scripts/adflow/__init__.py"]:
            path = self.root / rel
            path.write_text(path.read_text(encoding="utf-8").replace(adflow_verify.VERSION, old), encoding="utf-8")
        # 升级前是内部一致的旧版安装：init 通过，是否升级由 SKILL 的版本路由判断。
        self.assertEqual(self.run_external("--mode", "init")[0], 0)
        before = self.protected()
        # 按 references/10 第 4、5 步：逐字同步 12 个校验器文件，最后写入新版本锚点；其他内容不动。
        for rel in TOOL_FILES:
            shutil.copyfile(str(REPO / rel), str(self.root / rel))
            (self.root / rel).chmod((REPO / rel).stat().st_mode & 0o777)
        agents = (self.root / "AGENTS.md").read_text(encoding="utf-8").replace(
            "initialized v" + old, "initialized v" + adflow_verify.VERSION)
        (self.root / "AGENTS.md").write_text(agents, encoding="utf-8")
        index["adflow_version"] = adflow_verify.VERSION
        (self.root / "docs/index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
        anchors = {"AGENTS.md", "docs/index.json"}
        after_upgrade = self.protected()
        self.assertEqual({k: v for k, v in before.items() if k not in anchors},
                         {k: v for k, v in after_upgrade.items() if k not in anchors})
        self.assertIn("发布前由值班负责人复核", agents)
        # 升级后的检查与日常只读命令不改动受保护内容，定制规范不被当作逐字分发文件。
        for args in (("--mode", "init"), (), ("--board",), ("--topic", "Core", "--scope", "history"),
                     ("--next-id", "change"),
                     ("--scaffold", "new-card", "--plan", "--design-topic", "Core", "--title", "x",
                      "--card-version", "1.0.0", "--branch", "fix/x")):
            status, out, err = self.run_installed(*args)
            self.assertEqual(status, 0, (args, out, err))
        self.assertEqual(self.run_external("--mode", "init")[0], 0)
        self.assertEqual(after_upgrade, self.protected())
        self.assertEqual(list(self.root.rglob("*.pyc")), [])
        # 漏同步一个文件：已安装副本与外部校验都能定位。
        (self.root / "scripts/adflow/__init__.py").write_text(
            (REPO / "scripts/adflow/__init__.py").read_text(encoding="utf-8").replace(
                adflow_verify.VERSION, old), encoding="utf-8")
        status, out, _ = self.run_installed("--mode", "init")
        self.assertEqual(status, 4)
        self.assertIn("scripts/adflow/__init__.py", self.findings(out, "TOOL_VERSION_DRIFT"))


class ReadOnlyBytecodeTests(CollaborationFixture):
    """P2-1：只读命令不在项目内生成字节码，实测绑定保持 match，真实未跟踪源码仍被识别。"""

    def test_readonly_commands_keep_evidence(self):
        for direct in (False, True):
            with self.subTest(direct=direct):
                self.setUp()
                self.implemented()
                shutil.copytree(str(TOOL.parent), str(self.root / "scripts"),
                                ignore=shutil.ignore_patterns("__pycache__"))
                self.git("add", "scripts")
                self.git("commit", "-qm", "install tool")
                shim = isolating_shim(Path(self.tmp.name) / "shim")

                def run(*args, expect=0):
                    cmd = ([sys.executable, "-I", str(self.root / "scripts/adflow_verify.py")] if direct
                           else [str(self.root / "scripts/adflow-verify")])
                    result = subprocess.run(cmd + ["--json", *args], cwd=str(self.root), capture_output=True,
                                            text=True, env=clean_env(shim))
                    self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
                    return json.loads(result.stdout)

                # 冷启动：首个已安装命令即为绑定实测的检查点。
                run(*self.handoff(actor="agent1", evidence_run_id="123"))
                status = self.git("status", "--porcelain")
                self.assertEqual(run("--resume", "T01")["resume"]["evidence_state"], "match")
                run("--scaffold", "new-card", "--plan", *self.task)
                run("--topic", "Core", "--scope", "history")
                run("--next-id", "task")
                self.assertEqual(run("--resume", "T01")["resume"]["evidence_state"], "match")
                self.assertEqual(sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*.pyc")), [])
                self.assertEqual(self.git("status", "--porcelain"), status)
                self.write("new_feature.py", "VALUE = 1\n")
                self.assertEqual(run("--resume", "T01")["resume"]["evidence_state"], "stale")


if __name__ == "__main__":
    unittest.main()

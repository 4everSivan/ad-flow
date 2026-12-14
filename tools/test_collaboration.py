"""面向已安装项目的行为回归。所有写入均使用独立临时目录。"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import test_scaffold as fixture

sys.path.insert(0, str(fixture.REPO / "scripts"))
import adflow_verify as av  # noqa: E402


class CollaborationTests(fixture.ScaffoldFixture):
    task = ("--track", "task", "--design-topic", "Core", "--title", "导出",
            "--card-version", "v1.0.0", "--branch", "feat/export", "--milestone", "M1")
    idx = "docs/devel/task/index.json"
    rel = "docs/devel/task/T01.json"

    def cli(self, *args, expect=0):
        result = subprocess.run([sys.executable, str(fixture.TOOL), str(self.root), "--json", *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def refused(self, *args):
        findings = self.cli(*args, expect=4)["findings"]
        return "；".join(f["msg"] for f in findings if f["code"] == "WRITE_REFUSED")

    def handoff(self, card="T01", actor=None, **fields):
        """交接输入放在项目外，避免输入文件本身进入实现快照。"""
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        path = Path(outside.name) / "handoff.json"
        path.write_text(json.dumps(fields, ensure_ascii=False), encoding="utf-8")
        return ("--card", card, "--checkpoint", str(path)) + (("--actor", actor) if actor else ())

    def apply(self, options, key, expect=0):
        return self.cli("--scaffold", "new-card", "--apply", key, *options, expect=expect)

    def create(self, options=None):
        options = options or self.task
        p = self.run_json(*options)["scaffold"]
        self.assertTrue(p["executable"], p)
        return self.apply(options, p["plan_id"])

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.email=test@example.test",
                                        "-c", "user.name=Fixture", *args], cwd=self.root,
                                       text=True).strip()

    def read(self, rel):
        return json.loads((self.root / rel).read_text(encoding="utf-8"))

    def implemented(self):
        self.create()
        self.define_task()
        self.git("init", "-q")
        self.git("checkout", "-qb", "feat/export")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        self.cli("--card", "T01", "--claim", "agent1")
        card = self.read(self.rel)
        card["tasks"][0]["done"] = True
        proof = card["acceptance"]
        proof.update(result=True, run_id="123", user_quote="本次验收符合预期", signoff="Owner")
        for check in proof["checks"]:
            check.update(result=True, evidence="2 tests passed")
        self.write_json(self.rel, card)
        return card

    def define_task(self):
        card = self.read(self.rel)
        card["target"]["module"] = "Core"
        card["goal"] = "按业务规则导出数据"
        card["tasks"][0].update(title="导出", capability="仅导出筛选范围中的记录")
        self.write_json(self.rel, card)

    def test_priority_and_ambiguity(self):
        self.write("docs/devel/design/00-draft.md", "**status**: draft\n<!-- @topic: Core -->")
        self.write("docs/devel/design/01-core.md", "**status**: baseline\n<!-- @topic: Core -->")
        p = self.run_json(*self.task)["scaffold"]
        self.assertEqual(p["design"]["doc"], "docs/devel/design/01-core.md")
        self.assertFalse(self.run_json(*self.task[:-2])["scaffold"]["executable"])
        self.write("docs/devel/design/02-copy.md", "<!-- @topic: Core -->")
        self.write_json("docs/devel/index.json", {"subsystems": [{"name": "design", "designs": [
            {"file": "docs/devel/design/02-copy.md", "status": "baseline"}]}]})
        self.assertFalse(self.run_json(*self.task)["scaffold"]["executable"])
        self.assertFalse(self.run_json(*self.task, "--design-doc",
                                       "docs/devel/design/00-draft.md")["scaffold"]["executable"])

    def test_unique_todo_and_stale_plan(self):
        path = "docs/devel/todo/now.md"
        self.write(path, "| 编号 | 功能 |\n|---|---|\n| A | 导出 |\n| B | 导出明细 |\n")
        self.assertFalse(self.run_json(*self.task, "--todo", "导出")["scaffold"]["executable"])
        options = self.task + ("--todo", "| A | 导出 |")
        p = self.run_json(*options, "--compact")["scaffold"]
        self.assertNotIn("content", p["writes"][0])
        self.assertEqual(p["todo"]["path"], path)
        self.write(path, (self.root / path).read_text() + "| C | 录入 |\n")
        before = self.snapshot()
        self.apply(options, p["plan_id"], expect=4)
        self.assertEqual(before, self.snapshot())
        self.create(options)
        self.assertEqual((self.root / path).read_text(),
                         "| 编号 | 功能 |\n|---|---|\n| B | 导出明细 |\n| C | 录入 |\n")

    def test_multi_card_plan_and_ready(self):
        base = dict(track="task", title="Job", card_version="1.0.0", design_topic="Core",
                    branch="feat/first", milestone="M1")
        path = self.root / "batch.json"
        self.write_json("batch.json", [base, dict(base, branch="feat/second",
                                                  fields={"depends_on": ["T01"]})])
        self.write_json(self.idx, {"cards": {}, "custom": 3})
        opts = ("--batch", str(path))
        p = self.run_json(*opts)["scaffold"]
        self.assertEqual(self.apply(opts, p["plan_id"])["applied"], ["T01", "T02"])
        idx = self.read(self.idx)
        self.assertEqual(idx["custom"], 3)
        self.assertEqual(idx["milestones"]["M1"]["tasks"], ["T01", "T02"])
        self.assertEqual(idx["cards"]["T02"]["topic"], "Core")
        self.assertEqual(self.read("docs/devel/task/T02.json")["tasks"][0]["id"], "T02-1")
        self.assertEqual(self.cli("--ready")["ready"]["cards"], [])
        self.define_task()
        before = self.snapshot()
        self.apply(opts, p["plan_id"], expect=4)
        self.cli("--card", "T02", "--claim", "agent", expect=4)
        self.assertEqual([r["id"] for r in self.cli("--ready")["ready"]["cards"]], ["T01"])
        self.assertEqual(self.cli("--board")["board"]["cards"][1]["phase"], "blocked")
        self.assertEqual(before, self.snapshot())

    def test_cycle_and_dangling_never_write(self):
        for dep in ("T01", "T99"):
            self.write_json("batch.json", [dict(track="task", title="Job", card_version="1.0.0",
                                                design_topic="Core", branch="dev", milestone="M1",
                                                fields={"depends_on": [dep]})])
            opts = ("--batch", str(self.root / "batch.json"))
            p = self.run_json(*opts)["scaffold"]
            before = self.snapshot()
            self.apply(opts, p["plan_id"], expect=4)
            self.assertEqual(before, self.snapshot())

    def test_owner_and_checkpoint(self):
        self.create()
        self.define_task()
        self.cli("--card", "T01", "--claim", "alice")
        self.assertEqual(self.read(self.idx)["tasks"]["T01"]["status"], "in_progress")
        self.cli("--card", "T01", "--claim", "bob", expect=4)
        self.cli("--card", "T01", "--unclaim", "bob", expect=4)
        self.write_json("h.json", {"next_action": "测试切换", "unverified": ["现场"],
                                   "blockers": ["等待环境"],
                                   "ruled_out": ["连接池过小 — 加倍后仍复现"]})
        args = ("--card", "T01", "--checkpoint", str(self.root / "h.json"))
        self.cli(*args, expect=4)
        for bad in ({"ruled_out": [{"hypothesis": "连接池"}]}, {"findings": ["空闲连接未释放"]}):
            self.assertIn("交接", self.refused(*self.handoff(actor="alice", **bad)))
        self.cli(*args, "--actor", "alice")
        self.cli("--card", "T01", "--unclaim", "alice")
        before = self.snapshot()
        view = self.cli("--resume", "T01")["resume"]
        self.assertEqual(view["phase"], "blocked")
        self.assertEqual(view["handoff"]["unverified"], ["现场"])
        self.assertEqual(view["handoff"]["ruled_out"], ["连接池过小 — 加倍后仍复现"])
        self.assertIn("未覆盖：现场", self.cli("--card", "T01", "--receipt")["receipt"])
        self.assertIsNone(view["workspace"]["head"])
        self.assertEqual(self.cli("--context", "T01")["context"]["line"], 1)
        self.assertEqual(before, self.snapshot())

    def test_resume_and_review_current_workspace(self):
        card = self.implemented()
        self.write_json("h.json", {"evidence_run_id": "123"})
        self.cli("--card", "T01", "--checkpoint", str(self.root / "h.json"), "--actor", "agent1")
        view = self.cli("--resume", "T01")["resume"]
        self.assertEqual(view["phase"], "closure")
        self.assertIn("提交", view["next"])
        self.assertTrue(view["branch_match"])
        self.assertEqual(view["evidence_state"], "match")
        self.write("new.py", "value=1\n")
        self.git("add", "new.py")
        self.write("new.py", "value=2\n")
        self.write("temp.py", "pass\n")
        card = self.read(self.rel)
        card["acceptance"]["checks"].pop()
        self.write_json(self.rel, card)
        before = self.snapshot()
        review = self.cli("--review", "T01", "--base", "HEAD")["review"]
        self.assertEqual(review["evidence_state"], "stale")
        self.assertTrue(review["criteria_changed"])
        self.assertIn("new.py", review["workspace"]["staged"])
        self.assertIn("new.py", review["workspace"]["unstaged"])
        self.assertIn("temp.py", review["workspace"]["untracked"])
        self.assertEqual(before, self.snapshot())

    def test_committed_handoff_keeps_actionable_phase(self):
        self.implemented()
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123", pending_decisions=["是否发布"]))
        self.assertEqual(self.cli("--resume", "T01")["resume"]["phase"], "decision")
        # 交接需要提交才能跨机器；只提交卡片与总账不改变实现快照，不应掩盖待决定事项。
        self.git("add", ".")
        self.git("commit", "-qm", "handoff")
        view = self.cli("--resume", "T01")["resume"]
        self.assertEqual(view["checkpoint_changed"], ["head"])
        self.assertEqual((view["phase"], view["evidence_state"]), ("decision", "match"))
        self.assertIn("上次交接后仅有不含实现变化的提交", view["notes"])
        self.write("impl.py", "value = 1\n")
        view = self.cli("--resume", "T01")["resume"]
        self.assertEqual(view["phase"], "blocked")
        self.assertIn("上次交接后工作区已变化", view["reasons"])

    def test_same_run_cannot_rebind_changed_implementation(self):
        self.implemented()
        bind = self.handoff(actor="agent1", evidence_run_id="123")
        self.cli(*bind)
        self.cli(*bind)
        self.write("impl.py", "value = 2\n")
        before = self.snapshot()
        self.assertIn("已绑定其他实现快照", self.refused(*bind))
        self.assertEqual(before, self.snapshot())
        self.assertEqual(self.cli("--resume", "T01")["resume"]["evidence_state"], "stale")
        card = self.read(self.rel)
        card["acceptance"]["run_id"] = "124"
        self.write_json(self.rel, card)
        self.cli(*self.handoff(actor="agent1", evidence_run_id="124"))
        self.assertEqual(self.cli("--resume", "T01")["resume"]["evidence_state"], "match")

    def test_unbound_evidence_is_noted_before_acceptance(self):
        self.implemented()
        view = self.cli("--resume", "T01")["resume"]
        self.assertEqual(view["evidence_state"], "unknown")
        self.assertTrue(any("evidence_run_id" in n for n in view["notes"]))

    def test_checkpoint_survives_unrelated_card_error(self):
        self.create()
        self.define_task()
        self.cli("--card", "T01", "--claim", "alice")
        change_idx = "docs/devel/change/index.json"
        self.write_json(change_idx, {"cards": {"C001": {"file": "docs/devel/change/C001.json",
                                                        "status": "pending"}}, "topics": {}})
        self.assertIn("INDEX_FILE_DEAD", self.cli(expect=4)["summary"]["codes"])
        ledger = self.read(self.idx)
        note = self.handoff(actor="alice", next_action="修复 C001 登记后继续",
                            blockers=["C001 登记指向不存在的文件"])
        result = self.cli(*note, expect=4)
        self.assertEqual(result["updated"], "T01")
        self.assertNotIn("WRITE_REFUSED", result["summary"]["codes"])
        self.assertEqual(self.read(self.rel)["handoff"]["blockers"], ["C001 登记指向不存在的文件"])
        self.assertEqual(self.read(self.idx), ledger)
        self.assertIn("先处理全局阻断", self.refused("--card", "T01", "--claim", "bob"))
        self.assertIn("先处理全局阻断", self.refused("--card", "T01", "--actor", "alice",
                                                  "--to", "completed", "--sync"))
        self.assertEqual(self.cli("--card", "T01", "--unclaim", "alice", expect=4)["updated"], "T01")
        self.assertNotIn("owner", self.read(self.rel))
        self.write(change_idx, '{"cards":{"C001":{"file":"docs/devel/change/C001.json"},'
                               '"C001":{"file":"docs/devel/change/C001.json"}},"topics":{}}')
        self.assertIn("LEDGER_DUPLICATE_KEY", self.refused(*note))
        self.write_json(change_idx, {"cards": {}, "topics": {}})
        self.write_json("docs/index.json", {"adflow_version": "0.0.1"})
        before = self.snapshot()
        self.assertIn("先处理全局阻断", self.refused(*note))
        self.assertEqual(before, self.snapshot())

    def test_context_uses_existing_routes_and_distinguishes_unknown(self):
        self.create()
        self.assertEqual(self.cli("--resume", "T01")["resume"]["rules"], "AGENTS.md")
        self.assertIsNone(self.cli("--context", "T01")["context"]["coding"])
        self.write("references/03-task-sop.md", "# Task")
        self.write_json("docs/devel/coding-standards.json", {})
        view = self.cli("--context", "T01")["context"]
        self.assertEqual(view["rules"], "references/03-task-sop.md")
        self.assertEqual(view["coding"], "docs/devel/coding-standards.json")
        self.write("docs/devel/task/README.md", "# Task")
        self.write_json("docs/standards/coding.json", {})
        view = self.cli("--context", "T01")["context"]
        self.assertEqual(view["rules"], "docs/devel/task/README.md")
        self.assertEqual(view["coding"], "docs/standards/coding.json")
        self.write_json("handoff.json", {"unverified": []})
        self.cli("--card", "T01", "--checkpoint", str(self.root / "handoff.json"))
        receipt = self.cli("--card", "T01", "--receipt")["receipt"]
        self.assertIn("未覆盖：无", receipt)
        self.assertIn("需要你：〈执行者填写", receipt)

    def test_sync_checks_gate_and_input(self):
        card = self.implemented()
        card["sync"]["commit"] = self.git("rev-parse", "HEAD")
        self.write_json(self.rel, card)
        args = ("--card", "T01", "--actor", "agent1", "--to", "completed")
        self.cli(*args, "--sync", expect=4)
        self.cli(*args, "--record")
        self.write("new.py", "pass\n")
        self.cli(*args, "--sync", expect=4)
        self.assertEqual(self.read(self.rel)["status"], "in_progress")
        self.cli(*args, "--record")
        # 没有实测绑定时，代码变更后重做的预检不能直接完成验收。
        self.assertIn("实测未绑定", self.refused(*args, "--sync"))
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
        self.write("new.py", "pass\nvalue = 2\n")
        self.cli(*args, "--record")
        self.assertIn("实测已过期", self.refused(*args, "--sync"))
        self.assertEqual(self.read(self.rel)["status"], "in_progress")
        card = self.read(self.rel)
        card["acceptance"]["run_id"] = "124"
        self.write_json(self.rel, card)
        self.cli(*self.handoff(actor="agent1", evidence_run_id="124"))
        self.cli(*args, "--record")
        self.cli(*args, "--sync")
        self.assertEqual(self.read(self.rel)["status"], "completed")
        self.assertEqual(self.read(self.idx)["tasks"]["T01"]["status"], "completed")
        self.assertNotIn("owner", self.read(self.rel))
        self.assertIn("in_progress → completed", self.cli("--card", "T01", "--receipt")["receipt"])
        # 合入后的分支与快照漂移只提示，恢复视图与看板阶段一致。
        self.git("checkout", "-qb", "main")
        self.write("later.py", "pass\n")
        view = self.cli("--resume", "T01")["resume"]
        self.assertEqual(view["phase"], "terminal")
        self.assertEqual(view["reasons"], [])
        self.assertIn("声明分支与当前分支不同，核对工作树", view["notes"])
        self.assertIn("实现、验收条件或证据有变化，重新核验", view["notes"])
        self.assertEqual(self.cli("--board")["board"]["cards"][0]["phase"], "terminal")

    def test_failed_check_cannot_sync_despite_zero_exit(self):
        card = self.implemented()
        card["sync"]["commit"] = self.git("rev-parse", "HEAD")
        card["acceptance"]["checks"][0].update(result=False, evidence="")
        self.write_json(self.rel, card)
        args = ("--card", "T01", "--actor", "agent1", "--to", "completed")
        result = self.cli(*args, "--record")
        self.assertIn("CLOSURE_GAP", result["summary"]["codes"])
        self.assertIn("CHECKS_NOT_ALL_TRUE", result["summary"]["codes"])
        self.cli(*args, "--sync", expect=4)
        self.assertEqual(self.read(self.rel)["status"], "in_progress")

    def test_topic_and_version_conflicts(self):
        self.create()
        idx = self.read(self.idx)
        idx["tasks"]["T01"].pop("topic")
        idx["topics"]["Core"]["tasks"] = []
        idx["tasks"]["T01"]["version"] = "v2.0.0"
        self.write_json(self.idx, idx)
        data = self.cli()
        for code in ("TOPIC_ROUTE_MISSING", "CARD_VERSION_DRIFT"):
            self.assertIn(code, data["summary"]["codes"])
        self.assertFalse(self.cli("--ready")["ready"]["cards"])
        for version in ("1.0.0", "v2.0.0"):
            result = self.cli("--release", version, expect=4)
            self.assertEqual(result["version_conflicts"], ["T01"])
            self.assertIn("RELEASE_NOT_TERMINAL", result["summary"]["codes"])

    def test_compact_retains_severity_and_size(self):
        idx = {"tasks": {}, "topics": {}}
        for i in range(1, 51):
            cid = "T%02d" % i
            rel = "docs/devel/task/" + cid + ".json"
            idx["tasks"][cid] = {"file": rel, "status": "pending"}
            self.write_json(rel, {"id": cid, "status": "pending", "target": {
                "design_doc": "docs/devel/design/01-core.md"}})
        self.write_json(self.idx, idx)
        full = self.cli("--card", "T01")
        mini = self.cli("--card", "T01", "--compact")
        self.assertEqual(mini["summary"], full["summary"])
        self.assertEqual([f["count"] for f in mini["findings"]], [1, 49])
        self.assertLess(len(json.dumps(mini)), len(json.dumps(full)) // 5)
        self.assertEqual(len(self.cli("--list-checks", "--check-code", "CLOSURE_GAP")["checks"]), 1)

    def test_lock_and_interrupted_write(self):
        options = self.task
        p = self.run_json(*options)["scaffold"]
        with av.writer(self.root):
            self.apply(options, p["plan_id"], expect=4)
        from adflow import ops as av_ops
        original = av_ops.put_file

        def interrupt(path, data, before):
            if path.name == "index.json":
                raise KeyboardInterrupt
            original(path, data, before)

        with patch.object(av_ops, "put_file", interrupt), self.assertRaises(KeyboardInterrupt):
            av.main([str(self.root), "--scaffold", "new-card", "--apply", p["plan_id"], *options])
        key = av.digest(self.read(av.JOURNAL))
        self.cli("--recover", "wrong", expect=4)
        self.assertIn("WRITE_REFUSED", self.cli(expect=4)["summary"]["codes"])
        original_idx = self.read(self.idx)
        self.write_json(self.idx, dict(original_idx, custom="another writer"))
        self.cli("--recover", key, expect=4)
        self.assertEqual(self.read(self.idx)["custom"], "another writer")
        self.write_json(self.idx, original_idx)
        self.cli("--recover", key)
        self.assertEqual(self.read(self.idx)["tasks"]["T01"]["file"], self.rel)
        self.assertFalse((self.root / av.JOURNAL).exists())

    def test_views_do_not_mix_with_writes(self):
        for flags in (("--ready", "--record"), ("--review", "T01", "--claim", "alpha"),
                      ("--board", "--topic", "Core"), ("--sync", "--card", "T01"),
                      ("--resume", "T01", "--base", "HEAD"), ("--apply", "x")):
            result = subprocess.run([sys.executable, str(fixture.TOOL), *flags],
                                    capture_output=True, text=True, cwd=self.root)
            self.assertEqual(result.returncode, 2, result.stderr)

    def test_gate_failure_elsewhere_preserves_selected_success(self):
        self.implemented()
        args = ("--card", "T01", "--actor", "agent1", "--record")
        self.cli(*args)
        self.write_json("docs/index.json", {"adflow_version": "0.0.1"})
        self.cli(*args, expect=4)
        gate = self.read(self.rel)["gate"]
        self.assertEqual(gate["exit_code"], 0)
        self.assertEqual(gate["last_failure"]["exit_code"], 4)
        self.write_json("docs/index.json", {"adflow_version": "1.7.0"})
        self.assertIn("GATE_RECHECK_FAILED", self.cli()["summary"]["codes"])
        self.cli(*args)
        self.assertNotIn("last_failure", self.read(self.rel)["gate"])

    def test_change_must_verify_before_closing(self):
        self.create(("--design-topic", "Core", "--title", "排序", "--branch", "fix/sort",
                     "--card-version", "1.0.0"))
        self.git("init", "-q")
        self.git("checkout", "-qb", "fix/sort")
        self.git("add", ".")
        self.git("commit", "-qm", "test fixture")
        path = "docs/devel/change/C001.json"
        card = self.read(path)
        card["target"]["module"] = "Core"
        card["verification"].update(result=True, run_id="123", user_quote="排序实测符合当前要求",
                                    signoff="Owner")
        for c in card["verification"]["checks"]:
            c.update(result=True, evidence="order checked")
        card["sync"].update(commit=self.git("rev-parse", "HEAD"), changelog=True)
        self.write_json(path, card)
        self.write("CHANGELOG.md", "C001")
        self.cli("--card", "C001", "--claim", "alpha")
        args = ("--card", "C001", "--actor", "alpha", "--to")
        self.assertIn("CLOSURE_GAP", self.cli(*args, "closed", "--record")["summary"]["codes"])
        self.cli(*args, "closed", "--sync", expect=4)
        self.cli(*args, "verified", "--record")
        self.assertIn("实测未绑定", self.refused(*args, "verified", "--sync"))
        self.cli(*self.handoff("C001", "alpha", evidence_run_id="123"))
        self.cli(*args, "verified", "--record")
        self.cli(*args, "verified", "--sync")
        self.assertEqual(self.read(path)["status"], "verified")
        # 收口必需的设计回写与 CHANGELOG 会改变快照；绑定过实测的卡仍可关闭。
        self.write("docs/devel/design/01-core.md", "<!-- @topic: Core -->\n排序按稳定规则输出\n")
        self.write("CHANGELOG.md", "# Changelog\n\n- C001 排序\n")
        self.git("add", ".")
        self.git("commit", "-qm", "close")
        card = self.read(path)
        card["sync"].update(commit=self.git("rev-parse", "HEAD"), design_pinned=True)
        self.write_json(path, card)
        view = self.cli("--resume", "C001")["resume"]
        self.assertEqual(view["evidence_state"], "stale")
        self.assertNotEqual(view["phase"], "blocked")
        self.assertIn("实现、验收条件或证据有变化，重新核验", view["notes"])
        self.cli(*args, "closed", "--record")
        self.cli(*args, "closed", "--sync")
        self.assertEqual(self.read(path)["status"], "closed")

    def test_write_refuses_symlink_or_duplicate_ledger(self):
        original = self.read(self.idx)
        self.write_json("spare.json", original)
        (self.root / self.idx).unlink()
        (self.root / self.idx).symlink_to(self.root / "spare.json")
        before = self.snapshot()
        plan = self.run_json(*self.task)["scaffold"]
        self.apply(self.task, plan["plan_id"], expect=4)
        self.assertEqual(before, self.snapshot())
        (self.root / self.idx).unlink()
        self.write(self.idx, '{"tasks":{},"tasks":{}}')
        plan = self.run_json(*self.task)["scaffold"]
        self.apply(self.task, plan["plan_id"], expect=4)
        self.assertFalse((self.root / self.rel).exists())

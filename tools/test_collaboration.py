"""面向已安装项目的行为回归。所有写入均使用独立临时目录。"""
from datetime import date, timedelta
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import test_scaffold as fixture

sys.path.insert(0, str(fixture.REPO / "scripts"))
import adflow_verify as av  # noqa: E402


class CollaborationFixture(fixture.ScaffoldFixture):
    """协作流程夹具：辅助方法供其他回归文件复用，本类不含测试。"""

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

    def interrupt(self, argv, stop_name):
        """在指定受管文件写入前抛出中断；返回清单摘要（无清单时为 None）。"""
        from adflow import ops
        real = ops.put_file

        def stop(path, data, before):
            if path.name == stop_name:
                raise KeyboardInterrupt
            return real(path, data, before)

        with patch.object(ops, "put_file", stop), self.assertRaises(KeyboardInterrupt):
            av.main([str(self.root), *argv, "--json"])
        journal = self.root / av.JOURNAL
        return av.digest(self.read(av.JOURNAL)) if journal.exists() else None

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
        proof.update(result=True, run_id="123", user_quote="本次验收符合预期", signoff="Owner",
                     signoff_run_id="123")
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

    change_path = "docs/devel/change/C001.json"
    change_args = ("--card", "C001", "--actor", "alpha", "--to")

    @staticmethod
    def days_ago(days):
        return (date.today() - timedelta(days=days)).isoformat()

    def set_created(self, ids, created):
        for cid in ids:
            rel = "docs/devel/change/%s.json" % cid
            self.write_json(rel, dict(self.read(rel), created=created))

    def prepare_change(self, hotfix=False):
        self.create(("--design-topic", "Core", "--title", "排序", "--branch", "fix/sort",
                     "--card-version", "1.0.0"))
        self.write("sort.py", "def order(rows): return sorted(rows)\n")
        self.git("init", "-q")
        self.git("checkout", "-qb", "fix/sort")
        self.git("add", ".")
        self.git("commit", "-qm", "test fixture")
        path = self.change_path
        card = self.read(path)
        card["is_hotfix"] = hotfix
        card["target"]["module"] = "Core"
        card["verification"].update(result=True, run_id="123", user_quote="排序实测符合当前要求",
                                    signoff="Owner", signoff_run_id="123")
        for c in card["verification"]["checks"]:
            c.update(result=True, evidence="order checked")
        card["sync"].update(commit=self.git("rev-parse", "HEAD"), changelog=True)
        self.write_json(path, card)
        self.write("CHANGELOG.md", "C001")

    def verify_change(self):
        self.cli(*self.handoff("C001", "alpha", evidence_run_id="123"))
        self.cli(*self.change_args, "verified", "--record")
        self.cli(*self.change_args, "verified", "--sync")
        card = self.read(self.change_path)
        self.assertEqual(card["status"], "verified")
        card["sync"]["design_pinned"] = True
        self.write_json(self.change_path, card)



class CollaborationTests(CollaborationFixture):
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
        # 其他卡的登记错误不拖住本卡：换人领取只因执行者不符被拒，同步收口仍要求全局无阻断。
        self.assertIn("执行者不匹配", self.refused("--card", "T01", "--claim", "bob"))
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
        # 换绑新流水后沿用上一轮确认不能完成；记录本轮确认（原话可相同）后再同步。
        self.assertIn("signoff_run_id 记为 124", self.refused(*args, "--sync"))
        card = self.read(self.rel)
        card["acceptance"]["signoff_run_id"] = "124"
        self.write_json(self.rel, card)
        # 交付提交须包含实测时的 new.py：旧 HEAD 被拒，提交实现并回填后才能完成。
        self.cli(*args, "--record")
        self.assertIn("COMMIT_EVIDENCE_GAP", self.refused(*args, "--sync"))
        self.git("add", "new.py")
        self.git("commit", "-qm", "implementation")
        card = self.read(self.rel)
        card["sync"]["commit"] = self.git("rev-parse", "HEAD")
        self.write_json(self.rel, card)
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

    def test_hotfix_lifecycle(self):
        self.prepare_change(hotfix=True)
        for action in (("--card", "C001", "--claim", "alpha"),
                       self.handoff("C001", "alpha", next_action="核验排序"),
                       ("--card", "C001", "--unclaim", "alpha"),
                       ("--card", "C001", "--claim", "alpha")):
            result = self.cli(*action, expect=6)
            self.assertEqual(result["updated"], "C001")
            self.assertEqual(set(result["summary"]["codes"]), {"HOTFIX_OPEN"})
        self.cli(*self.change_args, "verified", "--record")
        self.assertIn("实测未绑定", self.refused(*self.change_args, "verified", "--sync"))
        self.cli(*self.handoff("C001", "alpha", evidence_run_id="123"), expect=6)
        self.assertNotEqual(self.cli("--resume", "C001", expect=6)["resume"]["phase"], "blocked")
        for target in ("verified", "closed"):
            if target == "closed":
                card = self.read(self.change_path)
                card["sync"]["design_pinned"] = True
                self.write_json(self.change_path, card)
            self.cli(*self.change_args, target, "--record")
            self.cli(*self.change_args, target, "--sync")
        card = self.read(self.change_path)
        self.assertTrue(card["is_hotfix"])
        self.assertEqual(card["status"], "closed")

    def test_hotfix_other_blocks(self):
        self.create()
        self.define_task()
        self.prepare_change()
        self.cli("--card", "C001", "--claim", "alpha")
        card = self.read(self.change_path)
        card["is_hotfix"] = True
        # 逾期、建卡日期缺失或无法解析的 Hotfix 阻断其他卡领取；补票期内的行为见 test_lifecycle_paths。
        for created in (self.days_ago(2), "", "2026/01/01", None):
            with self.subTest(created=created):
                self.write_json(self.change_path, dict(card, created=created))
                self.assertIn("HOTFIX_OPEN", self.refused("--card", "T01", "--claim", "alpha"))
        self.write_json(self.change_path, card)
        self.assertIn("执行者不匹配", self.refused(*self.handoff("C001", "beta", next_action="接手")))
        bind = self.handoff("C001", "alpha", evidence_run_id="123")
        self.assertEqual(self.cli(*bind, expect=6)["updated"], "C001")
        clean_idx = (self.root / self.idx).read_text(encoding="utf-8")
        self.write(self.idx, clean_idx.replace('"T01": {', '"T01": {}, "T01": {', 1))
        self.assertIn("LEDGER_DUPLICATE_KEY", self.refused(*bind))
        self.write(self.idx, clean_idx)
        card = self.read(self.change_path)
        card["verification"]["checks"][0]["true_if"] = ""
        self.write_json(self.change_path, card)
        self.assertIn("CONTRACT_INCOMPLETE", self.refused(*bind))
        card["verification"]["checks"][0]["true_if"] = "升序"
        self.write_json(self.change_path, card)
        self.write_json("docs/index.json", {"adflow_version": "0.0.1"})
        self.assertIn("先处理全局阻断", self.refused(*bind))
        self.assertIn("先处理全局阻断", self.refused("--card", "C001", "--claim", "alpha"))

    def test_design_path_identity(self):
        doc = "docs/devel/design/01-core.md"
        variants = (doc, "./" + doc, "docs/devel/../devel/design/01-core.md")

        def registry(file, status):
            self.write_json("docs/devel/index.json", {"subsystems": [{"name": "design", "designs": [
                {"file": file, "topic": "Core", "status": status}]}]})

        # 登记 draft、正文 baseline：任何写法、自动查找与批量输入都判为冲突，且不写任何文件。
        original = (self.root / doc).read_text()
        self.write(doc, "> **status** baseline\n" + original)
        for file in variants:
            registry(file, "draft")
            for name in variants:
                with self.subTest(registry=file, doc=name):
                    plan = self.run_json(*self.task, "--design-doc", name)["scaffold"]
                    self.assertFalse(plan["executable"])
                    self.assertEqual(plan["baseline"], "unapproved")
                    self.assertEqual(plan["design"]["doc"], doc)
            auto = self.run_json(*self.task)["scaffold"]
            self.assertFalse(auto["executable"], file)
            # 大小写不敏感的文件系统上大小写别名也能打开同一文件，判定必须一致。
            alias = self.run_json(*self.task, "--design-doc", "docs/devel/design/01-CORE.md")["scaffold"]
            self.assertFalse(alias["executable"], file)
            if (self.root / "docs/devel/design/01-CORE.md").exists():
                self.assertEqual((alias["baseline"], alias["design"]["doc"]), ("unapproved", doc))
            self.write_json("batch.json", [dict(track="task", title="导出", card_version="v1.0.0",
                                                design_topic="Core", branch="feat/export",
                                                milestone="M1", design_doc="./" + doc)])
            batch = self.run_json("--batch", str(self.root / "batch.json"))["scaffold"]
            self.assertFalse(batch["executable"], file)
            before = self.snapshot()
            self.apply(("--batch", str(self.root / "batch.json")), batch["plan_id"], expect=4)
            self.assertEqual(before, self.snapshot())
        if (self.root / "docs/devel/design/01-CORE.md").exists():
            registry("docs/devel/design/01-Core.MD", "draft")  # 登记本身是大小写别名
            self.assertFalse(self.run_json(*self.task, "--design-doc", doc)["scaffold"]["executable"])
        # 合法基线：别名写法可执行，落盘写入规范路径。
        registry("./" + doc, "baseline")
        options = self.task + ("--design-doc", "./" + doc)
        plan = self.run_json(*options)["scaffold"]
        self.assertTrue(plan["executable"], plan["missing"])
        self.assertEqual(plan["baseline"], "baseline")
        self.apply(options, plan["plan_id"])
        card = self.read(self.rel)
        self.assertEqual(card["target"]["design_doc"], doc)
        self.assertEqual(self.read(self.idx)["topics"]["Core"]["design_doc"], doc)
        self.assertNotIn("DESIGN_ROUTE_DRIFT", self.cli()["summary"]["codes"])
        # 缺锚标、README 与旧项目无状态：保持原结论，unknown 仍交人工核对。
        self.write("docs/devel/design/02-other.md", "<!-- @topic: Other -->")
        self.write("docs/devel/design/README.md", "<!-- @topic: Core -->")
        for name, reason in (("./docs/devel/design/02-other.md", "缺少 @Core 锚标"),
                             ("./docs/devel/design/README.md", "README")):
            missing = self.run_json(*self.task, "--design-doc", name)["scaffold"]["missing"]
            self.assertTrue(any(reason in m for m in missing), missing)
        (self.root / "docs/devel/index.json").unlink()
        self.write(doc, original)
        legacy = self.run_json(*self.task, "--design-doc", "./" + doc)["scaffold"]
        self.assertEqual((legacy["executable"], legacy["baseline"]), (True, "unknown"))

    def make_hotfixes(self, count):
        """count 张已领取的进行中 Hotfix 卡（C001…），均有完整证据与人工确认。"""
        self.prepare_change()
        for _ in range(count - 1):
            self.create(("--design-topic", "Core", "--title", "Second", "--branch", "fix/b",
                         "--card-version", "1.0.0"))
        ids = ["C%03d" % n for n in range(1, count + 1)]
        template = self.read(self.change_path)
        for cid in ids:
            card = dict(template, id=cid, is_hotfix=False, status="draft")
            self.write_json("docs/devel/change/%s.json" % cid, card)
            idx = self.read("docs/devel/change/index.json")
            idx["cards"][cid]["status"] = "draft"
            self.write_json("docs/devel/change/index.json", idx)
            self.cli("--card", cid, "--claim", "alpha")
        for cid in ids:
            rel = "docs/devel/change/%s.json" % cid
            card = self.read(rel)
            card["is_hotfix"] = True
            self.write_json(rel, card)
        self.write("CHANGELOG.md", " ".join(ids))
        return ids

    def close_hotfix(self, cid, others_open=True):
        """逐张补票：本卡预检 Exit 0；同步后普通复核在仍有其他 Hotfix 时为 Exit 6，以 updated 确认。"""
        args = ("--card", cid, "--actor", "alpha", "--to")
        for target in ("verified", "closed"):
            if target == "closed":
                rel = "docs/devel/change/%s.json" % cid
                card = self.read(rel)
                card["sync"]["design_pinned"] = True
                self.write_json(rel, card)
            result = self.cli(*args, target, "--record")
            self.assertNotIn("HOTFIX_OPEN", result["summary"]["codes"])
            synced = self.cli(*args, target, "--sync", expect=6 if others_open else 0)
            self.assertEqual(synced["updated"], cid)

    def test_parallel_hotfixes(self):
        self.create()  # 普通卡先登记；Hotfix 逾期未闭环时同样可登记，但不能领取或同步
        self.define_task()
        ids = self.make_hotfixes(3)
        self.assertEqual(self.cli(expect=6)["summary"]["codes"], {"HOTFIX_OPEN": {"WARN": 3}})
        for cid in ids:
            # 写入后输出普通复核：三张 Hotfix 均仍可见，以 updated 确认本卡写入。
            bound = self.cli(*self.handoff(cid, "alpha", evidence_run_id="123"), expect=6)
            self.assertEqual(bound["updated"], cid)
            self.assertEqual(bound["summary"]["codes"], {"HOTFIX_OPEN": {"WARN": 3}})
        focused = self.cli("--card", "C002", "--to", "verified")
        self.assertEqual(focused["summary"]["codes"], {"HOTFIX_PARALLEL": {"ADVISORY": 2}})
        # 补票逾期后普通卡须等待：领取被其他 Hotfix 告警拦截；Hotfix 之间仍可逐张补票。
        self.set_created(ids, self.days_ago(2))
        before = self.snapshot()
        self.assertIn("HOTFIX_OPEN", self.refused("--card", "T01", "--claim", "alpha"))
        self.assertEqual(before, self.snapshot())
        focused = self.cli("--card", "C002", "--to", "verified")
        self.assertEqual(focused["summary"]["codes"], {"HOTFIX_PARALLEL": {"ADVISORY": 2}})
        # 执行者不符与全局错误仍拒绝写入。
        self.assertIn("执行者不匹配", self.refused(*self.handoff("C002", "beta", next_action="接手")))
        self.write_json("docs/index.json", {"adflow_version": "0.0.1"})
        self.cli("--card", "C001", "--actor", "alpha", "--to", "verified", "--record", expect=4)
        self.assertIn("先处理全局阻断", self.refused("--card", "C001", "--actor", "alpha", "--to", "verified", "--sync"))
        self.write_json("docs/index.json", {"adflow_version": "1.7.0"})
        # 逐张补票：C001 收口时 C002、C003 仍未闭环，只作提示。
        self.close_hotfix("C001")
        self.assertEqual(self.read(self.change_path)["status"], "closed")
        self.assertEqual(self.cli(expect=6)["summary"]["codes"], {"HOTFIX_OPEN": {"WARN": 2}})
        # 一张卡缺实测不影响其他卡：C003 换新代码后未重新绑定。
        rel3 = "docs/devel/change/C003.json"
        card = self.read(rel3)
        card["verification"]["run_id"] = "125"
        self.write_json(rel3, card)
        self.cli("--card", "C003", "--actor", "alpha", "--to", "verified", "--record")
        self.assertIn("实测已过期", self.refused("--card", "C003", "--actor", "alpha", "--to", "verified", "--sync"))
        self.close_hotfix("C002")
        self.assertEqual(self.read("docs/devel/change/C002.json")["status"], "closed")
        self.assertTrue(self.read("docs/devel/change/C002.json")["is_hotfix"])
        self.cli(*self.handoff("C003", "alpha", evidence_run_id="125"), expect=6)
        card = self.read(rel3)
        card["verification"]["signoff_run_id"] = "125"
        self.write_json(rel3, card)
        self.close_hotfix("C003", others_open=False)
        self.assertEqual(self.cli()["exit_code"], 0)
        self.cli("--release", "1.0.0", expect=4)  # 普通卡 T01 未完成，发布仍按全部卡判定

    def test_cards_can_be_created_while_hotfix_open(self):
        # 另一起故障的补卡与普通卡均可经 A6 登记；补票逾期后普通卡不能领取。
        self.prepare_change(hotfix=True)
        self.cli("--card", "C001", "--claim", "alpha", expect=6)
        options = ("--design-topic", "Core", "--title", "第二起故障", "--branch", "fix/b", "--card-version", "1.0.0")
        plan = self.run_json(*options, expect=6)["scaffold"]
        self.assertTrue(plan["executable"], plan["missing"])
        created = self.apply(options, plan["plan_id"], expect=6)
        self.assertEqual(created["applied"], ["C002"])
        self.assertEqual(created["summary"]["codes"], {"HOTFIX_OPEN": {"WARN": 1}})
        plan = self.run_json(*self.task, expect=6)["scaffold"]
        self.assertEqual(self.apply(self.task, plan["plan_id"], expect=6)["applied"], ["T01"])
        self.define_task()
        self.set_created(["C001"], self.days_ago(2))
        self.assertIn("HOTFIX_OPEN", self.refused("--card", "T01", "--claim", "agent1"))
        # 一张卡自身的告警不妨碍登记无关的卡；全局错误与撞号仍阻断，且计划已提前写明。
        self.write_json(self.change_path, dict(self.read(self.change_path), files=["src/core/sort.py"]))
        plan = self.run_json(*options, expect=6)["scaffold"]
        self.assertEqual((plan["executable"], plan["blocked_by"]), (True, []))
        self.write_json("docs/index.json", {"adflow_version": "0.0.1"})
        plan = self.run_json(*options, expect=4)["scaffold"]
        self.assertFalse(plan["executable"])
        self.assertTrue(plan["blocked_by"])
        self.assertEqual(plan["missing"], [])
        before = self.snapshot()
        self.assertIn(plan["blocked_by"][0], json.dumps(self.apply(options, plan["plan_id"], expect=4),
                                                        ensure_ascii=False))
        self.assertEqual(before, self.snapshot())

    def test_task_card_flag_does_not_focus_hotfix(self):
        # 逐张补票只针对 C 卡 Hotfix：带 is_hotfix 的 T 卡不能借此越过补票优先。
        self.create()
        self.define_task()
        self.prepare_change()
        self.cli("--card", "T01", "--claim", "agent1")
        card = self.read(self.rel)
        card["is_hotfix"] = True
        self.write_json(self.rel, card)
        hotfix = self.read(self.change_path)
        hotfix.update(is_hotfix=True, created=self.days_ago(2))
        self.write_json(self.change_path, hotfix)
        result = self.cli("--card", "T01", "--to", "completed", expect=4)  # T01 未填实测，另有硬错误
        self.assertNotIn("HOTFIX_PARALLEL", result["summary"]["codes"])
        self.assertTrue(any(f["code"] == "HOTFIX_OPEN" and f["card"] == "C001" for f in result["findings"]))

    def test_second_hotfix_can_be_claimed(self):
        self.prepare_change()
        self.create(("--design-topic", "Core", "--title", "Second", "--branch", "fix/b",
                     "--card-version", "1.0.0"))
        rel = "docs/devel/change/C002.json"
        card = self.read(self.change_path)
        card.update(id="C002", is_hotfix=True, status="draft")
        self.write_json(rel, card)
        idx = self.read("docs/devel/change/index.json")
        idx["cards"]["C002"]["status"] = "draft"
        self.write_json("docs/devel/change/index.json", idx)
        card = self.read(self.change_path)
        card["is_hotfix"] = True
        self.write_json(self.change_path, card)
        self.assertEqual(self.cli("--card", "C001", "--claim", "alpha", expect=6)["updated"], "C001")
        # 已有一张进行中的 Hotfix 时，第二张 Hotfix 仍可由另一执行者领取。
        claimed = self.cli("--card", "C002", "--claim", "beta", expect=6)
        self.assertEqual(claimed["updated"], "C002")
        self.assertEqual(self.read(rel)["owner"], "beta")
        self.assertEqual(self.read(rel)["status"], "in_progress")
        self.assertEqual(self.cli("--card", "C002", "--to", "verified",
                                  expect=0)["summary"]["codes"], {"HOTFIX_PARALLEL": {"ADVISORY": 1}})

    def test_change_must_verify_before_closing(self):
        self.prepare_change()
        path = self.change_path
        # 旧卡保留 design.modified=true 时的回写语义，不追溯新版讨论记录。
        original = self.read(path)
        original.pop("workflow")
        original["design"]["modified"] = True
        self.write_json(path, original)
        self.cli("--card", "C001", "--claim", "alpha")
        args = self.change_args
        self.assertIn("CLOSURE_GAP", self.cli(*args, "closed", "--record")["summary"]["codes"])
        self.cli(*args, "closed", "--sync", expect=4)
        self.cli(*args, "verified", "--record")
        self.assertIn("实测未绑定", self.refused(*args, "verified", "--sync"))
        self.verify_change()
        # 收口必需的设计回写与 CHANGELOG 会改变快照；绑定过实测的卡仍可关闭。
        self.write("docs/devel/design/01-core.md", "<!-- @topic: Core -->\n排序按稳定规则输出\n")
        self.write("CHANGELOG.md", "# Changelog\n\n- C001 排序\n")
        self.git("add", ".")
        self.git("commit", "-qm", "close")
        self.git("checkout", "-qb", "main")
        card = self.read(path)
        card["sync"].update(commit=self.git("rev-parse", "HEAD"), design_pinned=True)
        self.write_json(path, card)
        view = self.cli("--resume", "C001")["resume"]
        self.assertEqual(view["evidence_state"], "stale")
        self.assertNotEqual(view["phase"], "blocked")
        self.assertTrue(view["closure_matches"])
        self.cli(*args, "closed", "--record")
        self.cli(*args, "closed", "--sync")
        self.assertEqual(self.read(path)["status"], "closed")
        self.write("later.py", "pass\n")
        self.assertEqual(self.cli("--resume", "C001")["resume"]["phase"], "terminal")

    def assert_closure_blocked(self):
        result = self.cli(*self.change_args, "closed", "--record")
        self.assertIn("CLOSURE_GAP", result["summary"]["codes"])
        before = self.snapshot()
        self.assertIn("重新验收", self.refused(*self.change_args, "closed", "--sync"))
        self.assertEqual(before, self.snapshot())
        self.assertEqual(self.read(self.change_path)["status"], "verified")
        for mode in ("--resume", "--review"):
            view = self.cli(mode, "C001")[mode[2:]]
            self.assertEqual(view["phase"], "blocked")
            self.assertFalse(view["closure_matches"])

    def test_closure_code_change(self):
        self.prepare_change()
        self.cli("--card", "C001", "--claim", "alpha")
        self.verify_change()
        self.write("CHANGELOG.md", "C001 排序\n")
        self.write("sort.py", "def order(rows): return sorted(rows, reverse=True)\n")
        self.git("add", ".")
        self.git("commit", "-qm", "changed merge result")
        self.assert_closure_blocked()
        # 重测不能代替重新验收。重做 verified 后才可继续收口。
        card = self.read(self.change_path)
        card["verification"].update(run_id="124", user_quote="重新确认降序符合要求", signoff_run_id="124")
        card["sync"]["commit"] = self.git("rev-parse", "HEAD")  # 交付提交为含降序实现的合入结果
        self.write_json(self.change_path, card)
        self.cli(*self.handoff("C001", "alpha", evidence_run_id="124"))
        self.assert_closure_blocked()
        for target in ("verified", "closed"):
            self.cli(*self.change_args, target, "--record")
            self.cli(*self.change_args, target, "--sync")

    def test_closure_evidence_change(self):
        self.prepare_change()
        self.cli("--card", "C001", "--claim", "alpha")
        self.verify_change()
        for name in ("tests/test_sort.py", "docs/devel/design/02-other.md"):
            self.write(name, "changed\n")
            self.assert_closure_blocked()
            (self.root / name).unlink()
        card = self.read(self.change_path)
        card["verification"]["checks"].pop()
        self.write_json(self.change_path, card)
        self.assert_closure_blocked()

    def test_closure_without_baseline(self):
        self.prepare_change()
        self.cli("--card", "C001", "--claim", "alpha")
        self.verify_change()
        card = self.read(self.change_path)
        del card["handoff"]["accepted"]
        self.write_json(self.change_path, card)
        self.assert_closure_blocked()
        self.verify_change()
        self.assertTrue(self.cli("--resume", "C001")["resume"]["closure_matches"])

    def test_run_checks_immutable(self):
        self.implemented()
        self.prepare_change_card_for_checks()
        for cid, actor, path, proof in (("T01", "agent1", self.rel, "acceptance"),
                                        ("C001", "alpha", self.change_path, "verification")):
            bind = self.handoff(cid, actor, evidence_run_id="123")
            self.cli(*bind)
            self.cli(*bind)
            original = self.read(path)
            for field in ("true_if", "false_if", "evidence", "remove"):
                with self.subTest(cid=cid, field=field):
                    card = self.read(path)
                    checks = card[proof]["checks"]
                    if field == "remove":
                        checks.pop()
                    else:
                        checks[0][field] += "（变更）"
                    self.write_json(path, card)
                    before = self.snapshot()
                    self.assertIn("验收", self.refused(*bind))
                    self.assertEqual(before, self.snapshot())
                    self.assertEqual(self.cli("--resume", cid)["resume"]["evidence_state"], "stale")
                    self.write_json(path, original)

    def prepare_change_card_for_checks(self):
        self.create(("--design-topic", "Core", "--title", "排序", "--branch", "feat/export",
                     "--card-version", "1.0.0"))
        card = self.read(self.change_path)
        card["target"]["module"] = "Core"
        card["verification"]["run_id"] = "123"
        self.write_json(self.change_path, card)
        self.cli("--card", "C001", "--claim", "alpha")

    def test_run_cannot_be_recycled(self):
        self.implemented()
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
        tested = self.read(self.rel)["handoff"]["tested"]
        self.git("add", ".")
        self.git("commit", "-qm", "handoff")
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
        self.assertEqual(self.read(self.rel)["handoff"]["tested"], tested)
        card = self.read(self.rel)
        card["acceptance"]["checks"][0]["true_if"] = "重新验收"
        card["acceptance"]["run_id"] = "124"
        self.write_json(self.rel, card)
        self.cli(*self.handoff(actor="agent1", evidence_run_id="124"))
        view = self.cli("--resume", "T01")["resume"]
        self.assertEqual(view["evidence_state"], "match")
        self.assertNotIn("retired_run_ids", view["handoff"])
        card = self.read(self.rel)
        for run in ("123", 123, "123 "):
            card["acceptance"]["run_id"] = run
            self.write_json(self.rel, card)
            self.assertIn("流水", self.refused(*self.handoff(actor="agent1", evidence_run_id=run)))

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

"""验收证据完整性回归：中断恢复重验、交付提交对应实测、人工确认轮次。

全部在独立临时 Git 仓库中运行；中断通过替换受管写入的单文件替换函数模拟。
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import test_scaffold as fixture
from test_collaboration import CollaborationFixture, av


class RecoveryTests(CollaborationFixture):
    """P1-1：恢复必须按原命令重验前提；失效时拒绝并保留现场，可显式撤回。"""

    sync_args = ("--card", "T01", "--actor", "agent1", "--to", "completed")

    def committed_task(self):
        card = self.implemented()
        self.write("export.py", "def select(rows): return rows[:1]\n")
        self.git("add", "export.py")
        self.git("commit", "-qm", "export v1")
        card["sync"]["commit"] = self.git("rev-parse", "HEAD")
        self.write_json(self.rel, card)
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
        self.cli(*self.sync_args, "--record")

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

    def statuses(self):
        return self.read(self.rel)["status"], self.read(self.idx)["tasks"]["T01"]["status"]

    def managed(self):
        return {rel: (self.root / rel).read_bytes() for rel in (self.rel, self.idx)}

    def test_invalidated_inputs_are_refused_and_can_be_rolled_back(self):
        mutations = {
            "tracked": lambda: self.write("export.py", "def select(rows): return rows\n"),
            "staged": lambda: (self.write("export.py", "def select(rows): return rows[::-1]\n"),
                               self.git("add", "export.py")),
            "design": lambda: self.write("docs/devel/design/01-core.md",
                                         (self.root / "docs/devel/design/01-core.md").read_text() + "\n新规则\n"),
        }
        for stop, expected in (("T01.json", ("in_progress", "in_progress")),
                               ("index.json", ("completed", "in_progress"))):
            for name, mutate in mutations.items():
                with self.subTest(stop=stop, mutation=name):
                    self.setUp()
                    self.committed_task()
                    key = self.interrupt(self.sync_args + ("--sync",), stop)
                    self.assertIsNotNone(key)
                    self.assertEqual(self.statuses(), expected)
                    mutate()
                    before = self.managed()
                    message = self.refused("--recover", key)
                    self.assertIn("原操作前提已失效", message)
                    self.assertIn("--rollback", message)
                    # 拒绝时保留清单与部分写入的现场，不推进卡片和总账。
                    self.assertEqual(before, self.managed())
                    self.assertTrue((self.root / av.JOURNAL).exists())
                    self.assertIn("WRITE_REFUSED", self.cli(expect=4)["summary"]["codes"])
                    result = self.cli("--recover", key, "--rollback")
                    self.assertFalse(result["recovered"])
                    self.assertEqual(result["rolled_back"], [self.rel] if stop == "index.json" else [])
                    self.assertEqual(self.statuses(), ("in_progress", "in_progress"))
                    self.assertFalse((self.root / av.JOURNAL).exists())
                    # 撤回后回到原流程：失效输入下正常同步同样拒绝。
                    self.assertIn("缺少匹配当前卡、设计和工作区的成功预检",
                                  self.refused(*self.sync_args, "--sync"))

    def test_interrupted_cancel_can_be_finished_or_undone(self):
        cancel = ("--card", "T01", "--actor", "agent1", "--cancel", "不做", "--confirm-quote", "这个不做了")
        for undo in (False, True):
            with self.subTest(undo=undo):
                self.setUp()
                self.committed_task()
                key = self.interrupt(cancel, "index.json")
                self.assertEqual(self.statuses(), ("cancelled", "in_progress"))
                self.cli("--recover", key, *(("--rollback",) if undo else ()))
                self.assertEqual(self.statuses(), ("in_progress",) * 2 if undo else ("cancelled",) * 2)
                self.assertNotIn("SEAL_BROKEN", self.cli()["summary"]["codes"])
                self.assertFalse((self.root / av.JOURNAL).exists())

    def test_unchanged_inputs_finish_once_and_keep_unrelated_edits(self):
        for stop in ("T01.json", "index.json"):
            with self.subTest(stop=stop):
                self.setUp()
                self.create(self.task)  # 先建 T01 再建 T02，T02 作为无关卡
                self.create(self.task)
                self.define_task()
                self.git("init", "-q")
                self.git("checkout", "-qb", "feat/export")
                self.git("add", ".")
                self.git("commit", "-qm", "fixture")
                self.cli("--card", "T01", "--claim", "agent1")
                card = self.read(self.rel)
                card["tasks"][0]["done"] = True
                card["acceptance"].update(result=True, run_id="123", user_quote="本次验收符合预期",
                                          signoff="Owner", signoff_run_id="123")
                for check in card["acceptance"]["checks"]:
                    check.update(result=True, evidence="2 tests passed")
                card["sync"]["commit"] = self.git("rev-parse", "HEAD")
                self.write_json(self.rel, card)
                self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
                self.cli(*self.sync_args, "--record")
                key = self.interrupt(self.sync_args + ("--sync",), stop)
                other = self.read("docs/devel/task/T02.json")
                other["goal"] = "另一执行者的无关补充"
                self.write_json("docs/devel/task/T02.json", other)
                self.assertTrue(self.cli("--recover", key)["recovered"])
                self.assertEqual(self.statuses(), ("completed", "completed"))
                self.assertFalse((self.root / av.JOURNAL).exists())
                self.assertEqual(self.read("docs/devel/task/T02.json")["goal"], "另一执行者的无关补充")
                once = self.managed()
                self.assertIn("没有可恢复的写入清单", self.refused("--recover", key))
                self.assertEqual(once, self.managed())

    def test_wrong_digest_third_party_branch_and_checkout_are_refused(self):
        self.committed_task()
        key = self.interrupt(self.sync_args + ("--sync",), "index.json")
        self.assertIn("恢复摘要或工作树不匹配", self.refused("--recover", "0" * 64))
        elsewhere = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(elsewhere), True)
        shutil.copytree(str(self.root), str(elsewhere / "copy"))
        copied = self.cli_at(elsewhere / "copy", "--recover", key, expect=4)
        self.assertIn("恢复摘要或工作树不匹配", json.dumps(copied, ensure_ascii=False))
        self.git("checkout", "-qb", "other")
        self.assertIn("恢复摘要或工作树不匹配", self.refused("--recover", key))
        self.assertIn("恢复摘要或工作树不匹配", self.refused("--recover", key, "--rollback"))
        self.git("checkout", "-q", "feat/export")
        card = self.read(self.rel)
        card["goal"] = "第三方修改"
        self.write_json(self.rel, card)
        message = self.refused("--recover", key)
        self.assertIn("文件已改变", message)
        self.assertIn("original", message)  # 给出核对与处置路径
        self.assertIn("文件已改变", self.refused("--recover", key, "--rollback"))
        self.assertEqual(self.read(self.rel)["goal"], "第三方修改")
        self.assertTrue((self.root / av.JOURNAL).exists())

    def cli_at(self, root, *args, expect=0):
        result = subprocess.run([sys.executable, str(fixture.TOOL), str(root), "--json", *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_change_verified_and_claim_recovery(self):
        self.prepare_change()
        self.cli("--card", "C001", "--claim", "alpha")
        self.cli(*self.handoff("C001", "alpha", evidence_run_id="123"))
        args = self.change_args + ("verified",)
        self.cli(*args, "--record")
        key = self.interrupt(args + ("--sync",), "index.json")
        self.assertEqual(self.read(self.change_path)["status"], "verified")
        self.write("sort.py", "def order(rows): return sorted(rows, reverse=True)\n")
        self.assertIn("原操作前提已失效", self.refused("--recover", key))
        self.assertEqual(self.cli("--recover", key, "--rollback")["rolled_back"], [self.change_path])
        self.assertEqual(self.read(self.change_path)["status"], "in_progress")
        self.assertNotIn("accepted", self.read(self.change_path)["handoff"])
        # 领取：全局出现阻断时恢复拒绝，输入复原后可完成。
        self.setUp()
        self.prepare_change()
        key = self.interrupt(("--card", "C001", "--claim", "alpha"), "index.json")
        self.write_json("docs/index.json", {"adflow_version": "0.0.1"})
        self.assertIn("先处理全局阻断", self.refused("--recover", key))
        self.write_json("docs/index.json", {"adflow_version": "1.7.0"})
        self.assertTrue(self.cli("--recover", key)["recovered"])
        self.assertEqual(self.read(self.change_path)["owner"], "alpha")
        self.assertEqual(self.read("docs/devel/change/index.json")["cards"]["C001"]["status"], "in_progress")

    def test_scaffold_recovery_revalidates_plan_inputs(self):
        options = self.task
        plan = self.run_json(*options)["scaffold"]
        before = self.snapshot()
        key = self.interrupt(("--scaffold", "new-card", "--apply", plan["plan_id"], *options), "index.json")
        self.assertTrue((self.root / self.rel).exists())
        self.write("docs/devel/design/01-core.md", "**status**: draft\n<!-- @topic: Core -->")
        self.assertIn("原操作前提已失效", self.refused("--recover", key))
        self.assertEqual(self.cli("--recover", key, "--rollback")["rolled_back"], [self.rel])
        after = self.snapshot()
        after.pop("docs/devel/design/01-core.md")
        before.pop("docs/devel/design/01-core.md")
        self.assertEqual(before, after)  # 创建的卡已移除，总账与待办保持原样

    def legacy_journal(self, stop):
        self.committed_task()
        self.interrupt(self.sync_args + ("--sync",), stop)
        doc = self.read(av.JOURNAL)
        doc.pop("op")
        doc.pop("date")
        for item in doc["files"].values():
            item.pop("original")
        self.write_json(av.JOURNAL, doc)
        return av.digest(doc)

    def test_legacy_journals_never_write_new_state(self):
        key = self.legacy_journal("T01.json")
        self.assertIn("旧版清单缺少操作前提记录", self.refused("--recover", key))
        self.assertEqual(self.cli("--recover", key, "--rollback")["rolled_back"], [])
        self.assertEqual(self.statuses(), ("in_progress", "in_progress"))
        self.setUp()
        key = self.legacy_journal("index.json")
        self.assertIn("已写入部分须按版本库逐项核对", self.refused("--recover", key))
        self.assertIn("旧版清单未保存原文", self.refused("--recover", key, "--rollback"))
        self.assertEqual(self.statuses(), ("completed", "in_progress"))
        self.assertTrue((self.root / av.JOURNAL).exists())


class CommitEvidenceTests(CollaborationFixture):
    """P1-2：新收口的提交须为提交号，提交树与实测快照或收口基准一致。"""

    args = ("--card", "T01", "--actor", "agent1", "--to", "completed")

    def attempt(self, commit, prepare=None):
        card = self.read(self.rel)
        card["sync"]["commit"] = commit
        self.write_json(self.rel, card)
        before = {rel: (self.root / rel).read_bytes() for rel in (self.rel, self.idx)}
        return before, self.cli(*self.args, "--record")

    def gap(self, result):
        return [f["msg"] for f in result["findings"] if f["code"] == "COMMIT_EVIDENCE_GAP"]

    def assert_refused(self, commit, needle):
        before, result = self.attempt(commit)
        self.assertTrue(any(needle in m for m in self.gap(result)), result["findings"])
        self.assertIn("COMMIT_EVIDENCE_GAP", self.refused(*self.args, "--sync"))
        after = {rel: (self.root / rel).read_bytes() for rel in (self.rel, self.idx)}
        self.assertEqual(json.loads(after[self.rel])["status"], "in_progress")
        self.assertEqual(json.loads(after[self.idx])["tasks"]["T01"]["status"], "in_progress")
        self.assertEqual(json.loads(before[self.idx]), json.loads(after[self.idx]))

    def test_task_commit_missing_tested_implementation(self):
        for kind in ("untracked", "staged"):
            with self.subTest(kind=kind):
                self.setUp()
                self.implemented()
                ancestor = self.git("rev-parse", "HEAD")
                self.write("export.py", "def export(rows): return rows\n")
                if kind == "staged":
                    self.git("add", "export.py")
                self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
                self.assertNotIn("export.py", self.git("ls-tree", "-r", "--name-only", ancestor).split())
                self.assert_refused(ancestor, "实现与实测快照不一致")

    def test_moving_refs_and_unrelated_or_missing_commits(self):
        self.implemented()
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
        for ref in ("HEAD", "feat/export", "HEAD~0"):
            with self.subTest(ref=ref):
                self.assert_refused(ref, "可变引用")
        self.git("checkout", "-qb", "side")
        self.write("unrelated.py", "pass\n")
        self.git("add", "unrelated.py")
        self.git("commit", "-qm", "unrelated")
        unrelated = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "feat/export")
        card = self.read(self.rel)
        card["sync"]["commit"] = unrelated
        self.write_json(self.rel, card)
        result = self.cli(*self.args, "--record", expect=4)
        self.assertIn("COMMIT_NOT_ANCESTOR", result["summary"]["codes"])
        self.assertTrue(self.gap(result))
        card = self.read(self.rel)
        card["sync"]["commit"] = "0" * 40
        self.write_json(self.rel, card)
        result = self.cli(*self.args, "--record", expect=4)
        self.assertIn("COMMIT_NOT_ANCESTOR", result["summary"]["codes"])
        self.assertEqual(self.gap(result), [])  # 缺失对象只报一次硬错误
        self.cli(*self.args, "--sync", expect=4)

    def test_hex_named_refs_are_not_commit_ids(self):
        self.implemented()
        old = self.git("rev-parse", "HEAD")
        self.git("branch", "abcdef1", old)
        self.git("tag", "20261215", old)
        self.write("export.py", "def export(rows): return rows\n")
        self.git("add", "export.py")
        self.git("commit", "-qm", "implementation")
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
        for ref in ("abcdef1", "20261215"):
            with self.subTest(ref=ref):
                self.assert_refused(ref, "解析为同名分支或标签")

    def test_untracked_scratch_file_is_named(self):
        self.implemented()
        self.write("export.py", "def export(rows): return rows\n")
        self.git("add", "export.py")
        self.git("commit", "-qm", "implementation")
        implementation = self.git("rev-parse", "HEAD")
        self.write("notes-scratch.txt", "临时笔记\n")
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
        _, result = self.attempt(implementation)
        self.assertTrue(any("notes-scratch.txt" in m and "未跟踪文件也计入实测快照" in m
                            for m in self.gap(result)), result["findings"])

    def test_valid_commit_card_only_commit_and_abbreviation_pass(self):
        self.implemented()
        self.write("export.py", "def export(rows): return rows\n")
        self.git("add", "export.py")
        self.git("commit", "-qm", "implementation")
        implementation = self.git("rev-parse", "HEAD")
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
        self.git("add", "docs")
        self.git("commit", "-qm", "card only")
        card_only = self.git("rev-parse", "HEAD")
        self.assertNotEqual(implementation, card_only)
        for commit in (implementation, implementation[:7]):
            _, result = self.attempt(commit)
            self.assertEqual(self.gap(result), [])
        _, result = self.attempt(card_only)
        self.assertEqual(result["findings"], [])
        self.cli(*self.args, "--sync")
        self.assertEqual(self.read(self.rel)["status"], "completed")

    def test_change_closure_allows_only_authorized_documents(self):
        self.prepare_change()
        from adflow.core import digest, discussion
        text = (self.root / "docs/devel/design/01-core.md").read_text()
        card = self.read(self.change_path)
        card["design"]["modified"] = True
        card["discussion"] = digest(discussion(text, "Core"))
        self.write_json(self.change_path, card)
        self.cli("--card", "C001", "--claim", "alpha")
        self.write("sort.py", "def order(rows): return sorted(rows, key=str)\n")  # 实测的是未提交实现
        self.verify_change()
        old = self.read(self.change_path)["sync"]["commit"]
        closing = self.change_args + ("closed",)
        result = self.cli(*closing, "--record")
        self.assertTrue(any("收口基准不一致" in m for m in self.gap(result)), result["findings"])
        self.assertIn("COMMIT_EVIDENCE_GAP", self.refused(*closing, "--sync"))
        self.write("CHANGELOG.md", "C001 排序\n")
        self.write("docs/devel/design/01-core.md", text + "\n排序规则已回写\n")
        self.git("add", "sort.py", "CHANGELOG.md", "docs/devel/design/01-core.md")
        self.git("commit", "-qm", "merge C001")
        card = self.read(self.change_path)
        card["sync"]["commit"] = self.git("rev-parse", "HEAD")
        self.write_json(self.change_path, card)
        self.assertNotEqual(old, card["sync"]["commit"])
        self.assertEqual(self.gap(self.cli(*closing, "--record")), [])
        self.cli(*closing, "--sync")
        self.assertEqual(self.read(self.change_path)["status"], "closed")

    def test_shallow_clone_stays_unverified_for_new_completion(self):
        self.implemented()
        base = self.git("rev-parse", "HEAD")
        self.write("export.py", "def export(rows): return rows\n")
        self.git("add", "export.py")
        self.git("commit", "-qm", "implementation")
        self.cli(*self.handoff(actor="agent1", evidence_run_id="123"))
        card = self.read(self.rel)
        card["sync"]["commit"] = base  # 浅克隆中不可见的旧提交
        self.write_json(self.rel, card)
        self.git("add", "-A")
        self.git("commit", "-qm", "card")
        clone = Path(self.tmp.name) / "clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "feat/export",
                        "file://" + str(self.root), str(clone)], check=True, capture_output=True)
        self.root = clone
        result = self.cli(*self.args, "--record", expect=6)
        self.assertIn("COMMIT_SHALLOW_UNVERIFIED", result["summary"]["codes"])
        self.assertNotIn("COMMIT_NOT_ANCESTOR", result["summary"]["codes"])
        self.assertEqual(self.gap(result), [])  # 无法核对时不冒充为“已确认不一致”
        self.cli(*self.args, "--sync", expect=4)

    def test_historical_closed_cards_are_not_rechecked(self):
        self.prepare_change()
        card = self.read(self.change_path)
        card.update(status="closed", gate={"exit_code": 0})
        del card["seal"], card["created"]  # 旧版建立的卡没有这两个字段，不追溯
        card["sync"]["commit"] = "HEAD"  # 旧卡的可变引用不追溯
        self.write_json(self.change_path, card)
        idx = self.read("docs/devel/change/index.json")
        idx["cards"]["C001"]["status"] = "closed"
        self.write_json("docs/devel/change/index.json", idx)
        self.git("checkout", "-q", "--orphan", "old-template")  # 历史中从未有过封记
        self.git("add", "-A")
        self.git("commit", "-qm", "project from the old template")
        self.assertNotIn("COMMIT_EVIDENCE_GAP", self.cli()["summary"]["codes"])


class SignoffRoundTests(CollaborationFixture):
    """P2-2：人工确认以 signoff_run_id 关联实测轮次；原话相同不构成也不妨碍新确认。"""

    def test_reacceptance_requires_confirmation_for_new_run(self):
        self.prepare_change()
        self.cli("--card", "C001", "--claim", "alpha")
        self.verify_change()
        quote = self.read(self.change_path)["verification"]["user_quote"]
        self.write("sort.py", "def order(rows): return sorted(rows, reverse=True)\n")
        self.git("add", "sort.py")
        self.git("commit", "-qm", "descending")
        card = self.read(self.change_path)
        card["verification"]["run_id"] = "124"
        card["sync"]["commit"] = self.git("rev-parse", "HEAD")
        self.write_json(self.change_path, card)
        self.cli(*self.change_args, "closed", "--record")
        self.assertIn("收口基准缺失", self.refused(*self.change_args, "closed", "--sync"))
        self.cli(*self.handoff("C001", "alpha", evidence_run_id="124"))
        self.cli(*self.change_args, "verified", "--record")
        self.assertIn("signoff_run_id 记为 124", self.refused(*self.change_args, "verified", "--sync"))
        self.cli(*self.change_args, "closed", "--record")
        self.assertIn("收口基准缺失", self.refused(*self.change_args, "closed", "--sync"))
        self.assertEqual(self.read(self.change_path)["status"], "verified")
        # 本轮确认可以与上一轮原话相同；以确认流水区分轮次。
        card = self.read(self.change_path)
        card["verification"]["signoff_run_id"] = "124"
        self.write_json(self.change_path, card)
        self.assertEqual(self.read(self.change_path)["verification"]["user_quote"], quote)
        for target in ("verified", "closed"):
            self.cli(*self.change_args, target, "--record")
            self.cli(*self.change_args, target, "--sync")
        self.assertEqual(self.read(self.change_path)["status"], "closed")
        self.assertIn("确认流水 124", self.cli("--card", "C001", "--receipt")["receipt"])

    def test_identical_retry_and_evidence_changes(self):
        self.prepare_change()
        self.cli("--card", "C001", "--claim", "alpha")
        self.verify_change()
        # 同一流水、同一确认的原样重试仍可同步，验收基准不变。
        accepted = self.read(self.change_path)["handoff"]["accepted"]
        self.cli(*self.change_args, "verified", "--record")
        self.cli(*self.change_args, "verified", "--sync")
        self.assertEqual(self.read(self.change_path)["handoff"]["accepted"], accepted)
        # 改验收证据而不换流水：绑定过期，确认流水一致也不能同步。
        card = self.read(self.change_path)
        card["verification"]["checks"][0]["evidence"] = "补充的新证据"
        self.write_json(self.change_path, card)
        self.cli(*self.change_args, "verified", "--record")
        self.assertIn("实测已过期", self.refused(*self.change_args, "verified", "--sync"))

    def test_rejection_rework_needs_new_round(self):
        self.prepare_change()
        self.cli("--card", "C001", "--claim", "alpha")
        card = self.read(self.change_path)
        card.update(status="rejected", rejections=[{"date": "2026-12-15", "reason": "降序要求未满足"}])
        card["verification"].update(user_quote="", signoff="")
        self.write_json(self.change_path, card)
        idx = self.read("docs/devel/change/index.json")
        idx["cards"]["C001"]["status"] = "rejected"
        self.write_json("docs/devel/change/index.json", idx)
        self.cli("--card", "C001", "--claim", "alpha")  # 同卡返工：重新领取回到进行中
        self.write("sort.py", "def order(rows): return sorted(rows, reverse=True)\n")
        card = self.read(self.change_path)
        card["verification"].update(run_id="124", user_quote="返工后降序符合要求", signoff="Owner")
        self.write_json(self.change_path, card)
        self.cli(*self.handoff("C001", "alpha", evidence_run_id="124"))
        self.cli(*self.change_args, "verified", "--record")
        self.assertIn("signoff_run_id 记为 124", self.refused(*self.change_args, "verified", "--sync"))
        card = self.read(self.change_path)
        card["verification"]["signoff_run_id"] = "124"
        self.write_json(self.change_path, card)
        self.cli(*self.change_args, "verified", "--record")
        self.cli(*self.change_args, "verified", "--sync")
        self.assertEqual(self.read(self.change_path)["status"], "verified")

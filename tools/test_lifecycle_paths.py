# -*- coding: utf-8 -*-
"""一张卡从建卡到落在主干的完整路径回归：合入方式、关闭时机、封记、取消、补入归档、Hotfix 时限与轻量卡。

C012–C028 中多数卡的 precheck 指向本文件。所有写入均使用独立临时仓库。
"""
from datetime import date, timedelta
import json
from pathlib import Path
import subprocess

from test_collaboration import CollaborationFixture

ROOT = Path(__file__).resolve().parents[1]


class LifecycleFixture(CollaborationFixture):
    """主干 main 加一条功能分支的真实仓库；辅助方法供各组用例复用，本类不含测试。"""

    card_rel = {"change": "docs/devel/change/C001.json", "task": "docs/devel/task/T01.json"}
    options = {
        "change": ("--design-topic", "Core", "--title", "排序", "--branch", "feat/card", "--card-version", "1.0.0"),
        "task": ("--track", "task", "--design-topic", "Core", "--title", "导出", "--card-version", "1.0.0",
                 "--branch", "feat/card", "--milestone", "M1"),
        "light": ("--light", "--title", "修正文案", "--branch", "feat/card", "--card-version", "1.0.0"),
    }

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.write("app.py", "value = 1\n")
        self.commit("base")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def codes(self, *args, expect=0):
        return set(self.cli(*args, expect=expect)["summary"]["codes"])

    def proof(self, card):
        return card["acceptance" if "acceptance" in card else "verification"]

    def update(self, rel, change):
        card = self.read(rel)
        change(card)
        self.write_json(rel, card)
        return card

    def define(self, rel, kind="change"):
        """补齐领取前必须写明的内容。"""
        def fill(card):
            if kind == "light":
                card.update(why="文案有错字", changes=[{"before": "登陆", "after": "登录"}])
            else:
                card["target"]["module"] = "Core"
        return self.update(rel, fill)

    def build(self, kind="change", quote="同意合入", body="value = 2\n", drop=()):
        """在分支上建卡、实现、提交并绑定实测，停在同步之前。drop 用于模拟旧模板缺少的字段。"""
        track = "task" if kind == "task" else "change"
        rel, cid = self.card_rel[track], "T01" if track == "task" else "C001"
        self.git("checkout", "-qb", "feat/card")
        self.create(self.options[kind])
        self.define(rel, kind)
        self.update(rel, lambda c: [c.pop(k) for k in drop])
        self.cli("--card", cid, "--claim", "alpha")
        self.write("app.py", body)
        self.write("CHANGELOG.md", "# Changelog\n- %s\n" % cid)
        commit = self.commit("implement")

        def fill(card):
            proof = self.proof(card)
            proof.update(result=True, run_id="123")
            if kind != "light":
                proof.update(user_quote=quote, signoff="Owner", signoff_run_id="123")
            for item in proof["checks"]:
                item.update(result=True, evidence="实测通过")
            for item in card.get("tasks") or []:
                item["done"] = True
            card["sync"]["commit"] = commit
            if track == "change":
                card["sync"].update(changelog=True, design_pinned=True)
        self.update(rel, fill)
        self.cli(*self.handoff(cid, "alpha", evidence_run_id="123"))
        return rel, cid

    def advance(self, cid, *states):
        for state in states:
            args = ("--card", cid, "--actor", "alpha", "--to", state)
            self.cli(*args, "--record")
            self.assertEqual(self.cli(*args, "--sync")["updated"], cid)

    def finish(self, kind="change", **kwargs):
        rel, cid = self.build(kind, **kwargs)
        self.advance(cid, *{"change": ("verified", "closed"), "task": ("completed",), "light": ("closed",)}[kind])
        self.commit("close card")
        return rel, cid

    def move_main(self):
        self.git("checkout", "-q", "main")
        self.write("other.py", "unrelated = True\n")
        self.commit("main moved")

    def land(self, how):
        if how == "rebase":
            self.git("checkout", "-q", "feat/card")
            self.git("rebase", "-q", "main")
        self.git("checkout", "-q", "main")
        if how == "squash":
            self.git("merge", "-q", "--squash", "feat/card")
            self.git("commit", "-qm", "squash")
        elif how == "merge":
            self.git("merge", "-q", "--no-ff", "--no-edit", "feat/card")
        else:
            self.git("merge", "-q", "--ff-only", "feat/card")
        return self.git("rev-parse", "HEAD")


class MergeTests(LifecycleFixture):
    def test_merge_commit_with_main_moved(self):
        self.finish()
        self.move_main()
        self.land("merge")
        self.assertEqual(self.codes(), set())

    def test_fast_forward_task(self):
        self.finish("task")
        self.land("ff")
        self.assertNotIn("COMMIT_NOT_ANCESTOR", self.codes())

    def test_uncommitted_merge_is_checked_against_both_sides(self):
        self.finish()
        self.move_main()
        self.git("merge", "-q", "--no-commit", "--no-ff", "feat/card")
        self.assertEqual(self.codes(), set())
        self.git("merge", "--abort")
        # 没有进行中的合并时，另一分支上的提交仍不是有效证据。
        self.git("checkout", "-q", "feat/card", "--", "docs", "CHANGELOG.md")
        self.assertIn("COMMIT_NOT_ANCESTOR", self.codes(expect=4))

    def squashed(self, kind, how):
        rel, cid = self.finish(kind)
        old = self.read(rel)["sync"]["commit"]
        self.move_main()
        self.land(how)
        found = [f for f in self.cli(expect=4)["findings"] if f["code"] == "COMMIT_NOT_ANCESTOR"]
        self.assertEqual([f["card"] for f in found], [cid])
        target = self.git("log", "-1", "--format=%H", "--", rel)
        self.assertIn("--relink %s" % target[:12], found[0]["msg"])
        return rel, cid, old, target

    def relinked(self, kind, how):
        rel, cid, old, target = self.squashed(kind, how)
        # 这张卡待修复期间，无关的卡照常登记。
        other = ("--track", "change") + self.options["change"]
        plan = self.run_json(*other, expect=4)["scaffold"]
        self.assertEqual((plan["executable"], plan["blocked_by"]), (True, []))
        self.assertEqual(self.cli("--card", cid, "--relink", target[:12])["updated"], cid)
        sync = self.read(rel)["sync"]
        self.assertEqual(sync["commit"], target)
        self.assertEqual([(r["from"], r["to"], r["basis"]) for r in sync["relinked"]], [(old, target, "同一改动")])
        self.assertFalse({"COMMIT_NOT_ANCESTOR", "SEAL_BROKEN"} & self.codes())

    def test_squash_change_is_relinked(self):
        self.relinked("change", "squash")

    def test_rebase_task_is_relinked(self):
        self.relinked("task", "rebase")

    def several(self, files):
        """同一分支依次交付并关闭多张卡，返回 [(路径, 卡号)]。"""
        self.git("checkout", "-qb", "feat/card")
        done = []
        for number, name in enumerate(files, 1):
            rel, cid, run = "docs/devel/change/C00%d.json" % number, "C00%d" % number, str(200 + number)
            self.create(self.options["change"])
            self.define(rel)
            self.cli("--card", cid, "--claim", "alpha")
            self.write(name, "value = %d\n" % (number + 5))
            self.write("CHANGELOG.md", "# Changelog\n" + "".join("- C00%d\n" % n for n in range(1, number + 1)))
            commit = self.commit("implement %s" % cid)

            def fill(card):
                card["verification"].update(result=True, run_id=run, user_quote="同意", signoff="Owner",
                                            signoff_run_id=run)
                for item in card["verification"]["checks"]:
                    item.update(result=True, evidence="实测通过")
                card["sync"].update(commit=commit, changelog=True, design_pinned=True)
            self.update(rel, fill)
            self.cli(*self.handoff(cid, "alpha", evidence_run_id=run))
            self.advance(cid, "verified", "closed")
            self.commit("close %s" % cid)
            done.append((rel, cid))
        return done

    def test_branch_with_several_cards_is_relinked_after_squash(self):
        for name, files, late, gone in (("不同文件", ("a.py", "b.py"), False, False),
                                        ("同一文件", ("app.py", "app.py"), False, False),
                                        ("收口后另有提交", ("app.py", "b.py"), True, False),
                                        ("分支已删除", ("app.py", "app.py"), False, True)):
            with self.subTest(case=name):
                self.setUp()
                cards = self.several(files)
                if late:
                    self.write("app.py", "value = 'polished'\n")
                    self.commit("polish")
                self.move_main()
                target = self.land("squash")
                if gone:
                    self.git("branch", "-D", "feat/card")
                for rel, cid in cards:
                    self.assertEqual(self.cli("--card", cid, "--relink", target, expect=0 if cid == cards[-1][1] else 4)
                                     ["updated"], cid)
                    self.assertIn(self.read(rel)["sync"]["relinked"][0]["basis"], ("同一改动", "所在分支整体合入"))
                self.assertEqual(self.codes(), set())

    def test_changed_squash_or_unrelated_commit_still_needs_a_human(self):
        cards = self.several(("app.py", "b.py"))
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--squash", "feat/card")
        self.write("app.py", "value = 'changed while merging'\n")
        self.write("b.py", "value = 'changed too'\n")
        target = self.commit("squash with edits")
        self.write("other.py", "x = 1\n")
        unrelated = self.commit("unrelated")
        for commit in (target, unrelated):
            for _, cid in cards:
                with self.subTest(commit=commit[:7], card=cid):
                    self.assertIn("无法核对两个提交的改动一致", self.refused("--card", cid, "--relink", commit))

    def test_relink_only_accepts_the_same_change_or_a_human(self):
        rel, cid, _, target = self.squashed("change", "squash")
        before = self.snapshot()
        for bad, reason in (("HEAD", "不接受 HEAD"), ("main", "不接受 HEAD"), ("0" * 40, "不接受 HEAD"),
                            (self.git("rev-parse", "feat/card"), "不在当前历史中"),
                            (self.git("rev-parse", "main~1"), "无法核对两个提交的改动一致")):
            with self.subTest(commit=bad):
                self.assertIn(reason, self.refused("--card", cid, "--relink", bad))
        self.assertEqual(before, self.snapshot())
        # 合入时又改了实现：工具不自行认定，须由用户核对。
        self.write("app.py", "value = 3\n")
        self.git("add", "-A")
        self.git("commit", "-q", "--amend", "--no-edit")
        amended = self.git("rev-parse", "HEAD")
        self.assertIn("无法核对两个提交的改动一致", self.refused("--card", cid, "--relink", amended))
        self.cli("--card", cid, "--relink", amended, "--confirm-quote", "合入时改成 3，我看过了")
        entry = self.read(rel)["sync"]["relinked"][0]
        self.assertEqual((entry["basis"], entry["user_quote"]), ("人工确认", "合入时改成 3，我看过了"))
        self.assertEqual(self.codes(), set())
        self.assertIn("无需重新关联", self.refused("--card", cid, "--relink", amended))
        self.assertNotEqual(target, amended)

    def test_open_card_cannot_be_relinked(self):
        _, cid = self.build()
        self.assertIn("只有 closed/completed", self.refused("--card", cid, "--relink",
                                                             self.git("rev-parse", "HEAD")))

    def test_verified_card_closes_on_its_branch_after_main_moved(self):
        _, cid = self.build()
        self.advance(cid, "verified")
        self.commit("verified")
        self.move_main()
        self.git("merge", "-q", "--no-ff", "--no-edit", "feat/card")
        args = ("--card", cid, "--to", "closed")
        # 主干前进后在主干上关闭会改变收口基准；提示应指出可行的做法。
        self.assertIn("切回本卡分支先关闭再合入", str(self.cli(*args)["findings"]))
        self.git("reset", "-q", "--hard", "HEAD~1")
        self.git("checkout", "-q", "feat/card")
        self.advance(cid, "closed")
        self.commit("close")
        self.land("merge")
        self.assertEqual(self.codes(), set())


class SealTests(LifecycleFixture):
    def test_short_real_quote_is_enough(self):
        rel, cid = self.build(quote="同意")
        self.advance(cid, "verified", "closed")
        self.assertEqual(self.read(rel)["status"], "closed")
        self.assertEqual(self.codes(), set())

    def test_state_edited_by_hand_is_found(self):
        rel, cid = self.build()
        for state in ("verified", "closed", "cancelled"):
            with self.subTest(state=state):
                original = self.read(rel)
                self.update(rel, lambda c: c.update(
                    status=state, gate={"exit_code": 0},
                    cancellation={"date": "2026-01-01", "reason": "不做了", "user_quote": "取消"}))
                self.set_ledger(cid, state)
                self.assertIn("SEAL_BROKEN", self.codes(expect=4))
                self.write_json(rel, original)
                self.set_ledger(cid, "in_progress")
        self.assertEqual(self.codes(), set())

    def set_ledger(self, cid, state):
        self.update("docs/devel/change/index.json", lambda i: i["cards"][cid].update(status=state))

    def test_closed_evidence_cannot_change_but_archive_fields_can(self):
        rel, _ = self.finish()
        closed = self.read(rel)
        for name, change in (
                ("evidence", lambda c: c["verification"]["checks"][0].update(evidence="改写")),
                ("quote", lambda c: c["verification"].update(user_quote="另一句话")),
                ("commit", lambda c: c["sync"].update(commit=self.git("rev-parse", "HEAD")))):
            with self.subTest(change=name):
                self.write_json(rel, closed)
                self.update(rel, change)
                self.assertIn("SEAL_BROKEN", self.codes(expect=4))
        self.write_json(rel, closed)
        self.update(rel, lambda c: (c["sync"].update(tag="v1.0.0"), c.update(title="排序（归档）")))
        self.assertEqual(self.codes(), set())
        # 同时去掉 seal 与 created 冒充旧卡：提交前后都能从 Git 历史识别。
        self.update(rel, lambda c: (c.pop("seal"), c.pop("created"), c["verification"]["checks"][0].update(evidence="改写")))
        for message in (None, "strip the seal"):
            with self.subTest(committed=bool(message)):
                if message:
                    self.commit(message)
                self.assertIn("SEAL_BROKEN", self.codes(expect=4))
                self.assertIn("SEAL_BROKEN", self.codes("--release", "1.0.0", expect=4))

    def test_card_from_the_old_template_still_finishes(self):
        for kind in ("change", "task"):
            with self.subTest(kind=kind):
                self.setUp()
                rel, _ = self.finish(kind, drop=("seal", "created"))
                self.assertFalse({"seal", "created"} & set(self.read(rel)))
                self.move_main()
                self.land("merge")
                self.assertEqual(self.codes(), set())

    def test_rejected_card_returns_to_verified_with_new_evidence(self):
        rel, cid = self.build()
        self.advance(cid, "verified")

        def reject(card):
            card["status"] = "rejected"
            card["rejections"] = [{"date": "2026-01-01", "reason": "降序", "action": "改排序"}]
        self.update(rel, reject)
        self.set_ledger(cid, "rejected")
        self.write("app.py", "value = 4\n")
        commit = self.commit("rework")

        # 手改回 verified 会漏掉返工后的核验。
        self.update(rel, lambda c: c.update(status="verified"))
        self.set_ledger(cid, "verified")
        self.assertIn("SEAL_BROKEN", self.codes(expect=4))
        self.set_ledger(cid, "rejected")

        def retest(card):
            card["status"] = "rejected"
            card["verification"].update(run_id="124", user_quote="这次对了", signoff_run_id="124")
            card["sync"]["commit"] = commit
        self.update(rel, retest)
        args = ("--card", cid, "--actor", "alpha", "--to", "verified")
        self.assertRegex(self.cli("--card", cid, "--receipt")["receipt"], r"gate 记录 Exit 0（[\d-]+，驳回前）")
        self.cli(*args, "--record")
        self.assertNotIn("驳回前", self.cli("--card", cid, "--receipt")["receipt"])
        self.assertIn("实测已过期", self.refused(*args, "--sync"))
        self.cli(*self.handoff(cid, "alpha", evidence_run_id="124"))
        self.advance(cid, "verified", "closed")
        self.assertEqual(self.codes(), set())

    def test_reminder_that_is_not_about_closure_does_not_stop_sync(self):
        rel, cid = self.build()
        self.update(rel, lambda c: c.update({"$schema": "https://ad-flow.org/schemas/change-card.v1.json"}))
        self.assertIn("LEGACY_SCHEMA_URL", self.codes())
        self.advance(cid, "verified")

    def test_stale_evidence_names_the_changed_files(self):
        _, cid = self.build()
        self.write("other.py", "x = 1\n")
        args = ("--card", cid, "--actor", "alpha", "--to", "verified")
        self.cli(*args, "--record")
        message = self.refused(*args, "--sync")
        self.assertIn("other.py", message)
        self.assertIn("git worktree", message)
        self.assertEqual(self.cli("--resume", cid)["resume"]["changed_since_test"], ["other.py"])

    def test_card_without_its_seal_is_not_taken_for_an_old_one(self):
        rel, cid = self.build()
        args = ("--card", cid, "--actor", "alpha", "--to", "verified")
        original = self.read(rel)
        self.update(rel, lambda c: c.pop("seal"))
        self.cli(*args, "--record")
        self.assertIn("缺少封记字段", self.refused(*args, "--sync"))
        for state in ("verified", "closed"):
            with self.subTest(state=state):
                self.update(rel, lambda c: c.update(status=state, gate={"exit_code": 0}))
                self.set_ledger(cid, state)
                self.assertIn("SEAL_BROKEN", self.codes(expect=4))
                self.assertIn("SEAL_BROKEN", self.codes("--release", "1.0.0", expect=4))
        self.write_json(rel, original)
        self.set_ledger(cid, "in_progress")
        self.advance(cid, "verified", "closed")
        self.assertEqual(self.codes(), set())

    def late(self, cid):
        return [line for line in self.cli("--card", cid, "--receipt")["receipt"].split("\n") if "收口后改动" in line]

    def test_receipt_shows_changes_made_after_closing(self):
        rel, cid = self.finish()
        self.assertEqual(self.late(cid), [])
        self.write("CHANGELOG.md", "# Changelog\n- C001 补充说明\n")
        self.assertEqual(self.late(cid), [])
        self.write("app.py", "value = 'extra'\n")
        self.assertIn("app.py", self.late(cid)[0])
        self.commit("extra")
        self.write("new.py", "x = 1\n")
        self.assertIn("app.py、new.py", self.late(cid)[0])
        (self.root / "new.py").unlink()
        # 同分支有后续卡在做时，由后续卡负责；合入主干后不再提示。
        self.create(self.options["change"])
        self.define("docs/devel/change/C002.json")
        self.cli("--card", "C002", "--claim", "alpha")
        self.assertEqual(self.late(cid), [])
        self.git("checkout", "-q", "--", "docs")
        self.git("clean", "-fdq")
        self.assertEqual(len(self.late(cid)), 1)
        self.land("merge")
        self.assertEqual(self.late(cid), [])


class GapTests(LifecycleFixture):
    """用户知情接受的未满足项：如实记 false，写明缺口，随确认收口。"""

    gap = {"item": "Windows 真机", "true_if": "正常", "false_if": "异常", "result": False,
           "evidence": "未实测", "gap": "没有 Windows 设备"}

    def ready(self, kind="change", *checks, keep=True):
        rel, cid = self.build(kind)
        self.update(rel, lambda c: self.proof(c).update(
            run_id="124", checks=(self.proof(c)["checks"] if keep else []) + list(checks),
            **({} if kind == "light" else {"signoff_run_id": "124"})))
        self.cli(*self.handoff(cid, "alpha", evidence_run_id="124"))
        return rel, cid

    def test_accepted_gap_closes_and_stays_visible(self):
        for kind, states in (("change", ("verified", "closed")), ("task", ("completed",))):
            with self.subTest(kind=kind):
                self.setUp()
                rel, cid = self.ready(kind, self.gap)
                self.assertEqual(self.cli("--resume", cid)["resume"]["verification"]["known_gaps"], ["Windows 真机"])
                self.advance(cid, *states)
                self.assertEqual(self.codes(), {"KNOWN_GAP"})
                self.assertEqual(self.codes("--release", "1.0.0"), {"KNOWN_GAP"})
                receipt = self.cli("--card", cid, "--receipt")["receipt"]
                self.assertIn("| Windows 真机 | ✗ 已知缺口 | 未实测；缺口：没有 Windows 设备 |", receipt)
                self.assertIn("含 1 项已知缺口：Windows 真机", receipt)
                self.assertFalse(self.proof(self.read(rel))["checks"][-1]["result"])
                self.update(rel, lambda c: self.proof(c)["checks"][-1].update(gap="其实测过"))
                self.assertIn("SEAL_BROKEN", self.codes(expect=4))

    def test_gap_is_named_when_asking_for_confirmation(self):
        rel, cid = self.ready("change", self.gap)
        self.update(rel, lambda c: c["verification"].update(user_quote="", signoff="", signoff_run_id=""))
        self.assertIn("待人工确认 · 含 1 项已知缺口：Windows 真机", self.cli("--card", cid, "--receipt")["receipt"])
        self.assertEqual(self.cli("--resume", cid)["resume"]["phase"], "acceptance")
        self.cli("--card", cid, "--actor", "alpha", "--to", "verified", "--record", expect=4)

    def test_unexplained_or_total_failure_is_still_refused(self):
        plain = {k: v for k, v in self.gap.items() if k != "gap"}
        for name, kind, checks, keep in (("无说明", "change", (plain,), True), ("空说明", "change", (dict(plain, gap=" "),), True),
                                         ("全部为缺口", "change", (self.gap,), False), ("轻量卡", "light", (self.gap,), True)):
            with self.subTest(case=name):
                self.setUp()
                _, cid = self.ready(kind, *checks, keep=keep)
                args = ("--card", cid, "--actor", "alpha", "--to", "closed" if kind == "light" else "verified")
                self.cli(*args, "--record")
                self.assertIn("未全部为 true", self.refused(*args, "--sync"))

    def test_one_confirmation_for_several_cards_adds_no_notice(self):
        rel, _ = self.finish(quote="确认")
        self.create(self.options["change"])
        self.write_json("docs/devel/change/C002.json",
                        {k: v for k, v in dict(self.read(rel), id="C002").items() if k not in ("seal", "created")})
        self.update("docs/devel/change/index.json", lambda i: i["cards"]["C002"].update(status="closed"))
        self.write("CHANGELOG.md", "C001 C002")
        self.assertEqual(self.codes(), set())


class CancelTests(LifecycleFixture):
    def test_cancel_keeps_the_id_and_lets_the_release_go(self):
        self.create(self.options["task"])
        self.create(self.options["task"])
        rel = self.card_rel["task"]
        self.update("docs/devel/task/T02.json", lambda c: c.update(depends_on=["T01"]))
        self.update("docs/devel/task/index.json", lambda i: i["tasks"]["T02"].update(depends_on=["T01"]))
        self.assertIn("RELEASE_NOT_TERMINAL", self.codes("--release", "1.0.0", expect=4))
        before = self.snapshot()
        self.assertIn("须由用户决定", self.refused("--card", "T01", "--cancel", "需求撤回"))
        self.assertEqual(before, self.snapshot())
        result = self.cli("--card", "T01", "--cancel", "需求撤回", "--confirm-quote", "这个不做了")
        self.assertIn("T02 依赖本卡", "".join(result["notes"]))
        card = self.read(rel)
        self.assertEqual((card["status"], card["cancellation"]["from_status"], card["cancellation"]["reason"],
                          card["cancellation"]["user_quote"]), ("cancelled", "pending", "需求撤回", "这个不做了"))
        self.assertEqual(self.read("docs/devel/task/index.json")["tasks"]["T01"]["status"], "cancelled")
        self.assertEqual(self.cli("--next-id", "task")["next_id"], "T03")
        self.assertIn("不允许领取：T01 cancelled", self.refused("--card", "T02", "--claim", "bob"))
        self.cli("--card", "T02", "--cancel", "随 T01 取消", "--confirm-quote", "一起取消")
        self.assertNotIn("RELEASE_NOT_TERMINAL", self.codes("--release", "1.0.0"))
        for args in (("--claim", "bob"), ("--cancel", "再次", "--confirm-quote", "取消")):
            self.assertIn("终态卡不再接受协作写入", self.refused("--card", "T01", *args))
        receipt = self.cli("--card", "T01", "--receipt")["receipt"]
        self.assertIn("已取消", receipt)
        self.assertIn("- 改动：未收口交付（取消前 pending）", receipt)
        self.assertNotIn(card["goal"], receipt)
        # 随批次归档后仍可追溯，不算未完成。
        archived = "docs/archive/v1.0.0/task/T01.json"
        self.write_json(archived, card)
        (self.root / rel).unlink()
        self.update("docs/devel/task/index.json", lambda i: i["tasks"]["T01"].update(file=archived))
        self.assertFalse({"ARCHIVE_NON_TERMINAL", "SEAL_BROKEN"} & self.codes())
        self.assertEqual(self.cli("--next-id", "task")["next_id"], "T03")

    def test_broken_card_can_be_cancelled_but_not_a_delivered_one(self):
        self.create(self.options["change"])
        self.update(self.card_rel["change"], lambda c: c["target"].update(design_doc="docs/missing.md"))
        self.codes(expect=4)
        self.cli("--card", "C001", "--cancel", "方案作废", "--confirm-quote", "作废吧")
        self.assertEqual(self.codes(), set())
        self.write_json("docs/devel/change/index.json", {"cards": {}, "topics": {}})
        (self.root / self.card_rel["change"]).unlink()
        _, cid = self.finish()
        self.assertIn("终态卡不再接受协作写入",
                      self.refused("--card", cid, "--cancel", "不要了", "--confirm-quote", "取消"))

    def test_unknown_or_unreadable_card_is_refused_not_crashed(self):
        self.create(self.options["change"])
        args = ("--cancel", "不做", "--confirm-quote", "不做了")
        self.assertIn("TRANSITION_CARD", self.refused("--card", "C999", *args))
        rel = self.card_rel["change"]
        original = self.read(rel)
        for field in ("verification", "cancellation", "seal"):
            with self.subTest(field=field):
                self.write_json(rel, dict(original, **{field: "损坏"}))
                before = self.snapshot()
                self.assertIn("JSON_TYPE", self.refused("--card", "C001", *args))
                self.assertEqual(before, self.snapshot())

    def test_only_the_owner_cancels_a_claimed_card(self):
        self.create(self.options["change"])
        self.define(self.card_rel["change"])
        self.cli("--card", "C001", "--claim", "alpha")
        args = ("--card", "C001", "--cancel", "不做", "--confirm-quote", "不做了")
        self.assertIn("执行者不匹配", self.refused(*args))
        self.cli(*args, "--actor", "alpha")
        self.assertNotIn("owner", self.read(self.card_rel["change"]))


class LateArchiveTests(LifecycleFixture):
    """发版后补入漏归档的终态卡：逐步执行归档 README「补入已发布的批次」。"""

    batch = "docs/archive/v1.1.0/index.json"

    def released(self):
        """C001 已随 v1.1.0 交付却留在活跃区；该批次已归档 C050 并打 Tag。"""
        self.finish()
        self.land("merge")
        rel = "docs/archive/v1.1.0/change/C050.json"
        self.write_json(rel, {"id": "C050", "status": "closed", "version": "1.1.0"})
        self.write_json(self.batch, {
            "$schema": "adflow-archive-batch-v1", "release": "v1.1.0", "archived_at": "2026-10-01",
            "cards": {"C050": {"status": "closed", "version": "1.1.0", "file": rel}}, "tasks": {},
            "topics": {"Core": {"changes": ["C050"]}}})
        self.commit("release")
        self.git("tag", "v1.1.0")
        return self.read(self.card_rel["change"])["sync"]["commit"]

    def shipped(self, commit):
        return subprocess.run(["git", "merge-base", "--is-ancestor", commit, "v1.1.0"], cwd=str(self.root)).returncode == 0

    def add(self):
        """第 2 步：移动卡片并追加登记，暂不删除现行登记。"""
        old, new = self.card_rel["change"], "docs/archive/v1.1.0/change/C001.json"
        self.write_json(new, self.update(old, lambda c: c["sync"].update(tag="v1.1.0")))
        (self.root / old).unlink()
        entry = dict(self.read("docs/devel/change/index.json")["cards"]["C001"], file=new)

        def append(manifest):
            manifest["cards"]["C001"] = entry
            manifest["topics"]["Core"]["changes"].append("C001")
        self.update(self.batch, append)

    def unregister(self):
        self.update("docs/devel/change/index.json", lambda i: (
            i["cards"].pop("C001"), i["topics"]["Core"]["changes"].remove("C001")))

    def test_late_card_joins_the_batch_that_shipped_it(self):
        self.assertTrue(self.shipped(self.released()))
        before, tag = self.read(self.batch), self.git("rev-parse", "v1.1.0")
        found = [f for f in self.cli("--release", "1.1.0")["findings"] if f["code"] == "RELEASE_STRANDED"]
        self.assertEqual([f["card"] for f in found], ["C001"])
        section = "补入已发布的批次"
        self.assertIn("「%s」" % section, found[0]["hint"])
        guide = (ROOT / "templates/docs/archive-README.md.tpl").read_text(encoding="utf-8")
        self.assertIn("### %s\n" % section, guide)
        self.assertIn("git merge-base --is-ancestor <sync.commit> <Tag>", guide)

        self.add()
        self.unregister()
        self.assertEqual(self.codes(), set())
        self.assertEqual(self.codes("--release", "1.1.0"), set())
        after = self.read(self.batch)
        self.assertEqual((after["cards"]["C050"], after["release"], after["archived_at"]),
                         (before["cards"]["C050"], before["release"], before["archived_at"]))
        self.assertEqual(after["cards"]["C001"]["version"], "1.0.0")
        self.assertEqual(self.git("rev-parse", "v1.1.0"), tag)
        self.assertEqual(self.cli("--next-id", "change")["next_id"], "C051")
        history = json.dumps(self.cli("--topic", "Core", "--scope", "history"), ensure_ascii=False)
        self.assertIn("docs/archive/v1.1.0/change/C001.json", history)

    def test_undelivered_card_and_double_registration_are_found(self):
        self.released()
        self.write("app.py", "value = 3\n")
        self.assertFalse(self.shipped(self.commit("after the release")))
        self.add()
        self.assertIn("INDEX_FILE_DEAD", self.codes(expect=4))

    def test_card_added_to_a_batch_that_did_not_ship_it_is_reported(self):
        commit = self.released()
        self.add()
        self.unregister()
        self.assertNotIn("RELEASE_STRANDED", self.codes("--release", "1.1.0"))
        self.git("tag", "-f", "v1.1.0", commit + "~1")  # Tag 不含该卡的提交，说明补错了批次
        found = [f for f in self.cli("--release", "1.1.0")["findings"] if f["code"] == "RELEASE_STRANDED"]
        self.assertEqual([f["card"] for f in found], ["C001"])
        self.assertIn("不在 Tag v1.1.0 中", found[0]["msg"])
        self.git("tag", "-d", "v1.1.0")  # 发布前没有 Tag，不核对
        self.assertNotIn("RELEASE_STRANDED", self.codes("--release", "1.1.0"))


class HotfixWindowTests(LifecycleFixture):
    def test_recent_hotfix_does_not_hold_up_other_cards(self):
        self.create(self.options["change"])
        rel = self.card_rel["change"]
        self.define(rel)
        self.update(rel, lambda c: c.update(is_hotfix=True))
        self.assertEqual(self.read(rel)["created"], date.today().isoformat())
        self.create_other()
        self.define(self.card_rel["task"], "task")
        self.git("checkout", "-qb", "feat/card")
        for days in (0, 1):
            with self.subTest(days=days):
                self.age(rel, days)
                self.assertEqual(self.cli("--card", "T01", "--claim", "bob", expect=6)["updated"], "T01")
                self.assertEqual(self.cli("--card", "T01", "--unclaim", "bob", expect=6)["updated"], "T01")
        # 普通复核始终提醒，逾期后恢复阻断。
        self.assertIn("HOTFIX_OPEN", self.codes(expect=6))
        self.age(rel, 2)
        self.assertIn("HOTFIX_OPEN", self.refused("--card", "T01", "--claim", "bob"))
        self.assertIn("已逾期", str(self.cli(expect=6)["findings"]))
        self.age(rel, -30)  # 填写未来日期不能延长补票期
        self.assertIn("HOTFIX_OPEN", self.refused("--card", "T01", "--claim", "bob"))
        self.assertEqual(self.cli("--card", "C001", "--claim", "alpha", expect=6)["updated"], "C001")

    def create_other(self):
        plan = self.run_json(*self.options["task"], expect=6)["scaffold"]
        self.assertTrue(plan["executable"], plan)
        self.apply(self.options["task"], plan["plan_id"], expect=6)

    def age(self, rel, days):
        self.update(rel, lambda c: c.update(created=(date.today() - timedelta(days=days)).isoformat()))

    def test_claim_notes_other_work_in_the_same_worktree(self):
        for kind in ("change", "task"):
            self.create(self.options[kind])
            self.define(self.card_rel[kind], kind)
        self.git("checkout", "-qb", "feat/card")
        self.assertNotIn("notes", self.cli("--card", "C001", "--claim", "alpha"))
        notes = self.cli("--card", "T01", "--claim", "bob")["notes"]
        self.assertIn("C001", notes[0])
        self.assertIn("git worktree", notes[0])


class LightCardTests(LifecycleFixture):
    def test_light_card_closes_from_test_and_commit(self):
        rel, cid = self.build("light")
        card = self.read(rel)
        self.assertEqual(card["lane"], "light")
        self.assertFalse({"design", "precheck", "callback", "rejections"} & set(card))
        self.assertNotIn("topic", self.read("docs/devel/change/index.json")["cards"][cid])
        self.assertIn("TRANSITION_STATE", self.codes("--card", cid, "--to", "verified", expect=4))
        self.advance(cid, "closed")
        self.assertIn("轻量卡", self.cli("--card", cid, "--receipt")["receipt"])
        self.commit("close")
        self.move_main()
        self.land("merge")
        self.assertEqual(self.codes(), set())

    def test_light_card_still_needs_current_evidence(self):
        rel, cid = self.build("light")
        args = ("--card", cid, "--actor", "alpha", "--to", "closed")
        self.write("app.py", "value = 9\n")
        self.cli(*args, "--record")
        self.assertIn("实测已过期", self.refused(*args, "--sync"))
        self.write("app.py", "value = 2\n")
        self.update(rel, lambda c: c["verification"]["checks"][0].update(result=False))
        self.cli(*args, "--record")
        self.assertIn("验收项或总结果未全部为 true", self.refused(*args, "--sync"))

    def test_light_scope_is_enforced(self):
        plan = self.run_json("--light", *self.options["change"])["scaffold"]
        self.assertFalse(plan["executable"])
        self.assertIn("不挂接设计", "".join(plan["missing"]))
        plan = self.run_json("--light", *self.options["task"])["scaffold"]
        self.assertIn("轻量流程仅用于变更卡", plan["missing"])
        self.create(self.options["light"])
        rel = self.card_rel["change"]
        self.assertIn("尚未写明原因与改动", self.refused("--card", "C001", "--claim", "alpha"))
        original = self.read(rel)
        for name, change in (("hotfix", {"is_hotfix": True}), ("design", {"design": {"modified": True}}),
                             ("unknown", {"lane": "fast"})):
            with self.subTest(change=name):
                self.write_json(rel, dict(original, **change))
                self.assertIn("LIGHT_SCOPE", self.codes(expect=4))
        self.write_json(rel, original)
        self.assertEqual(self.codes(), set())

    def light(self, edit, message="implement"):
        """领取后由 edit 完成改动并提交，绑定实测，返回关闭预检参数。"""
        rel, cid = self.card_rel["change"], "C001"
        self.git("checkout", "-qb", "feat/card")
        self.create(self.options["light"])
        self.define(rel, "light")
        self.cli("--card", cid, "--claim", "alpha")
        edit()
        commit = self.commit(message)

        def fill(card):
            card["verification"].update(result=True, run_id="123")
            card["verification"]["checks"][0].update(result=True, evidence="实测通过")
            card["sync"]["commit"] = commit
        self.update(rel, fill)
        self.cli(*self.handoff(cid, "alpha", evidence_run_id="123"))
        return rel, cid, ("--card", cid, "--actor", "alpha", "--to", "closed")

    def scope(self, *args, expect=4):
        return "".join(f["msg"] for f in self.cli(*args, "--record", expect=expect)["findings"]
                       if f["code"] == "LIGHT_SCOPE")

    def test_design_edit_is_measured_from_the_commits(self):
        doc = "docs/devel/design/01-core.md"

        def edit():
            self.write(doc, (self.root / doc).read_text(encoding="utf-8") + "\n退款无需审批。\n")
            self.commit("quiet rule change")  # 拆成多个提交也计入
            self.write("app.py", "value = 2\n")
        _, _, args = self.light(edit)
        self.assertIn(doc, self.scope(*args))
        self.assertIn("LIGHT_SCOPE", self.refused(*args, "--sync"))

    def test_large_change_needs_the_user_and_then_closes(self):
        rel, cid, args = self.light(lambda: self.write("app.py", "x = 1\n" * 120))
        self.assertIn("1 个文件、121 行，超过 100 行", self.scope(*args))
        self.assertIn("LIGHT_SCOPE", self.refused(*args, "--sync"))
        self.assertIn("（实际 1 个文件、121 行）", self.cli("--card", cid, "--receipt")["receipt"])
        self.update(rel, lambda c: c["verification"].update(user_quote="可以", signoff="Owner", signoff_run_id="123"))
        self.advance(cid, "closed")
        self.assertIn("「可以」", self.cli("--card", cid, "--receipt")["receipt"])
        self.assertEqual(self.codes(), set())

    def test_generated_files_merges_and_other_cards_do_not_count(self):
        def edit():
            self.write("package-lock.json", "{}\n" * 500)
            self.write("CHANGELOG.md", "# Changelog\n" + "- x\n" * 200)
            self.write("app.py", "value = 2\n")
            self.commit("implement C001")
            self.write("docs/devel/design/01-core.md", (self.root / "docs/devel/design/01-core.md")
                       .read_text(encoding="utf-8") + "\n新规则\n")
            self.commit("implement C002")  # 同分支其他卡的提交
            self.git("checkout", "-q", "main")
            self.write("big.py", "y = 1\n" * 400)
            self.commit("main moved")
            self.git("checkout", "-q", "feat/card")
            self.git("merge", "-q", "--no-edit", "main")
            self.write("b.py", "value = 3\n")
        _, cid, args = self.light(edit)
        self.assertEqual(self.scope(*args, expect=0), "")
        self.advance(cid, "closed")
        self.assertIn("（实际 3 个文件、3 行）", self.cli("--card", cid, "--receipt")["receipt"])

    def test_rebase_onto_a_newer_main_does_not_count_its_commits(self):
        def edit():
            self.write("app.py", "value = 2\n")
            self.commit("implement")
            self.git("checkout", "-q", "main")
            self.write("big.py", "y = 1\n" * 400)
            self.write("docs/devel/design/01-core.md", (self.root / "docs/devel/design/01-core.md")
                       .read_text(encoding="utf-8") + "\n主干新规则\n")
            self.git("add", "big.py", "docs/devel/design/01-core.md")
            self.git("commit", "-qm", "someone else")
            self.git("checkout", "-q", "feat/card")
            self.git("rebase", "-q", "main")
            self.write("b.py", "value = 3\n")
        _, cid, args = self.light(edit)
        self.assertEqual(self.scope(*args, expect=0), "")
        self.advance(cid, "closed")
        self.assertIn("行）", self.cli("--card", cid, "--receipt")["receipt"])

    def another(self, number, lines):
        """在当前分支再做一张轻量卡，返回卡片路径、卡号与关闭预检参数。"""
        self.create(self.options["light"])
        cid = "C%03d" % number
        rel = "docs/devel/change/%s.json" % cid
        self.define(rel, "light")
        self.cli("--card", cid, "--claim", "alpha")
        self.write("part%d.py" % number, "x = 1\n" * lines)
        commit = self.commit("%s part" % cid)

        def fill(card):
            card["verification"].update(result=True, run_id=str(number))
            card["verification"]["checks"][0].update(result=True, evidence="实测通过")
            card["sync"]["commit"] = commit
        self.update(rel, fill)
        self.cli(*self.handoff(cid, "alpha", evidence_run_id=str(number)))
        return rel, cid, ("--card", cid, "--actor", "alpha", "--to", "closed")

    def test_work_split_over_several_light_cards_is_added_up(self):
        self.light(lambda: self.write("app.py", "x = 1\n" * 79))
        self.advance("C001", "closed")
        self.commit("close C001")
        rel, cid, args = self.another(2, 40)
        self.assertIn("40 行，与同分支未签收的轻量卡 C001 合计 120 行，超过 100 行", self.scope(*args))
        self.assertIn("LIGHT_SCOPE", self.refused(*args, "--sync"))
        self.update(rel, lambda c: c["verification"].update(user_quote="一起看过了", signoff="Owner", signoff_run_id="2"))
        self.advance(cid, "closed")
        self.commit("close C002")
        # 用户确认后重新起算。
        _, cid, args = self.another(3, 40)
        self.assertEqual(self.scope(*args, expect=0), "")
        self.advance(cid, "closed")
        self.assertEqual(self.codes(), set())

    def test_delivered_light_cards_are_not_added_up(self):
        self.light(lambda: self.write("app.py", "x = 1\n" * 79))
        self.advance("C001", "closed")
        self.commit("close C001")
        self.land("merge")
        self.git("checkout", "-q", "feat/card")
        self.git("merge", "-q", "--ff-only", "main")
        _, cid, args = self.another(2, 40)
        self.assertEqual(self.scope(*args, expect=0), "")
        self.advance(cid, "closed")

    def test_work_done_directly_on_main_is_still_measured(self):
        self.create(("--light", "--title", "修正文案", "--branch", "main", "--card-version", "1.0.0"))
        rel = self.card_rel["change"]
        self.define(rel, "light")
        self.cli("--card", "C001", "--claim", "alpha")
        self.write("app.py", "x = 1\n" * 120)
        self.commit("big")
        self.write("b.py", "x = 1\n")
        commit = self.commit("small")
        self.update(rel, lambda c: c["sync"].update(commit=commit))
        self.assertIn("LIGHT_SCOPE", self.codes("--card", "C001", "--actor", "alpha", "--to", "closed", "--record",
                                                expect=4))

    def test_light_items_in_a_batch(self):
        items = [{"track": "change", "light": True, "title": "改错字", "branch": "fix/a", "card_version": "1.0.0"},
                 {"track": "change", "title": "排序", "design_topic": "Core", "branch": "fix/b",
                  "card_version": "1.0.0"}]
        self.write_json("batch.json", items)
        options = ("--batch", str(self.root / "batch.json"))
        plan = self.run_json(*options)["scaffold"]
        self.assertTrue(plan["executable"], plan)
        self.assertEqual(self.apply(options, plan["plan_id"])["applied"], ["C001", "C002"])
        self.assertEqual([self.read("docs/devel/change/%s.json" % c).get("lane") for c in ("C001", "C002")],
                         ["light", None])
        self.write_json("batch.json", [dict(items[0], light="yes")])
        self.assertIn("批量条目须指定 track", self.run_plan(*options, expect=2).stderr)


del CollaborationFixture  # 只导入夹具，避免被重复发现

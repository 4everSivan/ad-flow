"""七种卡片从 A6 计划到已发布批次的回归。阶段任务另见多工作树用例。"""
from workflow_fixture import WorkflowFixture


class LaneLifecycleTests(WorkflowFixture):
    def exercise(self, cid, lane, branch="main"):
        self.register([self.row(cid, lane, branch)])
        claim = ("--card", cid, "--claim", "alpha")
        task = cid.startswith("T")
        if lane == "major" or (task and lane == "standard"):
            self.assertIn("独立分支", self.refused(*claim))
            self.assertFalse(self.read(self.path(cid)).get("owner"))
        if branch != "main":
            self.git("checkout", "-qb", branch)
        self.cli(*claim)
        card = self.read(self.path(cid))
        self.assertEqual((card["status"], card["owner"], card["branch"]), ("in_progress", "alpha", branch))
        simple = lane in ("micro", "light")
        if not simple:
            self.assertEqual(self.cli("--context", cid)["context"]["rules_text"], {"R1.1": "输出为整数"})
        self.deliver(cid, "101", "def value(): return 42", "__import__('%s').value()" % cid, 42)
        if simple:
            self.assertIn("TRANSITION_STATE", self.codes("--card", cid, "--to", "verified", expect=4))
        else:
            self.assertEqual(self.cli("--resume", cid)["resume"]["phase"], "acceptance")
            self.assertFalse(self.proof(self.read(self.path(cid))).get("signoff_run_id"))
        self.close(cid, None if simple else "确认 %s 输出 42" % cid)
        if branch != "main":
            self.git("checkout", "-q", "main")
            self.git("merge", "-q", "--ff-only", branch)
        self.run_app("__import__('%s').value()" % cid, 42)
        self.archive([cid])

    def test_micro_change(self):
        self.exercise("C001", "micro")

    def test_mainline_micro_receipt_and_compound_sync(self):
        self.register([self.row("C001", "micro", "main")])
        self.cli("--card", "C001", "--claim", "alpha")
        self.deliver("C001", "105", "def value(): return 7", "__import__('C001').value()", 7)
        # 复合 --sync 无需单独 --record，直接返回回执，且主干直写不提示“合入仍须授权”。
        synced = self.cli("--card", "C001", "--actor", "alpha", "--to", "closed", "--sync")
        self.assertEqual(synced["updated"], "C001")
        self.assertIn("已在主干提交，推送与发布另须授权", synced["receipt"])
        self.assertNotIn("合入仍须授权", synced["receipt"])

    def test_micro_cannot_bypass_confirmation_for_large_diff(self):
        self.register([self.row("C001", "micro", "main")])
        self.cli("--card", "C001", "--claim", "alpha")
        body = "values = []\n" + "values.append(1)\n" * 101
        self.deliver("C001", "201", body, "sum(__import__('C001').values)", 101)
        args = ("--card", "C001", "--actor", "alpha", "--to", "closed")
        self.assertIn("LIGHT_SCOPE", self.codes(*args, "--record", expect=4))
        self.assertIn("LIGHT_SCOPE", self.refused(*args, "--sync"))
        self.update(self.change_path, lambda card: self.proof(card).update(
            user_quote="确认全部改动", signoff="Fixture", signoff_run_id="201"))
        self.advance("C001", "closed")
        self.assertIn("确认全部改动", self.cli("--card", "C001", "--receipt")["receipt"])

    def test_light_change(self):
        self.exercise("C001", "light")

    def test_standard_change(self):
        self.exercise("C001", "standard", "fix/standard")

    def test_major_change(self):
        self.exercise("C001", "major", "refactor/major")

    def test_single_task(self):
        self.exercise("T01", "single")

    def test_standard_task(self):
        self.exercise("T01", "standard", "feat/standard")

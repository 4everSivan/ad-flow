"""M9：实际运行安装入口，分别验证规划、调度与提交证据。"""
from test_collaboration import CollaborationFixture


class PlanningTests(CollaborationFixture):
    design = "docs/devel/design/01-core.md"

    def batch(self, **fields):
        row = dict(track="task", title="导出", milestone="M1", design_topic="Core",
                   branch="feat/job", card_version="1.0.0", fields=fields)
        self.write_json("batch.json", [row])
        options = ("--batch", str(self.root / "batch.json"))
        return options, self.run_json(*options)["scaffold"]

    def test_discussion_is_scoped_and_plan_invalidated(self):
        text = (self.root / self.design).read_text()
        for invalid in (text.splitlines()[0], text.replace('"Core"', '"Else"'),
                        text.replace('L1', 'L3'), text.replace('按此实现', ''),
                        "```\n" + text + "\n```"):
            self.write(self.design, invalid)
            self.assertFalse(self.batch()[1]["executable"])
        self.write(self.design, text)
        options, plan = self.batch()
        self.assertTrue(plan["executable"])
        self.write(self.design, text.replace("筛选结果", "所有行"))
        self.apply(options, plan["plan_id"], expect=4)
        self.assertFalse((self.root / self.rel).exists())

    def test_rule_coverage_checks_and_optional_failure(self):
        self.write(self.design, '<!-- @topic: Core -->\n- **R1.1** 只导出筛选行\n- **R1.2** 保留顺序\n'
                   '<!-- @grill: {"topic":"Core","level":"L2","approval":"采用",'
                   '"decision":"筛选结果","question":"范围？","rules":["R1.1"]} -->')
        check = dict(rule="R1.1", item="筛选后共 3 条", true_if="导出 3 行")
        for fields in ({}, dict(implements=["R1.1"]), dict(implements=["R1.1"], checks=[check]),
                       dict(implements=["R1.1", "R1.2"], checks=[check], unchecked={"R1.2": "另测"})):
            self.assertFalse(self.batch(**fields)[1]["executable"])
        options, plan = self.batch(implements=["R1.1"], checks=[check], deferred=["R1.2"])
        self.assertTrue(plan["executable"], plan)
        self.apply(options, plan["plan_id"])
        self.assertEqual(self.cli()["summary"]["errors"], 0)
        card = self.read(self.rel)
        card["acceptance"]["checks"][0]["rule"] = "R5.2"
        self.write_json(self.rel, card)
        self.assertIn("CONTRACT_INCOMPLETE", self.cli(expect=4)["summary"]["codes"])

    def test_rule_references_examples_and_duplicates(self):
        text = ('<!-- @topic: Core -->\n- **R1.1** 只导出筛选行\n'
                'R1.1、R1.2 来自讨论。\n~~~md\n- **R1.1** 示例\n~~~\n'
                '<!-- @grill: {"topic":"Core","level":"L1","approval":"批准",'
                '"decision":"筛选行","question":"范围？","rules":["R1.1"]} -->')
        self.write(self.design, text)
        check = dict(rule="R1.1", item="筛选三行", true_if="导出三行")
        self.assertTrue(self.batch(implements=["R1.1"], checks=[check])[1]["executable"])
        self.assertFalse(self.batch(implements=["R1.1", "R1.1"], checks=[check])[1]["executable"])
        self.write(self.design, text + "\n- **R1.1** 第二个定义")
        self.assertFalse(self.batch(implements=["R1.1"], checks=[check])[1]["executable"])

    def test_change_reason_controls_defect_fields(self):
        for reason in ("Refactor", "BugFix"):
            row = dict(track="change", title="导出", design_topic="Core", branch="fix/job",
                       card_version="1.0.0", fields={"type": reason})
            self.write_json("batch.json", [row])
            plan = self.run_json("--batch", str(self.root / "batch.json"))["scaffold"]
            self.assertTrue(plan["executable"], plan)
            content = plan["cards"][0]["writes"][0]["content"]
            self.assertEqual(content["type"], reason)
            for key in ("symptom", "root_cause", "reproduce", "regression_test"):
                self.assertEqual(key in content, reason == "BugFix")

    def test_micro_batch_uses_current_branch(self):
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.write_json("batch.json", [dict(track="change", title="间距对齐", lane="micro",
                                            card_version="1.0.0", fields={"changes": [{"after": "8pt"}]})])
        self.create(("--batch", str(self.root / "batch.json")))
        card = self.read(self.change_path)
        self.assertEqual((card["branch"], card["why"], card["lane"]), ("main", "间距对齐", "micro"))

    def test_plan_catches_invalid_step_and_requires_cycle(self):
        # Plan ≡ Apply：同批无效步骤或 requires 环路在 --plan 即判不可执行，不等到 --apply 才拒。
        self.write(self.design, '<!-- @topic: Core -->\n- **R1.1** 规则一\n- **R1.2** 规则二\n'
                   '<!-- @grill: {"topic":"Core","level":"L1","approval":"批准",'
                   '"decision":"双卡","question":"范围？","rules":["R1.1","R1.2"]} -->')
        bad_step = [
            dict(track="task", title="卡1", milestone="M1", design_topic="Core", branch="feat/t1", card_version="1.0.0",
                 fields=dict(implements=["R1.1"], checks=[dict(rule="R1.1", item="c1", true_if="ok")])),
            dict(track="task", title="卡2", milestone="M1", design_topic="Core", branch="feat/t2", card_version="1.0.0",
                 fields=dict(implements=["R1.2"], requires=[dict(id="T01", kind="implementation", step="T02-9")],
                             checks=[dict(rule="R1.2", item="c2", true_if="ok")])),
        ]
        self.write_json("batch.json", bad_step)
        plan = self.run_json("--batch", str(self.root / "batch.json"))["scaffold"]
        self.assertFalse(plan["executable"])
        self.assertTrue(any("DEP_DANGLING" in m for m in plan["cards"][1]["missing"]))
        cycle = [
            dict(track="task", title="环1", milestone="M1", design_topic="Core", branch="feat/t1", card_version="1.0.0",
                 fields=dict(implements=["R1.1"], requires=[dict(id="T02", kind="implementation")],
                             checks=[dict(rule="R1.1", item="c1", true_if="ok")])),
            dict(track="task", title="环2", milestone="M1", design_topic="Core", branch="feat/t2", card_version="1.0.0",
                 fields=dict(implements=["R1.2"], requires=[dict(id="T01", kind="implementation")],
                             checks=[dict(rule="R1.2", item="c2", true_if="ok")])),
        ]
        self.write_json("batch.json", cycle)
        plan2 = self.run_json("--batch", str(self.root / "batch.json"))["scaffold"]
        self.assertFalse(plan2["executable"])
        self.assertTrue(any("依赖环" in m for c in plan2["cards"] for m in c["missing"]))


class ScheduleTests(CollaborationFixture):
    def pair(self):
        self.create()
        self.define_task()
        self.create()
        rel = self.rel.replace("T01", "T02")
        card = self.read(rel)
        card["target"]["module"] = "Core"
        card["tasks"] = [dict(id="T02-" + n, title=n, done=False) for n in ("1", "2")]
        return rel, card

    def test_partial_readiness_and_integration(self):
        rel, card = self.pair()
        edge = dict(id="T01", kind="implementation", step="T02-1")
        card["requires"] = [edge]
        self.write_json(rel, card)
        view = self.cli("--ready")["ready"]["cards"][1]
        self.assertEqual(view["dependency_plan"]["ready_steps"], ["T02-2"])
        self.assertIn("T01", view["coordinate_with"])
        del edge["step"]
        for kind in ("implementation", "completion"):
            edge["kind"] = kind
            self.write_json(rel, card)
            self.assertEqual(self.cli("--context", "T02")["context"]["phase"], "blocked")
            self.cli("--card", "T02", "--claim", "agent", expect=4)
        edge["kind"] = "integration"
        self.write_json(rel, card)
        self.cli("--card", "T02", "--claim", "agent")
        self.assertIn("DEP_NOT_COMPLETED", self.cli("--card", "T02", "--to", "completed",
                                                   expect=4)["summary"]["codes"])

    def test_contract_revision_and_reading_pack(self):
        rel, card = self.pair()
        doc = "docs/devel/design/01-core.md"
        text = (self.root / doc).read_text() + "\n- **R1.1** amount in cents\n"
        self.write(doc, text)
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-qm", "design")
        self.git("checkout", "-qb", "delivery")
        version = self.git("rev-parse", "HEAD")
        card["requires"] = [dict(id="T01", kind="contract", rule="R1.1", version=version)]
        self.write_json(rel, card)
        view = self.cli("--context", "T02")["context"]
        self.assertEqual(view["phase"], "ready")
        self.assertEqual(view["dependency_plan"]["edges"][0]["contract"], "amount in cents")
        self.assertIn("tasks", view["content"])
        self.cli("--card", "T02", "--claim", "owner")
        self.assertEqual(self.read(self.idx)["tasks"]["T02"]["branch"], "delivery")
        self.write(doc, text.replace("cents", "dollars"))
        view = self.cli("--context", "T02")["context"]
        self.assertEqual(view["phase"], "blocked")
        self.assertEqual(view["worktree"], str(self.root.resolve()))


    def test_other_worktree_claim_and_main_isolation(self):
        self.create()
        self.define_task()
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.assertIn("独立分支", self.refused("--card", "T01", "--claim", "alice"))
        self.git("checkout", "-qb", "worker")
        self.git("worktree", "add", "-qb", "worker2", "other", "HEAD")
        first = self.root
        self.root = first / "other"
        self.cli("--card", "T01", "--claim", "bob")
        self.root = first
        self.assertIn("另一工作树", self.refused("--card", "T01", "--claim", "alice"))

    def test_schedule_groups_disjoint_modules(self):
        rel, card = self.pair()
        card["branch"] = "other"
        card["areas"] = ["ui"]
        self.write_json(rel, card)
        self.assertEqual(self.cli("--ready")["ready"]["schedule"]["groups"], [["T01", "T02"]])
        card["areas"] = ["Core"]
        self.write_json(rel, card)
        self.assertEqual(self.cli("--ready")["ready"]["schedule"]["groups"], [["T01"], ["T02"]])


class IntegrationTests(CollaborationFixture):
    def bind(self, number):
        self.create()
        rel = "docs/devel/task/T0%d.json" % number
        card = self.read(rel)
        card["target"]["module"] = "export"
        card["branch"] = "feat/export"
        self.write_json(rel, card)
        cid = card["id"]
        self.cli("--card", cid, "--claim", "alice")
        self.write("feature%d" % number, str(number))
        self.git("add", ".")
        self.git("commit", "-qm", "feat: " + cid)
        card = self.read(rel)
        card["sync"]["commit"] = self.git("rev-parse", "HEAD")
        card["tasks"][0]["done"] = True
        proof = card["acceptance"]
        proof.update(result=True, run_id=str(number), user_quote="接受本次测试", signoff="user",
                     signoff_run_id=str(number))
        for check in proof["checks"]:
            check.update(result=True, evidence="pass")
        self.write_json(rel, card)
        self.cli(*self.handoff(cid, "alice", evidence_run_id=str(number)))
        return card["sync"]["commit"]

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("checkout", "-qb", "feat/export")
        self.git("add", ".")
        self.git("commit", "-qm", "design")
        self.one = self.bind(1)
        self.two = self.bind(2)
        self.group = dict(run_id="333", members=["T01", "T02"], evidence="combined tests 5 passed")

    def test_commit_bound_combination_and_new_content(self):
        view = self.cli("--resume", "T01")["resume"]
        self.assertEqual(view["tested_commit"], self.one)
        self.assertNotEqual(view["evidence_state"], "match")
        self.cli(*self.handoff("T01", "alice", integration=self.group))
        self.assertEqual(self.cli("--resume", "T01")["resume"]["evidence_state"], "match")
        card = self.read(self.rel)
        self.assertFalse(card["acceptance"]["signoff_run_id"])
        card["acceptance"].update(user_quote="接受组合 333", signoff="user", signoff_run_id="1")
        self.write_json(self.rel, card)
        self.cli(*self.handoff("T01", "alice", integration=self.group))
        self.assertEqual(self.read(self.rel)["acceptance"]["signoff_run_id"], "1")
        self.write("extra", "changed")
        self.assertEqual(self.cli("--resume", "T01")["resume"]["evidence_state"], "stale")
        self.cli(*self.handoff("T01", "alice", integration=self.group), expect=4)
        self.git("add", "extra")
        self.git("commit", "-qm", "new version")
        self.cli(*self.handoff("T01", "alice", integration=self.group), expect=4)
        self.group["run_id"] = "334"
        self.cli(*self.handoff("T01", "alice", integration=self.group))
        self.cli(*self.handoff("T01", "alice", integration=dict(self.group, run_id="333")), expect=4)
        card = self.read(self.rel)
        self.assertFalse(card["acceptance"]["user_quote"])
        self.assertEqual(card["handoff"]["prior_signoffs"][-1]["integration"], "333")
        card["acceptance"].update(user_quote="接受组合 334", signoff="user", signoff_run_id="1")
        self.write_json(self.rel, card)
        args = ("--card", "T01", "--actor", "alice", "--to", "completed")
        self.cli(*args, "--record")
        self.cli(*args, "--sync")

    def test_receipt_scope_and_partial_rejection(self):
        receipt = self.cli("--receipt", "--card", "T01,T02")["receipt"]
        for cid in ("T01", "T02"):
            self.assertIn("### " + cid, receipt)
        self.cli("--receipt", "--card", "T01,T99", expect=4)
        self.cli("--receipt", "--card", "T01,T01", expect=4)
        previous = self.read(self.rel)
        self.cli(*self.handoff("T02", "alice", rejection="空状态错误"))
        self.assertEqual(previous, self.read(self.rel))
        card = self.read(self.rel.replace("T01", "T02"))
        self.assertFalse(card["sync"]["commit"])
        self.assertFalse(card["acceptance"]["signoff_run_id"])
        self.assertEqual(card["handoff"]["retired_run_ids"], ["2"])
        self.cli(*self.handoff("T01", "alice", integration=self.group), expect=4)

    def test_wrong_commit_is_not_a_test_result(self):
        card = self.read(self.rel)
        card["sync"]["commit"] = self.two
        self.write_json(self.rel, card)
        self.cli(*self.handoff("T01", "alice", integration=self.group), expect=4)

    def test_draft_change_is_ready_and_review_lists_uncarded_commits(self):
        self.write_json("batch.json", [dict(track="change", title="文案微调", lane="micro",
                                            card_version="1.0.0", fields={"why": "修正", "changes": [{"after": "新文案"}]})])
        plan = self.run_json("--batch", str(self.root / "batch.json"))["scaffold"]
        self.apply(("--batch", str(self.root / "batch.json")), plan["plan_id"])
        ready_ids = [c["id"] for c in self.cli("--ready")["ready"]["cards"]]
        self.assertIn("C001", ready_ids)
        base = self.git("rev-parse", "HEAD")
        self.write("rogue.py", "X = 1\n")
        self.git("add", "rogue.py")
        self.git("commit", "-qm", "feat: uncarded change")
        review = self.cli("--review", "T01", "--base", base)["review"]
        self.assertEqual(len(review["uncarded_commits"]), 1)
        self.assertIn("rogue.py", review["uncarded_commits"][0]["files"])

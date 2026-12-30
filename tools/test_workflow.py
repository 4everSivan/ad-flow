"""M9：实际运行安装入口，分别验证规划、调度与提交证据。"""
import json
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

    def test_micro_batch_uses_current_branch(self):
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.write_json("batch.json", [dict(track="change", title="间距对齐", lane="micro",
                                            card_version="1.0.0", fields={"changes": [{"after": "8pt"}]})])
        self.create(("--batch", str(self.root / "batch.json")))
        card = self.read(self.change_path)
        self.assertEqual((card["branch"], card["why"], card["lane"]), ("main", "间距对齐", "micro"))

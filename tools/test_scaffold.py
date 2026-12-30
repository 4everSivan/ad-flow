"""建卡只读计划（A6）的回归用例。"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "scripts/adflow_verify.py"


class ScaffoldFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write("AGENTS.md", "<!-- @ad-flow: initialized v1.7.0 -->")
        self.write_json("docs/index.json", {"adflow_version": "1.7.0"})
        self.write("docs/devel/design/01-core.md", "<!-- @topic: Core -->\n"
                   '<!-- @grill: {"topic":"Core","level":"L1","question":"范围？",'
                   '"decision":"筛选结果","approval":"按此实现"} -->')
        self.write_json("docs/devel/change/index.json", {"cards": {}, "topics": {}})
        self.write_json("docs/devel/task/index.json", {"tasks": {}, "topics": {}})
        self.write("docs/devel/todo/now.md", "| 事项 |\n|---|\n| 修复登录提示 |\n")
        self.write("docs/devel/todo/future.md", "| 事项 |\n|---|\n| 新增导出能力 |\n")
        self.write("CHANGELOG.md", "# Changelog\n")
        self.install_templates()

    def install_templates(self):
        for name in ("change", "task"):
            source = REPO / ("templates/docs/standards/%s-template.json.tpl" % name)
            self.write("docs/standards/%s-template.json" % name,
                       source.read_text(encoding="utf-8"))

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def write_json(self, rel, value):
        self.write(rel, json.dumps(value, ensure_ascii=False))

    def run_plan(self, *args, expect=0):
        result = subprocess.run([sys.executable, str(TOOL), str(self.root),
                                 "--scaffold", "new-card", "--plan", *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return result

    def run_json(self, *args, expect=0):
        result = self.run_plan("--json", *args, expect=expect)
        data = json.loads(result.stdout)
        self.assertEqual(data["exit_code"], expect)
        return data

    def snapshot(self):
        return {str(p.relative_to(self.root)): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}


class CardFieldTests(ScaffoldFixture):
    """C030：卡片字段、建卡提示与设计版本。"""
    CHANGE = ("--design-topic", "Core", "--title", "修复导出", "--card-version", "v0.1.0", "--branch", "fix/export")
    TASK = CHANGE + ("--track", "task", "--milestone", "M1")
    LIGHT = ("--light", "--title", "改错字", "--card-version", "v0.1.0", "--branch", "fix/typo")
    NEW = {"change": {"implements", "related", "not_doing", "symptom", "reproduce", "root_cause", "regression_test"},
           "task": {"implements", "related", "not_doing", "shared", "prototype", "decisions"}}

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                              cwd=str(self.root), check=True, capture_output=True, text=True).stdout.strip()

    def commit_all(self):
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")

    def planned(self, args):
        plan = self.run_json(*args)["scaffold"]
        self.assertTrue(plan["executable"], plan["missing"])
        return plan, plan["writes"][0]["content"]

    def assert_prompts_exist(self, plan, card):
        for name in plan["complete_before_work"]:
            node = card
            for key in name.split("."):
                self.assertIn(key, node, "提示补全的字段不在卡中：%s" % name)
                node = node[key]

    def test_templates_drop_unused_fields_and_explain_new_ones(self):
        def texts(value):
            if isinstance(value, dict):
                value = list(value.values())
            return [t for v in value for t in texts(v)] if isinstance(value, list) else [value]
        for track, added in self.NEW.items():
            with self.subTest(track=track):
                tpl = json.loads((REPO / ("templates/docs/standards/%s-template.json.tpl" % track))
                                 .read_text(encoding="utf-8"))
                self.assertFalse({"precheck", "callback", "rejections"} & set(tpl))
                self.assertNotIn("component", tpl["target"])
                self.assertNotIn("changelog", tpl["sync"])
                self.assertFalse({"doc", "topic"} & set(tpl.get("design") or {}))
                self.assertIn("tag", tpl["sync"])
                self.assertFalse(added - set(tpl))
                for value in [tpl[k] for k in added] + [tpl["target"]["design_version"]]:
                    self.assertTrue(texts(value) and all(str(t).strip() for t in texts(value)), value)
                checks = (tpl.get("verification") or tpl["acceptance"])["checks"]
                self.assertTrue(any(c.get("rule") for c in checks))
        self.assertTrue(tpl["tasks"][0]["rules"])

    def test_created_cards_prompt_only_for_their_own_fields(self):
        self.commit_all()
        commit, day = self.git("log", "-1", "--format=%H %cd", "--date=short", "--",
                               "docs/devel/design/01-core.md").split()
        for args, track in ((self.CHANGE, "change"), (self.TASK, "task")):
            with self.subTest(track=track):
                plan, card = self.planned(args)
                self.assert_prompts_exist(plan, card)
                self.assertFalse(self.NEW[track] - {"implements"} - set(plan["complete_before_work"]))
                self.assertFalse({"precheck", "callback"} & set(plan["complete_before_work"]))
                self.assertEqual(card["target"]["design_version"], {"commit": commit, "date": day})
                self.assertFalse({"doc", "topic"} & set(card.get("design") or {}))

    def test_design_version_stays_empty_until_the_design_is_committed(self):
        blank = {"commit": "", "date": ""}
        for state in ("没有 Git", "有未提交的修改"):
            with self.subTest(state=state):
                plan = self.run_json(*self.CHANGE)["scaffold"]
                self.assertEqual(plan["executable"], state == "没有 Git")
                card = plan["writes"][0]["content"]
                self.assertEqual(card["target"]["design_version"], blank)
                self.assertIn("target.design_version", plan["complete_before_work"])
            if state == "没有 Git":
                self.commit_all()
                self.write("docs/devel/design/01-core.md", "<!-- @topic: Core -->\n新规则\n")

    def test_light_card_keeps_its_short_form(self):
        plan, card = self.planned(self.LIGHT)
        self.assertEqual(set(card), {"workflow", "$schema", "id", "title", "version", "created", "type", "status", "branch", "lane",
                                     "handoff", "target", "why", "changes", "verification", "sync", "seal", "gate"})
        self.assertEqual(plan["complete_before_work"], ["why", "changes", "verification.checks"])
        self.assertEqual(card["target"], {})
        self.assertEqual(len(card["verification"]["checks"]), 1)

    def test_projects_with_the_old_template_are_unchanged(self):
        rel = "docs/standards/change-template.json"
        tpl = json.loads((self.root / rel).read_text(encoding="utf-8"))
        for key in self.NEW["change"]:
            tpl.pop(key)
        tpl.pop("workflow")
        tpl["target"].pop("design_version")
        tpl["design"].update(doc="", topic="")
        tpl.update(precheck={"command": ""}, callback={"before": [], "after": []})
        self.write_json(rel, tpl)
        plan, card = self.planned(self.CHANGE)
        self.assertEqual(plan["complete_before_work"], ["target.module", "precheck", "callback", "why", "changes",
                                                        "design", "verification.checks"])
        self.assertEqual((card["design"]["doc"], card["design"]["topic"]), ("docs/devel/design/01-core.md", "Core"))
        self.assertNotIn("design_version", card["target"])


class ScaffoldPlanTests(ScaffoldFixture):
    def test_complete_change_plan_is_executable_and_read_only(self):
        self.write("docs/devel/design/README.md", "<!-- @topic: Core -->")
        before = self.snapshot()
        data = self.run_json("--design-topic", "Core", "--title", "修复登录提示",
                             "--card-version", "v0.1.0", "--branch", "fix/C001-login",
                             "--todo", "修复登录提示")
        plan = data["scaffold"]
        self.assertTrue(plan["executable"], plan["missing"])
        self.assertEqual(plan["card_id"], "C001")
        self.assertEqual(plan["design"], {"doc": "docs/devel/design/01-core.md",
                                          "topic": "Core", "anchor_ok": True})
        self.assertEqual(plan["writes"][0]["path"], "docs/devel/change/C001.json")
        self.assertEqual(plan["writes"][0]["content"]["status"], "draft")
        self.assertEqual(plan["writes"][0]["content"]["version"], "v0.1.0")
        self.assertEqual(plan["writes"][0]["content"]["target"]["design_doc"],
                         "docs/devel/design/01-core.md")
        self.assertEqual(plan["writes"][1]["collection"], "cards")
        self.assertEqual(plan["writes"][1]["entry"]["C001"]["file"],
                         "docs/devel/change/C001.json")
        self.assertEqual(plan["topics"]["key"], "changes")
        self.assertEqual(plan["todo"], {"path": "docs/devel/todo/now.md", "action": "remove",
                                        "match": "修复登录提示", "present": True})
        self.assertEqual(before, self.snapshot(), "只读计划不得写入任何文件")

        text = self.run_plan("--design-topic", "Core", "--title", "修复登录提示",
                             "--card-version", "v0.1.0", "--branch", "fix/C001-login").stdout
        self.assertIn("写入计划（未落盘）", text)
        self.assertIn("executable=yes", text)
        self.assertIn("按建卡 SOP 落盘并复核", text)

    def test_missing_inputs_are_listed_and_plan_is_not_executable(self):
        data = self.run_json("--design-topic", "Core")
        plan = data["scaffold"]
        self.assertFalse(plan["executable"])
        for label in ("标题", "发布批次", "执行分支"):
            self.assertIn(label, plan["missing"])
        self.assertEqual(data["summary"]["codes"], {})

    def test_topic_without_anchor_cannot_resolve_design(self):
        data = self.run_json("--design-topic", "Missing", "--title", "x",
                             "--card-version", "v0.1.0", "--branch", "fix/C001-x")
        plan = data["scaffold"]
        self.assertFalse(plan["executable"])
        self.assertIsNone(plan["design"]["doc"])
        self.assertTrue(any("未在现行设计正文中命中" in item for item in plan["missing"]),
                        plan["missing"])

    def test_unapproved_design_is_named(self):
        self.write("docs/devel/design/09-draft.md", "# D\n\n> **status**: draft\n\n<!-- @topic: Draft -->\n")
        plan = self.run_json("--design-topic", "Draft", "--title", "x", "--card-version", "v0.1.0",
                             "--branch", "fix/x")["scaffold"]
        self.assertFalse(plan["executable"])
        self.assertIn("docs/devel/design/09-draft.md 尚未批准，状态改为 baseline 后才能建卡", "".join(plan["missing"]))

    def test_readme_example_is_not_a_design_document(self):
        readme = "docs/devel/design/README.md"
        self.write(readme, "<!-- @topic: TopicName -->")
        before = self.snapshot()
        for track in ("change", "task"):
            for explicit in (False, True):
                with self.subTest(track=track, explicit=explicit):
                    options = ("--design-doc", readme) if explicit else ()
                    data = self.run_json("--track", track, "--design-topic", "TopicName",
                                         "--title", "示例主题", "--card-version", "v0.1.0",
                                         "--branch", "review-scaffold", *options)
                    plan = data["scaffold"]
                    self.assertFalse(plan["executable"], plan)
                    self.assertIsNot(plan["design"]["anchor_ok"], True)
                    expected = "README 不能作为设计正文" if explicit else "未在现行设计正文中命中"
                    self.assertTrue(any(expected in item for item in plan["missing"]), plan["missing"])
        self.assertEqual(before, self.snapshot())

    def test_explicit_design_doc_outside_design_directory_blocks_plan(self):
        outside = "docs/guide/core.md"
        self.write(outside, "<!-- @topic: Core -->")
        data = self.run_json("--design-topic", "Core", "--design-doc", outside,
                             "--title", "x", "--card-version", "v0.1.0", "--branch", "fix/C001-x")
        plan = data["scaffold"]
        self.assertFalse(plan["executable"], plan)
        self.assertTrue(any("docs/devel/design/" in item for item in plan["missing"]), plan["missing"])

    def test_explicit_design_doc_without_anchor_blocks_plan(self):
        data = self.run_json("--design-topic", "Other", "--design-doc",
                             "docs/devel/design/01-core.md", "--title", "x",
                             "--card-version", "v0.1.0", "--branch", "fix/C001-x")
        plan = data["scaffold"]
        self.assertFalse(plan["executable"])
        self.assertFalse(plan["design"]["anchor_ok"])
        self.assertTrue(any("@Other" in item for item in plan["missing"]), plan["missing"])

    def test_unmatched_todo_text_blocks_plan(self):
        data = self.run_json("--design-topic", "Core", "--title", "x",
                             "--card-version", "v0.1.0", "--branch", "fix/C001-x",
                             "--todo", "不存在的待办事项")
        plan = data["scaffold"]
        self.assertFalse(plan["executable"])
        self.assertFalse(plan["todo"]["present"])
        self.assertTrue(any("todo" in item for item in plan["missing"]), plan["missing"])

    def test_task_track_uses_task_ledger_and_milestone(self):
        data = self.run_json("--track", "task", "--design-topic", "Core",
                             "--design-doc", "docs/devel/design/01-core.md",
                             "--title", "导出能力", "--card-version", "v0.2.0",
                             "--branch", "feat/T01-export", "--milestone", "M1-导出",
                             "--todo", "新增导出能力")
        plan = data["scaffold"]
        self.assertTrue(plan["executable"], plan["missing"])
        self.assertEqual(plan["card_id"], "T01")
        self.assertEqual(plan["writes"][0]["path"], "docs/devel/task/T01.json")
        self.assertEqual(plan["writes"][0]["content"]["status"], "pending")
        self.assertEqual(plan["writes"][0]["content"]["milestone"], "M1-导出")
        self.assertEqual(plan["writes"][1]["collection"], "tasks")
        self.assertEqual(plan["topics"]["key"], "tasks")
        self.assertEqual(plan["todo"]["path"], "docs/devel/todo/future.md")

    def test_scaffold_read_only_even_when_project_has_findings(self):
        card = {"id": "C009", "status": "pending",
                "target": {"design_doc": "docs/devel/design/README.md", "design_topic": "Core"},
                "verification": {"run_id": "local-20261117-01", "checks": []}}
        self.write_json("docs/devel/change/C009.json", card)
        self.write_json("docs/devel/change/index.json",
                        {"cards": {"C009": {"status": "pending",
                                            "file": "docs/devel/change/C009.json"}},
                         "topics": {}})
        before = self.snapshot()
        data = self.run_json("--design-topic", "Core", "--title", "x",
                             "--card-version", "v0.1.0", "--branch", "fix/C010-x",
                             expect=4)
        self.assertIn("NO_README_AS_DESIGN_DOC",
                      {f["code"] for f in data["findings"]})
        self.assertEqual(data["scaffold"]["card_id"], "C010")
        self.assertEqual(before, self.snapshot())

    def test_scaffold_argument_rules(self):
        combos = (("--scaffold", "new-card"),
                  ("--scaffold", "new-card", "--plan", "--card", "C001"),
                  ("--scaffold", "new-card", "--plan", "--next-id", "change"),
                  ("--plan",),
                  ("--track", "change"),
                  ("--design-topic", "Core"),
                  ("--title", "x"))
        for extra in combos:
            with self.subTest(args=extra):
                result = subprocess.run([sys.executable, str(TOOL), str(self.root), *extra],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertTrue(result.stderr.strip())


if __name__ == "__main__":
    unittest.main()

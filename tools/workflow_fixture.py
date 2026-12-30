"""新流程的临时 Git 项目，使用真实命令和可运行的最小业务代码。"""
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from test_lifecycle_paths import LifecycleFixture


class WorkflowFixture(LifecycleFixture):
    version = "v1.0.0"
    design = "docs/devel/design/01-core.md"

    def setUp(self):
        super().setUp()
        discussion = dict(topic="Core", level="L3", question="输出单位？", decision="整数",
                          approval="采用整数接口", rules=["R1.1"], architecture="生成与展示分离",
                          interfaces="返回整数", failure="非法输入拒绝", acceptance="会合后实测")
        self.write(self.design, "<!-- @topic: Core -->\n- **R1.1** 输出为整数\n<!-- @grill: "
                   + json.dumps(discussion, ensure_ascii=False) + " -->\n")
        self.baseline = self.commit("docs: approved contract")

    @staticmethod
    def path(cid):
        track = "task" if cid.startswith("T") else "change"
        return "docs/devel/%s/%s.json" % (track, cid)

    def row(self, cid, lane, branch, requires=None):
        task = cid.startswith("T")
        brief = lane in ("micro", "light")
        check = dict(item="调用 " + cid, true_if="得到预期整数")
        fields = dict(checks=[check], areas=[cid])
        row = dict(track="task" if task else "change", title="整数输出 " + cid,
                   lane=lane, branch=branch, card_version=self.version, fields=fields)
        if not brief:
            row["design_topic"] = "Core"
            check["rule"] = "R1.1"
            fields["implements"] = ["R1.1"]
        if requires:
            fields["requires"] = requires
        if task:
            row["milestone"] = "M1"
            fields.update(goal="输出整数", tasks=[dict(title="输出", capability="整数输出",
                                                        rules=["R1.1"], done=False)])
        else:
            fields.update(type="Refactor", why="简化展示", changes=[dict(before="字符串", after="整数")])
        return row

    def register(self, rows):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "batch.json"
            path.write_text(json.dumps(rows), encoding="utf-8")
            options = ("--batch", str(path))
            plan = self.run_json(*options)["scaffold"]
            self.assertTrue(plan["executable"], [c["missing"] for c in plan["cards"]])
            ids = [c["card_id"] for c in plan["cards"]]
            for cid, spec, entry in zip(ids, rows, plan["cards"]):
                self.assertFalse((self.root / self.path(cid)).exists())
                self.assertEqual(entry["routing"]["lane"], spec["lane"])
                level = "L3" if cid.startswith("T") or spec["lane"] == "major" else "L0"
                self.assertEqual(entry["routing"]["discussion"], level)
            self.assertEqual(self.apply(options, plan["plan_id"])["applied"], ids)
        for cid, spec in zip(ids, rows):
            card = self.read(self.path(cid))
            self.assertEqual(card.get("lane", "standard"), spec["lane"])
            if spec.get("design_topic"):
                for key in ("related", "prototype", "decisions", "shared", "not_doing"):
                    card.pop(key, None)
                card["target"]["module"] = cid
                self.assertEqual(card["target"]["design_version"]["commit"], self.baseline)
                self.write_json(self.path(cid), card)
        self.assertIn("RELEASE_NOT_TERMINAL", self.codes("--release", self.version, expect=4))
        self.commit("docs: register batch")

    def run_app(self, expression, expected):
        actual = subprocess.check_output([sys.executable, "-B", "-c", "print(" + expression + ")"],
                                         cwd=self.root, text=True).strip()
        self.assertEqual(actual, str(expected))
        return expression + " = " + actual

    def deliver(self, cid, run, body, expression, expected):
        """先提交实际代码，运行后记录结果。此时不写任何签收信息。"""
        self.write(cid + ".py", body + "\n")
        if cid.startswith("C"):
            self.write("CHANGELOG.md", "## [Unreleased]\n- %s 整数输出\n" % cid)
        commit = self.commit("feat: implement " + cid)
        evidence = self.run_app(expression, expected)
        card = self.read(self.path(cid))
        proof = self.proof(card)
        proof.update(result=True, run_id=run)
        for check in proof["checks"]:
            check.update(result=True, evidence=evidence)
        for step in card.get("tasks", []):
            step["done"] = True
        card["sync"]["commit"] = commit
        self.write_json(self.path(cid), card)
        self.cli(*self.handoff(cid, "alpha", evidence_run_id=run))
        self.assertEqual(self.cli("--resume", cid)["resume"]["tested_commit"], commit)
        self.commit("docs: record " + cid)
        return commit

    def integrate(self, ids, run, evidence):
        for cid in ids:
            info = dict(members=ids, run_id=run, evidence=evidence)
            self.cli(*self.handoff(cid, "alpha", integration=info))
            self.assertEqual(self.cli("--resume", cid)["resume"]["evidence_state"], "match")

    def close(self, cid, quote=None):
        rel = self.path(cid)
        card = self.read(rel)
        proof = self.proof(card)
        if quote:
            proof.update(user_quote=quote, signoff="Fixture", signoff_run_id=proof["run_id"])
            self.write_json(rel, card)
        if cid.startswith("T"):
            self.advance(cid, "completed")
        else:
            if quote:
                self.advance(cid, "verified")
                self.assertEqual(self.read(rel)["status"], "verified")
                self.assertIn("RELEASE_NOT_TERMINAL", self.codes("--release", self.version, expect=4))
            self.advance(cid, "closed")
        done = self.read(rel)
        self.assertNotIn("owner", done)
        self.assertEqual(done["status"], "completed" if cid.startswith("T") else "closed")
        self.assertIn(done["status"], self.cli("--card", cid, "--receipt")["receipt"])
        if not quote:
            self.assertFalse(self.proof(done).get("signoff"))
        self.commit("docs: close " + cid)

    def archive(self, ids):
        """仅在临时仓库按归档规程移动文件，前后均跑真实预检。"""
        self.assertEqual(self.git("branch", "--show-current"), "main")
        originals = {cid: self.read(self.path(cid)) for cid in ids}
        self.assertEqual(self.cli("--release", self.version)["members"], sorted(ids))
        folder = "docs/archive/" + self.version
        batch = {"$schema": "adflow-archive-batch-v1", "release": self.version,
                 "archived_at": date.today().isoformat(), "cards": {}, "tasks": {}, "topics": {}}
        for cid in ids:
            track, key, field = (("task", "tasks", "tasks") if cid.startswith("T") else
                                 ("change", "cards", "changes"))
            index = "docs/devel/%s/index.json" % track
            ledger = self.read(index)
            entry = ledger[key].pop(cid)
            old = self.path(cid)
            new = "%s/%s/%s.json" % (folder, track, cid)
            self.assertEqual(entry["file"], old)
            self.assertEqual(entry["status"], self.read(old)["status"])
            batch[key][cid] = dict(entry, file=new)
            for topic, group in ledger["topics"].items():
                if cid in group.get(field, []):
                    group[field].remove(cid)
                    batch["topics"].setdefault(topic, {}).setdefault(field, []).append(cid)
            self.write_json(index, ledger)
            (self.root / new).parent.mkdir(parents=True, exist_ok=True)
            (self.root / old).rename(self.root / new)
            self.assertFalse((self.root / old).exists())
        self.write_json(folder + "/index.json", batch)
        self.write("CHANGELOG.md", "## [Unreleased]\n\n## [%s] - %s\n%s\n" %
                   (self.version, date.today(), "\n".join("- " + cid for cid in ids)))
        self.assertEqual(self.codes(), set())
        self.commit("chore: archive " + self.version)
        self.git("tag", self.version)
        self.assertEqual(self.codes("--release", self.version), set())
        self.assertEqual(self.cli("--release", self.version)["members"], sorted(ids))
        for cid in ids:
            key, track = ("tasks", "task") if cid.startswith("T") else ("cards", "change")
            path = batch[key][cid]["file"]
            card = self.read(path)
            self.git("merge-base", "--is-ancestor", card["sync"]["commit"], self.version)
            self.assertEqual(card, originals[cid])
            self.assertEqual(self.read(folder + "/index.json")[key][cid]["file"], path)
            self.assertNotIn(cid, self.read("docs/devel/%s/index.json" % track)[key])
            self.assertNotIn(self.cli("--next-id", track)["next_id"], ids)
            if card.get("target", {}).get("design_topic"):
                history = self.cli("--topic", "Core", "--scope", "history")
                self.assertIn(path, json.dumps(history))

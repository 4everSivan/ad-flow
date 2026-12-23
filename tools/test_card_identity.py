"""卡片身份回归：四位及以上卡号的取号与识别，非法卡片身份的结构化诊断。"""
import json
import subprocess
import sys

import test_scaffold as fixture
from test_collaboration import CollaborationFixture, av
from adflow.core import CARD_ID_RE, mentions

CHANGE = ("--design-topic", "Core", "--title", "Sort", "--branch", "fix/sort", "--card-version", "1.0.0")


class CardIdTests(CollaborationFixture):
    """P2-3：C/T 两轨跨过 999 后继续递增，所有识别点使用同一规则。"""

    def seed(self, track, cid, archived=False):
        key = "tasks" if track == "task" else "cards"
        design = {"design_doc": "docs/devel/design/01-core.md", "design_topic": "Core"}
        if archived:
            rel = "docs/archive/v0.9.0/%s/%s.json" % (track, cid)
            status = "completed" if track == "task" else "closed"
            self.write_json(rel, {"id": cid, "status": status, "target": design})
            self.write_json("docs/archive/v0.9.0/index.json", {
                "$schema": "adflow-archive-batch-v1", "release": "v0.9.0", "cards": {}, "tasks": {},
                "topics": {}, key: {cid: {"status": status, "file": rel}}})
            return
        rel = "docs/devel/%s/%s.json" % (track, cid)
        self.write_json(rel, {"id": cid, "status": "pending", "target": design})
        idx = self.read("docs/devel/%s/index.json" % track)
        idx[key][cid] = {"status": "pending", "file": rel, "topic": "Core"}
        self.write_json("docs/devel/%s/index.json" % track, idx)

    def test_both_tracks_cross_999(self):
        for track, prefix, options in (("change", "C", CHANGE), ("task", "T", self.task)):
            for archived in (False, True):
                with self.subTest(track=track, archived=archived):
                    self.setUp()
                    self.seed(track, prefix + "999", archived)
                    self.assertEqual(self.cli("--next-id", track)["next_id"], prefix + "1000")
                    self.assertEqual(self.create(options)["applied"], [prefix + "1000"])
                    self.assertEqual(self.cli("--next-id", track)["next_id"], prefix + "1001")
                    plan = self.run_json(*options)["scaffold"]
                    self.assertEqual((plan["card_id"], plan["executable"]), (prefix + "1001", True))
                    self.assertEqual(self.apply(options, plan["plan_id"])["applied"], [prefix + "1001"])
                    self.assertEqual(self.cli("--topic", "Core")["topic"]["cards"][-1]["id"], prefix + "1001")

    def test_batch_crosses_boundary(self):
        self.seed("change", "C998")
        items = [dict(track="change", title="t%d" % n, design_topic="Core", branch="fix/b",
                      card_version="1.0.0") for n in range(3)]
        self.write_json("batch.json", items)
        opts = ("--batch", str(self.root / "batch.json"))
        plan = self.run_json(*opts)["scaffold"]
        self.assertEqual([p["card_id"] for p in plan["cards"]], ["C999", "C1000", "C1001"])
        self.assertEqual(self.apply(opts, plan["plan_id"])["applied"], ["C999", "C1000", "C1001"])
        self.assertEqual(self.cli("--next-id", "change")["next_id"], "C1002")

    def test_short_ids_keep_padding(self):
        self.seed("task", "T09")
        self.assertEqual(self.cli("--next-id", "task")["next_id"], "T10")
        self.seed("change", "C041")
        self.assertEqual(self.cli("--next-id", "change")["next_id"], "C042")

    def test_branch_visible_four_digit_ids(self):
        self.git("init", "-q")
        self.git("checkout", "-qb", "main")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.git("checkout", "-qb", "other")
        self.seed("change", "C1003")
        self.git("add", ".")
        self.git("commit", "-qm", "other branch card")
        self.git("checkout", "-q", "main")
        basis = self.cli("--next-id", "change")
        self.assertEqual(basis["next_id"], "C1004")
        self.assertEqual(basis["next_id_basis"]["max"], "C1003")
        self.assertIn("refs/heads/other", basis["next_id_basis"]["found_in"])

    def test_recognition_is_exact(self):
        cases = {"C1000": ["C1000"], "修复C1000问题": ["C1000"], "T12345 完成": ["T12345"],
                 "C001 与 T01": ["C001", "T01"], "C0999 T0111": [], "XC1000 C1000x": [],
                 "C100、C1000": ["C100", "C1000"]}
        for text, expected in cases.items():
            self.assertEqual(CARD_ID_RE.findall(text), expected, text)
        self.assertTrue(mentions("合入 C1000", "C1000"))
        self.assertFalse(mentions("合入 C1000", "C100"))
        self.assertFalse(mentions("合入 C100", "C1000"))

    def test_duplicate_collision_and_todo_use_same_rule(self):
        self.create(CHANGE)
        self.seed("change", "C1000")
        idx_rel = "docs/devel/change/index.json"
        raw = (self.root / idx_rel).read_text(encoding="utf-8")
        self.write(idx_rel, raw.replace('"C1000": {', '"C1000": {"status": "pending", "file": '
                                        '"docs/devel/change/C1000.json"}, "C1000": {', 1))
        codes = self.cli(expect=4)["summary"]["codes"]
        self.assertIn("LEDGER_DUPLICATE_KEY", codes)
        self.write(idx_rel, raw)
        self.write_json("docs/archive/v0.1.0/change/C1000.json", {"id": "C1000", "status": "closed"})
        self.assertIn("ARCHIVE_ID_COLLISION", self.cli(expect=4)["summary"]["codes"])
        (self.root / "docs/archive/v0.1.0/change/C1000.json").unlink()
        self.write("docs/devel/todo/now.md", "| 事项 |\n|---|\n| 处理C1000遗留 |\n| C100 不是卡号 |\n")
        result = self.cli(expect=4)
        hits = [(f["card"], f["path"]) for f in result["findings"] if f["code"] == "ZERO_SEDIMENT_VIOLATION"]
        self.assertEqual(hits, [("C1000", "docs/devel/todo/now.md:3")])


class MalformedIdentityTests(fixture.ScaffoldFixture):
    """P2-4：非法卡片身份在全部 JSON 输出中给出结构化 JSON_TYPE，不中断诊断聚合。"""

    def run_raw(self, *args):
        result = subprocess.run([sys.executable, str(fixture.TOOL), str(self.root), "--json", *args],
                                capture_output=True, text=True)
        return result.returncode, result.stdout, result.stderr

    def test_every_output_mode_reports_json_type(self):
        for bad in (["C001"], {"id": "C001"}, None, 7):
            with self.subTest(id=bad):
                self.setUp()
                card = {"id": bad, "status": "pending",
                        "target": {"design_doc": "docs/devel/design/01-core.md", "design_topic": "Core"}}
                self.write_json("docs/devel/change/C001.json", card)
                # 相邻的合法卡带真实问题，其诊断须保留。
                self.write_json("docs/devel/change/C002.json", {"id": "C002", "status": "pending",
                                                                "target": {"design_doc": "docs/devel/design/09.md"}})
                self.write_json("docs/devel/change/index.json", {"cards": {
                    "C001": {"status": "pending", "file": "docs/devel/change/C001.json"},
                    "C002": {"status": "pending", "file": "docs/devel/change/C002.json"}}, "topics": {}})
                before = self.snapshot()
                for mode in ((), ("--compact",), ("--board",), ("--board", "--compact"),
                             ("--resume", "C002"), ("--context", "C002")):
                    code, out, err = self.run_raw(*mode)
                    self.assertEqual(code, 4, (mode, out, err))
                    self.assertNotIn("Traceback", err)
                    data = json.loads(out)
                    hits = [f for f in data["findings"] if f["code"] == "JSON_TYPE"]
                    self.assertTrue(hits, mode)
                    self.assertEqual(hits[0]["path"], "docs/devel/change/C001.json")
                    self.assertIsNone(hits[0]["card"])
                    self.assertIn("id 必须为字符串", hits[0]["msg"])
                    self.assertIn("DESIGN_DOC_MISSING", data["summary"]["codes"], mode)
                # 坏数据存在时写入被拒，文件保持不变。
                code, out, _ = self.run_raw("--card", "C002", "--claim", "alpha")
                self.assertEqual(code, 4)
                self.assertIn("WRITE_REFUSED", json.loads(out)["summary"]["codes"])
                self.assertEqual(before, self.snapshot())

    def test_archived_and_ledger_identity(self):
        self.write_json("docs/archive/v0.1.0/change/C001.json", {"id": ["C001"], "status": "closed"})
        code, out, err = self.run_raw("--board", "--compact")
        self.assertEqual(code, 4, err)
        data = json.loads(out)
        self.assertEqual([f["path"] for f in data["findings"] if f["code"] == "JSON_TYPE"],
                         ["docs/archive/v0.1.0/change/C001.json"])

    def test_add_normalizes_unhashable_card(self):
        ctx = av.Ctx(self.root)
        ctx.hard("JSON_TYPE", ["C001"], "x.json", "id 必须为字符串")
        self.assertIsNone(ctx.findings[0]["card"])

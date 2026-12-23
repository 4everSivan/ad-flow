"""CLI behavior and compatibility checks using isolated project fixtures."""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "scripts/adflow_verify.py"
BUMP = REPO / "tools/bump_version.py"
sys.path.insert(0, str(REPO / "scripts"))
from adflow import core  # noqa: E402
# 版本号只在校验器中维护；测试随之读取，发版时无需手改。
VERSION = re.search(r'^VERSION = "([^"]+)"', TOOL.read_text(encoding="utf-8"), re.M).group(1)


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write("AGENTS.md", "<!-- @ad-flow: initialized v1.1.0 -->")
        self.write_json("docs/index.json", {"adflow_version": "1.1.0"})
        self.write("docs/devel/design/01-core.md", "<!-- @topic: Core -->")
        self.write_json("docs/devel/change/index.json", {"cards": {}})
        self.write_json("docs/devel/task/index.json", {"cards": {}})

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def write_json(self, rel, value):
        self.write(rel, json.dumps(value, ensure_ascii=False))

    def read_json(self, rel):
        return json.loads((self.root / rel).read_text(encoding="utf-8"))

    def card(self, cid="C001", track="change", status="pending"):
        checks = [{"item": "behavior", "true_if": "correct", "false_if": "incorrect",
                   "result": True, "evidence": "fixture evidence"}]
        card = {"id": cid, "status": status,
                "target": {"design_doc": "docs/devel/design/01-core.md", "design_topic": "Core"},
                "verification" if track == "change" else "acceptance": {
                    "run_id": "local-20261010-01", "checks": checks}}
        if track == "change":
            card["verification"].update(user_quote="这次实测符合预期，可以验收", signoff="Owner (AI代签)")
        self.save_card(card, track)
        return card

    def save_card(self, card, track="change"):
        cid = card["id"]
        rel = "docs/devel/%s/%s.json" % (track, cid)
        self.write_json(rel, card)
        index_rel = "docs/devel/%s/index.json" % track
        index = self.read_json(index_rel)
        key = "tasks" if track == "task" and "tasks" in index else "cards"
        index[key][cid] = {"status": card["status"], "file": rel}
        self.write_json(index_rel, index)

    def run_tool(self, *args, expect=0):
        result = subprocess.run([sys.executable, str(TOOL), str(self.root), "--json", *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["exit_code"], expect)
        return data

    def files(self):
        return {str(p.relative_to(self.root)): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}

    def git_commit(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                        "commit", "--allow-empty", "-qm", "fixture"], cwd=self.root,
                       check=True, capture_output=True)
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()

    def closed_cards(self, *ids):
        commit = self.git_commit()
        for cid in ids:
            card = self.card(cid, status="closed")
            card.update(sync={"commit": commit}, gate={"exit_code": 0})
            self.save_card(card)
        self.write("CHANGELOG.md", " ".join(ids))

    def install_skeleton(self):
        sources = {
            "AGENTS.md": "AGENTS.md.tpl", "CHANGELOG.md": "docs/changelog.md.tpl",
            "docs/README.md": "docs/README.md.tpl", "docs/index.json": "docs/index.json.tpl",
            "docs/assets/README.md": "docs/assets/README.md.tpl",
            "docs/guide/README.md": "docs/guide/README.md.tpl",
            "docs/guide/index.json": "docs/guide/index.json.tpl",
            "docs/guide/01-本地部署指南.md": "docs/guide/01-本地部署指南.md.tpl",
            "docs/devel/README.md": "docs/devel-README.md.tpl",
            "docs/devel/index.json": "docs/devel-index.json.tpl",
            "docs/standards/coding.json": "docs/standards/coding.json.tpl",
            "docs/devel/design/README.md": "docs/design/README.md.tpl",
            "docs/devel/change/README.md": "docs/change/README.md.tpl",
            "docs/devel/change/index.json": "docs/change/index.json.tpl",
            "docs/standards/change-template.json": "docs/standards/change-template.json.tpl",
            "docs/devel/task/README.md": "docs/task/README.md.tpl",
            "docs/devel/task/index.json": "docs/task/index.json.tpl",
            "docs/standards/task-template.json": "docs/standards/task-template.json.tpl",
            "docs/devel/todo/README.md": "docs/todo/README.md.tpl",
            "docs/devel/todo/now.md": "docs/todo/now.md.tpl",
            "docs/devel/todo/future.md": "docs/todo/future.md.tpl",
            "docs/devel/env/README.md": "docs/env/README.md.tpl",
            "docs/devel/env/01-环境缓存与依赖清理指南.md": "docs/env/01-环境缓存与依赖清理指南.md.tpl",
            "docs/archive/README.md": "docs/archive-README.md.tpl",
        }
        for dest, source in sources.items():
            self.write(dest, (REPO / "templates" / source).read_text(encoding="utf-8"))
        self.write("AGENTS.md", (self.root / "AGENTS.md").read_text(encoding="utf-8") +
                   "\n<!-- @ad-flow: initialized v%s -->" % VERSION)
        for rel in ["scripts/adflow_verify.py", "scripts/adflow-verify"] + [
            str(p.relative_to(REPO)) for p in sorted((REPO / "scripts" / "adflow").glob("*.py"))
        ]:
            self.write(rel, (REPO / rel).read_text(encoding="utf-8"))
            # 按安装契约逐字复制并保留执行位（包装脚本须可执行）。
            (self.root / rel).chmod((REPO / rel).stat().st_mode & 0o777)

    def test_legacy_version_passes_read_only(self):
        self.card()
        before = self.files()
        self.run_tool()
        self.assertEqual(before, self.files())

    def test_missing_topic_is_nonblocking_advisory(self):
        card = self.card()
        del card["target"]["design_topic"]
        self.save_card(card)
        result = self.run_tool()
        self.assertEqual(result["summary"]["advisories"], 1)
        self.assertEqual(result["findings"][0]["sev"], "ADVISORY")

    def test_dependency_cycle_is_nonblocking_advisory(self):
        for cid, dep in (("T01", "T02"), ("T02", "T01")):
            card = self.card(cid, "task")
            card["depends_on"] = [dep]
            self.save_card(card, "task")
        result = self.run_tool()
        self.assertIn("DEP_CYCLE", {f["code"] for f in result["findings"]})

    def test_existing_dangling_dependency_still_blocks(self):
        card = self.card("T01", "task")
        card["depends_on"] = ["T99"]
        self.save_card(card, "task")
        self.run_tool(expect=4)

    def test_task_template_index_key_is_supported(self):
        self.card("T01", "task")
        index = self.read_json("docs/devel/task/index.json")
        index["tasks"] = index.pop("cards")
        self.write_json("docs/devel/task/index.json", index)
        self.run_tool()

    def test_preview_verified_checks_future_evidence_without_writes(self):
        card = self.card()
        card["verification"]["user_quote"] = ""
        self.save_card(card)
        before = self.files()
        result = self.run_tool("--card", "C001", "--to", "verified", expect=4)
        self.assertIn("EVIDENCE_QUOTE", {f["code"] for f in result["findings"]})
        self.assertEqual(before, self.files())

    def test_preview_record_changes_only_selected_gate(self):
        original = self.card()
        self.card("C002")
        before = self.files()
        self.run_tool("--card", "C001", "--to", "verified", "--record")
        after = self.files()
        self.assertEqual({p for p in before if before[p] != after[p]},
                         {"docs/devel/change/C001.json"})
        actual = self.read_json("docs/devel/change/C001.json")
        gate = actual.pop("gate")
        self.assertEqual(actual, original)
        self.assertEqual(gate["target_status"], "verified")
        self.assertEqual(gate["exit_code"], 0)

    def test_closed_candidate_can_record_before_status_change(self):
        commit = self.git_commit()
        card = self.card(status="verified")
        card["sync"] = {"commit": commit}
        self.save_card(card)
        self.write("CHANGELOG.md", "C001")
        self.run_tool("--card", "C001", "--to", "closed", "--record")
        card = self.read_json("docs/devel/change/C001.json")
        self.assertEqual(card["status"], "verified")
        card["status"] = "closed"
        self.save_card(card)
        self.run_tool()

    def test_task_candidate_requires_completed_dependencies(self):
        commit = self.git_commit()
        self.card("T01", "task")
        card = self.card("T02", "task", "in_progress")
        card.update(depends_on=["T01"], sync={"commit": commit})
        self.save_card(card, "task")
        result = self.run_tool("--card", "T02", "--to", "completed", expect=4)
        self.assertIn("DEP_NOT_COMPLETED", {f["code"] for f in result["findings"]})

    def test_completed_task_records_then_validates(self):
        commit = self.git_commit()
        card = self.card("T01", "task", "in_progress")
        card["sync"] = {"commit": commit}
        self.save_card(card, "task")
        self.run_tool("--card", "T01", "--to", "completed", "--record")
        card = self.read_json("docs/devel/task/T01.json")
        self.assertEqual(card["status"], "in_progress")
        card["status"] = "completed"
        self.save_card(card, "task")
        self.run_tool()

    def test_wrong_track_or_missing_card_does_not_record(self):
        self.card()
        before = self.files()
        self.run_tool("--card", "C001", "--to", "completed", "--record", expect=4)
        self.run_tool("--card", "C099", "--to", "verified", "--record", expect=4)
        self.assertEqual(before, self.files())

    def test_global_violation_is_recorded_as_failure(self):
        self.card()
        self.write_json("docs/index.json", {"adflow_version": "0.9.0"})
        self.run_tool("--card", "C001", "--to", "verified", "--record", expect=4)
        self.assertEqual(self.read_json("docs/devel/change/C001.json")["gate"]["exit_code"], 4)

    def test_duplicate_ids_block_and_do_not_record(self):
        card = self.card()
        self.write_json("docs/devel/change/C002.json", copy.deepcopy(card))
        before = self.files()
        result = self.run_tool("--record", expect=4)
        self.assertIn("ID_DUPLICATE", {f["code"] for f in result["findings"]})
        self.assertEqual(before, self.files())

    def test_warn_only_never_reports_errors_as_zero(self):
        self.card()
        self.write_json("docs/index.json", {"adflow_version": "0.9.0"})
        result = self.run_tool("--warn-only", expect=6)
        self.assertEqual(result["summary"]["errors"], 0)
        self.assertGreater(result["summary"]["warnings"], 0)

    def test_warn_only_cannot_record(self):
        self.card()
        before = self.files()
        result = subprocess.run([sys.executable, str(TOOL), str(self.root),
                                 "--warn-only", "--record"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(before, self.files())

    def test_legacy_record_still_records_all_active_cards(self):
        self.card()
        self.card("C002")
        self.run_tool("--record")
        for cid in ("C001", "C002"):
            self.assertEqual(self.read_json("docs/devel/change/%s.json" % cid)["gate"]["exit_code"], 0)

    def test_existing_warning_exit_is_preserved(self):
        card = self.card()
        card["is_hotfix"] = True
        self.save_card(card)
        self.run_tool(expect=6)

    def test_failed_acceptance_is_reported_without_new_hard_gate(self):
        card = self.card()
        card["verification"]["checks"][0]["result"] = False
        self.save_card(card)
        result = self.run_tool("--card", "C001", "--to", "verified")
        self.assertIn("CHECKS_NOT_ALL_TRUE", {f["code"] for f in result["findings"]})

    def test_registered_card_missing_from_disk_blocks(self):
        self.card()
        (self.root / "docs/devel/change/C001.json").unlink()
        result = self.run_tool(expect=4)
        self.assertIn("INDEX_FILE_DEAD", {f["code"] for f in result["findings"]})

    def test_index_cannot_point_to_a_different_card(self):
        self.card()
        self.card("C002")
        index = self.read_json("docs/devel/change/index.json")
        index["cards"]["C001"]["file"] = "docs/devel/change/C002.json"
        self.write_json("docs/devel/change/index.json", index)
        result = self.run_tool(expect=4)
        codes = {f["code"] for f in result["findings"]}
        self.assertIn("INDEX_ID_DRIFT", codes)
        self.assertIn("INDEX_FILE_DRIFT", codes)

    def test_missing_empty_card_index_blocks(self):
        (self.root / "docs/devel/task/index.json").unlink()
        result = self.run_tool(expect=4)
        self.assertIn("INDEX_MISSING", {f["code"] for f in result["findings"]})

    def test_unregistered_active_card_still_blocks(self):
        self.card()
        self.write_json("docs/devel/change/index.json", {"cards": {}})
        result = self.run_tool(expect=4)
        self.assertIn("INDEX_MISSING_CARD", {f["code"] for f in result["findings"]})

    def test_card_route_must_stay_in_its_track(self):
        card = self.card()
        card["verification"] = {}
        for route in ("docs/other/C001.json", "docs/devel/task/C001.json",
                      "docs/archive/v1/task/C001.json"):
            with self.subTest(route=route):
                self.write_json(route, card)
                self.write_json("docs/devel/change/index.json", {"cards": {
                    "C001": {"status": card["status"], "file": route}}})
                result = self.run_tool(expect=4)
                self.assertIn("INDEX_FILE_INVALID", {f["code"] for f in result["findings"]})
                (self.root / route).unlink()

    def test_real_task_template_closes_and_resolves_archived_dependency(self):
        commit = self.git_commit()
        template = json.loads((REPO / "templates/docs/standards/task-template.json.tpl").read_text(encoding="utf-8"))
        self.write_json("docs/devel/task/index.json", json.loads(
            (REPO / "templates/docs/task/index.json.tpl").read_text(encoding="utf-8")))
        card = copy.deepcopy(template)
        card.update(id="T01", version="v0.1.0", target={"design_doc": "docs/devel/design/01-core.md",
                                                     "design_topic": "Core"})
        card["sync"]["commit"] = commit
        card["acceptance"].update(result=True, run_id="local-20261012-01")
        for task in card["tasks"]:
            task["done"] = True
        for check in card["acceptance"]["checks"]:
            check.update(result=True, evidence="fixture acceptance")
        self.save_card(card, "task")
        self.run_tool("--card", "T01", "--to", "completed", "--record")
        card = self.read_json("docs/devel/task/T01.json")
        self.assertEqual(card["status"], "pending")
        card["status"] = "completed"
        self.save_card(card, "task")
        # 新模板的卡手改终态会被发现；经受管写入留下封记后才通过。
        self.assertIn("SEAL_BROKEN", {f["code"] for f in self.run_tool(expect=4)["findings"]})
        core.seal(card, "task", "2026-10-12")
        self.save_card(card, "task")
        self.run_tool()
        archived = "docs/archive/v0.1.0/task/T01.json"
        card["target"]["design_doc"] = "docs/devel/design/removed-historical-design.md"
        self.write_json(archived, card)
        (self.root / "docs/devel/task/T01.json").unlink()
        index = self.read_json("docs/devel/task/index.json")
        index["tasks"]["T01"]["file"] = archived
        self.write_json("docs/devel/task/index.json", index)
        archived_before = (self.root / archived).read_bytes()
        successor = self.card("T02", "task", "in_progress")
        successor.update(depends_on=["T01"], sync={"commit": commit})
        self.save_card(successor, "task")
        self.run_tool("--card", "T02", "--to", "completed", "--record")
        self.run_tool("--record")
        self.assertEqual((self.root / archived).read_bytes(), archived_before)
        self.assertEqual(self.read_json("docs/devel/task/T02.json")["gate"]["exit_code"], 0)

    def test_archived_task_identity_and_status_still_match_index(self):
        rel = "docs/archive/v0.1.0/task/T01.json"
        self.write_json(rel, {"id": "T02", "status": "completed"})
        self.write_json("docs/devel/task/index.json", {"tasks": {
            "T01": {"status": "completed", "file": rel}}})
        result = self.run_tool(expect=4)
        self.assertIn("INDEX_ID_DRIFT", {f["code"] for f in result["findings"]})
        self.write_json(rel, {"id": "T01", "status": "pending"})
        result = self.run_tool(expect=4)
        self.assertIn("INDEX_STATUS_DRIFT", {f["code"] for f in result["findings"]})

    def test_archived_and_active_duplicate_ids_still_block_record(self):
        card = self.card("T01", "task")
        rel = "docs/archive/v0.1.0/task/T01.json"
        self.write_json(rel, card)
        self.write_json("docs/devel/task/index.json", {"tasks": {
            "T01": {"status": card["status"], "file": rel}}})
        before = self.files()
        result = self.run_tool("--record", expect=4)
        self.assertIn("ID_DUPLICATE", {f["code"] for f in result["findings"]})
        self.assertEqual(before, self.files())

    def test_archived_non_terminal_card_blocks(self):
        for track, cid, status in (("change", "C001", "in_progress"),
                                   ("change", "C001", "verified"),
                                   ("change", "C001", "rejected"),
                                   ("task", "T01", "in_progress"),
                                   ("task", "T01", "pending")):
            with self.subTest(track=track, status=status):
                card = self.card(cid, track, status)
                rel = "docs/archive/v0.1.0/%s/%s.json" % (track, cid)
                self.write_json(rel, card)
                index = self.read_json("docs/devel/%s/index.json" % track)
                key = "tasks" if track == "task" and "tasks" in index else "cards"
                index[key][cid] = {"status": status, "file": rel}
                self.write_json("docs/devel/%s/index.json" % track, index)
                (self.root / ("docs/devel/%s/%s.json" % (track, cid))).unlink()
                result = self.run_tool(expect=4)
                self.assertIn("ARCHIVE_NON_TERMINAL", {f["code"] for f in result["findings"]})

    def test_archived_terminal_cards_do_not_block(self):
        for track, cid, status in (("change", "C001", "closed"),
                                   ("task", "T01", "completed")):
            card = self.card(cid, track, status)
            rel = "docs/archive/v0.1.0/%s/%s.json" % (track, cid)
            self.write_json(rel, card)
            index = self.read_json("docs/devel/%s/index.json" % track)
            key = "tasks" if track == "task" and "tasks" in index else "cards"
            index[key][cid] = {"status": status, "file": rel}
            self.write_json("docs/devel/%s/index.json" % track, index)
            (self.root / ("docs/devel/%s/%s.json" % (track, cid))).unlink()
        self.run_tool()

    def test_milestone_drift_is_nonblocking_advisory(self):
        self.card("T01", "task", "in_progress")
        index = self.read_json("docs/devel/task/index.json")
        index["cards"]["T01"]["milestone"] = "M1-首发"
        index["milestones"] = {"M1-首发": {"status": "completed"}}
        self.write_json("docs/devel/task/index.json", index)
        result = self.run_tool()
        self.assertIn("MILESTONE_STATUS_DRIFT", {f["code"] for f in result["findings"]})
        # list 型里程碑没有状态标记，不产生该诊断。
        index["milestones"] = {"M1-首发": ["T01"]}
        self.write_json("docs/devel/task/index.json", index)
        result = self.run_tool()
        self.assertNotIn("MILESTONE_STATUS_DRIFT", {f["code"] for f in result["findings"]})

    def test_milestone_drift_matches_title_label_and_tasks_list(self):
        # 真实项目形态：里程碑对象带 tasks 成员清单，任务卡 milestone 字段填标题。
        self.card("T10", "task", "in_progress")
        index = self.read_json("docs/devel/task/index.json")
        index["cards"]["T10"]["milestone"] = "M1-v0.1.0-首发里程碑"
        index["milestones"] = {"M1": {"title": "M1-v0.1.0-首发里程碑 (已发版归档)",
                                      "status": "completed", "tasks": ["T01", "T10"]}}
        self.write_json("docs/devel/task/index.json", index)
        result = self.run_tool()
        self.assertIn("MILESTONE_STATUS_DRIFT", {f["code"] for f in result["findings"]})

    def test_milestone_drift_matches_title_without_tasks_list(self):
        # 无 tasks 清单时，任务卡填里程碑标题（含带后缀标题）同样应被识别为成员。
        self.card("T10", "task", "in_progress")
        index = self.read_json("docs/devel/task/index.json")
        index["cards"]["T10"]["milestone"] = "M1-首发"
        index["milestones"] = {"M1": {"title": "M1-首发", "status": "completed"}}
        self.write_json("docs/devel/task/index.json", index)
        result = self.run_tool()
        self.assertIn("MILESTONE_STATUS_DRIFT", {f["code"] for f in result["findings"]})

    def test_milestone_prefix_does_not_cross_match_sibling(self):
        # M1 的完成标记不得误伤 M10 的未完成任务（前缀必须落在整词边界上）。
        self.card("T10", "task", "in_progress")
        index = self.read_json("docs/devel/task/index.json")
        index["cards"]["T10"]["milestone"] = "M10-后续里程碑"
        index["milestones"] = {"M1": {"title": "M1-首发", "status": "completed"},
                               "M10": {"title": "M10-后续里程碑", "status": "pending"}}
        self.write_json("docs/devel/task/index.json", index)
        result = self.run_tool()
        self.assertNotIn("MILESTONE_STATUS_DRIFT", {f["code"] for f in result["findings"]})

    def test_milestone_all_members_completed_is_silent(self):
        # 成员全部完成后不得残留诊断（终态卡按契约补齐 gate 与提交锚点）。
        commit = self.git_commit()
        card = self.card("T10", "task", "completed")
        card.update(sync={"commit": commit}, gate={"exit_code": 0})
        self.save_card(card, "task")
        index = self.read_json("docs/devel/task/index.json")
        index["cards"]["T10"]["milestone"] = "M1-v0.1.0-首发里程碑"
        index["milestones"] = {"M1": {"title": "M1-v0.1.0-首发里程碑",
                                      "status": "completed", "tasks": ["T10"]}}
        self.write_json("docs/devel/task/index.json", index)
        result = self.run_tool()
        self.assertNotIn("MILESTONE_STATUS_DRIFT", {f["code"] for f in result["findings"]})

    def test_batch_record_recovers_after_global_failure_is_fixed(self):
        self.closed_cards("C001", "C002")
        self.run_tool()
        self.write_json("docs/index.json", {"adflow_version": "0.9.0"})
        self.run_tool("--record", expect=4)
        for cid in ("C001", "C002"):
            self.assertEqual(self.read_json("docs/devel/change/%s.json" % cid)["gate"]["exit_code"], 4)
        self.write_json("docs/index.json", {"adflow_version": "1.1.0"})
        result = self.run_tool(expect=4)
        self.assertEqual({f["code"] for f in result["findings"] if f["sev"] != "ADVISORY"}, {"GATE_EXIT_NONZERO"})
        self.run_tool("--record")
        self.run_tool()

    def test_selected_record_rechecks_own_gate_but_not_other_gate(self):
        self.closed_cards("C001", "C002")
        for cid in ("C001", "C002"):
            card = self.read_json("docs/devel/change/%s.json" % cid)
            card["gate"]["exit_code"] = 4
            self.save_card(card)
        result = self.run_tool("--card", "C001", "--record", expect=4)
        self.assertEqual({f["card"] for f in result["findings"] if f["code"] == "GATE_EXIT_NONZERO"},
                         {"C002"})
        self.run_tool("--record")
        self.run_tool()

    def test_record_does_not_ignore_current_evidence_failure(self):
        self.closed_cards("C001")
        card = self.read_json("docs/devel/change/C001.json")
        card["verification"]["user_quote"] = ""
        self.save_card(card)
        result = self.run_tool(expect=4)
        self.assertIn("GATE_CLAIM_CONTRADICTION", {f["code"] for f in result["findings"]})
        result = self.run_tool("--record", expect=4)
        self.assertIn("EVIDENCE_QUOTE", {f["code"] for f in result["findings"]})
        self.assertEqual(self.read_json("docs/devel/change/C001.json")["gate"]["exit_code"], 4)

    def test_status_must_be_valid_for_its_track(self):
        for cid, track, status in (("C001", "change", "closed "),
                                   ("C001", "change", "completed"), ("T01", "task", "closed")):
            with self.subTest(track=track, status=status):
                self.card(cid, track, status)
                result = self.run_tool(expect=4)
                self.assertTrue(any(f["code"] == "STATUS_INVALID" and f["card"] == cid
                                    for f in result["findings"]))

    def test_rejected_status_keeps_its_audit_contract(self):
        card = self.card(status="rejected")
        card["rejections"] = [{"reason": "实测行为未符合契约"}]
        self.save_card(card)
        self.run_tool()

    def test_bad_card_field_types_return_json_findings(self):
        original = self.card()
        for field, value in (("status", {}), ("target", []), ("depends_on", [1]),
                             ("verification", {"checks": [None]}), ("gate", 4)):
            with self.subTest(field=field):
                card = copy.deepcopy(original)
                card[field] = value
                self.write_json("docs/devel/change/C001.json", card)
                result = self.run_tool(expect=4)
                self.assertIn("JSON_TYPE", {f["code"] for f in result["findings"]})

    def test_bad_index_types_return_json_findings(self):
        for data in ([], {"cards": []}, {"cards": {"C001": []}}, {"topics": [None]}):
            with self.subTest(data=data):
                self.write_json("docs/devel/change/index.json", data)
                result = self.run_tool(expect=4)
                self.assertIn("JSON_TYPE", {f["code"] for f in result["findings"]})

    def test_design_doc_alias_cannot_point_to_readme(self):
        card = self.card()
        card["design"] = {"doc": "docs/devel/design/README.md"}
        self.save_card(card)
        result = self.run_tool(expect=4)
        self.assertIn("NO_README_AS_DESIGN_DOC", {f["code"] for f in result["findings"]})

    def test_init_checks_tools_json_and_version_without_requiring_empty_project_design(self):
        self.install_skeleton()
        (self.root / "docs/devel/design/01-core.md").unlink()
        self.run_tool("--mode", "init")
        for rel in ("scripts/adflow_verify.py", "scripts/adflow-verify"):
            original = (self.root / rel).read_bytes()
            (self.root / rel).unlink()
            result = self.run_tool("--mode", "init", expect=4)
            self.assertIn("BASE_FILE_MISSING", {f["code"] for f in result["findings"]})
            (self.root / rel).write_bytes(original)
        self.write("docs/devel/index.json", "{invalid")
        result = self.run_tool("--mode", "init", expect=4)
        self.assertIn("JSON_PARSE", {f["code"] for f in result["findings"]})
        self.write_json("docs/devel/index.json", {})
        self.write_json("docs/index.json", {"adflow_version": "0.9.0"})
        result = self.run_tool("--mode", "init", expect=4)
        self.assertIn("VERSION_DRIFT", {f["code"] for f in result["findings"]})

    def test_init_registered_standards_require_canonical_files(self):
        for rel in ("docs/standards/coding.json", "docs/standards/task-template.json",
                    "docs/standards/change-template.json"):
            with self.subTest(rel=rel):
                self.install_skeleton()
                original = (self.root / rel).read_bytes()
                (self.root / rel).unlink()
                # A stale legacy copy must not mask a broken canonical registration.
                legacy = {"coding.json": "docs/devel/coding-standards.json",
                          "task-template.json": "docs/devel/task/template.json",
                          "change-template.json": "docs/devel/change/template.json"}[Path(rel).name]
                self.write(legacy, original.decode())
                result = self.run_tool("--mode", "init", expect=4)
                self.assertIn(rel, {f["path"] for f in result["findings"]
                                    if f["code"] == "BASE_FILE_MISSING"})
                self.write(rel, original.decode())

    def test_init_legacy_layout_is_read_only_and_preserves_custom_policy(self):
        self.install_skeleton()
        index = self.read_json("docs/index.json")
        del index["standards"]
        self.write_json("docs/index.json", index)
        for current, legacy in (
            ("docs/standards/task-template.json", "docs/devel/task/template.json"),
            ("docs/standards/change-template.json", "docs/devel/change/template.json"),
            ("docs/guide/01-本地部署指南.md", "docs/guide/01-local-deployment.md"),
            ("docs/devel/env/01-环境缓存与依赖清理指南.md",
             "docs/devel/env/01-cache-and-dependency-cleanup.md"),
        ):
            (self.root / current).rename(self.root / legacy)
        (self.root / "docs/standards/coding.json").unlink()
        before = self.files()
        self.run_tool("--mode", "init")
        self.assertEqual(before, self.files())
        rel = "docs/devel/coding-standards.json"
        devel = self.read_json("docs/devel/index.json")
        devel["coding_standards"] = rel
        self.write_json("docs/devel/index.json", devel)
        result = self.run_tool("--mode", "init", expect=4)
        self.assertIn(rel, {f["path"] for f in result["findings"]
                            if f["code"] == "BASE_FILE_MISSING"})
        self.write(rel, '{ "common": ["custom rule"], "languages": {}, "custom": true }\n')
        before = self.files()
        self.run_tool("--mode", "init")
        self.assertEqual(before, self.files())
        # Retained project guides also work after standards are explicitly synchronized.
        for current, legacy in (
            ("docs/standards/task-template.json", "docs/devel/task/template.json"),
            ("docs/standards/change-template.json", "docs/devel/change/template.json"),
            ("docs/standards/coding.json", rel),
        ):
            self.write(current, (self.root / legacy).read_text())
        index["standards"] = {"coding": "docs/standards/coding.json",
                              "task_template": "docs/standards/task-template.json",
                              "change_template": "docs/standards/change-template.json"}
        self.write_json("docs/index.json", index)
        for legacy in ("docs/devel/task/template.json", "docs/devel/change/template.json"):
            (self.root / legacy).unlink()
        self.run_tool("--mode", "init")

    def test_init_standards_routes_and_json_are_validated(self):
        self.install_skeleton()
        for routes in ([], None, {}, {"coding": "../outside.json"}):
            with self.subTest(routes=routes):
                index = self.read_json("docs/index.json")
                index["standards"] = routes
                self.write_json("docs/index.json", index)
                result = self.run_tool("--mode", "init", expect=4)
                self.assertIn("STANDARD_ROUTE", {f["code"] for f in result["findings"]})
        self.install_skeleton()
        for rel in ("docs/standards/coding.json", "docs/devel/coding-standards.json"):
            for invalid, code in (("{invalid", "JSON_PARSE"), ("[]", "JSON_TYPE")):
                with self.subTest(rel=rel, invalid=invalid):
                    self.write(rel, invalid)
                    result = self.run_tool("--mode", "init", expect=4)
                    self.assertIn(code, {f["code"] for f in result["findings"]})
            self.write_json(rel, {"common": ["custom"], "languages": {}, "custom": True})

    def test_init_rejects_missing_version_and_nonobject_json(self):
        self.install_skeleton()
        self.write_json("docs/index.json", {})
        self.write_json("docs/guide/index.json", [])
        result = self.run_tool("--mode", "init", expect=4)
        codes = {f["code"] for f in result["findings"]}
        self.assertIn("VERSION_MISSING", codes)
        self.assertIn("JSON_TYPE", codes)

    def test_installed_wrapper_runs_outside_skill_source(self):
        self.card()
        scripts = self.root / "scripts"
        scripts.mkdir()
        for name in ("adflow_verify.py", "adflow-verify"):
            shutil.copy2(REPO / "scripts" / name, scripts / name)
        shutil.copytree(REPO / "scripts" / "adflow", scripts / "adflow")
        result = subprocess.run([str(scripts / "adflow-verify"), "--json"],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["target"], str(self.root.resolve()))

    def test_legacy_template_forbidden_when_standards_enabled(self):
        self.install_skeleton()
        for legacy in ("docs/devel/change/template.json", "docs/devel/task/template.json"):
            with self.subTest(legacy=legacy):
                self.write(legacy, "{}")
                result = self.run_tool("--mode", "init", expect=4)
                self.assertIn("LEGACY_TEMPLATE_EXISTS", {f["code"] for f in result["findings"]})
                result = self.run_tool(expect=4)
                self.assertIn("LEGACY_TEMPLATE_EXISTS", {f["code"] for f in result["findings"]})
                (self.root / legacy).unlink()

    def codes(self, result):
        return {f["code"] for f in result["findings"]}

    def test_unregistered_archived_non_terminal_card_still_blocks(self):
        # 绕过总账直接放入归档区的未收口卡，不能逃过归档终态门禁。
        rel = "docs/archive/v0.1.0/change/C001.json"
        self.write_json(rel, {"id": "C001", "status": "in_progress"})
        result = self.run_tool(expect=4)
        self.assertIn("ARCHIVE_NON_TERMINAL", self.codes(result))
        self.assertIn("ARCHIVE_UNREGISTERED", self.codes(result))

    def test_unregistered_archived_card_requires_status(self):
        for track, name, card in (("change", "C001", {"id": "C001"}),
                                  ("change", "C002", {}),
                                  ("change", "legacy", {"id": "C003"}),
                                  ("task", "T01", {"id": "T01"})):
            with self.subTest(track=track, name=name):
                rel = "docs/archive/v0.1.0/%s/%s.json" % (track, name)
                self.write_json(rel, card)
                before = self.files()
                result = self.run_tool(expect=4)
                self.assertTrue(any(f["code"] == "JSON_TYPE" and f["path"] == rel
                                    and "status" in f["msg"] for f in result["findings"]))
                self.assertEqual(before, self.files())
                (self.root / rel).unlink()

    def test_unregistered_archived_terminal_card_is_advisory_only(self):
        self.write_json("docs/archive/v0.1.0/task/T01.json", {"id": "T01", "status": "completed"})
        # 批次总账快照与非卡片资料不按卡片检查。
        self.write_json("docs/archive/v0.1.0/task/index.json", {"tasks": {}})
        self.write_json("docs/archive/v0.1.0/task/coverage.json", {"id": "coverage", "lines": 91})
        self.write_json("docs/archive/v0.1.0/task/other.json", {"id": "T0111", "lines": 91})
        self.write("docs/archive/v0.1.0/task/broken.json", "{not json")
        result = self.run_tool()
        self.assertEqual([f["path"] for f in result["findings"] if f["code"] == "ARCHIVE_UNREGISTERED"],
                         ["docs/archive/v0.1.0/task/T01.json"])

    def test_routed_archived_card_is_not_reported_twice(self):
        rel = "docs/archive/v0.1.0/task/T01.json"
        self.write_json(rel, {"id": "T01", "status": "pending"})
        self.write_json("docs/devel/task/index.json", {"tasks": {"T01": {"status": "pending", "file": rel}}})
        result = self.run_tool(expect=4)
        # 旧布局由现行总账路由归档卡：终态违规只报一次，另有一条聚合的瘦身提示。
        self.assertEqual([f["code"] for f in result["findings"]],
                         ["ARCHIVE_NON_TERMINAL", "LEDGER_ARCHIVED_ENTRIES"])

    def archived(self, batch, cid, track="change", status=None, **fields):
        """在归档批次中放入一张冻结卡，返回其批次总账登记条目。"""
        status = status or ("closed" if track == "change" else "completed")
        rel = "docs/archive/%s/%s/%s.json" % (batch, track, cid)
        self.write_json(rel, dict({"id": cid, "status": status}, **fields))
        return dict({"status": status, "file": rel}, **fields)

    def manifest(self, batch, cards=None, tasks=None, topics=None):
        self.write_json("docs/archive/%s/index.json" % batch, {
            "$schema": "adflow-archive-batch-v1", "release": batch, "archived_at": "2026-10-01",
            "cards": cards or {}, "tasks": tasks or {}, "topics": topics or {}})

    def test_batch_manifest_routes_archived_cards_like_the_live_ledger(self):
        self.manifest("v0.1.0", cards={"C001": self.archived("v0.1.0", "C001")},
                      tasks={"T01": self.archived("v0.1.0", "T01", "task")},
                      topics={"Core": {"changes": ["C001"], "tasks": ["T01"]}})
        successor = self.card("T02", "task", "in_progress")
        successor["depends_on"] = ["T01"]
        self.save_card(successor, "task")
        before = self.files()
        result = self.run_tool()
        # 冻结路由参与依赖判定，归档卡不再被视为未登记，现行总账也无需瘦身提示。
        self.assertEqual(self.codes(result) & {"DEP_DANGLING", "DEP_NOT_READY", "ARCHIVE_UNREGISTERED",
                                               "LEDGER_ARCHIVED_ENTRIES"}, set())
        self.assertEqual(before, self.files())

    def test_batch_manifest_keeps_routing_hard_checks(self):
        cases = {
            "INDEX_FILE_INVALID": lambda: {"C001": dict(self.archived("v0.0.9", "C001"))},
            "INDEX_FILE_DEAD": lambda: {"C001": {"status": "closed",
                                                 "file": "docs/archive/v0.1.0/change/C001.json"}},
            "INDEX_ID_DRIFT": lambda: {"C002": self.archived("v0.1.0", "C001")},
            "INDEX_STATUS_DRIFT": lambda: {"C001": dict(self.archived("v0.1.0", "C001"), status="pending")},
            "ARCHIVE_NON_TERMINAL": lambda: {"C001": self.archived("v0.1.0", "C001", status="verified")},
            "ID_DUPLICATE": lambda: (self.card(), {"C001": self.archived("v0.1.0", "C001")})[1],
        }
        for code, cards in cases.items():
            with self.subTest(code=code):
                shutil.rmtree(self.root / "docs/archive", ignore_errors=True)
                self.write_json("docs/devel/change/index.json", {"cards": {}})
                for stale in (self.root / "docs/devel/change").glob("C*.json"):
                    stale.unlink()
                self.manifest("v0.1.0", cards=cards())
                self.assertIn(code, self.codes(self.run_tool(expect=4)))
        # 条目只能指向本批次的对应轨道。
        shutil.rmtree(self.root / "docs/archive")
        self.manifest("v0.1.0", tasks={"C001": self.archived("v0.1.0", "C001")})
        self.assertIn("INDEX_FILE_INVALID", self.codes(self.run_tool(expect=4)))
        for bad in ({"cards": []}, {"topics": {"Core": {"changes": "C001"}}}, {"topics": []}):
            with self.subTest(bad=bad):
                self.write_json("docs/archive/v0.1.0/index.json",
                                dict({"$schema": "adflow-archive-batch-v1"}, **bad))
                self.assertIn("JSON_TYPE", self.codes(self.run_tool(expect=4)))
        self.write("docs/archive/v0.1.0/index.json", '{"$schema": "adflow-archive-batch-v1", ')
        self.assertIn("JSON_PARSE", self.codes(self.run_tool(expect=4)))

    def test_unmarked_batch_root_files_are_not_parsed_as_manifests(self):
        # 项目自建的批次快照或无关资料不按清单解析，也不新增阻断。
        self.archived("v0.1.0", "C001")
        for text in ('{"kind": "project-snapshot", "cards": ["C001"]}', "{not json"):
            with self.subTest(text=text):
                self.write("docs/archive/v0.1.0/index.json", text)
                result = self.run_tool()
                self.assertEqual(self.codes(result), {"ARCHIVE_UNREGISTERED"})

    def test_legacy_ledger_layout_compacts_into_batch_manifest(self):
        legacy = {cid: self.archived("v0.1.0", cid, topic="Core") for cid in ("C001", "C002")}
        self.card("C003")
        index = self.read_json("docs/devel/change/index.json")
        index["cards"].update(legacy)
        index["topics"] = {"Core": {"design_doc": "docs/devel/design/01-core.md",
                                    "changes": ["C001", "C002", "C003"]}}
        self.write_json("docs/devel/change/index.json", index)
        before = self.run_tool()
        notes = [f for f in before["findings"] if f["code"] == "LEDGER_ARCHIVED_ENTRIES"]
        self.assertEqual([(f["path"], f["sev"]) for f in notes],
                         [("docs/devel/change/index.json", "ADVISORY")])
        self.assertIn("2 张归档卡、2 处主题引用归档卡", notes[0]["msg"])
        # 过渡期两处同时登记同一路径，不算撞号。
        self.manifest("v0.1.0", cards=legacy, topics={"Core": {"changes": ["C001", "C002"]}})
        self.assertNotIn("ID_DUPLICATE", self.codes(self.run_tool()))
        # 瘦身完成：现行总账只留活跃卡，其余发现、下一卡号与主题历史均不变。
        for cid in legacy:
            del index["cards"][cid]
        index["topics"]["Core"]["changes"] = ["C003"]
        self.write_json("docs/devel/change/index.json", index)
        after = self.run_tool()
        strip = lambda r: [f for f in r["findings"] if f["code"] != "LEDGER_ARCHIVED_ENTRIES"]
        self.assertEqual(strip(before), strip(after))
        self.assertNotIn("LEDGER_ARCHIVED_ENTRIES", self.codes(after))
        self.assertEqual(self.run_tool("--next-id", "change")["next_id"], "C004")
        self.assertEqual([c["id"] for c in self.run_tool("--topic", "Core")["topic"]["cards"]],
                         ["C001", "C002", "C003"])

    def test_next_id_spans_live_ledger_batches_and_archive_files(self):
        self.assertEqual(self.run_tool("--next-id", "change")["next_id"], "C001")
        self.assertEqual(self.run_tool("--next-id", "task")["next_id"], "T01")
        self.card("C002")
        self.manifest("v0.1.0", cards={"C007": self.archived("v0.1.0", "C007")},
                      tasks={"T09": self.archived("v0.1.0", "T09", "task")})
        self.assertEqual(self.run_tool("--next-id", "change")["next_id"], "C008")
        # 未登记的归档文件与失效登记同样占用卡号。
        self.archived("v0.0.9", "C011")
        self.assertEqual(self.run_tool("--next-id", "change")["next_id"], "C012")
        index = self.read_json("docs/devel/change/index.json")
        index["cards"]["C020"] = {"status": "pending", "file": "docs/devel/change/C020.json"}
        self.write_json("docs/devel/change/index.json", index)
        before = self.files()
        self.assertEqual(self.run_tool("--next-id", "change", expect=4)["next_id"], "C021")
        self.assertEqual(self.run_tool("--next-id", "task", expect=4)["next_id"], "T10")
        self.assertEqual(before, self.files())
        # 文本模式只输出卡号，非零复核另在 stderr 提示。
        result = subprocess.run([sys.executable, str(TOOL), str(self.root), "--next-id", "change"],
                                capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stdout), (4, "C021\n"))
        self.assertIn("Exit 4", result.stderr)
        # 非 git 目录只统计当前工作区。
        basis = self.run_tool("--next-id", "change", expect=4)["next_id_basis"]
        self.assertEqual(basis, {"max": "C020", "found_in": ["当前工作区"],
                                 "scanned": {"branches": 0, "worktrees": 0}})

    def git(self, *args, cwd=None):
        return subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                               *args], cwd=cwd or self.root, check=True, capture_output=True,
                              text=True).stdout

    def closed_with_commit(self, commit, cid="C001"):
        card = self.card(cid, status="closed")
        card.update(sync={"commit": commit}, gate={"exit_code": 0})
        self.save_card(card)
        self.write("CHANGELOG.md", cid)

    def test_shallow_clone_reports_commit_as_unverified(self):
        # 真实浅克隆：HEAD 只保留证据提交，sync.commit 指向的父提交对象不可见。
        self.git("init", "-q")
        self.card("C001")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        base = self.git("rev-parse", "HEAD").strip()
        self.closed_with_commit(base)
        self.git("add", "-A")
        self.git("commit", "-qm", "evidence")
        clone = Path(self.tmp.name) / "clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1",
                        "file://" + str(self.root), str(clone)],
                       check=True, capture_output=True)
        self.assertEqual(self.git("rev-parse", "--is-shallow-repository", cwd=clone).strip(), "true")
        self.root = clone
        data = self.run_tool(expect=6)
        codes = [f["code"] for f in data["findings"]]
        self.assertIn("COMMIT_SHALLOW_UNVERIFIED", codes)
        self.assertNotIn("COMMIT_NOT_ANCESTOR", codes)

    def test_missing_commit_object_in_full_repo_is_hard(self):
        self.git("init", "-q")
        self.card("C001")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        self.closed_with_commit("0123456789abcdef0123456789abcdef01234567")
        data = self.run_tool(expect=4)
        codes = [f["code"] for f in data["findings"]]
        self.assertIn("COMMIT_NOT_ANCESTOR", codes)
        self.assertNotIn("COMMIT_SHALLOW_UNVERIFIED", codes)
        message = [f["msg"] for f in data["findings"] if f["code"] == "COMMIT_NOT_ANCESTOR"][0]
        self.assertIn("无法解析", message)

    def test_existing_commit_outside_history_is_hard(self):
        self.git("init", "-q")
        self.card("C001")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        main = self.git("rev-parse", "--abbrev-ref", "HEAD").strip()
        self.git("checkout", "-q", "--orphan", "side")
        self.git("commit", "-qm", "side")
        side = self.git("rev-parse", "HEAD").strip()
        self.git("checkout", "-q", main)
        self.closed_with_commit(side)
        data = self.run_tool(expect=4)
        codes = [f["code"] for f in data["findings"]]
        self.assertIn("COMMIT_NOT_ANCESTOR", codes)
        self.assertNotIn("COMMIT_SHALLOW_UNVERIFIED", codes)
        message = [f["msg"] for f in data["findings"] if f["code"] == "COMMIT_NOT_ANCESTOR"][0]
        self.assertIn("非 HEAD 祖先", message)

    def test_next_id_sees_other_branches_worktrees_and_remotes(self):
        self.git("init", "-q")
        self.card("C001")
        self.git("add", "-A")
        self.git("commit", "-qm", "base")
        # 另一条本地分支已提交的卡片：切回主线后工作区里看不到它，但仍占号。
        self.git("checkout", "-qb", "feat")
        self.card("C005")
        self.git("add", "-A")
        self.git("commit", "-qm", "feat C005")
        self.git("checkout", "-q", "-")
        result = self.run_tool("--next-id", "change")
        self.assertEqual((result["next_id"], result["next_id_basis"]["found_in"]),
                         ("C006", ["refs/heads/feat"]))
        # 远端跟踪分支（他人已推送、本机已 fetch）同样占号。
        self.git("checkout", "-qb", "peer")
        self.card("C012")
        self.git("add", "-A")
        self.git("commit", "-qm", "peer C012")
        self.git("update-ref", "refs/remotes/origin/peer", "HEAD")
        self.git("checkout", "-q", "-")
        self.git("branch", "-qD", "peer")
        result = self.run_tool("--next-id", "change")
        self.assertEqual((result["next_id"], result["next_id_basis"]["found_in"]),
                         ("C013", ["refs/remotes/origin/peer"]))
        # 其他工作树中尚未提交的卡片也占号。
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        tree = Path(other.name).resolve() / "wt"
        self.git("worktree", "add", "-q", str(tree), "-b", "wt")
        self.addCleanup(self.git, "worktree", "remove", "--force", str(tree))
        (tree / "docs/devel/change/C020.json").write_text('{"id": "C020", "status": "pending"}', encoding="utf-8")
        before = {k: v for k, v in self.files().items() if not k.startswith(".git")}
        result = self.run_tool("--next-id", "change")
        self.assertEqual(result["next_id"], "C021")
        self.assertEqual(result["next_id_basis"]["found_in"], ["工作树 %s" % tree])
        self.assertEqual(result["next_id_basis"]["scanned"], {"branches": 2, "worktrees": 1})
        self.assertEqual(before, {k: v for k, v in self.files().items() if not k.startswith(".git")})
        # 文本模式仍只输出卡号，出处另在 stderr 说明。
        text = subprocess.run([sys.executable, str(TOOL), str(self.root), "--next-id", "change"],
                              capture_output=True, text=True)
        self.assertEqual((text.returncode, text.stdout), (0, "C021\n"))
        self.assertIn("最大卡号 C020 位于 工作树", text.stderr)

    def test_duplicate_ledger_keys_block(self):
        self.card("C001")
        entry = '"C001": {"status": "pending", "file": "docs/devel/change/C001.json"}'
        # 合并冲突保留两侧登记：JSON 重名键会被静默折叠成一条。
        self.write("docs/devel/change/index.json", '{"updated_at": "a", "updated_at": "b", "cards": {%s, %s}}'
                   % (entry, entry))
        result = self.run_tool("--card", "C001", "--record", expect=4)
        notes = [f for f in result["findings"] if f["code"] == "LEDGER_DUPLICATE_KEY"]
        self.assertEqual([(f["card"], f["path"], f["sev"]) for f in notes],
                         [("C001", "docs/devel/change/index.json", "ERROR")])
        self.assertIn("登记了 2 次", notes[0]["msg"])
        self.assertNotIn("ID_DUPLICATE", self.codes(result))
        self.assertEqual(self.read_json("docs/devel/change/C001.json")["gate"]["exit_code"], 4)
        archived = self.archived("v0.1.0", "C009")
        self.write("docs/archive/v0.1.0/index.json",
                   '{"$schema": "adflow-archive-batch-v1", "cards": {"C009": %s, "C009": %s}}'
                   % (json.dumps(archived), json.dumps(archived)))
        self.assertIn(("C009", "docs/archive/v0.1.0/index.json"),
                      {(f["card"], f["path"]) for f in self.run_tool(expect=4)["findings"]
                       if f["code"] == "LEDGER_DUPLICATE_KEY"})

    def test_unregistered_archived_collisions_block_and_do_not_resolve_dependencies(self):
        self.card("C002")
        self.archived("v0.1.0", "C002")
        result = self.run_tool(expect=4)
        self.assertEqual([(f["path"], f["sev"]) for f in result["findings"] if f["code"] == "ARCHIVE_ID_COLLISION"],
                         [("docs/archive/v0.1.0/change/C002.json", "ERROR")])
        self.assertIn("ARCHIVE_UNREGISTERED", self.codes(result))
        # 两个批次各有一份未登记的同号卡。
        (self.root / "docs/devel/change/C002.json").unlink()
        self.write_json("docs/devel/change/index.json", {"cards": {}})
        self.archived("v0.2.0", "C002")
        self.assertEqual([f["path"] for f in self.run_tool(expect=4)["findings"] if f["code"] == "ARCHIVE_ID_COLLISION"],
                         ["docs/archive/v0.2.0/change/C002.json"])
        # 未登记的归档前置卡仍不可作为依赖，DEP_DANGLING 照常阻断。
        self.archived("v0.1.0", "T01", "task")
        successor = self.card("T02", "task", "in_progress")
        successor["depends_on"] = ["T01"]
        self.save_card(successor, "task")
        self.assertIn("DEP_DANGLING", self.codes(self.run_tool(expect=4)))

    def test_topic_history_spans_live_ledger_and_batches(self):
        self.manifest("v0.1.0", cards={"C001": self.archived("v0.1.0", "C001", title="旧修复", version="v0.1.0")},
                      tasks={"T01": self.archived("v0.1.0", "T01", "task")},
                      topics={"Core": {"changes": ["C001"], "tasks": ["T01"]}})
        self.card("C002")  # 只声明 design_topic、尚未登记主题清单的活跃卡也应出现
        other = self.card("C003")
        other["target"]["design_topic"] = None
        self.save_card(other)
        index = self.read_json("docs/devel/change/index.json")
        index["topics"] = {"Core": {"design_doc": "docs/devel/design/01-core.md", "changes": ["C009"]}}
        self.write_json("docs/devel/change/index.json", index)
        topic = self.run_tool("--topic", "Core")["topic"]
        self.assertEqual(topic["design_docs"], ["docs/devel/design/01-core.md"])
        self.assertEqual([(c["id"], c["status"], c["file"]) for c in topic["cards"]], [
            ("C001", "closed", "docs/archive/v0.1.0/change/C001.json"),
            ("C002", "pending", "docs/devel/change/C002.json"),
            ("C009", None, None),
            ("T01", "completed", "docs/archive/v0.1.0/task/T01.json")])
        result = subprocess.run([sys.executable, str(TOOL), str(self.root), "--topic", "Core"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("### 主题 Core · docs/devel/design/01-core.md\n"))
        self.assertIn("| C001 | closed | v0.1.0 | 旧修复 | docs/archive/v0.1.0/change/C001.json |", result.stdout)
        self.assertIn("| C009 | 缺失 | — | — | — |", result.stdout)
        self.assertIn("TOPIC_EMPTY", self.codes(self.run_tool("--topic", "Missing")))

    def test_topic_scope_active(self):
        # T01：active 只返回现行卡池登记；旧总账里的归档登记与归档实体都不出现。
        self.card("C001", status="pending")
        self.card("C002", status="closed")
        self.card("T01", "task", "in_progress")
        legacy = self.archived("v0.1.0", "C003", title="旧卡", version="v0.1.0")
        change = self.read_json("docs/devel/change/index.json")
        change["topics"] = {"Core": {"design_doc": "docs/devel/design/01-core.md",
                                     "changes": ["C001", "C002", "C003"]}}
        change["cards"]["C003"] = legacy
        self.write_json("docs/devel/change/index.json", change)
        task = self.read_json("docs/devel/task/index.json")
        task["topics"] = {"Core": {"design_doc": "docs/devel/design/01-core.md",
                                   "tasks": ["T01"]}}
        self.write_json("docs/devel/task/index.json", task)
        data = self.run_tool("--topic", "Core", "--scope", "active")
        topic = data["topic"]
        self.assertEqual(topic["scope"], "active")
        self.assertEqual([(c["id"], c["status"], c["file"]) for c in topic["cards"]], [
            ("C001", "pending", "docs/devel/change/C001.json"),
            ("C002", "closed", "docs/devel/change/C002.json"),
            ("T01", "in_progress", "docs/devel/task/T01.json")])
        self.assertEqual(data["summary"]["codes"], {})

    def test_topic_scope_active_skips_archive_io(self):
        # T01：归档清单损坏、归档目录不可读时 active 仍成功；且不调用全量采集/归档扫描。
        self.card("C001", status="pending")
        change = self.read_json("docs/devel/change/index.json")
        change["topics"] = {"Core": {"design_doc": "docs/devel/design/01-core.md",
                                     "changes": ["C001"]}}
        self.write_json("docs/devel/change/index.json", change)
        self.write("docs/archive/v0.1.0/index.json", "{broken")
        self.write("docs/archive/v0.1.0/change/C099.json", "{broken")
        self.run_tool("--topic", "Core", "--scope", "active")

        sys.path.insert(0, str(REPO / "scripts"))
        import adflow_verify as av
        from adflow import audit as av_audit, core as av_core, query as av_query
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest import mock
        with mock.patch.object(av_audit, "collect_cards", side_effect=AssertionError("full collection")), \
                mock.patch.object(av_core, "batch_manifests", side_effect=AssertionError("archive scan")), \
                mock.patch.object(av_query, "batch_manifests", side_effect=AssertionError("archive scan")), \
                mock.patch.object(av_audit, "scan_archive", side_effect=AssertionError("archive scan")):
            with redirect_stdout(StringIO()):
                code = av.main([str(self.root), "--topic", "Core", "--scope", "active", "--json"])
        self.assertEqual(code, 0)

        archive = self.root / "docs/archive"
        os.chmod(str(archive), 0o000)
        try:
            self.run_tool("--topic", "Core", "--scope", "active")
        finally:
            os.chmod(str(archive), 0o755)

    def test_topic_scope_history(self):
        # T02：history 合并批次总账与旧布局登记，排除活跃卡和非 schema 快照。
        self.card("C001", status="pending")
        self.manifest("v0.1.0",
                      cards={"C003": self.archived("v0.1.0", "C003", title="旧三", version="v0.1.0"),
                             "C010": self.archived("v0.1.0", "C010", title="旧十", version="v0.1.0")},
                      topics={"Core": {"design_doc": "docs/devel/design/01-core.md",
                                       "changes": ["C003", "C010"]}})
        self.manifest("v0.2.0",
                      cards={"C020": self.archived("v0.2.0", "C020", title="旧二十", version="v0.2.0")},
                      topics={"Core": {"changes": ["C020"]}})
        self.write_json("docs/archive/v0.2.0/change/C030.json", {"id": "C030", "status": "closed"})
        change = self.read_json("docs/devel/change/index.json")
        change["topics"] = {"Core": {"design_doc": "docs/devel/design/01-core.md",
                                     "changes": ["C001", "C030"]}}
        change["cards"]["C030"] = {"status": "closed",
                                   "file": "docs/archive/v0.2.0/change/C030.json"}
        self.write_json("docs/devel/change/index.json", change)
        self.write_json("docs/archive/self/index.json",
                        {"topics": {"Core": {"changes": ["C099"]}},
                         "cards": {"C099": {"file": "docs/archive/self/change/C099.json"}}})
        # 归档卡正文损坏不影响列表：history 只读总账。
        self.write("docs/archive/v0.1.0/change/C010.json", "{broken")

        data = self.run_tool("--topic", "Core", "--scope", "history")
        topic = data["topic"]
        self.assertEqual(topic["scope"], "history")
        self.assertEqual([(c["id"], c["batch"], c["version"]) for c in topic["cards"]], [
            ("C003", "v0.1.0", "v0.1.0"),
            ("C010", "v0.1.0", "v0.1.0"),
            ("C020", "v0.2.0", "v0.2.0"),
            ("C030", "v0.2.0", None)])
        self.assertEqual(data["summary"]["codes"], {})

    def test_topic_scope_history_uses_only_ledgers(self):
        # T02：列表不得打开归档卡正文；拦截归档卡 load_json 后查询仍成功。
        self.manifest("v0.1.0",
                      cards={"C003": self.archived("v0.1.0", "C003", title="旧三", version="v0.1.0")},
                      topics={"Core": {"changes": ["C003"]}})
        self.write("docs/archive/v0.1.0/change/C003.json", "{broken")
        sys.path.insert(0, str(REPO / "scripts"))
        import adflow_verify as av
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest import mock
        original = av.Ctx.load_json

        def guarded(ctx, rel):
            if re.match(r"docs/archive/[^/]+/(change|task)/[^/]+\.json$", rel):
                raise AssertionError("archived card body read: " + rel)
            return original(ctx, rel)

        with mock.patch.object(av.Ctx, "load_json", guarded):
            with redirect_stdout(StringIO()) as out:
                code = av.main([str(self.root), "--topic", "Core", "--scope", "history", "--json"])
        self.assertEqual(code, 0)
        self.assertIn("C003", out.getvalue())

    def test_topic_scope_history_dedupes_and_reports_conflict(self):
        # 同号同路径只出现一次；同号异路径显式冲突，不能部分结果冒充完整。
        entry = self.archived("v0.1.0", "C003", title="旧三")
        self.manifest("v0.1.0", cards={"C003": entry},
                      topics={"Core": {"changes": ["C003"]}})
        change = self.read_json("docs/devel/change/index.json")
        change["topics"] = {"Core": {"changes": ["C003"]}}
        change["cards"]["C003"] = dict(entry)  # 与批次总账同路径
        self.write_json("docs/devel/change/index.json", change)
        data = self.run_tool("--topic", "Core", "--scope", "history")
        self.assertEqual([c["id"] for c in data["topic"]["cards"]], ["C003"])

        self.write_json("docs/archive/v0.1.0/change/C004.json", {"id": "C004", "status": "closed"})
        change["cards"]["C003"] = {"status": "closed",
                                   "file": "docs/archive/v0.1.0/change/C004.json"}
        self.write_json("docs/devel/change/index.json", change)
        data = self.run_tool("--topic", "Core", "--scope", "history", expect=4)
        self.assertIn("ID_DUPLICATE", self.codes(data))

    def test_topic_scope_history_reports_broken_manifest_and_invalid_path(self):
        self.write_json("docs/archive/v0.1.0/index.json",
                        {"$schema": "adflow-archive-batch-v1", "release": "v0.1.0",
                         "cards": {}, "tasks": {}, "topics": {}})
        self.write("docs/archive/v0.1.0/index.json", '{"$schema": "adflow-archive-batch-v1", bad')
        data = self.run_tool("--topic", "Core", "--scope", "history", expect=4)
        self.assertIn("JSON_PARSE", self.codes(data))

        self.write_json("docs/archive/v0.1.0/index.json",
                        {"$schema": "adflow-archive-batch-v1", "release": "v0.1.0",
                         "cards": {"C003": {"status": "closed",
                                            "file": "/absolute/docs/archive/v0.1.0/change/C003.json"}},
                         "tasks": {}, "topics": {"Core": {"changes": ["C003"]}}})
        data = self.run_tool("--topic", "Core", "--scope", "history", expect=4)
        self.assertIn("INDEX_FILE_INVALID", self.codes(data))

    def test_topic_scope_active_reports_missing_or_broken_ledger(self):
        change = self.read_json("docs/devel/change/index.json")
        change["topics"] = {"Core": {"changes": ["C001"]}}
        self.write_json("docs/devel/change/index.json", change)
        (self.root / "docs/devel/task/index.json").unlink()
        data = self.run_tool("--topic", "Core", "--scope", "active", expect=4)
        self.assertIn("INDEX_MISSING", self.codes(data))

        self.write_json("docs/devel/task/index.json", {"tasks": {}, "topics": {}})
        self.write("docs/devel/change/index.json", "{broken")
        data = self.run_tool("--topic", "Core", "--scope", "active", expect=4)
        self.assertIn("JSON_PARSE", self.codes(data))

    def test_scope_argument_rules(self):
        self.card("C001")
        for args in (("--scope", "active"),
                     ("--topic", "Core", "--scope", "bogus"),
                     ("--topic", "Core", "--scope", "active", "--card", "C001"),
                     ("--topic", "Core", "--scope", "active", "--warn-only"),
                     ("--topic", "Core", "--scope", "active", "--next-id", "change"),
                     ("--topic", "Core", "--scope", "active", "--mode", "init")):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, str(TOOL), str(self.root), *args],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_query_argument_rules(self):
        self.card()
        before = self.files()
        for args in (("--next-id", "change", "--topic", "Core"), ("--next-id", "change", "--card", "C001"),
                     ("--topic", "Core", "--record"), ("--topic", "Core", "--release", "v0.1.0"),
                     ("--next-id", "change", "--mode", "init"), ("--next-id", "task", "--warn-only"),
                     ("--card", "C001", "--receipt", "--topic", "Core"),
                     ("--topic", "bad-name"), ("--topic", ""), ("--next-id", "other")):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, str(TOOL), str(self.root), *args],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(before, self.files())

    def test_changelog_link_ignores_template_comment_and_longer_ids(self):
        self.closed_cards("C001")
        self.write("CHANGELOG.md", (REPO / "templates/docs/changelog.md.tpl").read_text(encoding="utf-8"))
        result = self.run_tool(expect=6)
        self.assertIn("CHANGELOG_LINK_MISSING", self.codes(result))
        self.write("CHANGELOG.md", "- C0011 unrelated\n")
        self.run_tool(expect=6)
        self.write("CHANGELOG.md", "- [C001](docs/devel/change/C001.json)：修复日K\n")
        self.run_tool()

    def test_zero_sediment_detects_card_ids_next_to_cjk_text(self):
        self.card()
        self.write("docs/devel/todo/now.md", "| B1 | 行情 | 修复C001问题 | 2026-10-01 | 建卡 |\n")
        result = self.run_tool(expect=4)
        self.assertIn("ZERO_SEDIMENT_VIOLATION", self.codes(result))
        self.write("docs/devel/todo/now.md", "| B1 | 行情 | 时区 UTC0012 偏移 | 2026-10-01 | 待定 |\n")
        self.run_tool()

    def test_release_preflight_blocks_non_terminal_batch_cards(self):
        card = self.card(status="verified")
        card["version"] = "v0.1.0"
        self.save_card(card)
        later = self.card("C002")
        later["version"] = "v0.2.0"
        self.save_card(later)
        before = self.files()
        self.run_tool()
        for release in ("v0.1.0", "0.1.0"):
            with self.subTest(release=release):
                result = self.run_tool("--release", release, expect=4)
                self.assertEqual({f["card"] for f in result["findings"]
                                  if f["code"] == "RELEASE_NOT_TERMINAL"}, {"C001"})
                self.assertEqual(result["release"], release)
        self.run_tool("--release", "v0.2.0", expect=4)
        self.assertEqual(before, self.files())

    def test_release_scope_falls_back_to_index_and_flags_unknown_batches(self):
        self.card()
        self.card("T01", "task", "in_progress")
        index = self.read_json("docs/devel/change/index.json")
        index["cards"]["C001"]["version"] = "v0.1.0"
        self.write_json("docs/devel/change/index.json", index)
        result = self.run_tool("--release", "v0.1.0", expect=4)
        self.assertIn("RELEASE_NOT_TERMINAL", self.codes(result))
        self.assertEqual({f["card"] for f in result["findings"]
                          if f["code"] == "RELEASE_SCOPE_UNKNOWN"}, {"T01"})

    def test_release_preflight_passes_terminal_batch(self):
        self.closed_cards("C001")
        card = self.read_json("docs/devel/change/C001.json")
        card["version"] = "v0.1.0"
        self.save_card(card)
        result = self.run_tool("--release", "v0.1.0")
        self.assertNotIn("RELEASE_BATCH_EMPTY", self.codes(result))
        result = self.run_tool("--release", "v9.9.9")
        self.assertIn("RELEASE_BATCH_EMPTY", self.codes(result))

    def test_release_flags_terminal_cards_stranded_by_earlier_batches(self):
        self.closed_cards("C001", "C002", "C003", "C004", "C005")
        for cid, version in (("C001", "0.16.1"), ("C002", "0.17.0"), ("C003", "0.12.0+"),
                             ("C004", "v0.17"), ("C005", "")):
            card = self.read_json("docs/devel/change/%s.json" % cid)
            card["version"] = version
            self.save_card(card)
        later = self.card("C006", status="in_progress")
        later["version"] = "0.16.1"
        self.save_card(later)
        result = self.run_tool("--release", "v0.17.0")
        # 只提示早于本次发布的终态卡；同一批次的不同写法、无批次卡与未收口卡不在此列。
        self.assertEqual({f["card"] for f in result["findings"] if f["code"] == "RELEASE_STRANDED"},
                         {"C001", "C003"})
        self.assertEqual({f["sev"] for f in result["findings"] if f["code"] == "RELEASE_STRANDED"},
                         {"ADVISORY"})
        self.assertNotIn("RELEASE_STRANDED", self.codes(self.run_tool()))

    def test_release_is_read_only_preflight(self):
        self.card()
        before = self.files()
        for args in (("--release", "v0.1.0", "--record"), ("--release", "v0.1.0", "--card", "C001"),
                     ("--release", "v", ), ("--mode", "init", "--release", "v0.1.0")):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, str(TOOL), str(self.root), *args],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(before, self.files())

    def test_in_progress_task_with_unfinished_dependency_is_advisory(self):
        self.card("T01", "task")
        card = self.card("T02", "task", "in_progress")
        card["depends_on"] = ["T01"]
        self.save_card(card, "task")
        result = self.run_tool()
        self.assertIn("DEP_NOT_READY", self.codes(result))

    def test_conflicting_initialization_tags_are_advisory(self):
        self.write("AGENTS.md", "<!-- @ad-flow: initialized v1.1.0 -->\n\n<!-- @ad-flow: initialized v1.0.0 -->")
        result = self.run_tool()
        self.assertIn("TAG_DUPLICATE", self.codes(result))

    def test_init_detects_stale_verifier_copy(self):
        self.install_skeleton()
        self.run_tool("--mode", "init")
        tool = self.root / "scripts/adflow_verify.py"
        tool.write_text(tool.read_text(encoding="utf-8").replace(
            'VERSION = "%s"' % VERSION, 'VERSION = "1.2.0"'), encoding="utf-8")
        result = self.run_tool("--mode", "init", expect=4)
        self.assertIn("TOOL_VERSION_DRIFT", self.codes(result))

    def test_init_reports_unrendered_placeholders_as_advisory(self):
        self.install_skeleton()
        result = self.run_tool("--mode", "init")
        flagged = {f["path"] for f in result["findings"] if f["code"] == "PLACEHOLDER_UNRENDERED"}
        self.assertIn("docs/index.json", flagged)
        self.assertIn("AGENTS.md", flagged)
        self.assertIn("docs/devel/design/README.md", flagged)
        # 渲染文首元数据与 JSON 元数据后诊断消失；正文中的格式示例保留占位符。
        for rel in [p for p in self.files() if p.endswith(".md")]:
            lines = (self.root / rel).read_text(encoding="utf-8").splitlines()
            head = [l.replace("MyProject", "Demo").replace("YYYY-MM-DD", "2026-10-19") for l in lines[:6]]
            self.write(rel, "\n".join(head + lines[6:]))
        for rel in ("docs/index.json", "docs/devel/index.json", "docs/guide/index.json",
                    "docs/devel/change/index.json", "docs/devel/task/index.json"):
            data = self.read_json(rel)
            data.update({k: "Demo" if k == "project" else "2026-10-19" for k in
                         ("project", "created", "last_change", "updated_at") if k in data})
            self.write_json(rel, data)
        result = self.run_tool("--mode", "init")
        self.assertNotIn("PLACEHOLDER_UNRENDERED", self.codes(result))
        self.assertIn("YYYY-MM-DD", (self.root / "docs/README.md").read_text(encoding="utf-8"))

    def test_init_placeholder_check_handles_nonstring_metadata(self):
        self.install_skeleton()
        for rel, field, value in (("docs/index.json", "project", {"name": "Demo"}),
                                  ("docs/devel/index.json", "created", []),
                                  ("docs/guide/index.json", "last_change", {}),
                                  ("docs/devel/change/index.json", "updated_at", []),
                                  ("docs/devel/task/index.json", "updated_at", {})):
            with self.subTest(rel=rel, field=field):
                original = self.read_json(rel)
                data = copy.deepcopy(original)
                data[field] = value
                self.write_json(rel, data)
                before = self.files()
                try:
                    self.run_tool("--mode", "init")
                    self.assertEqual(before, self.files())
                finally:
                    self.write_json(rel, original)

    def receipt(self, cid, expect=0):
        result = self.run_tool("--card", cid, "--receipt", expect=expect)
        return result["receipt"]

    def test_record_keeps_from_status_for_receipt_transition(self):
        self.card()
        self.run_tool("--card", "C001", "--to", "verified", "--record")
        gate = self.read_json("docs/devel/change/C001.json")["gate"]
        self.assertEqual((gate["from_status"], gate["target_status"]), ("pending", "verified"))

    def test_receipt_fixed_layout_for_closed_change(self):
        commit = self.git_commit()
        card = self.card(status="verified")
        card.update(title="修复日K", version="v0.1.0", branch="fix/C001-kline",
                    sync={"commit": commit, "design_pinned": True},
                    design={"doc": "docs/devel/design/01-core.md", "modified": True},
                    changes=[{"after": "返回 7 元组"}])
        self.save_card(card)
        self.write("CHANGELOG.md", "- [C001](docs/devel/change/C001.json)\n")
        self.run_tool("--card", "C001", "--to", "closed", "--record")
        card = self.read_json("docs/devel/change/C001.json")
        card["status"] = "closed"
        self.save_card(card)
        before = self.files()
        text = self.receipt("C001")
        self.assertEqual(before, self.files())
        lines = text.splitlines()
        self.assertEqual(lines[0], "### C001 · 修复日K · verified → closed")
        self.assertEqual(lines[1], "批次 v0.1.0 · 分支 fix/C001-kline · 设计 01-core.md @Core")
        self.assertEqual(lines[3:6], ["| 验收项 | 结果 | 证据 |", "|---|---|---|",
                                      "| behavior | ✓ | fixture evidence |"])
        rows = [l.split("：", 1)[0] for l in lines if l.startswith("- ")]
        self.assertEqual(rows, ["- 门禁", "- 同步", "- 人工", "- 改动", "- 未覆盖", "- 需要你"])
        self.assertIn("复核 Exit 0 · gate 记录 Exit 0", text)
        self.assertIn("- 同步：commit %s · CHANGELOG ✓ · 设计回写 ✓" % commit[:7], text)
        self.assertIn("- 人工：「这次实测符合预期，可以验收」— Owner (AI代签)", text)
        self.assertIn("- 改动：返回 7 元组", text)
        # 文本模式只输出回执，便于原样转交。
        plain = subprocess.run([sys.executable, str(TOOL), str(self.root), "--card", "C001", "--receipt"],
                               capture_output=True, text=True)
        self.assertEqual(plain.stdout.strip(), text)

    def test_receipt_before_signoff_asks_for_confirmation(self):
        card = self.card(status="in_progress")
        card["verification"]["user_quote"] = ""
        card["verification"]["checks"].append({"item": "a|b", "true_if": "y", "false_if": "n",
                                                "result": None, "evidence": "line1\nline2"})
        self.save_card(card)
        text = self.receipt("C001")
        self.assertTrue(text.startswith("### C001 · — · in_progress\n"))
        self.assertIn("| a\\|b | 待定 | line1 line2 |", text)
        self.assertIn("- 人工：待人工确认", text)
        self.assertIn("- 同步：commit 待回填 · CHANGELOG 待登记 · 设计回写 待回写", text)

    def test_receipt_task_lists_capabilities_and_dependencies(self):
        self.card("T01", "task")
        card = self.card("T02", "task", "in_progress")
        card.update(depends_on=["T01"], tasks=[{"id": "T02-1", "title": "契约", "done": True},
                                               {"id": "T02-2", "title": "费用", "done": False}])
        self.save_card(card, "task")
        text = self.receipt("T02")
        self.assertIn("- 同步：commit 待回填 · 依赖 T01 pending", text)
        self.assertIn("- 人工：待人工确认", text)
        self.assertIn("- 改动：T02-1 契约 ✓；T02-2 费用 ✗", text)
        self.assertIn("ADVISORY DEP_NOT_READY[本卡]", text)

    def test_receipt_reports_failures_with_real_exit_code(self):
        self.closed_cards("C001", "C002")
        for cid in ("C001", "C002"):
            card = self.read_json("docs/devel/change/%s.json" % cid)
            card["gate"]["exit_code"] = 4
            self.save_card(card)
        text = self.receipt("C001", expect=4)
        self.assertIn("复核 Exit 4 · gate 记录 Exit 4", text)
        self.assertIn("ERROR GATE_EXIT_NONZERO×2[含本卡]", text)

    def test_receipt_shows_rejection_history(self):
        card = self.card(status="rejected")
        card["rejections"] = [{"date": "2026-10-01", "reason": "旧原因"},
                              {"date": "2026-10-02", "reason": "实测仍返回空数组"}]
        self.save_card(card)
        self.assertIn("- 驳回：共 2 次，最近 2026-10-02：实测仍返回空数组", self.receipt("C001"))

    def test_receipt_array_field_types_return_json_findings(self):
        for cid, track, field in (("C001", "change", "changes"), ("T01", "task", "tasks")):
            original = self.card(cid, track)
            for value in (1, True, "invalid", {"title": "invalid"}, [None]):
                with self.subTest(field=field, value=value):
                    card = copy.deepcopy(original)
                    card[field] = value
                    self.save_card(card, track)
                    before = self.files()
                    for args in ((), ("--card", cid, "--receipt")):
                        result = self.run_tool(*args, expect=4)
                        self.assertTrue(any(f["code"] == "JSON_TYPE" and f["card"] == cid
                                            and field in f["msg"] for f in result["findings"]))
                    self.assertEqual(before, self.files())
            for value in (None, [], [{}]):
                with self.subTest(field=field, valid_value=value):
                    card = copy.deepcopy(original)
                    card[field] = value
                    self.save_card(card, track)
                    self.receipt(cid)
            self.save_card(original, track)

    def test_receipt_argument_rules(self):
        self.card()
        for args in (("--receipt",), ("--card", "C001", "--receipt", "--record"),
                     ("--card", "C001", "--to", "verified", "--receipt"),
                     ("--card", "C001", "--receipt", "--warn-only"),
                     ("--mode", "init", "--card", "C001", "--receipt")):
            with self.subTest(args=args):
                result = subprocess.run([sys.executable, str(TOOL), str(self.root), *args],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stderr)
        result = self.run_tool("--card", "C099", "--receipt", expect=4)
        self.assertNotIn("receipt", result)
        self.assertIn("TRANSITION_CARD", self.codes(result))

    def test_task_completion_records_human_signoff(self):
        card = self.card("T01", "task", "in_progress")
        card.update(sync={"commit": self.git_commit()},
                    tasks=[{"id": "T01-1", "title": "契约", "done": False}])
        self.save_card(card, "task")
        result = self.run_tool("--card", "T01", "--to", "completed")
        self.assertEqual({f["code"] for f in result["findings"] if f["card"] == "T01"},
                         {"TASK_SIGNOFF_MISSING", "TASKS_NOT_ALL_DONE"})
        self.assertIn("- 人工：待人工确认", self.receipt("T01"))
        card["acceptance"].update(user_quote="撮合规则我抽查过了，可以完成", signoff="Owner (AI代签)")
        card["tasks"][0]["done"] = True
        self.save_card(card, "task")
        self.assertEqual(self.run_tool("--card", "T01", "--to", "completed", "--record")["findings"], [])
        card = self.read_json("docs/devel/task/T01.json")
        card["status"] = "completed"
        self.save_card(card, "task")
        text = self.receipt("T01")
        self.assertTrue(text.startswith("### T01 · — · in_progress → completed\n"))
        self.assertIn("- 人工：「撮合规则我抽查过了，可以完成」— Owner (AI代签)", text)

    def test_rejection_voids_previous_signoff(self):
        card = self.card(status="verified")
        card.update(status="rejected", rejections=[{"date": "2026-10-25", "reason": "实例仍返回空数组"}])
        self.save_card(card)
        self.assertIn("SIGNOFF_STALE", self.codes(self.run_tool()))
        text = self.receipt("C001")
        self.assertIn("- 人工：已驳回，返工后重新请求确认", text)
        self.assertIn("ADVISORY SIGNOFF_STALE[本卡]", text)
        card["verification"].update(user_quote="", signoff="")
        self.save_card(card)
        self.assertNotIn("SIGNOFF_STALE", self.codes(self.run_tool()))
        # 返工后的 verified 预检必须取得新的确认，不能沿用驳回前的原话。
        result = self.run_tool("--card", "C001", "--to", "verified", expect=4)
        self.assertIn("EVIDENCE_QUOTE", self.codes(result))

    def test_reverification_cannot_silently_reuse_pre_rejection_quote(self):
        self.card()
        self.run_tool("--card", "C001", "--to", "verified", "--record")
        card = self.read_json("docs/devel/change/C001.json")
        self.assertEqual((card["gate"]["signed_quote"], card["gate"]["signed_rejection_count"]),
                         ("这次实测符合预期，可以验收", 0))
        # 驳回后未清空旧原话就返工重验：预检报告过期代签，gate 保留驳回前的指纹。
        card.update(status="in_progress", rejections=[{"date": "2026-10-25", "reason": "实例仍返回空数组"}])
        self.save_card(card)
        result = self.run_tool("--card", "C001", "--to", "verified", "--record")
        self.assertIn("SIGNOFF_STALE", self.codes(result))
        card = self.read_json("docs/devel/change/C001.json")
        self.assertEqual(card["gate"]["signed_rejection_count"], 0)
        card["status"] = "verified"
        self.save_card(card)
        self.assertIn("ADVISORY SIGNOFF_STALE[本卡]", self.receipt("C001"))
        # 取得新的确认原话后提示消失，指纹更新为驳回后的确认。
        card["verification"]["user_quote"] = "返工后日K正常，同意合入"
        self.save_card(card)
        self.assertNotIn("SIGNOFF_STALE", self.codes(self.run_tool()))
        self.run_tool("--card", "C001", "--to", "verified", "--record")
        self.assertEqual(self.read_json("docs/devel/change/C001.json")["gate"]["signed_rejection_count"], 1)

    def test_receipt_sync_row_flags_gaps_only_after_closure(self):
        self.closed_cards("C001")
        self.write("CHANGELOG.md", "")
        text = self.receipt("C001", expect=6)
        self.assertRegex(text, r"- 同步：commit [0-9a-f]{7} · CHANGELOG 未登记 · 设计回写 未回写")

    def test_version_sites_agree_with_verifier(self):
        result = subprocess.run([sys.executable, str(BUMP), "--check"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_bump_version_updates_every_site_and_cuts_changelog(self):
        root = self.root / "skill"
        shutil.copytree(REPO, root, ignore=shutil.ignore_patterns(".git", ".zcode", "__pycache__"))
        log = root / "CHANGELOG.md"
        log.write_text(log.read_text(encoding="utf-8").replace(
            "## [Unreleased]\n", "## [Unreleased]\n\n### Fixed\n\n- fixture entry\n", 1), encoding="utf-8")
        new = "%d.0.0" % (int(VERSION.split(".")[0]) + 1)

        def bump(*args):
            return subprocess.run([sys.executable, str(root / "tools/bump_version.py"), *args],
                                  capture_output=True, text=True)

        result = bump(new, "--date", "2030-01-02")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(bump("--check").returncode, 0)
        self.assertIn('VERSION = "%s"' % new, (root / "scripts/adflow_verify.py").read_text(encoding="utf-8"))
        self.assertNotIn("initialized v%s" % VERSION,
                         (root / "templates/AGENTS.md.tpl").read_text(encoding="utf-8"))
        text = log.read_text(encoding="utf-8")
        url = "https://github.com/4everSivan/ad-flow/compare/"
        self.assertIn("## [Unreleased]\n\n## [%s] - 2030-01-02\n" % new, text)
        self.assertIn("[Unreleased]: %sv%s...HEAD\n[%s]: %sv%s...v%s\n" % (url, new, new, url, VERSION, new), text)
        # 空的 [Unreleased] 与非递增版本都拒绝发版，且不写任何文件。
        before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        self.assertNotEqual(bump("%d.0.1" % int(new.split(".")[0])).returncode, 0)
        self.assertNotEqual(bump(VERSION).returncode, 0)
        self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_examples_match_current_templates(self):
        # 样例是 Agent 的仿写对象，字段集合须与现行模板同步。
        for sample, template in (("sample-change-card.json", "change-template.json.tpl"),
                                 ("sample-task-card.json", "task-template.json.tpl")):
            with self.subTest(sample=sample):
                card = json.loads((REPO / "examples" / sample).read_text(encoding="utf-8"))
                tpl = json.loads((REPO / "templates/docs/standards" / template).read_text(encoding="utf-8"))
                # 样例任务没有界面，按模板说明删去 prototype。
                self.assertEqual(set(tpl) - set(card), {"prototype"} if "task" in sample else set())
                self.assertFalse(set(card) - set(tpl), "样例含模板已移除的字段")
                for key, value in tpl.items():
                    if isinstance(value, dict):
                        self.assertEqual(set(value) - set(card[key]), set(), key)
                self.assertTrue(card["version"])
                self.assertRegex(card["created"], r"^\d{4}-\d{2}-\d{2}$")
                self.assertIsNone(core.seal_issue(card, "change" if "change" in sample else "task"))
                self.assertEqual(card["gate"]["exit_code"], 0)
                self.assertTrue(card["sync"]["commit"])
                for check in (card.get("verification") or card["acceptance"])["checks"]:
                    self.assertNotEqual(check["true_if"], check["false_if"])
                rules = {c.get("rule") for c in (card.get("verification") or card["acceptance"])["checks"]}
                self.assertFalse(set(card["implements"]) - rules, "每个规则编号至少一项检查")
        doc = (REPO / "examples/sample-design-doc.md").read_text(encoding="utf-8")
        self.assertRegex(doc, r"\*\*created\*\*: \d{4}-\d{2}-\d{2} ｜ \*\*last-change\*\*: "
                              r"\d{4}-\d{2}-\d{2} ｜ \*\*status\*\*: \w+")
        self.assertEqual(re.findall(r"^## (\d)\. ", doc, re.M), ["1", "2", "3", "4"])
        topic = re.search(r"<!-- @topic: (\w+) -->", doc).group(1)
        self.assertIn("(../change/index.json#%s)" % topic, doc)
        # 设计正文不直接链接会随归档移动的卡片文件。
        self.assertNotRegex(doc, r"\]\([^)]*[CT]\d{2,3}\.json\)")

    def test_index_samples_follow_layered_ledger(self):
        # 现行总账样例只登记活跃卡，主题只列活跃卡号；归档路由只出现在批次总账样例中。
        for sample, track, key in (("sample-change-index.json", "change", "cards"),
                                   ("sample-task-index.json", "task", "tasks")):
            with self.subTest(sample=sample):
                index = json.loads((REPO / "examples" / sample).read_text(encoding="utf-8"))
                self.assertTrue(all(e["file"] == "docs/devel/%s/%s.json" % (track, cid)
                                    for cid, e in index[key].items()))
                listed = {cid for t in index["topics"].values() for cid in t.get("changes", t.get("tasks", []))}
                self.assertLessEqual(listed, set(index[key]))
        manifest = json.loads((REPO / "examples/sample-archive-index.json").read_text(encoding="utf-8"))
        batch = "docs/archive/%s" % manifest["release"]
        self.write_json(batch + "/index.json", manifest)
        for track, key in (("change", "cards"), ("task", "tasks")):
            for cid, ent in manifest[key].items():
                self.assertEqual(ent["file"], "%s/%s/%s.json" % (batch, track, cid))
                self.write_json(ent["file"], {"id": cid, "status": ent["status"]})
        result = self.run_tool()
        self.assertEqual(self.codes(result) & {"ARCHIVE_UNREGISTERED", "LEDGER_ARCHIVED_ENTRIES"}, set())
        self.assertEqual(self.run_tool("--next-id", "change")["next_id"], "C011")


if __name__ == "__main__":
    unittest.main()


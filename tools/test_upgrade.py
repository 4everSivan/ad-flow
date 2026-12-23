"""真实安装、合并与复核，只替换 GitHub 元数据和压缩包传输。"""
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
from unittest.mock import patch

from test_maintenance import Isolated, Response, metadata
from adflow import VERSION
from adflow import upgrade as u
from adflow.core import TOOL_FILES

SOURCE = Path(__file__).resolve().parents[1]
NEW = "99.10.0"


def bundle(number, edits=None):
    files = {path.relative_to(SOURCE).as_posix() for path in u.sources(SOURCE, VERSION).values()}
    files.add("workflow.yaml")
    out = io.BytesIO()
    with tarfile.open(mode="w:gz", fileobj=out) as archive:
        for rel in sorted(files):
            path = SOURCE / rel
            body = path.read_bytes().replace(VERSION.encode(), number.encode())
            if edits and rel in edits:
                body = edits[rel](body)
            info = tarfile.TarInfo("project/" + rel)
            info.mode = path.stat().st_mode & 0o777
            info.size = len(body)
            archive.addfile(info, io.BytesIO(body))
        for rel in u.TEMPLATES:
            info = tarfile.TarInfo("project/" + rel)
            info.type = tarfile.SYMTYPE
            info.linkname = "../../templates/" + rel + ".tpl"
            archive.addfile(info)
    return out.getvalue()


class Upgrades(Isolated):
    def setUp(self):
        super().setUp()
        self.fetch = patch.object(u, "request")
        self.archives = self.fetch.start()
        self.addCleanup(self.fetch.stop)
        self.args = ["--upgrade", "v" + NEW, "--confirm-quote", "确认升级当前项目到 v" + NEW]
        self.http.side_effect = [metadata("v" + NEW), metadata("v" + VERSION)]
        self.archives.side_effect = [Response(bundle(NEW)), Response(bundle(VERSION))]

    def files(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}

    def test_real_upgrade_retains_custom_data_and_validates(self):
        subprocess.run(["git", "init", "-q"], cwd=str(self.root), check=True)
        (self.root / ".gitignore").write_text("# user")
        (self.root / "local").mkdir()
        (self.root / "local/data").write_bytes(b"local")
        previous = self.root / "_adflow_backup/upgrade_snapshot/old"
        previous.mkdir(parents=True)
        (previous / "file").write_text("previous")
        for rel in ("AGENTS.md", "docs/devel/design/README.md", "docs/archive/README.md"):
            with (self.root / rel).open("a") as out:
                out.write("\n### 项目扩展\n\n保留这段原文\n")
        for rel in ("docs/standards/task-template.json", "docs/standards/coding.json", "docs/index.json"):
            path = self.root / rel
            obj = json.loads(path.read_text())
            obj["project_field"] = 42
            path.write_text(json.dumps(obj))
        before = self.files()
        data = self.cli(*self.args)["upgrade"]
        self.assertTrue(data["applied"])
        self.assertTrue(all(data[k]["exit_code"] == 0 for k in ("init", "source_init", "process")))
        self.assertEqual(list(self.staging.iterdir()), [])
        self.assertEqual(self.http.call_count, 2)
        self.assertEqual(self.archives.call_count, 2)
        after = self.files()
        for rel, original in before.items():
            if rel == ".gitignore":
                self.assertEqual(after[rel], b"# user\n/_adflow_backup/\n")
            elif rel in data["updated"]:
                self.assertEqual(after[data["snapshot"] + "/" + rel], original, rel)
            else:
                self.assertEqual(after[rel], original, rel)
        self.assertIn("保留这段原文", after["AGENTS.md"].decode())
        self.assertIn(NEW.encode(), after["AGENTS.md"])
        self.assertEqual(json.loads(after["docs/index.json"])["project_field"], 42)
        template = json.loads(after["docs/standards/task-template.json"])
        self.assertEqual(template["project_field"], 42)
        self.assertEqual(template["gate"]["version"], NEW)

    def test_confirmation_and_downgrade_precede_network(self):
        before = self.files()
        self.cli("--upgrade", NEW, code=4)
        self.cli("--upgrade", NEW, "--confirm-quote", "yes", code=4)
        self.cli("--upgrade", NEW, "--confirm-quote", "暂不升级这个项目", code=4)
        self.cli("--upgrade", VERSION, "--confirm-quote", "确认升级目标项目", code=4)
        self.http.assert_not_called()
        self.archives.assert_not_called()
        self.assertEqual(before, self.files())

    def test_conflicting_document_and_template_fields_refuse_merge(self):
        with self.assertRaisesRegex(ValueError, "无法安全合并"):
            u.merge_document(self.staging, "AGENTS.md", b"base\n", b"local\n", b"new\n")
        with self.assertRaisesRegex(ValueError, "自定义字段冲突"):
            u.merge_fields({"x": 1}, {"x": 2}, {"x": 3}, "template")
        self.assertEqual(u.merge_fields({"x": 1}, {"x": 1, "custom": 2},
                                        {"x": 3}, "template"), {"custom": 2, "x": 3})

    def test_download_failure_cleans_staging_before_any_write(self):
        self.archives.side_effect = TimeoutError("test timeout")
        before = self.files()
        data = self.cli(*self.args, code=4)["upgrade"]
        self.assertIn("test timeout", data["error"])
        self.assertFalse(list(self.staging.iterdir()))
        self.assertEqual(before, self.files())

    def test_changed_release_tag_rejected_before_download(self):
        self.http.side_effect = [metadata("v8.0.0")]
        self.cli(*self.args, code=4)
        self.archives.assert_not_called()
        self.assertFalse(list(self.staging.iterdir()))

    def test_section_added_at_the_end_survives_a_changed_last_paragraph(self):
        base = b"# T\n\nintro\n\n**Hotfix** old\n"
        new = b"# T\n\nintro 2\n\n**Cancel** new\n\n**Hotfix** new\n"
        tail = b"\n---\n\n## Ours\n\nkeep  this\n\n"
        with tempfile.TemporaryDirectory() as tmp:
            merge = lambda local: u.merge_document(Path(tmp), "docs/x.md", base, local, new)  # noqa: E731
            self.assertEqual(merge(base + tail), new + tail)
            self.assertEqual(merge(base.replace(b"# T", b"# Mine") + tail), new.replace(b"# T", b"# Mine") + tail)
            for local in (base.replace(b"Hotfix** old", b"Hotfix** ours") + tail, base.replace(b"intro", b"ours") + tail):
                with self.assertRaisesRegex(ValueError, "无法安全合并 docs/x.md，冲突始于：.*ours"):
                    merge(local)

    def test_other_skill_projects_upgrade_but_the_skill_itself_does_not(self):
        (self.root / "SKILL.md").write_text("# other skill\n", encoding="utf-8")
        (self.root / "workflow.yaml").write_text("skill: other\n", encoding="utf-8")
        self.assertTrue(self.cli(*self.args)["upgrade"]["applied"])
        self.assertEqual((self.root / "workflow.yaml").read_text(encoding="utf-8"), "skill: other\n")
        (self.root / "workflow.yaml").write_bytes((SOURCE / "workflow.yaml").read_bytes())
        before = self.files()
        self.assertIn("拒绝原地修改技能包", self.cli(*self.args, code=4)["upgrade"]["error"])
        self.assertEqual(before, self.files())

    def test_patch_conflict_has_no_target_side_effects(self):
        with (self.root / TOOL_FILES[0]).open("a") as stream:
            stream.write("# LOCAL PATCH\n")
        before = self.files()
        data = self.cli(*self.args, code=4)["upgrade"]
        self.assertIn("本地校验器改动", data["error"])
        self.assertEqual(before, self.files())
        self.assertEqual(list(self.staging.iterdir()), [])

    def test_untrusted_or_inconsistent_archive_rejected_before_writes(self):
        self.archives.side_effect = [Response(bundle(VERSION))]
        before = self.files()
        data = self.cli(*self.args, code=4)["upgrade"]
        self.assertIn("版本不符", data["error"])
        self.assertEqual(before, self.files())
        self.assertEqual(list(self.staging.iterdir()), [])

    def test_unsafe_archive_paths_types_and_links(self):
        for path, kind in [("pkg/../out", tarfile.REGTYPE), ("/tmp/abs", tarfile.REGTYPE),
                           ("pkg/x", tarfile.SYMTYPE), ("pkg/y", tarfile.LNKTYPE),
                           ("pkg/z", tarfile.CHRTYPE)]:
            with self.subTest(path=path):
                stream = self.home / "test.tar.gz"
                with tarfile.open(str(stream), "w:gz") as tar:
                    info = tarfile.TarInfo(path)
                    info.type = kind
                    info.linkname = "../../escape"
                    tar.addfile(info)
                with self.assertRaises(ValueError):
                    u.unpack(stream, self.home / "extract")
                self.assertFalse((self.home / "out").exists())

    def test_failed_init_restores_writes_and_keeps_snapshot(self):
        bad = bundle(NEW, {"scripts/adflow/query.py": lambda _: b"# missing entrypoints\n"})
        self.archives.side_effect = [Response(bad), Response(bundle(VERSION))]
        before = self.files()
        data = self.cli(*self.args, code=4)["upgrade"]
        self.assertFalse(data["applied"])
        self.assertEqual(data["rollback_conflicts"], [])
        self.assertEqual(data["init"]["exit_code"], 4)
        self.assertTrue((self.root / data["snapshot"]).exists())
        after = self.files()
        self.assertEqual(before, {k: after[k] for k in before})
        self.assertEqual(list(self.staging.iterdir()), [])

    def test_existing_violations_surface_without_rewriting_cards(self):
        archived = self.root / "docs/archive/v0.1.0/task/T01.json"
        archived.parent.mkdir(parents=True)
        archived.write_text('{"id":"T01","status":"pending"}')
        before = archived.read_bytes()
        data = self.cli(*self.args, code=4)["upgrade"]
        self.assertTrue(data["applied"], data)
        self.assertEqual(data["process"]["exit_code"], 4)
        self.assertIn("ARCHIVE_NON_TERMINAL", [r["code"] for r in data["process"]["findings"]])
        self.assertEqual(archived.read_bytes(), before)

    def test_upgrade_detects_and_repairs_legacy_schema_urls(self):
        legacy_tpl = "https://ad-flow.org/schemas/task-card.v1.json"
        legacy_change = "https://ad-flow.org/schemas/change-card.v1.json"
        legacy_tidx = "https://ad-flow.org/schemas/task-index.v1.json"
        legacy_cidx = "https://ad-flow.org/schemas/change-index.v1.json"

        # 模拟旧版项目：模板、现行总账、活跃卡与归档卡均带有旧外部占位 $schema URL
        for rel, url in (("docs/standards/task-template.json", legacy_tpl),
                         ("docs/standards/change-template.json", legacy_change),
                         ("docs/devel/task/index.json", legacy_tidx),
                         ("docs/devel/change/index.json", legacy_cidx)):
            path = self.root / rel
            obj = json.loads(path.read_text(encoding="utf-8"))
            obj["$schema"] = url
            path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        design = self.root / "docs/devel/design/01-core.md"
        design.write_text("# Core\n<!-- @topic: Core -->\n", encoding="utf-8")
        active_card = self.root / "docs/devel/task/T01.json"
        active_card.write_text(json.dumps({
            "$schema": legacy_tpl, "id": "T01", "title": "保留标题", "status": "pending",
            "target": {"design_doc": "docs/devel/design/01-core.md", "design_topic": "Core"},
            "custom_note": "must-stay",
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tidx = json.loads((self.root / "docs/devel/task/index.json").read_text(encoding="utf-8"))
        tidx["tasks"]["T01"] = {"status": "pending", "file": "docs/devel/task/T01.json", "topic": "Core"}
        (self.root / "docs/devel/task/index.json").write_text(
            json.dumps(tidx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        archived_card = self.root / "docs/archive/v0.1.0/change/C001.json"
        archived_card.parent.mkdir(parents=True)
        archived_card.write_text(json.dumps({
            "$schema": legacy_change, "id": "C001", "status": "closed", "custom_keep": 7,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        # 升级前：init 与日常审计均应检出 LEGACY_SCHEMA_URL（ADVISORY，不改退出码）
        init_before = self.cli("--mode", "init")
        self.assertIn("LEGACY_SCHEMA_URL", [r["code"] for r in init_before["findings"]])
        proc_before = self.cli()
        self.assertIn("LEGACY_SCHEMA_URL", [r["code"] for r in proc_before["findings"]])

        # 日常审计可能触发在线探测消费 mock 队列，升级前重置两次发布元数据响应
        self.http.side_effect = [metadata("v" + NEW), metadata("v" + VERSION)]
        before = self.files()
        data = self.cli(*self.args)["upgrade"]
        self.assertTrue(data["applied"], data)
        self.assertTrue(all(data[k]["exit_code"] == 0 for k in ("init", "source_init", "process")))
        for phase in ("init", "source_init", "process"):
            self.assertNotIn("LEGACY_SCHEMA_URL", [r["code"] for r in data[phase]["findings"]])

        repaired_paths = {item["path"]: item for item in data["schema_repaired"]}
        for rel, expected in (("docs/devel/task/index.json", "adflow-task-index-v1"),
                              ("docs/devel/change/index.json", "adflow-change-index-v1"),
                              ("docs/devel/task/T01.json", "adflow-task-card-v1"),
                              ("docs/archive/v0.1.0/change/C001.json", "adflow-change-card-v1")):
            self.assertIn(rel, repaired_paths)
            self.assertEqual(repaired_paths[rel]["to"], expected)
            self.assertEqual(json.loads((self.root / rel).read_text(encoding="utf-8"))["$schema"], expected)
            # 快照保留修复前的原件
            self.assertEqual((self.root / data["snapshot"] / rel).read_bytes(), before[rel])

        self.assertEqual(json.loads((self.root / "docs/standards/task-template.json").read_text())["$schema"],
                         "adflow-task-card-v1")
        self.assertEqual(json.loads((self.root / "docs/standards/change-template.json").read_text())["$schema"],
                         "adflow-change-card-v1")
        self.assertEqual(json.loads(active_card.read_text(encoding="utf-8"))["custom_note"], "must-stay")
        self.assertEqual(json.loads(archived_card.read_text(encoding="utf-8"))["custom_keep"], 7)

    def test_merge_fields_migrates_legacy_schema_without_conflict(self):
        merged = u.merge_fields(
            {"$schema": "adflow-task-card-v1", "id": "T01"},
            {"$schema": "https://ad-flow.org/schemas/task-card.v1.json", "id": "T01", "custom": 1},
            {"$schema": "adflow-task-card-v1", "id": "T01"},
            "docs/standards/task-template.json",
        )
        self.assertEqual(merged["$schema"], "adflow-task-card-v1")
        self.assertEqual(merged["custom"], 1)

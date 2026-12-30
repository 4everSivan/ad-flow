"""指令层回归：命令参数、规则出处与文档链接都能对上，且同一规则只写一处。"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "scripts/adflow_verify.py"
NEW_FLAGS = ["--list-checks", "--scaffold", "--plan", "--track", "--design-topic",
             "--title", "--card-version", "--branch", "--design-doc", "--todo",
             "--milestone", "--light", "--cancel", "--relink"]
SURFACES = {
    "SKILL.md": REPO / "SKILL.md",
    "command reference": REPO / "references/08-agent-commands.md",
    "source AGENTS": REPO / "AGENTS.md",
    "AGENTS template": REPO / "templates/AGENTS.md.tpl",
    "change SOP": REPO / "references/02-change-sop.md",
    "task SOP": REPO / "references/03-task-sop.md",
    "change README": REPO / "templates/docs/change/README.md.tpl",
    "task README": REPO / "templates/docs/task/README.md.tpl",
    "workflow": REPO / "workflow.yaml",
}
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")


def anchors(text):
    """GitHub 的标题锚点：小写、去标点、空格转连字符。"""
    body = re.sub(r"^ *```.*?^ *```", "", text, flags=re.M | re.S)
    titles = re.findall(r"^#{1,6} (.+?)\s*$", body, re.M)
    return {re.sub(r"[^\w\- ]", "", re.sub(r"[`*]", "", t).lower()).replace(" ", "-") for t in titles}


def links(text):
    """正文中的链接；代码块与行内代码只是示例。"""
    return LINK_RE.findall(re.sub(r"`[^`\n]*`", "", re.sub(r"^ *```.*?^ *```", "", text, flags=re.M | re.S)))


def installed_sources():
    """安装后路径 -> 模板源，用于按目标项目的布局核对模板中的链接。"""
    text = (REPO / "workflow.yaml").read_text(encoding="utf-8")
    found = {}
    for name in ("install-agents", "install-readmes", "install-hubs"):
        block = re.search(r"manifest-begin %s\n(.*?)# @adflow:manifest-end" % name, text, re.S).group(1)
        rows = json.loads(block)
        for row in rows if isinstance(rows, list) else [rows]:
            dest = row.get("dest") or row.get("readme") or row["target_file"]
            found[dest.replace("${target_dir}/", "")] = REPO / row["template"]
    return found


class AgentSurfaceTests(unittest.TestCase):
    def text(self, path):
        return path.read_text(encoding="utf-8")

    def cli_flags(self):
        result = subprocess.run([sys.executable, str(TOOL), "--help"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return sorted(set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", result.stdout)) - {"--help"})

    def test_cli_exposes_every_documented_flag(self):
        for flag in NEW_FLAGS:
            self.assertIn(flag, self.cli_flags(), flag)

    def test_every_cli_flag_is_in_reference_and_agents(self):
        flags = self.cli_flags()
        self.assertGreaterEqual(len(flags), 20, flags)
        self.assertIn("references/08-agent-commands.md", self.text(SURFACES["SKILL.md"]))
        for name in ("command reference", "AGENTS template"):
            text = self.text(SURFACES[name])
            for flag in flags:
                self.assertIn(flag, text, "%s 缺少 %s" % (name, flag))

    def test_every_new_flag_appears_in_at_least_two_surfaces(self):
        for flag in NEW_FLAGS:
            hits = [name for name, path in SURFACES.items() if flag in self.text(path)]
            self.assertGreaterEqual(len(hits), 2, "%s 只出现在 %r" % (flag, hits))

    def test_agent_consumes_hint_and_summary_codes(self):
        for name in ("SKILL.md", "command reference", "AGENTS template"):
            text = self.text(SURFACES[name])
            for token in ("hint", "summary.codes", "--list-checks"):
                self.assertIn(token, text, "%s 缺少 %s" % (name, token))

    def test_card_creation_requires_read_only_plan(self):
        for name in ("source AGENTS", "AGENTS template", "change SOP", "task SOP"):
            self.assertIn("--scaffold new-card --plan", self.text(SURFACES[name]), name)

    def test_source_task_grill_me_precedes_a6(self):
        prompt = "templates/docs/task/README.md.tpl#grill-me"
        for name, prefix in (("source AGENTS", ""), ("task SOP", "../")):
            with self.subTest(surface=name):
                text = self.text(SURFACES[name])
                link = "(" + prefix + prompt + ")"
                self.assertIn(link, text)
                before_plan = text.split("--scaffold new-card --plan", 1)[0]
                self.assertIn(link, before_plan)
        self.assertIn("../" + prompt, self.text(SURFACES["change SOP"]))

    def test_source_checkout_reuses_card_templates(self):
        for name in ("change-template.json", "task-template.json"):
            with self.subTest(template=name):
                checkout_template = REPO / "docs/standards" / name
                package_template = REPO / "templates/docs/standards" / (name + ".tpl")
                self.assertEqual(checkout_template.resolve(strict=True),
                                 package_template.resolve(strict=True))

    def test_agents_rule_keeps_human_out_of_the_cli(self):
        text = self.text(SURFACES["AGENTS template"])
        self.assertIn("自然语言", text)
        self.assertIn("Agent 执行", text)

    def test_workflow_names_where_each_rule_lives(self):
        text = self.text(SURFACES["workflow"])
        self.assertIn('agent_command_surface: "references/08-agent-commands.md"', text)
        targets = re.findall(r'^\s+(?:details|rule|boundaries|version_routing|agent_command_surface|'
                             r'diagnostic_policy): "([^",]+)', text, re.M)
        self.assertGreaterEqual(len(targets), 14, targets)
        for target in targets:
            with self.subTest(target=target):
                self.resolve(REPO / target.split("#")[0], target.partition("#")[2])

    def resolve(self, path, anchor):
        self.assertTrue(path.exists(), path)
        if anchor and path.suffix in (".md", ".tpl"):
            self.assertIn(anchor, anchors(self.text(path)), path)

    def test_document_links_resolve(self):
        sources = [REPO / n for n in ("SKILL.md", "AGENTS.md", "README.md")] + sorted((REPO / "references").glob("*.md"))
        for path in sources:
            for link in links(self.text(path)):
                if re.match(r"[a-z]+:", link) or "<" in link:
                    continue
                target, _, anchor = link.partition("#")
                with self.subTest(source=path.name, link=link):
                    self.resolve((path.parent / target).resolve() if target else path, anchor)

    def test_installed_links_resolve_in_the_target_layout(self):
        installed = installed_sources()
        for dest, source in installed.items():
            if not dest.endswith(".md"):
                continue
            for link in links(self.text(source)):
                if re.match(r"[a-z]+:", link) or "<" in link:
                    continue
                target, _, anchor = link.partition("#")
                resolved = str((REPO / dest).parent.joinpath(target).resolve().relative_to(REPO)) if target else dest
                if not re.search(r"\.(md|json)$", resolved) or resolved not in installed:
                    continue  # 目录与示例路径
                with self.subTest(source=dest, link=link):
                    if anchor and resolved.endswith(".md"):
                        self.assertIn(anchor, anchors(self.text(installed[resolved])))

    def test_card_creation_condition_is_not_restated(self):
        # 能否建卡由工具给出 executable 与 blocked_by；各文档只引用结论，不再复述例外条款。
        docs = [p for p in SURFACES.values()] + sorted((REPO / "references").glob("*.md")) + \
            sorted((REPO / "templates").rglob("*.md.tpl"))
        for path in docs:
            text = self.text(path)
            self.assertIsNone(re.search(r"(?:唯一例外|sole exception|every WARN|所有 WARN)[^\n]*HOTFIX_OPEN", text), path)
        for name in ("source AGENTS", "AGENTS template", "change SOP", "task SOP", "command reference"):
            self.assertIn("blocked_by", self.text(SURFACES[name]), name)

    def test_rules_read_for_every_fix_stay_small_and_in_one_place(self):
        """修一个缺陷必读根规则、文档中心与变更卡池说明；C033 提升人类可读性后上限校准至 17000 / 4300 字符。"""
        daily = ["templates/AGENTS.md.tpl", "templates/docs/README.md.tpl", "templates/docs/change/README.md.tpl"]
        self.assertLess(sum(len(self.text(REPO / path)) for path in daily), 17000)
        self.assertLess(len(self.text(REPO / "templates/docs/task/README.md.tpl")), 4300)
        # 规则正文只在文档中心第 5 节，卡池说明不再复述。
        center = self.text(REPO / daily[1])
        for token in ("evidence_run_id", "COMMIT_EVIDENCE_GAP", "sync.relinked", "KNOWN_GAP", "SEAL_BROKEN",
                      "HOTFIX_PARALLEL", "绑定为 match"):
            self.assertIn(token, center)
            for path in (daily[2], "templates/docs/task/README.md.tpl"):
                self.assertNotIn(token, self.text(REPO / path), path)

    def test_options_and_codes_do_not_grow(self):
        """上限取 v1.11.0：新增参数或诊断码前，先合并或删除一个；确有必要时连同理由一起上调。"""
        source = self.text(REPO / "scripts/adflow_verify.py")
        self.assertLessEqual(len(set(re.findall(r'add_argument\("(--[a-z-]+)"', source))), 48)
        self.assertLessEqual(len(json.loads(subprocess.check_output(
            [sys.executable, str(REPO / "scripts/adflow_verify.py"), "--list-checks", "--json"]))["checks"]), 79)

    def test_skill_entry_stays_small(self):
        text = self.text(SURFACES["SKILL.md"])
        self.assertLess(len(text), 9000)
        self.assertLess(max(map(len, text.splitlines())), 1200)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发版前用真实下游项目核对兼容性（维护者工具，不安装到目标项目）。

用法：tools/check_downstream.py PROJECT [PROJECT ...]

只读取 PROJECT 已提交的内容并克隆到临时目录，原项目不写入。核对两件事：
1. 新校验器对该项目不新增 ERROR 或 WARN；
2. 能升级到当前工作树的版本，项目自有内容逐行保留，卡片除 $schema 标识外零改动。项目自带升级器时用旧版自己的
   代码；没有（v1.10 之前）或旧版会误认为技能包时，改用当前升级器从技能包执行。
"""
import argparse
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from adflow import VERSION  # noqa: E402
from adflow.upgrade import base_sources, sources  # noqa: E402

CANDIDATE = "99.0.0"  # 模拟升级用的版本号，总是高于已安装版本
# 执行指定目录中的升级代码，只把下载换成本地目录；与用户实际升级时运行的代码一致。
RUNNER = """
import sys
from pathlib import Path
code, old, new, project, current, number = sys.argv[1:]
sys.path.insert(0, code + "/scripts")
import adflow_verify, adflow.upgrade as u
folders = {current: Path(old), number: Path(new)}
u.fetch = lambda tmp, wanted, like=None: (
    u.base_sources(folders[wanted], wanted, like) if like else u.sources(folders[wanted], wanted))
sys.exit(adflow_verify.main([project, "--upgrade", "v" + number, "--confirm-quote",
                             "确认升级当前项目到 v" + number, "--json"]))
"""


def run(args, cwd=None):
    env = dict(os.environ, ADFLOW_NO_UPDATE_CHECK="1", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([str(a) for a in args], cwd=str(cwd or REPO), env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, universal_newlines=True)


def report_of(done, what):
    try:
        return json.loads(done.stdout)
    except ValueError:
        raise SystemExit("%s 没有返回可解析的结果：%s" % (what, (done.stderr or done.stdout).strip()[-300:]))


def blocking(report):
    return {(f["code"], f.get("card") or f["path"]) for f in report["findings"] if f["sev"] != "ADVISORY"}


def released(tag, dest):
    """取出发布版源码；标签不存在时返回 False。"""
    done = subprocess.run(["git", "archive", tag], cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if done.returncode:
        return False
    with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
        archive.extractall(str(dest))
    return True


def candidate(dest):
    """当前工作树的待发布内容，只把版本锚点换成模拟版本号。"""
    dest.mkdir()
    shutil.copy2(str(REPO / "workflow.yaml"), str(dest))
    for name in ("scripts", "templates"):
        shutil.copytree(str(REPO / name), str(dest / name), ignore=shutil.ignore_patterns("__pycache__"))
    for path in dest.rglob("*"):
        if path.is_file():
            path.write_bytes(path.read_bytes().replace(VERSION.encode(), CANDIDATE.encode()))
    return dest


def card_changes(project):
    """升级改动的卡片与归档；仅替换废弃的 $schema 标识属于升级说明写明的迁移，不计。"""
    changed = []
    for rel in run(["git", "diff", "--name-only", "-z", "HEAD", "--", "docs/archive/", "docs/devel/change/C*.json",
                    "docs/devel/task/T*.json"], project).stdout.split("\0"):
        if not rel or rel == "docs/archive/README.md":
            continue
        before = run(["git", "show", "HEAD:" + rel], project).stdout
        after = (project / rel).read_text(encoding="utf-8") if (project / rel).is_file() else "null"
        if rel.endswith(".json"):
            before, after = ([(k, v) for k, v in json.loads(text).items() if k != "$schema"] if text != "null" else None
                             for text in (before, after))
        if before != after:
            changed.append(rel)
    return changed


def own_lines(project, old, number, new=None):
    """项目在受管 Markdown 中的自有内容：不在旧模板里的行。日期、项目名与版本标记由安装时写入，不算。"""
    own = {}
    name = json.loads((project / "docs/index.json").read_text(encoding="utf-8")).get("project", "")
    for rel, template in (base_sources(old, number, new) if new else sources(old, number)).items():
        path = project / rel
        if rel.endswith(".md") and path.is_file():
            known = set(template.read_text(encoding="utf-8").replace("MyProject", name).splitlines())
            own[rel] = [line for line in path.read_text(encoding="utf-8").splitlines()
                        if line.strip() and line not in known
                        and not any(word in line for word in ("**created**", "@ad-flow:", "(ad-flow v"))]
    return own


def check(source, tmp):
    """返回失败原因列表；过程写到标准输出。"""
    project = tmp / "project"
    done = run(["git", "clone", "-q", "--no-hardlinks", source, project])
    if done.returncode:
        return ["无法克隆：" + done.stderr.strip()[-200:]]
    current = json.loads((project / "docs/index.json").read_text(encoding="utf-8")).get("adflow_version")
    before = report_of(run([sys.executable, project / "scripts/adflow_verify.py", project, "--json"]), "已安装的校验器")
    after = report_of(run([sys.executable, REPO / "scripts/adflow_verify.py", project, "--json"]), "当前校验器")
    added = sorted(blocking(after) - blocking(before))
    print("  复核：v%s Exit %d → 当前 Exit %d，提示 %d → %d" % (
        current, before["exit_code"], after["exit_code"], before["summary"]["advisories"],
        after["summary"]["advisories"]))
    problems = ["当前校验器新增 %s：%s" % item for item in added]
    old = tmp / "old"
    old.mkdir()
    if not released("v%s" % current, old):
        return problems + ["本仓库没有 v%s 的标签，无法模拟升级（先 git fetch --tags）" % current]
    new = candidate(tmp / "new")
    builtin = (old / "scripts/adflow/upgrade.py").is_file() and not (
        (project / "SKILL.md").exists() and (project / "workflow.yaml").exists())
    own = own_lines(project, old, current, sources(new, CANDIDATE))
    done = report_of(run([sys.executable, "-c", RUNNER, old if builtin else new, old, new, project, current, CANDIDATE]),
                     "升级器")
    result = done.get("upgrade") or {}
    if not result.get("applied"):
        return problems + ["升级被拒绝：%s" % (result.get("error") or "；".join(f["msg"] for f in done["findings"]))]
    lost = [(rel, line) for rel, lines in own.items() for line in lines
            if line not in (project / rel).read_text(encoding="utf-8").splitlines()]
    problems += ["升级丢失项目内容 %s：%s" % (rel, line[:60]) for rel, line in lost]
    problems += ["升级改动了卡片或归档：" + rel for rel in card_changes(project)]
    final = report_of(run([project / "scripts/adflow-verify", "--json"], project), "升级后的校验器")
    problems += ["升级后新增 %s：%s" % item for item in sorted(blocking(final) - blocking(before))]
    print("  升级：v%s → 当前版本（%s升级器），项目自有内容 %d 行，丢失 %d 行，复核 Exit %d" % (
        current, "旧版自带" if builtin else "当前", sum(map(len, own.values())), len(lost), final["exit_code"]))
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description="用真实下游项目的临时副本核对复核结论与升级")
    ap.add_argument("project", nargs="+", help="已安装 ad-flow 的 Git 项目根目录")
    failed = False
    for source in ap.parse_args(argv).project:
        print("项目 %s" % source)
        with tempfile.TemporaryDirectory(prefix="adflow-downstream-") as tmp:
            problems = check(Path(source).resolve(), Path(tmp).resolve())
        for text in problems:
            print("  ✗ " + text)
        failed = failed or bool(problems)
        if not problems:
            print("  ✓ 通过")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

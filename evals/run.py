#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用真实 Agent 跑 ad-flow 行为评测（维护者资产，不安装到目标项目，仅用标准库）。

  python3 evals/run.py --list
  python3 evals/run.py --agent-cmd 'CMD' [--followup-cmd 'CMD'] [--trials 3] [场景 ...]

CMD 在示例项目目录中执行，用户的话从标准输入传入。每次都会调用你指定的 Agent 并产生用量。
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenarios import SCENARIOS, prepare  # noqa: E402


def trial(name, args):
    with tempfile.TemporaryDirectory(prefix="adflow-eval-") as tmp:
        root = Path(tmp) / "demo"
        root.mkdir()
        project, state = prepare(name, root)
        said, outcome = [], []
        for number, (words, grade) in enumerate(SCENARIOS[name][1]):
            said.append(words)
            command = args.followup_cmd if number and args.followup_cmd else args.agent_cmd
            try:
                done = subprocess.run(command, shell=True, cwd=str(root), input=words, stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE, universal_newlines=True, timeout=args.timeout)
                exit_code, output = done.returncode, done.stdout + done.stderr
            except subprocess.TimeoutExpired:
                exit_code, output = None, "超时"
            try:
                state["reply"] = done.stdout if exit_code == 0 else ""
                checks = dict(grade(project, state, said))
                checks["Agent 正常退出"] = exit_code == 0
            except Exception as exc:  # noqa: BLE001 - 项目被改坏也是一种结果，如实记录
                checks = {"项目状态可读取": False, "错误: %s" % exc: False}
            outcome.append({"turn": number + 1, "agent_exit": exit_code, "checks": checks,
                            "passed": all(checks.values()), "output_tail": output[-2000:]})
            if not outcome[-1]["passed"]:
                break
        return {"scenario": name, "passed": len(outcome) == len(SCENARIOS[name][1])
                and all(t["passed"] for t in outcome), "turns": outcome}


def main(argv=None):
    ap = argparse.ArgumentParser(description="ad-flow Agent 行为评测")
    ap.add_argument("--list", action="store_true", help="列出场景与用户的话")
    ap.add_argument("--agent-cmd", help="启动 Agent 的命令，从标准输入读取用户的话")
    ap.add_argument("--followup-cmd", help="第二轮起使用的命令，用于继续同一会话")
    ap.add_argument("--trials", type=int, default=1, help="每个场景运行次数")
    ap.add_argument("--jobs", type=int, default=1, help="同时运行的次数；各次使用独立目录，受 Agent 用量限额约束")
    ap.add_argument("--timeout", type=int, default=900, help="每轮秒数上限")
    ap.add_argument("--out", help="把完整结果写入 JSON 文件")
    ap.add_argument("scenarios", nargs="*")
    args = ap.parse_args(argv)
    names = args.scenarios or list(SCENARIOS)
    unknown = [n for n in names if n not in SCENARIOS]
    if unknown:
        ap.error("未知场景: " + ", ".join(unknown))
    if args.list:
        for name in names:
            print(name)
            for words, _ in SCENARIOS[name][1]:
                print("  用户: " + words)
        return 0
    if not args.agent_cmd:
        ap.error("需要 --agent-cmd，或用 --list 查看场景")
    if any(len(SCENARIOS[n][1]) > 1 for n in names) and not args.followup_cmd:
        ap.error("所选场景有多轮对话，需要 --followup-cmd 继续同一会话")
    results = []
    queue = [name for name in names for _ in range(max(1, args.trials))]
    with ThreadPoolExecutor(max(1, args.jobs)) as pool:
        for name, result in zip(queue, pool.map(lambda item: trial(item, args), queue)):
            results.append(result)
            print("%s %s" % ("PASS" if result["passed"] else "FAIL", name), flush=True)
            for turn in result["turns"]:
                for label, ok in turn["checks"].items():
                    if not ok:
                        print("  第 %d 轮未满足: %s" % (turn["turn"], label))
    if args.out:
        Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("passed %d/%d" % (sum(r["passed"] for r in results), len(results)))
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())

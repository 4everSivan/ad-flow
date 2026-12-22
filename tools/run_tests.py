#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""并行运行 tools/ 下的回归（维护者资产，不安装到目标项目，仅用标准库）。

  python3 tools/run_tests.py [-j N] [模式 ...]

各用例使用独立临时目录，可以拆开运行。测试先全部发现，再按用例分给多个进程；实际运行的
用例数与发现数不一致时判失败，避免漏跑被当作通过。模式按用例全名的子串筛选。
子进程以较低优先级运行，机器繁忙时减少并行数，不与使用者的程序抢占资源。
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import unittest

TOOLS = Path(__file__).resolve().parent


def discover():
    sys.path.insert(0, str(TOOLS))
    names, stack = [], [unittest.defaultTestLoader.discover(str(TOOLS))]
    while stack:
        for item in stack.pop():
            if isinstance(item, unittest.TestSuite):
                stack.append(item)
            else:
                names.append(item.id())
    # 模块导入失败时 unittest 以 _FailedTest 占位，直接报告而不是当作普通用例。
    broken = [n for n in names if "_FailedTest" in n]
    if broken:
        raise SystemExit("无法导入测试模块: " + ", ".join(sorted(broken)))
    return sorted(set(names))


def default_jobs():
    """留出两个 CPU；负载已超过 CPU 数时只用一半，继续加进程只会更慢。"""
    cpus = os.cpu_count() or 2
    try:
        busy = os.getloadavg()[0] > cpus
    except (AttributeError, OSError):
        busy = False
    return max(2, min(6, cpus - 2) // (2 if busy else 1))


def run(name):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", ADFLOW_NO_UPDATE_CHECK="1")
    started = time.time()
    done = subprocess.run([sys.executable, "-m", "unittest", name], cwd=str(TOOLS), env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    ran = re.search(r"^Ran (\d+) test", done.stdout, re.M)
    skipped = re.search(r"skipped=(\d+)", done.stdout)
    return (name, done.returncode == 0, int(ran.group(1)) if ran else 0,
            int(skipped.group(1)) if skipped else 0, time.time() - started, done.stdout)


def main(argv=None):
    ap = argparse.ArgumentParser(description="并行运行 ad-flow 维护者回归")
    ap.add_argument("-j", "--jobs", type=int, default=default_jobs(), help="并行进程数，默认按 CPU 与当前负载选择")
    ap.add_argument("patterns", nargs="*", help="只运行全名包含任一片段的用例")
    args = ap.parse_args(argv)
    names = [n for n in discover() if not args.patterns or any(p in n for p in args.patterns)]
    if not names:
        raise SystemExit("没有匹配的用例")
    started = time.time()
    if hasattr(os, "nice"):
        os.nice(5)
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        results = list(pool.map(run, names))
    failed = [r for r in results if not r[1]]
    for name, _, _, _, _, output in failed:
        print("FAIL %s\n%s" % (name, output))
    total = sum(r[2] for r in results)
    print("ran %d/%d tests in %.1fs with %d jobs, failures=%d, skipped=%d"
          % (total, len(names), time.time() - started, args.jobs, len(failed), sum(r[3] for r in results)))
    for name, _, _, _, seconds, _ in sorted(results, key=lambda r: -r[4])[:3]:
        print("  slowest %.1fs %s" % (seconds, name))
    if total != len(names):
        print("实际运行数与发现数不一致，按失败处理")
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T03 基准：对比 `--topic` 全量查询与 `--scope active|history` 的读取量和延迟。

  python3 tools/bench_topic_query.py [--tiers 0,500,2000,5000] [--runs 20] [--out-dir DIR]

构造固定 20 个归档批次；Core 主题固定命中 3 张活跃卡和 5 张历史卡，其余归档卡
不属于查询主题。读取计数在进程内统计（覆盖 read_text 与 read_bytes，嵌套调用只计一次），
延迟用独立 CLI 进程预热后测量，两者互不混用。验收逐项核对命中卡号、退出码与读数：
全量查询须读到全部批次清单与归档正文（正对照，证明计数器有效），active 不触碰归档，
history 只读清单。任何一项不符即判 FAIL。结果默认写入 local/bench/（不纳入版本控制）。
小样本（runs < 20）的 p95 只作参考，不据此判断尾延迟；合成延迟不代表真实项目收益。
"""
import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "scripts" / "adflow_verify.py"
sys.path.insert(0, str(REPO / "scripts"))
import adflow_verify as av  # noqa: E402

DESIGN = "docs/devel/design/01-core.md"


def write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(root, rel, value):
    write(root, rel, json.dumps(value, ensure_ascii=False))


def card(cid, title, version):
    return {"id": cid, "title": title, "version": version, "status": "pending",
            "target": {"design_doc": DESIGN, "design_topic": "Core"},
            "verification": {"run_id": "local-20261117-01", "checks": [
                {"item": "行为", "true_if": "正常", "false_if": "异常",
                 "result": None, "evidence": ""}]}}


def build(root, archived, batches=20):
    root.mkdir(parents=True, exist_ok=True)
    write(root, "AGENTS.md", "<!-- @ad-flow: initialized v%s -->" % av.VERSION)
    write_json(root, "docs/index.json", {"adflow_version": av.VERSION})
    write(root, "docs/devel/design/01-core.md",
          "<!-- @topic: Core -->\n\n# Core\n\n<!-- @topic: Bulk -->\n")
    write_json(root, "docs/devel/task/index.json", {"tasks": {}, "topics": {}})

    active_ids = ["C001", "C002", "C003"]
    cards = {}
    for cid in active_ids:
        write_json(root, "docs/devel/change/%s.json" % cid, card(cid, "active-" + cid, "v1.0.0"))
        cards[cid] = {"status": "pending", "file": "docs/devel/change/%s.json" % cid}
    write_json(root, "docs/devel/change/index.json", {
        "topics": {"Core": {"design_doc": DESIGN, "changes": active_ids}},
        "cards": cards})

    core_total = min(5, archived)
    bulk_total = archived - core_total
    per_batch = [0] * batches
    for i in range(archived):
        per_batch[i % batches] += 1
    core_by_batch = {i: [] for i in range(batches)}
    for i in range(core_total):
        core_by_batch[i % batches].append("C9%03d" % (i + 1))

    bulk_index = 0
    for b in range(batches):
        if per_batch[b] == 0 and not core_by_batch[b]:
            continue
        batch_dir = "v0.%d.0" % (b + 1)
        entries = {}
        for cid in core_by_batch[b]:
            rel = "docs/archive/%s/change/%s.json" % (batch_dir, cid)
            write_json(root, rel, {"id": cid, "status": "closed"})
            entries[cid] = {"status": "closed", "file": rel, "title": "history-" + cid,
                            "version": batch_dir}
        remaining = per_batch[b] - len(core_by_batch[b])
        for _ in range(remaining):
            bulk_index += 1
            cid = "C%04d" % (1000 + bulk_index)
            rel = "docs/archive/%s/change/%s.json" % (batch_dir, cid)
            write_json(root, rel, {"id": cid, "status": "closed"})
            entries[cid] = {"status": "closed", "file": rel, "version": batch_dir}
        topics = {"Core": {"design_doc": DESIGN, "changes": core_by_batch[b]}} \
            if core_by_batch[b] else {}
        write_json(root, "docs/archive/%s/index.json" % batch_dir, {
            "$schema": "adflow-archive-batch-v1", "release": batch_dir,
            "archived_at": "2026-11-01", "cards": entries, "tasks": {}, "topics": topics})
    return active_ids, core_total


def classify(root, path):
    try:
        return Path(path).relative_to(root)
    except ValueError:
        return None


def measure(root, args):
    counts = {"archive_dir": 0, "manifest": 0, "card": 0, "active": 0}
    original_read = Path.read_text
    original_bytes = Path.read_bytes
    original_glob = Path.glob
    original_rglob = Path.rglob
    depth = [0]

    def note(path):
        rel = classify(root, path)
        if rel is None:
            return
        parts = Path(rel).parts
        if parts[:2] == ("docs", "archive"):
            if len(parts) == 4 and parts[-1] == "index.json":
                counts["manifest"] += 1
            elif len(parts) == 5 and parts[-1].endswith(".json"):
                counts["card"] += 1
        elif (parts[:2] == ("docs", "devel") and len(parts) == 4
              and parts[2] in ("change", "task") and parts[-1].endswith(".json")):
            counts["active"] += 1

    def counted(original):
        # 同一次读取可能经 read_text 再调用 read_bytes（不同 Python 版本实现不同），只计最外层。
        def wrapper(self, *a, **k):
            if depth[0] == 0:
                note(self)
            depth[0] += 1
            try:
                return original(self, *a, **k)
            finally:
                depth[0] -= 1
        return wrapper

    def walk(original):
        def wrapper(self, *a, **k):
            rel = classify(root, self)
            if rel is not None and Path(rel).parts[:2] == ("docs", "archive"):
                counts["archive_dir"] += 1
            return original(self, *a, **k)
        return wrapper

    out = StringIO()
    with mock.patch.object(Path, "read_text", counted(original_read)), \
            mock.patch.object(Path, "read_bytes", counted(original_bytes)), \
            mock.patch.object(Path, "glob", walk(original_glob)), \
            mock.patch.object(Path, "rglob", walk(original_rglob)):
        with redirect_stdout(out):
            code = av.main([str(root), *args, "--json"])
    return code, counts, json.loads(out.getvalue())


def latency(root, args, runs, expect=0):
    """独立 CLI 进程计时：先预热一次，再测 runs 次；退出码异常计入 failures。"""
    cmd = [sys.executable, str(TOOL), str(root), *args, "--json"]
    codes = [subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode]
    values = []
    for _ in range(runs):
        start = time.perf_counter()
        codes.append(subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode)
        values.append((time.perf_counter() - start) * 1000)
    values.sort()
    if not values:
        return {"runs": 0, "p50": None, "p95": None, "min": None, "max": None,
                "p95_reliable": False, "unexpected_exits": sorted({c for c in codes if c != expect})}
    p95 = values[min(len(values) - 1, max(0, int(round(0.95 * len(values))) - 1))]
    return {"runs": len(values), "p50": round(statistics.median(values), 2), "p95": round(p95, 2),
            "min": round(values[0], 2), "max": round(values[-1], 2), "p95_reliable": len(values) >= 20,
            "unexpected_exits": sorted({c for c in codes if c != expect})}


def ids_of(data):
    return [c["id"] for c in data.get("topic", {}).get("cards", [])]


def expected_reads(root):
    """按夹具实际文件计算正对照读数：非空批次清单数与归档卡正文数。"""
    manifests = sorted((root / "docs" / "archive").glob("*/index.json"))
    cards = [p for p in (root / "docs" / "archive").glob("*/*/*.json") if p.name != "index.json"]
    return len(manifests), len(cards)


def evaluate(archived, batches=20, runs=5, measure_fn=None, latency_fn=None):
    """构造一档夹具并判定：返回该档结果，failures 非空即该档失败。"""
    measure_fn = measure_fn or measure
    latency_fn = latency_fn or latency
    with tempfile.TemporaryDirectory() as tmp:
        root = (Path(tmp) / "project").resolve()
        active_ids, core_total = build(root, archived, batches)
        history_ids = ["C9%03d" % (i + 1) for i in range(core_total)]
        manifests, bodies = expected_reads(root)
        cases = {
            "default": (["--topic", "Core"], sorted(active_ids + history_ids)),
            "active": (["--topic", "Core", "--scope", "active"], sorted(active_ids)),
            "history": (["--topic", "Core", "--scope", "history"], sorted(history_ids)),
        }
        reads, codes, hits, lat, failures = {}, {}, {}, {}, []
        for name, (cli, expected) in cases.items():
            try:
                code, counter, data = measure_fn(root, cli)
            except Exception as exc:  # noqa: BLE001  测量失败本身即判失败
                code, counter, data = None, {}, {}
                failures.append("%s: 测量异常 %r" % (name, exc))
            reads[name], codes[name], hits[name] = counter, code, sorted(ids_of(data))
            if code != 0:
                failures.append("%s: 退出码 %r（期望 0）" % (name, code))
            if hits[name] != expected:
                failures.append("%s: 命中 %r，期望 %r" % (name, hits[name], expected))
            lat[name] = latency_fn(root, cli, runs)
            if lat[name].get("unexpected_exits"):
                failures.append("%s: 计时进程退出码异常 %r" % (name, lat[name]["unexpected_exits"]))
        default, active, history = reads["default"], reads["active"], reads["history"]
        if (default.get("manifest"), default.get("card")) != (manifests, bodies):
            failures.append("default: 读数 manifest/card=%r/%r，实际文件 %d/%d（计数器失效或读取范围变化）"
                            % (default.get("manifest"), default.get("card"), manifests, bodies))
        if active.get("archive_dir") or active.get("manifest") or active.get("card"):
            failures.append("active: 触碰归档 %r" % active)
        if (history.get("manifest"), history.get("card")) != (manifests, 0):
            failures.append("history: 读数 manifest/card=%r/%r，期望 %d/0"
                            % (history.get("manifest"), history.get("card"), manifests))
        return {
            "archived": archived, "batches": batches,
            "expected": {"manifests": manifests, "card_bodies": bodies,
                         "hits": {k: v[1] for k, v in cases.items()}},
            "hits": hits, "reads": reads, "latency_ms": lat, "exit_codes": codes,
            "failures": failures,
        }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Topic query benchmark (T03)")
    ap.add_argument("--tiers", default="0,500,2000,5000")
    ap.add_argument("--batches", type=int, default=20)
    ap.add_argument("--runs", type=int, default=20)
    ap.add_argument("--out-dir", default=str(REPO / "local/bench"))
    args = ap.parse_args(argv)

    tiers = [int(value) for value in args.tiers.split(",") if value.strip()]
    rows = []
    for archived in tiers:
        row = evaluate(archived, args.batches, args.runs)
        rows.append(row)
        reads, lat = row["reads"], row["latency_ms"]

        def p50(name):
            return "%.2fms" % lat[name]["p50"] if lat[name]["p50"] is not None else "-"
        print("archived=%-5d active(reads=%s, p50=%s) history(reads=%s, p50=%s) default(reads=%s, p50=%s)"
              % (archived, reads["active"], p50("active"), reads["history"], p50("history"),
                 reads["default"], p50("default")))
        for reason in row["failures"]:
            print("FAIL archived=%d %s" % (archived, reason))
    failed = any(row["failures"] for row in rows)

    payload = {
        "tool": "bench_topic_query", "version": av.VERSION,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "batches": args.batches, "runs": args.runs, "tiers": rows,
        "acceptance": {"passed": not failed,
                       "rule": "exact hit IDs and exit 0 per scope; default reads every manifest and "
                               "archived body (positive control); active touches no archive; "
                               "history reads manifests only"},
    }
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path = out_dir / ("topic-query-%s.json" % stamp)
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Topic query benchmark", "",
             "- generated: %s" % payload["generated_at"],
             "- batches: %d · measured CLI runs per case: %d (after 1 warm-up)" % (args.batches, args.runs),
             "- python: %s" % payload["python"],
             "- rule: %s" % payload["acceptance"]["rule"],
             "- p95 is indicative only when runs < 20; synthetic latency does not predict real-project savings", "",
             "| archived | hits default/active/history | default reads (manifest/card) "
             "| active reads (dir/manifest/card) | history reads (manifest/card) "
             "| p50 default/active/history (ms) | max default/active/history (ms) | result |",
             "|---|---|---|---|---|---|---|---|"]

    def ms(row, name, key):
        value = row["latency_ms"][name][key]
        return "-" if value is None else "%.2f" % value
    for row in rows:
        r = row["reads"]
        lines.append("| %d | %d/%d/%d | %s/%s | %s/%s/%s | %s/%s | %s/%s/%s | %s/%s/%s | %s |" % (
            row["archived"], len(row["hits"]["default"]), len(row["hits"]["active"]),
            len(row["hits"]["history"]),
            r["default"].get("manifest"), r["default"].get("card"),
            r["active"].get("archive_dir"), r["active"].get("manifest"), r["active"].get("card"),
            r["history"].get("manifest"), r["history"].get("card"),
            ms(row, "default", "p50"), ms(row, "active", "p50"), ms(row, "history", "p50"),
            ms(row, "default", "max"), ms(row, "active", "max"), ms(row, "history", "max"),
            "PASS" if not row["failures"] else "FAIL: " + "; ".join(row["failures"])))
    md_path = out_dir / ("topic-query-%s.md" % stamp)
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("benchmark: %s" % json_path)
    print("summary:   %s" % md_path)
    print("acceptance: %s" % ("PASS" if not failed else "FAIL"))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())

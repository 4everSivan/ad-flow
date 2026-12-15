"""主题查询基准的自检（P2-5）：读数正对照、命中卡号与退出码，测量失效时必须判失败。"""
from contextlib import redirect_stdout
import io
import json
import unittest
from pathlib import Path
from unittest import mock

import bench_topic_query as bench


def no_latency(root, args, runs, expect=0):
    return {"runs": 0, "p50": None, "p95": None, "min": None, "max": None,
            "p95_reliable": False, "unexpected_exits": []}


class BenchTests(unittest.TestCase):
    def test_counts_match_actual_reads_and_hits(self):
        row = bench.evaluate(40, batches=4, runs=0, latency_fn=no_latency)
        self.assertEqual(row["failures"], [])
        self.assertEqual((row["expected"]["manifests"], row["expected"]["card_bodies"]), (4, 40))
        self.assertEqual((row["reads"]["default"]["manifest"], row["reads"]["default"]["card"]), (4, 40))
        self.assertEqual((row["reads"]["history"]["manifest"], row["reads"]["history"]["card"]), (4, 0))
        self.assertEqual(row["reads"]["active"]["archive_dir"] + row["reads"]["active"]["manifest"]
                         + row["reads"]["active"]["card"], 0)
        self.assertEqual(row["hits"]["default"], ["C001", "C002", "C003", "C9001", "C9002", "C9003",
                                                  "C9004", "C9005"])
        self.assertEqual(row["hits"]["history"], ["C9001", "C9002", "C9003", "C9004", "C9005"])

    def test_zero_archive_tier_has_no_history(self):
        row = bench.evaluate(0, batches=4, runs=0, latency_fn=no_latency)
        self.assertEqual(row["failures"], [])
        self.assertEqual(row["hits"]["history"], [])

    def test_broken_counter_fails(self):
        # 复刻修复前的计数方式：只拦截 read_text，而校验器实际以 read_bytes 读取，读数漏计。
        def old_measure(root, args):
            counts = {"archive_dir": 0, "manifest": 0, "card": 0, "active": 0}
            original = Path.read_text

            def read_text(self, *a, **k):
                parts = self.relative_to(root).parts if str(self).startswith(str(root)) else ()
                if parts[:2] == ("docs", "archive"):
                    counts["manifest" if parts[-1] == "index.json" else "card"] += 1
                return original(self, *a, **k)
            with mock.patch.object(Path, "read_text", read_text):
                out = io.StringIO()
                with redirect_stdout(out):
                    code = bench.av.main([str(root), *args, "--json"])
            return code, counts, json.loads(out.getvalue())

        row = bench.evaluate(40, batches=4, runs=0, measure_fn=old_measure, latency_fn=no_latency)
        self.assertTrue(any("计数器失效" in f for f in row["failures"]), row["failures"])

    def test_wrong_hits_and_unexpected_exit_fail(self):
        def wrong(root, args):
            code, counts, data = bench.measure(root, args)
            data = dict(data, topic=dict(data["topic"], cards=data["topic"]["cards"][:-1]))
            return (4 if "active" in args else code), counts, data
        row = bench.evaluate(40, batches=4, runs=0, measure_fn=wrong, latency_fn=no_latency)
        text = "\n".join(row["failures"])
        self.assertIn("default: 命中", text)
        self.assertIn("active: 退出码 4", text)

        def crashing(root, args, runs, expect=0):
            return dict(no_latency(root, args, runs), unexpected_exits=[1])
        row = bench.evaluate(40, batches=4, runs=0, latency_fn=crashing)
        self.assertTrue(any("计时进程退出码异常" in f for f in row["failures"]))

    def test_main_returns_nonzero_on_failure(self):
        with mock.patch.object(bench, "evaluate", return_value={
                "archived": 1, "batches": 1, "expected": {}, "hits": {"default": [], "active": [], "history": []},
                "reads": {k: {} for k in ("default", "active", "history")},
                "latency_ms": {k: {"p50": None, "max": None} for k in ("default", "active", "history")},
                "exit_codes": {}, "failures": ["default: 计数器失效"]}):
            import tempfile
            with tempfile.TemporaryDirectory() as out, mock.patch("sys.stdout"):
                self.assertEqual(bench.main(["--tiers", "1", "--runs", "0", "--out-dir", out]), 1)
                self.assertTrue(list(Path(out).glob("topic-query-*.md")))


if __name__ == "__main__":
    unittest.main()

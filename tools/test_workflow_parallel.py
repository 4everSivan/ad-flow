"""两个实际工作树独立提交，再以三卡组合验证依赖、返工、确认与交付。"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile

from workflow_fixture import WorkflowFixture


class ParallelDeliveryTests(WorkflowFixture):
    def test_completion_waits_for_recovered_signoff(self):
        ids = ["T01", "T02"]
        self.register([self.row("T01", "single", "main"),
                       self.row("T02", "single", "main", [dict(id="T01", kind="completion")])])
        self.cli("--card", "T01", "--claim", "alpha")
        self.deliver("T01", "401", "def value(): return 7", "__import__('T01').value()", 7)
        self.assertIn("正式完成", self.refused("--card", "T02", "--claim", "alpha"))
        card = self.read(self.rel)
        self.proof(card).update(user_quote="确认 T01", signoff="Fixture", signoff_run_id="401")
        self.write_json(self.rel, card)
        args = ("--card", "T01", "--actor", "alpha", "--to", "completed")
        self.cli(*args, "--record")
        other = self.read(self.path("T02"))
        key = self.interrupt(args + ("--sync",), "index.json")
        self.assertTrue(key)
        self.assertEqual(self.read(self.rel)["status"], "completed")
        self.assertEqual(self.read(self.idx)["tasks"]["T01"]["status"], "in_progress")
        self.assertTrue(self.cli("--recover", key)["recovered"])
        self.assertIn("没有可恢复的写入清单", self.refused("--recover", key))
        self.assertEqual(self.read(self.idx)["tasks"]["T01"]["status"], "completed")
        self.assertEqual(self.read(self.path("T02")), other)
        self.assertEqual([r["id"] for r in self.cli("--ready")["ready"]["cards"]], ["T02"])
        self.cli("--card", "T02", "--claim", "alpha")
        self.deliver("T02", "402", "from T01 import value\ndef result(): return value() * 3",
                     "__import__('T02').result()", 21)
        self.close("T02", "确认 T02")
        self.archive(ids)

    def test_stage_and_change_join_rework_and_release(self):
        ids = ["T01", "C001", "T02"]
        data, client = "feat/data", "feat/client"
        contract = dict(id="T01", kind="contract", rule="R1.1", version=self.baseline)
        self.register([self.row("T01", "stage", data),
                       self.row("C001", "standard", client, [contract]),
                       self.row("T02", "stage", data, [dict(id="T01", kind="implementation"),
                                                      dict(id="C001", kind="integration")])])
        self.assertEqual(self.read(self.idx)["milestones"]["M1"]["tasks"], ["T01", "T02"])
        self.git("checkout", "-qb", data)
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        peer = WorkflowFixture()
        peer.root = Path(outside.name) / "client"
        self.addCleanup(peer.doCleanups)
        self.git("worktree", "add", "-q", "-b", client, str(peer.root), "main")
        self.assertIn("T02", self.cli("--ready")["ready"]["schedule"]["waiting"])
        self.assertIn("等待已验证", self.refused("--card", "T02", "--claim", "alpha"))
        self.cli("--card", "T01", "--claim", "alpha")
        self.assertIn("另一工作树", peer.refused("--card", "T01", "--claim", "beta"))
        peer.cli("--card", "C001", "--claim", "alpha")
        edge = peer.cli("--context", "C001")["context"]["dependency_plan"]["edges"][0]
        self.assertEqual(edge["contract"], "输出为整数")
        self.assertTrue(edge["integration_required"])

        # 两侧均只看得到自己的业务代码，服务端实测与客户端契约样例可同时完成。
        with ThreadPoolExecutor(max_workers=2) as pool:
            provider = pool.submit(self.deliver, "T01", "101", "def value(): return 4",
                                   "__import__('T01').value()", 4)
            consumer = pool.submit(peer.deliver, "C001", "102", "def double(n): return n * 2",
                                   "__import__('C001').double(3)", 6)
            first, second = provider.result(), consumer.result()
        self.assertFalse((peer.root / "T01.py").exists())
        self.assertFalse((self.root / "C001.py").exists())
        self.assertTrue(peer.cli("--resume", "C001")["resume"]["dependency_plan"]["delivery"])
        self.assertEqual([r["id"] for r in self.cli("--ready")["ready"]["cards"]], ["T02"])
        self.cli("--card", "T02", "--claim", "alpha")
        self.deliver("T02", "103", "def transform(n): return n + 1", "__import__('T02').transform(2)", 3)
        incomplete = dict(members=ids, run_id="200", evidence="样例通过")
        self.assertIn("依赖", self.refused(*self.handoff("T02", "alpha", integration=incomplete)))

        self.git("merge", "-q", "--no-ff", "-m", "join client and data", client)
        self.assertEqual(self.git("rev-parse", "HEAD^2"), peer.git("rev-parse", "HEAD"))
        self.assertEqual(self.codes(), set())
        self.assertEqual(self.cli("--resume", "T01")["resume"]["tested_commit"], first)
        self.assertEqual(self.cli("--resume", "C001")["resume"]["tested_commit"], second)
        self.assertIn("CONTRACT_INCOMPLETE", self.codes("--card", "T01", "--to", "completed", expect=4))
        expression = "__import__('C001').double(__import__('T02').transform(__import__('T01').value()))"
        self.integrate(ids, "201", self.run_app(expression, 10))
        # 模拟只驳回上游，消费者的单卡结果保留，旧组合不可签收。
        client_card = self.read(self.change_path)
        self.cli(*self.handoff("T01", "alpha", rejection="输入改为 5"))
        self.assertEqual(self.read(self.change_path), client_card)
        for cid in ("T02", "C001"):
            view = self.cli("--resume", cid)["resume"]
            self.assertEqual(view["evidence_state"], "stale")
            self.assertTrue(view["dependency_plan"]["delivery"])
        self.assertIn("RELEASE_NOT_TERMINAL", self.codes("--release", self.version, expect=4))
        replacement = self.deliver("T01", "104", "def value(): return 5", "__import__('T01').value()", 5)
        self.assertNotEqual(first, replacement)
        self.assertEqual(self.cli("--resume", "C001")["resume"]["evidence_state"], "stale")
        self.integrate(ids, "202", self.run_app(expression, 12))
        for cid in ids:
            binding = self.read(self.path(cid))["handoff"]["integration"]
            self.assertEqual(binding["versions"]["T01"]["commit"], replacement)
            self.assertEqual(binding["versions"]["C001"]["commit"], second)

        quote = "确认 T01、C001、T02 本轮结果"
        self.close("T01", quote)
        self.assertFalse(self.proof(self.read(self.change_path)).get("user_quote"))
        self.assertIn("RELEASE_NOT_TERMINAL", self.codes("--release", self.version, expect=4))
        self.close("C001", quote)
        self.close("T02", quote)
        receipt = self.cli("--card", ",".join(ids), "--receipt")["receipt"]
        for cid, run in zip(ids, ("104", "102", "103")):
            self.assertIn("### " + cid, receipt)
            self.assertEqual(self.proof(self.read(self.path(cid)))["signoff_run_id"], run)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--ff-only", data)
        self.run_app(expression, 12)
        self.archive(ids)

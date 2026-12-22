"""🧠 Chọn model Claude (Claude CLI giả)."""
import json
import types
from unittest import mock

from app import claude_cli as CC

from .helpers import Case


def cli(out, code=0):
    return mock.patch.object(CC.subprocess, "run", return_value=types.SimpleNamespace(stdout=out, stderr="", returncode=code))


class Model(Case):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(CC, "claude_path", lambda: "claude")
        p.start()
        self.addCleanup(p.stop)

    def test_ten_model_that(self):
        out = json.dumps({"result": "OK", "modelUsage": {"claude-nho": {"costUSD": 0.001}, "claude-lon": {"costUSD": 0.02}}})
        with cli(out) as run:
            self.assertEqual(CC.test_model("opus")["model"], "claude-lon")
            self.assertEqual(run.call_args.args[0][-2:], ["--model", "opus"])
            CC.test_model("")
            self.assertNotIn("--model", run.call_args.args[0])

    def test_loi(self):
        for out, code in ((json.dumps({"is_error": True, "result": "model not found"}), 1), ("", 1), ("[]", 0)):
            with self.subTest(out), cli(out, code), self.assertRaises(RuntimeError):
                CC.test_model("sai")
        with self.assertRaises(ValueError):
            CC.test_model("--danger x")

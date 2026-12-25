"""⏱️ Claude tra web quá lâu: giới hạn số lần tra, tự thử lại bản gọn, báo lỗi dễ hiểu."""
import json
import subprocess
from unittest import mock

from app import claude_cli, extras

from .helpers import Case

IDEAS = json.dumps([{"title": "十四歳の弟子が師匠に勝った日", "sport": "soccer"}], ensure_ascii=False)


class Timeout(Case):
    def test_qua_gio_thi_thu_lai_ban_gon(self):
        for fn in (lambda: extras.suggest_ideas("ja", "サッカー"), lambda: extras.trending_ideas("ja", "soccer")["ideas"],
                   lambda: extras.calendar_ideas("ja", "soccer")["ideas"]):
            extras._save_history([])
            with mock.patch.object(extras, "ask", side_effect=[claude_cli.ClaudeTimeout("x"), IDEAS]) as a:
                self.assertEqual(len(fn()), 1)
            first, second = a.call_args_list[:2]            # gợi ý ý tưởng còn thiếu thì hỏi bù thêm lượt nữa
            self.assertIn("調べ方の上限", first.args[0])
            self.assertNotIn("今回は急ぎ", first.args[0])
            self.assertIn("今回は急ぎ", second.args[0])
            self.assertLess(second.kwargs["timeout"], first.kwargs["timeout"])

    def test_loi_khac_khong_thu_lai(self):
        with mock.patch.object(extras, "ask", side_effect=RuntimeError("hết lượt")) as a, self.assertRaisesRegex(RuntimeError, "hết lượt"):
            extras.suggest_ideas("ja", "サッカー")
        self.assertEqual(a.call_count, 1)

    def test_thong_bao_de_hieu(self):
        with open(claude_cli.__file__, encoding="utf-8") as f:
            ns = {"__name__": "app.claude_cli_real", "__package__": "app"}
            exec(compile(f.read(), "claude_cli.py", "exec"), ns)                       # bản thật (bản trong test đã bị chặn)
        ns["claude_path"] = lambda: "claude"
        with mock.patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired(["claude"], 600)), self.assertRaises(RuntimeError) as e:
            ns["ask"]("x")
        self.assertIn("sau 10 phút", str(e.exception))
        self.assertNotIn("claude'", str(e.exception))

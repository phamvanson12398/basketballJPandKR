"""➕ Gợi ý ý tưởng: thiếu thì tự hỏi bù, quá giờ không bỏ cuộc, ghi rõ vì sao ra ít."""
import json
from unittest import mock

from app import claude_cli, extras

from .helpers import Case, make


def J(*titles):
    return json.dumps([{"title": t, "subject": t, "sport": "soccer"} for t in titles], ensure_ascii=False)


class TopUp(Case):
    def run_(self, answers, count=3, **kw):
        info = {}
        with mock.patch.object(extras, "ask", side_effect=answers) as a:
            r = extras.suggest_ideas("ja", "サッカー", count=count, info=info, **kw)
        return r, info, a.call_args_list

    def test_thieu_thi_hoi_bu(self):
        make(title="佐藤の年俸の秘密", sport="soccer")
        r, info, calls = self.run_([J("佐藤の年俸の秘密", "鈴木の少年時代", "佐藤の年俸の秘密"), J("田中の恩師", "高橋の決断")])
        self.assertEqual([x["title"] for x in r], ["鈴木の少年時代", "田中の恩師", "高橋の決断"])
        self.assertEqual(len(calls), 2)
        bu = calls[1].args[0]
        self.assertIn("今回は急ぎ", bu)                                     # lượt bù chỉ xin phần thiếu
        self.assertIn("鈴木の少年時代", bu.split("すでに出したので")[1])       # và dặn không lặp lại ý tưởng đã có
        self.assertEqual((info["rounds"], info["got"], info["asked"], info["timeouts"]), (2, 3, 3, 0))
        self.assertEqual(info["drop_dup"], 2)

    def test_du_thi_chi_hoi_1_lan(self):
        r, info, calls = self.run_([J("A選手の話", "B選手の話", "C選手の話", "D選手の話")])
        self.assertEqual((len(r), len(calls), info["rounds"]), (3, 1, 1))

    def test_qua_gio_khong_bo_cuoc(self):
        r, info, calls = self.run_([claude_cli.ClaudeTimeout("x"), J("A選手の話", "B選手の話"), J("C選手の話")])
        self.assertEqual(len(r), 3)
        self.assertEqual((info["timeouts"], info["rounds"]), (1, 2))
        self.assertLess(calls[1].kwargs["timeout"], calls[0].kwargs["timeout"])

    def test_hoi_bu_loi_van_giu_y_tuong(self):
        r, info, _ = self.run_([J("A選手の話"), RuntimeError("hết lượt")])
        self.assertEqual(len(r), 1)
        self.assertIn("hết lượt", info["error"])

    def test_qua_gio_het_thi_bao_loi(self):
        t = claude_cli.ClaudeTimeout("x")
        with self.assertRaises(claude_cli.ClaudeTimeout):
            self.run_([t, t, t])

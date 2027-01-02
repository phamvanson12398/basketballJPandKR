"""👤 Bóng chày: gợi ý ý tưởng lần lượt từng cầu thủ chưa làm video."""
import json
import random
from unittest import mock

from app import extras, roster as RO

from .helpers import Case


def PL(*names):
    return json.dumps({"players": [{"name": n, "team": "巨人", "era": "2000年代", "known": "有名"} for n in names]}, ensure_ascii=False)


def IDEAS(*subs):
    return json.dumps([{"title": f"{s}が明かした両親とのお金の話", "subject": s, "sport": "baseball"} for s in subs], ensure_ascii=False)


class Roster(Case):
    def test_lap_danh_sach_va_bo_trung(self):
        with mock.patch("app.claude_cli.ask", return_value=PL("山田太郎", "佐藤一郎", "山田 太郎")):
            self.assertEqual(RO.build("ja", "ja", log=lambda *a: None), 2)
        with mock.patch("app.claude_cli.ask", return_value=PL("佐藤一郎", "鈴木次郎")) as a:
            self.assertEqual(RO.build("ja", "ja", log=lambda *a: None), 1)   # bổ sung: không thêm người đã có
        self.assertIn("山田太郎", a.call_args.args[0])                          # dặn AI không đưa lại người đã có
        self.assertEqual([p["name"] for p in RO.players("ja", "ja")], ["山田太郎", "佐藤一郎", "鈴木次郎"])

    def test_boc_nguoi_chua_lam_va_xoay_vong(self):
        names = [f"選手{i:02d}" for i in range(30)]
        with mock.patch("app.claude_cli.ask", return_value=PL(*names)):
            RO.build("ja", "ja", log=lambda *a: None)
        with mock.patch.object(RO, "made_people", return_value=["選手00", "選手01"]):
            a = RO.pick("ja", "ja", "tiktok", 10, log=lambda *a: None, rng=random.Random(1))
            self.assertEqual({"選手00", "選手01"} & {p["name"] for p in a}, {"選手00", "選手01"})   # người đã làm vẫn đào chuyện khác
            self.assertEqual(sum(1 for p in a if p["_made"]), 2)                                  # nhưng phần lớn là người mới
            RO.record("ja", "ja", "tiktok", a, [{"subject": p["name"]} for p in a[:7]])
            b = RO.pick("ja", "ja", "tiktok", 10, log=lambda *a: None, rng=random.Random(2))
            self.assertFalse({p["name"] for p in a} & {p["name"] for p in b})   # lần sau bốc người khác
            miss = [p["name"] for p in a[7:]]
            RO.record("ja", "ja", "tiktok", [p for p in RO.players("ja", "ja") if p["name"] in miss], [])
            self.assertFalse(set(miss) & {p["name"] for p in RO.left("ja", "ja", "tiktok")})   # 2 lần không có chuyện → bỏ qua
            self.assertTrue(set(miss) & {p["name"] for p in RO.left("ja", "ja", "facebook")})  # nền tảng khác tính riêng

    def test_gan_vao_goi_y(self):
        names = [f"選手{i:02d}" for i in range(40)]
        with mock.patch("app.claude_cli.ask", return_value=PL(*names)):
            RO.build("ja", "ja", log=lambda *a: None)
        info = {}
        def answer(prompt, **kw):                                             # AI trả chuyện cho 3 người đầu trong danh sách được giao
            part = prompt.split("今回の主役")[1]
            return IDEAS(*[n for n in names if f"- {n}" in part][:3])
        with mock.patch.object(extras, "ask", side_effect=answer) as a:
            r = extras.suggest_ideas("ja", "プロ野球", count=3, story="roster", info=info)
        p = a.call_args.args[0]
        self.assertIn("今回の主役", p)
        self.assertIn("本人が明かした", p.replace("本人・家族が明かした", "本人が明かした"))
        self.assertEqual(len(r), 3)
        self.assertEqual(r[0]["story_type"], "money")                        # video viết kiểu tiền & chuyện đời
        self.assertEqual((info["roster"]["total"], info["roster"]["picked"], info["roster"]["got"]), (40, 7, 3))

    def test_tu_bat_cho_luong_thuong_va_luot_bu_nguoi_moi(self):
        names = [f"選手{i:02d}" for i in range(60)]
        with mock.patch("app.claude_cli.ask", return_value=PL(*names)):
            RO.build("ja", "ja", log=lambda *a: None)
        groups = []

        def answer(prompt, **kw):                                             # lượt 1 chỉ ra 2 ý tưởng → tool hỏi bù
            part = prompt.split("今回の主役")[1]
            g = [n for n in names if f"- {n}（" in part]
            groups.append(g)
            self.assertIn("年俸・契約金", part)                                # 💰 → dặn đúng chuyện lương, thưởng
            return IDEAS(*g[:2])
        info = {}
        with mock.patch.object(extras, "ask", side_effect=answer):
            r = extras.suggest_ideas("ja", "プロ野球", count=5, story="salary", info=info)
        self.assertGreaterEqual(len(groups), 2)
        self.assertFalse(set(groups[0]) & set(groups[1]))                    # lượt bù giao nhóm người mới
        self.assertGreaterEqual(len(r), 4)
        self.assertEqual(info["roster"]["got"], len(r))

    def test_chua_lap_duoc_danh_sach_van_goi_y(self):
        info = {}
        with mock.patch("app.claude_cli.ask", side_effect=RuntimeError("AI lỗi")), \
                mock.patch.object(extras, "ask", return_value=IDEAS("A")) as a:
            r = extras.suggest_ideas("ja", "プロ野球", count=1, story="money", info=info)
        self.assertEqual(len(r), 1)
        self.assertNotIn("今回の主役", a.call_args.args[0])

    def test_cau_thu_nhieu_chuyen(self):
        from .helpers import make
        make(title="選手00が明かした契約金の使い道", subjects=["選手00"])
        with mock.patch("app.claude_cli.ask", return_value=PL(*[f"選手{i:02d}" for i in range(30)])):
            RO.build("ja", "ja", log=lambda *a: None)
        with mock.patch.object(RO, "made_people", return_value=["選手00"]), \
                mock.patch.object(RO, "told", return_value=["選手00が明かした契約金の使い道"]):
            a = RO.pick("ja", "ja", "tiktok", 10, log=lambda *a: None)
            txt = RO.block(a)
        self.assertIn("- 選手00", txt)
        self.assertIn("別の出来事を探す", txt.split("- 選手00")[1].split("\n- ")[0])      # dặn tìm chuyện khác, kèm chuyện đã làm
        self.assertIn("契約金の使い道", txt)
        self.assertEqual(RO.stats("ja", "ja", "tiktok")["total"], 30)

    def test_khong_phai_bong_chay_thi_nhu_tien(self):
        info = {}
        with mock.patch.object(extras, "ask", return_value=IDEAS("A")) as a:
            extras.suggest_ideas("ja", "サッカー", count=1, story="roster", info=info)
        self.assertNotIn("今回の主役", a.call_args.args[0])
        self.assertNotIn("roster", info)

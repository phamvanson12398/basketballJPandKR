"""📊 Số liệu TikTok."""
import json
from unittest import mock

from app import extras, stats
from app import project as P
from app.config import save_settings

from .helpers import Case, make


def rec(i, views, hook="money", lang="ja", **kw):
    return {"id": f"v{i}", "title": f"題{i}", "lang": lang, "sport": "baseball", "genre": "sports", "kind": "money", "sec": 65,
            "first": f"一文目{i}", "hook": hook, "ai_cover": False, "views": views, **kw}


GOOD = [rec(i, 100000 + i, "money") for i in range(3)] + [rec(i, 100 + i, "question") for i in range(3, 6)]


class Parse(Case):
    def test_luot_xem(self):
        for s, n in {"12345": 12345, "12.345": 12345, "12,345": 12345, "1.234.567": 1234567, "12,3K": 12300, "12.3k": 12300,
                     "1.2M": 1200000, "1,2tr": 1200000, "3.4万": 34000, "2만": 20000, " 900 ": 900, "": None, None: None}.items():
            with self.subTest(s):
                self.assertEqual(stats.parse_views(s), n)
        for s in ("abc", "12x", "-5", "."):
            with self.subTest(s), self.assertRaises(ValueError):
                stats.parse_views(s)

    def test_giay_va_phan_tram(self):
        for s, n in {"18,75": 18.75, "18.75s": 18.75, "0:18": 18, "1:05": 65, "9,2%": 9.2, "": None}.items():
            with self.subTest(s):
                self.assertEqual(stats._dec(s, "x", 100), n)
        with self.assertRaises(ValueError):
            stats._dec("120", "% xem hết", 100)

    def test_kieu_mo_dau(self):
        for s, k in {"年俸40億円を断った男": "money", "연봉 100억 원": "money", "Er verdient 5 Millionen Euro": "money",
                     "「もう投げられない」と彼は言った": "quote", "なぜ彼は消えたのか？": "question", "背番号51の秘密": "number",
                     "一度も笑わなかった投手がいる": "person", "彼は最後まで投げた": "statement"}.items():
            with self.subTest(s):
                self.assertEqual(stats.hook_of(s), k)


class Save(Case):
    def test_luu_va_danh_dau_da_dang(self):
        p = make(sec=6.0, output="render/a.mp4")
        stats.save(p["id"], {"views": "12,3K", "avg_sec": "18,75", "full_pct": "9,2"})
        r = stats.load()[0]
        self.assertEqual((r["views"], r["avg_sec"], r["full_pct"], r["sec"]), (12300, 18.75, 9.2, 60.0))
        self.assertTrue(P.load(p["id"])["posted"])
        self.assertEqual(stats.items_view()[0]["views"], 12300)
        stats.save(p["id"], {"views": "", "avg_sec": "", "full_pct": ""})       # xóa hết số → bỏ khỏi sổ
        self.assertEqual(stats.load(), [])

    def test_xoa_video_van_giu_so_lieu(self):
        import shutil
        p = make(output="render/a.mp4")
        stats.save(p["id"], {"views": "100"})
        shutil.rmtree(P.pdir(p["id"]))
        self.assertTrue(stats.items_view()[0]["gone"])
        stats.save(p["id"], {"views": "200"})
        self.assertEqual((stats.load()[0]["views"], stats.load()[0]["title"]), (200, "テスト"))

    def test_file_hong_thi_khong_ghi_de(self):
        stats.FILE.write_text("{hỏng", encoding="utf-8")
        p = make(output="render/a.mp4")
        with self.assertRaises(ValueError):
            stats.save(p["id"], {"views": "1"})
        self.assertEqual(stats.FILE.read_text(encoding="utf-8"), "{hỏng")
        self.assertEqual(stats.idea_block("ja"), "")              # gợi ý ý tưởng vẫn chạy bình thường


class Report(Case):
    def test_it_video_thi_chua_ket_luan(self):
        self.assertFalse(stats.report("ja", GOOD[:5])["ready"])
        r = stats.report("ja", GOOD[:5] + [rec(9, 5, "quote")])
        self.assertEqual({x["key"]: x["verdict"] for x in r["dims"]["hook"]}["quote"], "few")

    def test_an_va_yeu(self):
        r = stats.report("ja", GOOD)
        self.assertEqual({x["key"]: x["verdict"] for x in r["dims"]["hook"]}, {"money": "good", "question": "bad"})
        self.assertNotIn("topic", r["dims"])                      # cả 6 video cùng 1 lĩnh vực → không có gì để so
        self.assertEqual(r["top"][0]["id"], "v2")
        self.assertFalse({x["id"] for x in r["top"]} & {x["id"] for x in r["low"]})

    def test_khong_tron_ngon_ngu(self):
        r = stats.report("ko", GOOD + [rec(i, i, lang="ko") for i in range(20, 23)])
        self.assertEqual((r["n"], r["ready"]), (3, False))

    def test_bang_nhau_thi_khong_khen_chê(self):
        r = stats.report("ja", [rec(i, 500, "money" if i < 3 else "question") for i in range(6)])
        self.assertEqual({x["verdict"] for x in r["dims"]["hook"]}, {"mid"})


class Prompt(Case):
    def ideas_prompt(self):
        with mock.patch.object(extras, "ask", return_value="[]") as ask:
            extras.suggest_ideas("ja", "プロ野球")
        return ask.call_args.args[0]

    def test_dua_vao_goi_y_y_tuong(self):
        self.assertNotIn("このチャンネルの実績", self.ideas_prompt())
        stats.FILE.write_text(json.dumps(GOOD), encoding="utf-8")
        s = self.ideas_prompt()
        self.assertIn("1文目の型で伸びている: お金の数字（3本）", s)
        self.assertIn("100,002回再生", s)
        save_settings({"learn_stats": False})
        self.assertNotIn("このチャンネルの実績", self.ideas_prompt())

    def test_sao_luu_gom_so_lieu(self):
        from app import backup
        self.assertIn("video_stats.json", backup.LIB_FILES)

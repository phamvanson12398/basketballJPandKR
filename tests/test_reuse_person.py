"""♻️ Nhân vật cũ được quay lại với chuyện khác; chuyện đã kể thì vẫn chặn."""
import datetime
import json
from unittest import mock

from app import config as C
from app import extras

from .helpers import Case


def day(n):
    return (datetime.date.today() - datetime.timedelta(days=n)).strftime("%Y%m%d")


def made(n, who, title, topic="", **kw):
    return {"id": f"{day(n)}-{title}", "date": day(n), "title": title, "topic": topic, "subjects": [who], "lang": "ja", **kw}


def idea(who, title):
    return {"title": title, "subject": who, "sport": "soccer", "genre": "sports", "topic": "x"}


class Reuse(Case):
    def hist(self, *items):
        (C.LIBRARY / "made_history.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")

    def ask(self, ideas, **kw):
        with mock.patch.object(extras, "ask", return_value=json.dumps(ideas, ensure_ascii=False)) as a:
            r = extras.suggest_ideas("ja", "サッカー", **kw)
        return [x["title"] for x in r], a.call_args.args[0]

    def test_quay_lai_ngay_voi_chuyen_khac(self):
        self.hist(made(40, "本田圭佑", "本田圭佑が年俸5億円を断った日", "移籍の話"), made(0, "三笘薫", "三笘薫が大学を選んだ理由"))
        got, q = self.ask([idea("本田圭佑（元日本代表）", "祖父の一言が本田を変えた夜"), idea("三笘薫", "三笘薫と兄の約束とは"),
                           idea("久保建英", "10歳で海を渡った少年")])
        self.assertEqual(got, ["祖父の一言が本田を変えた夜", "三笘薫と兄の約束とは", "10歳で海を渡った少年"])
        self.assertNotIn("今回は主役にしない", q)
        self.assertIn("前に扱った人物の新しい話", q)
        self.assertIn("本田圭佑: 本田圭佑が年俸5億円を断った日（移籍の話）", q)

    def test_chuyen_cu_van_chan(self):
        self.hist(made(90, "本田圭佑", "本田圭佑が年俸5億円を断った日", "破格の年俸を断った日"))
        got, _ = self.ask([idea("本田圭佑", "なぜ本田は5億円に背を向けたのか")])            # cùng số tiền
        self.assertEqual(got, [])
        got, _ = self.ask([idea("本田圭佑", "破格の年俸を断った日、本当の理由")])               # tiêu đề na ná
        self.assertEqual(got, [])
        got, _ = self.ask([idea("久保建英", "スペインで5億円の家を買った理由")])              # người khác thì số tiền trùng cũng được
        self.assertEqual(len(got), 1)

    def test_goi_y_chua_lam_khong_khoa_nguoi(self):
        a = idea("本田圭佑", "祖父の一言が本田を変えた夜")
        self.assertEqual(len(self.ask([a])[0]), 1)
        self.assertEqual(self.ask([a])[0], [])                                               # đúng ý tưởng đó thì không lặp
        self.assertEqual(len(self.ask([idea("本田圭佑", "ミランの10番を背負った代償")])[0]), 1)

    def test_yeu_cau_dich_danh(self):
        self.hist(made(1, "本田圭佑", "本田圭佑が年俸5億円を断った日"))
        two = [idea("本田圭佑", "祖父の一言が本田を変えた夜"), idea("本田圭佑", "ミランの10番を背負った代償"), idea("本田圭佑", "5億円の謎")]
        self.assertEqual(len(self.ask(two, request="chuyện của Honda")[0]), 2)
        self.assertEqual(self.ask([idea("本田圭佑", "5億円の謎")], request="chuyện của Honda")[0], [])      # chuyện cũ thì vẫn chặn

    def test_nguoi_khac_tieu_de_na_na_khong_bi_loai(self):
        self.hist(made(5, "佐藤翔平", "佐藤翔平と恩師との約束"))
        self.assertEqual(len(self.ask([idea("鈴木大輔", "鈴木大輔と恩師との約束"), idea("高橋誠也", "高橋誠也と恩師との約束")])[0]), 2)
        self.assertEqual(self.ask([idea("佐藤翔平", "佐藤翔平、恩師との約束")])[0], [])
        self.assertEqual(self.ask([idea("", "佐藤翔平と恩師との約束。")])[0], [])                # AI không ghi tên → vẫn so tiêu đề

    def test_chu_de_khong_co_nhan_vat(self):
        for old, new, sub, keep in (("昭和40年の銭湯はいくらだった？", "昭和40年のラーメンはいくらだった？", "ラーメン", 1),
                                    ("黒電話はなぜ消えたのか", "公衆電話はなぜ消えたのか", "公衆電話", 1),
                                    ("なぜスイスは金持ちなのか", "なぜノルウェーは金持ちなのか", "ノルウェー", 1),
                                    ("なぜスイスは金持ちなのか", "スイスはなぜ金持ちなのか", "スイス", 0),
                                    ("なぜスイスは金持ちなのか", "なぜスイスは時計が有名なのか", "スイス", 1),
                                    ("江戸時代の離婚の実態", "江戸時代の離婚事情とは", "離婚", 0),
                                    ("昭和40年の銭湯はいくらだった？", "銭湯、昭和40年はいくらだった？", "銭湯", 0)):
            with self.subTest(new):
                extras._save_history([])
                self.hist({**made(5, "x", old), "subjects": []})
                self.assertEqual(len(self.ask([idea(sub, new)])[0]), keep)

    def test_kenh_lam_nhieu(self):
        self.hist(*[made(900 - i, f"選手{i:04d}", f"話{i}", lang="ja" if i < 250 else "ko") for i in range(600)])
        q = self.ask([idea("久保建英", "10歳で海を渡った少年")])[1]
        self.assertEqual(q.count("\n  - 選手"), 300)
        self.assertTrue(all(f"選手{i:04d}: " in q for i in range(250)))                       # làm video Nhật → đủ người bên Nhật

    def test_ten_nguoi(self):
        self.assertTrue(extras._same_person("앤서니 조슈아 (Anthony Joshua)", "앤서니 조슈아"))
        self.assertFalse(extras._same_person("大谷", "大谷翔平"))
        self.assertFalse(extras._same_person("", "大谷翔平"))

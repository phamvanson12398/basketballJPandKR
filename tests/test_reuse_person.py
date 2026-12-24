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

    def test_quay_lai_sau_2_tuan(self):
        self.hist(made(40, "本田圭佑", "本田圭佑が年俸5億円を断った日", "移籍の話"), made(3, "三笘薫", "三笘薫が大学を選んだ理由"))
        got, q = self.ask([idea("本田圭佑（元日本代表）", "祖父の一言が本田を変えた夜"), idea("三笘薫", "三笘薫と兄の約束とは"),
                           idea("久保建英", "10歳で海を渡った少年")])
        self.assertEqual(got, ["祖父の一言が本田を変えた夜", "10歳で海を渡った少年"])      # Honda quay lại, Mitoma mới làm 3 ngày → nghỉ
        rest = next(x for x in q.splitlines() if "今回は主役にしない" in x)
        self.assertIn("三笘薫", rest)
        self.assertNotIn("本田圭佑", rest)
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
        self.assertEqual(self.ask(two)[0], [])

    def test_doi_so_ngay(self):
        self.hist(made(1, "本田圭佑", "本田圭佑が年俸5億円を断った日"))
        C.SETTINGS_FILE.write_text(json.dumps({"person_gap_days": 0}), encoding="utf-8")
        self.assertEqual(len(self.ask([idea("本田圭佑", "祖父の一言が本田を変えた夜")])[0]), 1)

    def test_ten_nguoi(self):
        self.assertTrue(extras._same_person("앤서니 조슈아 (Anthony Joshua)", "앤서니 조슈아"))
        self.assertFalse(extras._same_person("大谷", "大谷翔平"))
        self.assertFalse(extras._same_person("", "大谷翔平"))

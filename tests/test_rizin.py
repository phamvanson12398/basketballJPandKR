"""🥋 Chế độ RIZIN / MMA Nhật: thêm nút riêng (không gộp vào boxing), luật & thuật ngữ MMA, tag và từ khóa tìm ảnh riêng."""
import json
import re
from pathlib import Path
from unittest import mock

from app import extras, main, media, script_gen

from .helpers import Case

HTML = (Path(main.__file__).parent / "static/index.html").read_text(encoding="utf-8")
IDEAS = [{"title": "朝倉未来が明かしたファイトマネーの使い道", "subject": "朝倉未来", "sport": "mma", "story_type": "money"},
         {"title": "井上尚弥の少年時代", "subject": "井上尚弥", "sport": "baseball"}]


def chip(label):
    return next((a, t) for a, t in re.findall(r"<a (data-t=[^>]+)>([^<]+)</a>", HTML) if t.startswith(label))


class Rizin(Case):
    def test_nut(self):
        a, _ = chip("🥋 RIZIN")
        self.assertIn('data-sp="boxing"', a)
        self.assertIn("data-n-ko=", a)
        self.assertTrue(extras.rizin(re.search(r'data-n="([^"]+)"', a).group(1)))
        self.assertFalse(extras.rizin(re.search(r'data-n="([^"]+)"', chip("💰 Boxing: tiền bạc")[0]).group(1)))   # chế độ cũ giữ nguyên

    def ask(self, niche, lang="ja", story="any"):
        with mock.patch.object(extras, "ask", return_value=json.dumps(IDEAS, ensure_ascii=False)) as a:
            return extras.suggest_ideas(lang, niche, count=1, story=story), a.call_args_list[0].args[0]

    def test_kieu_luong_gia_dinh(self):
        for story in ("money", "family", "salary"):          # 💴 / 👨‍👩‍👧 / 💰 + RIZIN: kiểu chuyện theo bạn chọn, người là võ sĩ RIZIN
            with self.subTest(story):
                extras._save_history([])
                r, q = self.ask("RIZIN – võ tổng hợp MMA", story=story)
                self.assertIn("今回の指定", q)
                self.assertIn("RIZIN（日本の総合格闘技 MMA）の企画", q)
                rb = q.split("RIZIN（日本の総合格闘技 MMA）の企画")[1].split("## 調べ方")[0]
                self.assertNotIn("題材をばらけさせる", rb)                   # luật RIZIN không trộn kiểu nữa
                self.assertIn("今回の指定」が優先", rb)
                self.assertEqual(r[0]["story_type"], "money")               # 👨‍👩‍👧 / 💰 thuộc nhóm 💴
        _, q = self.ask("RIZIN – võ tổng hợp MMA")
        self.assertIn("題材をばらけさせる", q)

    def test_goi_y(self):
        niche = re.search(r'data-n="([^"]+)"', chip("🥋 RIZIN")[0]).group(1)
        r, q = self.ask(niche)
        self.assertIn("RIZIN（日本の総合格闘技 MMA）の企画", q)
        self.assertNotIn("世界中のボクシングの話を対象にする", q)
        self.assertIn("今回は扱わない型", q)                         # ⚡ không có chuyện sự cố trên sân
        self.assertEqual(r[0]["sport"], "boxing")                   # AI ghi "mma" → khung boxing
        self.assertEqual(extras.scope_of(r[0]), "rizin")
        _, q = self.ask("Boxing khắp thế giới")
        self.assertNotIn("RIZIN（日本の総合格闘技 MMA）の企画", q)
        self.assertIn("世界中のボクシングの話を対象にする", q)

    def test_viet_content_tag_anh(self):
        p = {"sport": "boxing", "lang": "ja", "topic": extras.SCOPE_MARK["rizin"] + "\n朝倉未来の話"}
        self.assertEqual(script_gen.fixed_tags(p), ("#格闘技", ("#RIZIN",)))
        self.assertEqual(script_gen.fixed_tags({"sport": "boxing", "lang": "ja", "topic": "x"})[0], "#ボクシング")
        self.assertEqual(script_gen.fixed_tags(dict(p, lang="ko"))[0], "#격투기")
        self.assertIn("ファイター", script_gen.RIZIN_LEAD)
        self.assertIn('if p.get("sport") == "boxing" and scope == "rizin"', Path(script_gen.__file__).read_text(encoding="utf-8"))
        self.assertIn("RIZIN", media.SPORT_WORDS["boxing"])
        sc = {"who": "朝倉未来"}
        self.assertIn("朝倉未来 RIZIN", media.query_ladder(["朝倉未来 大晦日"], sc, p))              # tìm ảnh: "… RIZIN"
        self.assertIn("朝倉未来 ボクシング", media.query_ladder(["朝倉未来 大晦日"], sc, dict(p, topic="x")))

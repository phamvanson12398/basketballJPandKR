"""🖼️ Bài viết ảnh Facebook: AI viết bài → tìm ảnh → in chữ to lên ảnh 4:5; sửa chữ / đổi ảnh / copy; không lặp ý tưởng."""
import json
import shutil
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

from app import fb_posts as FP
from app import main, media
from app import vision as VIS

from .helpers import Case

STATIC = Path(main.__file__).parent / "static"
POST = {"headline": ["朝倉未来が明かした", "ファイトマネー1億円"], "body": "一行目\n\n二行目\nあなたならどうする？",
        "hashtags": ["朝倉未来", "#RIZIN", "#RIZIN"], "first_comment": "出典: ABEMA（2023年）", "who": "朝倉未来",
        "image_queries": ["朝倉未来 RIZIN"], "title_vi": "Asakura Mikuru tiết lộ", "body_vi": "Tóm tắt"}


def fake_download(url, dest, **kw):
    im = Image.new("RGB", (1200, 800), (60, 90, 140))
    ImageDraw.Draw(im).ellipse((500, 100, 700, 350), fill=(230, 190, 160))
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest)
    return True


class FbPosts(Case):
    def setUp(self):
        super().setUp()
        shutil.rmtree(FP.POSTS, ignore_errors=True)
        st = mock.patch.object(FP, "_start")          # không chạy luồng nền thật trong test (tự gọi FP.make)
        st.start()
        self.addCleanup(st.stop)

    def run_make(self, answer=None):
        r = FP.create([{"title": "朝倉未来のファイトマネー", "subject": "朝倉未来", "topic": "メモ", "lang": "ja"}], "ja")
        with mock.patch.object(FP, "_start"), \
                mock.patch.object(FP, "ask_writer", return_value=answer or ("調べました [1]\n" + json.dumps(POST, ensure_ascii=False))), \
                mock.patch.object(media, "search_images", return_value=[{"url": f"https://img.example/{i}.jpg", "page": "", "title": "朝倉未来",
                                                                       "src": "google", "w": 1200, "h": 800} for i in range(12)]), \
                mock.patch.object(media, "download_image", side_effect=fake_download), \
                mock.patch.object(VIS, "provider", return_value="off"):
            FP.make(r["made"][0])
        return FP.load(r["made"][0])

    def test_lam_bai(self):
        p = self.run_make()
        self.assertEqual(p["state"], "done", p.get("error"))
        self.assertEqual(p["headline"], POST["headline"])
        self.assertEqual(p["hashtags"], ["#朝倉未来", "#RIZIN"])                  # thêm # và bỏ trùng
        self.assertEqual(len(p["cands"]), FP.N_CANDS)
        im = Image.open(FP.pdir(p["id"]) / "final.jpg")
        self.assertEqual(im.size, (1080, 1350))                                  # ảnh dọc 4:5
        self.assertIn("#RIZIN", FP.post_text(p))
        self.assertTrue(FP.post_text(p).startswith("一行目"))

    def test_sua_va_doi_anh(self):
        p = self.run_make()
        t0 = p["rendered"]
        p = FP.set_fields(p["id"], {"headline": ["新しい1行目", "新しい2行目"], "pick": 2, "posted": True, "hashtags": ["a b", "#c"]})
        self.assertEqual((p["pick"], p["posted"], p["hashtags"]), (2, True, ["#ab", "#c"]))
        self.assertGreaterEqual(p["rendered"], t0)

    def test_khong_lap_y_tuong(self):
        self.run_make()
        r = FP.create([{"title": "朝倉未来の ファイトマネー！", "lang": "ja"}, {"title": "別の話", "lang": "ja"}], "ja")
        self.assertEqual((len(r["made"]), len(r["skipped"])), (1, 1))

    def test_ai_khong_viet_duoc(self):
        p = self.run_make(answer=json.dumps({"body": "x"}))
        self.assertEqual(p["state"], "error")
        self.assertIn("tiêu đề", p["error"])

    def test_chu_dai_va_tieng_anh(self):
        src = FP.POSTS / "_t" / "src.jpg"
        fake_download("", src)
        for lang, hl in (("ja", ["井上尚弥が18歳で父に誓った約束とは何だったのか", "1回300万円"]),
                         ("en", ["He turned down $300 million", "for his mother's promise"]), ("ko", ["추성훈", "대전료 10억 원"])):
            out = FP.compose(src, hl, lang, FP.POSTS / "_t" / f"{lang}.jpg")
            self.assertEqual(Image.open(out).size, (1080, 1350))
        self.assertEqual(FP._split2("朝倉未来がファイトマネー1億円"), ["朝倉未来が", "ファイトマネー1億円"])

    def test_giao_dien(self):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        js = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="btnFbPosts" class="soft pf-only-fb hidden"', html)    # chỉ hiện ở chế độ 📘 Facebook
        self.assertIn('id="fbPostsPage"', html)
        self.assertIn("🖼️ Làm bài viết ảnh", js)
        self.assertIn("/api/fbposts", js)

    def test_api_file_an_toan(self):
        p = self.run_make()
        r = main.fbposts_file(p["id"], "final.jpg")
        self.assertTrue(str(r.path).endswith("final.jpg"))
        from fastapi import HTTPException
        for bad in ("../../settings.json", "post.json"):
            with self.assertRaises(HTTPException):
                main.fbposts_file(p["id"], bad)
        with self.assertRaises(HTTPException):
            main.fbposts_file("../x", "final.jpg")

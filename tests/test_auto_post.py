"""📝 Tự chạy bước 1, 2, 5: content + giọng đọc + title / hashtag, bỏ ảnh & xuất video."""
from app import pipeline

from .helpers import Case, make


class AutoPost(Case):
    def test_chi_chay_buoc_1_2_5(self):
        p = make(script_approved=False)
        p = pipeline.set_auto(p["id"], "post")
        self.assertEqual(p["auto"]["mode"], "post")
        self.assertEqual(pipeline._next(p), "approve")                 # chế độ này tự duyệt content (như 🎙️ / 🚀)
        self.assertIn("post", pipeline.MODES)
        p["script_approved"] = True
        self.assertEqual(pipeline._next(p), "tts")
        for s in p["scenes"]:
            s["audio"] = "a.wav"
        p["auto"]["did"] = ["tts"]
        self.assertEqual(pipeline._next(p), "tiktok")                 # bỏ qua ảnh + xuất video
        p["tiktok"] = {"captions": ["x"]}
        self.assertEqual(pipeline._next(p), "done")

    def test_tao_video_bat_che_do(self):
        from app.main import create_project
        import inspect
        self.assertIn("pipeline.MODES", inspect.getsource(create_project))

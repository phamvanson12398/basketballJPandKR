"""🔀 Biến thể: 1 câu chuyện → nhiều video khác cách kể, khác ảnh, khác title."""
from unittest import mock

from app import media, project as P, variants as V

from .helpers import Case, make


class Variants(Case):
    def src(self):
        p = make(title="山田太郎の契約金", sport="baseball", layout="fullscreen", story_type="money")
        return P.update(p["id"], lambda pp: pp.update(voice={"mode": "clone", "voice": "nam", "speed": 1.1},
                                                      tiktok={"captions": [{"ja": "契約金1億円の行方"}], "covers": [{"text": "1億円"}]}))

    def test_tao_bien_the_cach_ke_khac_nhau(self):
        p = self.src()
        vs = V.make(p["id"], 3)
        self.assertEqual(len(vs), 3)
        self.assertEqual(len({v["variant_angle"] for v in vs}), 3)                    # mỗi bản 1 cách kể
        for v in vs:
            self.assertEqual((v["variant_group"], v["layout"], v["story_type"], v["voice"]["voice"]), (p["id"], "fullscreen", "money", "nam"))
            self.assertFalse(v["scenes"])                                             # content viết lại từ đầu
        self.assertEqual([v["variant_no"] for v in vs], [1, 2, 3])
        more = V.make(p["id"], 2)                                                     # tạo thêm → cách kể chưa dùng, số tiếp theo
        self.assertFalse({m["variant_angle"] for m in more} & {v["variant_angle"] for v in vs})
        self.assertEqual([m["variant_no"] for m in more], [4, 5])
        self.assertEqual(len(V.siblings(P.load(p["id"]))), 5)

    def test_chon_cach_ke(self):
        p = self.src()
        vs = V.make(p["id"], 2, ["quiz", "reverse"])
        self.assertEqual([v["variant_angle"] for v in vs], ["quiz", "reverse"])

    def test_dan_ai_viet_khac_va_title_khac(self):
        p = self.src()
        v = V.make(p["id"], 1, ["quote"])[0]
        b = V.script_block(v)
        self.assertIn("引用から始める", b)                                           # cách kể được giao
        self.assertIn("山田太郎の契約金", b)                                           # kèm content bản gốc để khác đi
        self.assertIn("契約金1億円の行方", V.caption_block(v))                         # không trùng title bản khác
        self.assertIn("1億円", V.caption_block(v))
        self.assertEqual(V.script_block(P.load(p["id"])), "")                         # bản gốc viết như thường

    def test_tranh_anh_cac_ban_khac(self):
        p = self.src()
        P.update(p["id"], lambda pp: pp["scenes"][0].__setitem__("items", [{"kind": "image", "file": "media/x.jpg", "url": "http://a/1.jpg"}]))
        v = V.make(p["id"], 1)[0]
        urls, files = V.used_media(v)
        self.assertEqual(urls, {"http://a/1.jpg"})
        self.assertEqual(len(files), 1)
        seen = {}
        P.update(v["id"], lambda pp: pp.update(scenes=[{"id": "s01", "chunks": ["x"], "tts": "x", "kind": "image", "items": []}]))
        with mock.patch.object(media, "fill_images", side_effect=lambda pid, s, used, log, **kw: seen.setdefault("used", set(used))), \
                mock.patch.object(media, "fill_video", return_value=None):
            try:
                media.fill_all(v["id"], lambda *a, **k: None)
            except Exception:  # noqa: BLE001 – chỉ cần biết ảnh bản khác đã vào danh sách tránh
                pass
        self.assertIn("http://a/1.jpg", seen.get("used", set()))

    def test_api(self):
        from app.main import project_variants, get_project
        p = self.src()
        with mock.patch("app.jobs.start") as js:
            r = project_variants(p["id"], {"n": 2})
        self.assertEqual(len(r["ids"]), 2)
        self.assertEqual(js.call_count, 2)                                           # "Chỉ viết content" → viết ngay
        g = get_project(r["ids"][0])
        self.assertEqual(len(g["variants"]), 2)                                       # bản gốc + bản kia


class BulkVariants(Case):
    def test_lam_hang_loat_va_danh_dau(self):
        from app.main import board_bulk
        a = make(title="A の話", sport="baseball")
        b = make(title="B の話", sport="baseball")
        r = board_bulk({"ids": [a["id"], b["id"]], "action": "variants", "n": 2, "auto": "voice"})
        self.assertEqual((r["ok"], r["made"], r["errors"]), (2, 4, []))
        for pid in r["made_ids"]:
            q = P.load(pid)
            self.assertIn(q["variant_group"], (a["id"], b["id"]))
            self.assertEqual((q.get("auto") or {}).get("mode"), "voice")
        items = {x["id"]: x for x in P.list_all()}                                   # nhãn 🔀 ở danh sách
        self.assertEqual((items[a["id"]]["vgroup"], items[a["id"]]["vno"]), (a["id"], 0))   # video gốc
        v = items[r["made_ids"][0]]
        self.assertEqual((v["vgroup"], v["vno"]), (a["id"], 1))
        self.assertTrue(v["vangle"])
        c = make(title="C の話")
        self.assertNotIn("vgroup", {x["id"]: x for x in P.list_all()}[c["id"]])        # video thường: không có nhãn
        from app.main import _board_item
        self.assertEqual(_board_item(P.load(r["made_ids"][0]))["vno"], 1)              # nhãn ở bảng tổng quan

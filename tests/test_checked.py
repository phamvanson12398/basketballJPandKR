"""👀 Dấu "đã xem lại" video đã xuất: tự bỏ khi video bị xuất lại sau khi xem; bảng tổng quan tách Chờ xem lại / Đã xem."""
import time
from pathlib import Path

from app import main
from app import project as P

from .helpers import Case, make


def exported(**kw):
    return make(sec=3, images=True, output="out/video.mp4", rendered_at=time.time() - 100, tiktok={"captions": [1]}, exported="x", **kw)


class Checked(Case):
    def test_trang_thai(self):
        self.assertEqual(P.check_state(make()), "")                     # chưa xuất
        p = exported()
        self.assertEqual(P.check_state(p), "new")
        p = P.set_checked(p["id"])
        self.assertEqual(P.check_state(p), "seen")
        p = P.update(p["id"], lambda pp: pp.update(rendered_at=time.time() + 5))     # xuất lại sau khi xem
        self.assertEqual(P.check_state(p), "changed")
        p = P.update(p["id"], lambda pp: pp.update(output=""))                         # làm lại, chưa xuất
        self.assertEqual(P.check_state(p), "")
        p = P.update(p["id"], lambda pp: pp.update(output="out/video (2).mp4", rendered_at=time.time() + 6))
        self.assertEqual(P.check_state(p), "changed")
        self.assertEqual(P.check_state(P.set_checked(p["id"], False)), "new")
        self.assertEqual(P.check_state(P.update(p["id"], lambda pp: pp.update(posted=True))), "seen")   # đã đăng = đã xem

    def test_chua_xuat_khong_danh_dau(self):
        with self.assertRaises(ValueError):
            P.set_checked(make()["id"])

    def test_bang_tong_quan_va_hang_loat(self):
        a, b, c = exported(), exported(), make()
        P.set_checked(a["id"])
        st = {x["id"]: x["status"] for x in main.board()}
        self.assertEqual((st[a["id"]], st[b["id"]]), ("checked", "ready"))
        r = main.board_bulk({"ids": [a["id"], b["id"], c["id"]], "action": "checked"})
        self.assertEqual(r["ok"], 2)                                    # video chưa xuất → báo lỗi riêng
        self.assertEqual(len(r["errors"]), 1)
        self.assertTrue(all(P.check_state(P.load(i)) == "seen" for i in (a["id"], b["id"])))
        main.board_bulk({"ids": [a["id"], b["id"]], "action": "checked"})        # đều đã xem → bấm lại = bỏ dấu
        self.assertTrue(all(P.check_state(P.load(i)) == "new" for i in (a["id"], b["id"])))
        self.assertEqual(main.get_project(a["id"])["check"], "new")
        self.assertEqual(main.project_checked(a["id"], {"on": True})["check"], "seen")
        self.assertEqual({x["id"]: x["check"] for x in P.list_all()}[a["id"]], "seen")

    def test_xuat_video_ghi_thoi_diem(self):
        src = (Path(main.__file__).parent / "render.py").read_text(encoding="utf-8")
        self.assertIn("rendered_at=time.time()", src)

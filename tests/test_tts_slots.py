"""🎙️ Số video đọc giọng cùng lúc: đúng giới hạn, hết bộ nhớ card thì tự lùi về 1."""
import sys
import threading
import time
import types
from unittest import mock

from app import jobs, main, pipeline, tts
from app import project as P
from app.config import save_settings

from .helpers import Case, log, make
from .test_layout import FakeModel

VOICE = {"mode": "auto", "auto_instruct": "male", "speed": 1.0, "auto_speed": False}


class Slow(FakeModel):
    """Đếm số lượt đọc cùng lúc; `cap` = số lượt card chịu được."""

    def __init__(self, cap=99):
        self.cap, self.now, self.peak, self.oom, self.l = cap, 0, 0, 0, threading.Lock()

    def generate(self, **kw):
        with self.l:
            if self.now >= self.cap:
                self.oom += 1
                raise RuntimeError("CUDA out of memory. Tried to allocate 1 GiB")
            self.now += 1
            self.peak = max(self.peak, self.now)
        time.sleep(0.05)
        try:
            return super().generate(**kw)
        finally:
            with self.l:
                self.now -= 1


class Slots(Case):
    def setUp(self):
        super().setUp()
        tts._gate.oom = False
        self.addCleanup(setattr, tts._gate, "oom", False)

    def read(self, model, n=4):
        errs, msgs, ids = [], [], [make(3, voice=dict(VOICE))["id"] for _ in range(n)]

        def one(pid):
            try:
                tts.synth(pid, lambda m, p=None: msgs.append(m))
            except Exception as e:  # noqa: BLE001
                errs.append(e)
        with mock.patch.object(tts, "get_model", lambda log: model), mock.patch.object(tts, "OOM_WAIT", 0.05), \
                mock.patch.dict(sys.modules, {"omnivoice": types.SimpleNamespace(VoiceClonePrompt=mock.Mock())}):
            ts = [threading.Thread(target=one, args=(i,)) for i in ids]
            [t.start() for t in ts]
            [t.join(30) for t in ts]
        self.assertEqual(errs, [])
        self.assertEqual(tts._gate.used, 0)
        for i in ids:
            self.assertTrue(all(s.get("duration") for s in P.load(i)["scenes"]))
        return msgs

    def test_dung_so_luong(self):
        for n in (1, 2, 3):
            with self.subTest(n):
                save_settings({"auto_tts_slots": n})
                m = Slow()
                self.read(m)
                self.assertEqual(m.peak, n)

    def test_het_bo_nho_thi_lui_ve_1(self):
        save_settings({"auto_tts_slots": 3})
        m = Slow(cap=1)
        msgs = self.read(m)
        self.assertGreater(m.oom, 0)
        self.assertEqual(tts.slots(), 1)
        self.assertEqual(sum("hết bộ nhớ khi" in x for x in msgs), 1)
        main.put_settings({"auto_tts_slots": 2})        # lưu lại cài đặt → thử lại
        self.assertEqual(tts.slots(), 2)

    def test_loi_khac_van_bao(self):
        m = mock.Mock()
        m.generate.side_effect = ValueError("hỏng")
        with self.assertRaisesRegex(ValueError, "hỏng"):
            tts._generate(m, log, text="x")
        self.assertFalse(tts._gate.oom)

    def test_gia_tri_la(self):
        for v, k in ((0, 1), (99, 4), ("3", 3), ("abc", 1), (None, 1), (-2, 1)):
            save_settings({"auto_tts_slots": v})
            self.assertEqual(tts.slots(), k, v)

    def queue(self, n):
        """4 video chờ đọc giọng + 1 video chờ xuất → xem hàng đợi bắt đầu những bước nào."""
        save_settings({"auto_tts_slots": n})
        for step in ["render"] + ["tts"] * 4:
            p = make(3, title=step)
            P.update(p["id"], lambda pp: pp.__setitem__("auto", {"state": "queued", "mode": "full", "queued": time.time()}))
        got = []
        with mock.patch.object(pipeline, "_next", lambda p: p["title"]), mock.patch.object(jobs, "running", lambda pid: False), \
                mock.patch.object(pipeline, "_running_slots", lambda: {"claude": 0, "media": 0, "tts": 0, "render": 0}), \
                mock.patch.object(jobs, "start", lambda pid, name, fn: got.append(name)):
            pipeline.tick()
        return sorted(got)

    def test_hang_doi_1(self):
        self.assertEqual(self.queue(1), ["render"])                       # như trước: card chỉ làm 1 việc

    def test_hang_doi_3(self):
        self.assertEqual(self.queue(3), ["render", "tts", "tts", "tts"])

"""📁 Chuyển tool sang folder khác."""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from . import REAL_ROOT
from .helpers import Case

spec = importlib.util.spec_from_file_location("chuyen_folder", REAL_ROOT / "scripts" / "chuyen_folder.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class Move(Case):
    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp(prefix="shorts_test_move_")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src = self.tmp / "o C" / "tool (cũ)"
        self.other = str(self.tmp / "cho khac")
        self.write("settings.json", {"ready_dir": str(self.src / "library" / "ready"), "youtube_cookies_file": self.other, "x": 1})
        self.write("projects/a/project.json", {"id": "a", "exported": str(self.src / "library" / "ready" / "動画.mp4"), "title": "題"})
        self.write("projects/b/project.json", {"id": "b", "exported": str(self.src) + " 2/x.mp4"})     # folder khác, tên gần giống
        self.write("app/__pycache__/x.pyc", {})
        self.before = M.scan(self.src)

    def write(self, name, data):
        f = self.src / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def move(self, dst):
        with contextlib.redirect_stdout(io.StringIO()) as out, mock.patch.object(M, "try_python", return_value=""):
            M.move(self.src, dst)
        return out.getvalue()

    def read(self, f):
        return json.loads(f.read_text(encoding="utf-8"))

    def test_copy_va_sua_duong_dan(self):
        dst = M.target(self.src, f'"{self.tmp / "o D" / "tool"}"')
        self.move(dst)
        s = self.read(dst / "settings.json")
        self.assertEqual((s["ready_dir"], s["youtube_cookies_file"], s["x"]), (str(dst / "library" / "ready"), self.other, 1))
        self.assertEqual(self.read(dst / "projects/a/project.json")["exported"], str(dst / "library" / "ready" / "動画.mp4"))
        self.assertEqual(self.read(dst / "projects/b/project.json")["exported"], str(self.src) + " 2/x.mp4")
        self.assertFalse((dst / M.MARK).exists())
        self.assertFalse((dst / "app/__pycache__").exists())
        self.assertEqual(M.scan(self.src), self.before)                                     # folder cũ không đổi gì
        self.assertEqual(self.read(self.src / "settings.json")["ready_dir"], str(self.src / "library" / "ready"))

    def test_chon_cho_moi(self):
        busy = self.tmp / "o D"
        (busy / "đồ khác").mkdir(parents=True)
        self.assertEqual(M.target(self.src, str(busy)), busy / self.src.name)               # folder có đồ → tạo folder con
        (busy / self.src.name / "x").mkdir(parents=True)
        for bad in (str(busy), "", "tool", str(self.src), str(self.src / "trong"), str(self.src.parent.parent / "o C" / "tool (cũ)" / "a")):
            with self.subTest(bad), self.assertRaises(ValueError):
                M.target(self.src, bad)

    def test_dang_do_thi_chep_tiep(self):
        dst = self.tmp / "o D" / "tool"
        with mock.patch.object(M, "scan", side_effect=[self.before, {}]), self.assertRaises(RuntimeError):
            self.move(dst)
        self.assertTrue((dst / M.MARK).exists())
        self.assertEqual(M.target(self.src, str(dst)), dst)
        self.move(dst)
        self.assertFalse((dst / M.MARK).exists())

    def test_het_cho_trong(self):
        dst = self.tmp / "o D" / "tool"
        with mock.patch.object(M.shutil, "disk_usage", return_value=mock.Mock(free=1000)), self.assertRaises(RuntimeError):
            self.move(dst)
        self.assertFalse(dst.exists())

    def test_windows_robocopy(self):
        dst = self.tmp / "o D"
        for code, ok in ((0, True), (1, True), (3, True), (8, False), (16, False)):
            with self.subTest(code), mock.patch.object(M, "os", mock.Mock(wraps=os)) as o, \
                    mock.patch.object(M.subprocess, "run", return_value=mock.Mock(returncode=code)) as run:
                o.name = "nt"
                with contextlib.nullcontext() if ok else self.assertRaises(RuntimeError):
                    M.copy(self.src, dst)
                self.assertFalse({"/MIR", "/PURGE", "/MOV", "/MOVE"} & set(run.call_args.args[0]))      # không lệnh nào biết xóa

    def test_bat_khong_ghi_cung_duong_dan(self):
        for n in ("run.bat", "kiem_tra.bat", "install.bat", "chuyen_folder.bat"):
            with self.subTest(n):
                s = (REAL_ROOT / n).read_text(encoding="utf-8")
                self.assertNotIn("Scripts\\activate", s)              # activate.bat ghi cứng folder cũ → chuyển chỗ là hỏng
                self.assertIn("%~dp0", s)

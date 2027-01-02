"""Server web: chạy `python -m app.main` rồi mở http://127.0.0.1:7860"""
import subprocess
import re
import shutil
import time
import webbrowser
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import jobs
from . import media as M
from . import platforms as PF
from . import project as P
from .config import BGM, FONTS, PROJECTS, STATIC, VOICES, load_settings, save_settings

app = FastAPI(title="Shorts Maker")


@app.on_event("startup")
def _start_autopilot():
    from . import pipeline
    pipeline.start()       # 🤖 hàng đợi tự chạy + 🌅 gợi ý ý tưởng mỗi ngày (luồng nền)
    import threading

    def warm():            # đọc sẵn tóm tắt các video lúc mở tool → danh sách / tổng quan hiện ngay lần đầu
        for f in P.all_files():
            try:
                P.summary(f, "list", P._list_item)
                P.summary(f, "board", _board_item)
            except Exception:  # noqa: BLE001
                pass
    threading.Thread(target=warm, daemon=True, name="warm-cache").start()
    try:
        from . import fb_posts
        fb_posts.resume_queue()   # 🖼️ bài viết ảnh Facebook đang chờ / làm dở → chạy tiếp
    except Exception as e:  # noqa: BLE001
        print("  ⚠️ Không chạy tiếp được bài viết ảnh:", e)


def _safe_name(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\s]+', "_", name).strip("._")
    return name[:60] or "file"


def _err(e: Exception):
    raise HTTPException(400, str(e))


# ---------------------------------------------------------------- dự án
@app.get("/api/projects")
def projects():
    from .script_gen import STORY_TYPES_BY_SPORT, story_type
    out = P.list_all()
    for x in out:      # kiểu video thực tế (kể cả khi để Tự động) → nhãn ở danh sách bên trái
        typed = x["sport"] in STORY_TYPES_BY_SPORT and x["genre"] in ("sports", "biography")
        x["kind"] = story_type(x) if typed else ""
        del x["topic"]
    return out


# môn thể thao thật: ý tưởng gắn thể loại "Lịch sử" vẫn là video thể thao (chuyện ngày xưa của môn đó)
REAL_SPORTS = ("baseball", "basketball", "soccer", "sumo", "boxing", "horse", "esports", "golf", "volleyball", "figure",
               "tabletennis", "tennis", "rugby", "ekiden", "motorsport", "nfl", "cricket", "cycling",
               "badminton", "archery", "shorttrack", "prowres", "keirin")


@app.post("/api/projects")
def create_project(data: dict = Body(...)):
    title, topic = data.get("title", ""), data.get("topic", "")
    genre = data.get("genre") or "sports"
    if genre != "news" and not title.strip() and not topic.strip():
        _err(ValueError("Nhập title hoặc chủ đề nhé"))
    if genre == "history" and data.get("sport") in REAL_SPORTS:
        # Claude hay gắn "Lịch sử" cho chuyện thể thao ngày xưa (VD cầu thủ thời Showa, "ngày này năm xưa") →
        # đó vẫn là video thể thao: giữ bố cục & tỉ lệ ảnh/video của thể thao, không ép 100% ảnh
        genre = "sports"
    vpct = int(data.get("video_pct") if data.get("video_pct") is not None else 30)
    if not data.get("ratio_locked") and (genre == "history" or (genre not in ("news", "brand") and data.get("sport") == "history")):
        vpct = 0   # lịch sử (samurai, cổ đại…): khó tìm video → 100% ảnh (tranh cổ, chân dung, di tích)
    pf = PF.norm(data.get("platform"))
    p = P.create(title, topic, int(data.get("duration") or PF.DEFAULT_SEC[pf]), genre, vpct,
                 data.get("news") if genre == "news" else None, data.get("lang") or "ja",
                 data.get("ranking_n"), data.get("sport") or "other", data.get("audience") or "all", pf)
    art = data.get("article")
    if isinstance(art, dict) and str(art.get("url", "")).startswith("http"):   # 📰 viết theo bài báo đã chọn
        art = {k: str(art.get(k) or "")[:3000] for k in ("title", "title_vi", "source", "date", "url", "summary", "summary_vi")}
        p = P.update(p["id"], lambda pp: pp.__setitem__("article", art))
    if data.get("writer") in ("claude", "antigravity"):        # AI viết content của video này
        p = P.update(p["id"], lambda pp: pp.__setitem__("writer", data["writer"]))
    if data.get("story_type") and data["story_type"] != "auto":   # kiểu video bóng chày
        p = P.update(p["id"], lambda pp: pp.__setitem__("story_type", data["story_type"]))
    # 📋 mẫu cài đặt theo kênh: giọng, nhạc nền, bố cục…
    preset = {k: data[k] for k in ("voice", "bgm", "layout", "bg", "screen") if isinstance(data.get(k), (dict, str)) and data.get(k)}
    if preset:
        p = P.update(p["id"], lambda pp: pp.update(preset))
    choice = data.get("voice_name") if isinstance(data.get("voice_name"), str) else ""
    if not choice:     # không chọn → mặc định của nước đó trong Cài đặt (có thể là "@auto" / "@design:…")
        d = (load_settings().get("default_voices") or {}).get(p.get("lang") or "ja") or ""
        choice = d if d.startswith("@") else ""
    if choice:         # 🎙️ giọng chọn khi tạo (lẻ / hàng loạt): giọng mẫu, 🤖 tool chọn, hoặc ✍️ mô tả giọng
        from .tts import apply_choice

        def setc(pp, choice=choice):
            try:
                apply_choice(pp.setdefault("voice", {}), choice)
            except ValueError:
                pass
        p = P.update(p["id"], setc)
    if not (p.get("voice") or {}).get("voice") and (p.get("voice") or {}).get("mode", "clone") == "clone":
        from .tts import default_voice
        dv = default_voice(p.get("lang") or "ja")
        if dv:
            p = P.update(p["id"], lambda pp: pp["voice"].__setitem__("voice", dv))
    from . import pipeline
    if data.get("auto") in pipeline.MODES:           # 🤖 tự chạy hết các bước
        p = pipeline.set_auto(p["id"], data["auto"])
    return p


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    p = P.load(pid)
    p["ratio"] = P.ratio_info(p["scenes"]) if p["scenes"] else None
    p["job"] = jobs.get(pid)
    from .bgm_gen import resolve as resolve_bgm
    from .layouts import resolve as resolve_layout
    p["bgm_resolved"] = resolve_bgm(p)
    p["eff_layout"] = resolve_layout(p)      # bố cục thực tế (kể cả khi kiểu video được tự đoán)
    p["check"] = P.check_state(p)            # 👀 đã xem lại chưa
    if p.get("variant_group"):               # 🔀 các bản cùng câu chuyện
        from . import variants as V
        p["variants"] = [{"id": q["id"], "title": q.get("title", ""), "no": q.get("variant_no") or 0,
                          "angle": V.ANGLE.get(q.get("variant_angle") or "", ("📄 Bản gốc", ""))[0]}
                         for q in sorted(V.siblings(p), key=lambda q: q.get("variant_no") or 0)]
    if p.get("platform") == "youtube":
        from .youtube import names_todo
        p["yt_names_todo"] = len(names_todo(p))   # 🗣️ số câu có thể đọc sai tên (video cũ / bảng cách đọc đã đổi)
    return p


@app.post("/api/projects/{pid}/checked")
def project_checked(pid: str, data: dict = Body(default={})):
    """👀 Đánh dấu đã xem lại video đã xuất (on=false: bỏ dấu)."""
    try:
        p = P.set_checked(pid, bool(data.get("on", True)))
        return {"check": P.check_state(p), "checked": p.get("checked")}
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.put("/api/projects/{pid}")
def put_project(pid: str, data: dict = Body(...)):
    """Lưu chỉnh sửa content / giọng / nhạc nền từ giao diện."""
    def apply(p):
        for k in ("title", "topic", "duration", "voice", "bgm", "script_approved", "genre", "video_pct", "news", "tiktok", "lang", "ranking_n",
                  "screen", "layout", "bg", "sport", "audience", "story_type", "writer", "article"):
            if k in data:
                p[k] = data[k]
        # vừa đổi sang Lịch sử (thể loại hoặc lĩnh vực) → 100% ảnh
        if ("genre" in data and data["genre"] == "history") or ("sport" in data and data["sport"] == "history"):
            if "video_pct" not in data:
                p["video_pct"] = 0
                if p.get("scenes") and "scenes" not in data:
                    P.rebalance(p["scenes"], 0)   # cảnh video (trừ cảnh bạn đã khóa) → ảnh
        if "scenes" in data:
            old = {s["id"]: s for s in p["scenes"]}
            new = []
            for i, s in enumerate(data["scenes"]):
                sid = s.get("id") or f"n{i}"
                base = dict(old.get(sid, {}))
                text_changed = (base.get("chunks") != s.get("chunks") or base.get("tts") != s.get("tts"))
                base.update({k: s[k] for k in ("chunks", "tts", "kind", "image_query", "video_query",
                                               "action", "locked_kind", "story", "rank", "rank_label",
                                               "year", "chapter", "banzuke", "name", "record",
                                               "kimarite", "score", "minute", "player", "team",
                                               "stat", "split", "image_query2", "who", "query_alt", "uniform", "call",
                                               "sticker", "sticker_pos", "era", "mark", "mark_target",
                                               "map_place", "map_lat", "map_lon", "map_info", "map_all", "play") if k in s})
                if "fit" in s:                            # 🎥 ảnh ngang: tự động / luôn lia máy / cắt tràn
                    base["fit"] = s["fit"] if s["fit"] in ("pan", "fill") else ""
                base["id"] = sid
                if "board" in s:                          # 🏟️ sa bàn: JSON bạn sửa tay → chuẩn hóa; JSON hỏng → giữ bản cũ
                    from .tactics import clean_board
                    raw = s["board"]
                    if raw in (None, "", {}):
                        base.pop("board", None)
                    else:
                        bd = clean_board(raw, "baseball" if p.get("sport") == "baseball" else "soccer")
                        if bd:
                            base["board"] = bd
                _analysis_fields(base, s)                 # 🔍 dừng hình phân tích (JSON bạn sửa tay, chỗ vẽ bạn kéo)
                if "bout" in s:                           # ⚪ võ đài sumo: JSON bạn sửa tay → chuẩn hóa; JSON hỏng → giữ bản cũ
                    from .dohyo import clean_bout
                    if s["bout"] in (None, "", {}):
                        base.pop("bout", None)
                    else:
                        bt = clean_bout(s["bout"])
                        if bt:
                            base["bout"] = bt
                if text_changed and base.get("audio"):
                    base["audio_stale"] = True  # cần đọc lại
                if text_changed and i == 0:
                    from .cover import sync_text        # 🎯 chữ to trên ảnh mở đầu đi theo lời mới
                    sync_text(base, P.scene_plain_text(old.get(sid) or {}), P.scene_plain_text(base))
                if text_changed and base.get("fact"):
                    base["fact"]["status"] = "edited"   # bạn đã sửa chữ → nên kiểm tra lại
                new.append(base)
            ids = {s["id"] for s in new}
            for i, s in enumerate(new):  # id mới cho cảnh thêm
                if s["id"].startswith("n"):
                    k = 1
                    while f"s{k:02d}" in ids:
                        k += 1
                    s["id"] = f"s{k:02d}"
                    ids.add(s["id"])
            p["scenes"] = new
    p = P.update(pid, apply)
    vname = (data.get("voice") or {}).get("voice") if isinstance(data.get("voice"), dict) else ""
    if vname:
        s = load_settings()
        dv = dict(s.get("default_voices") or {})
        if not dv.get(p.get("lang") or "ja"):
            dv[p.get("lang") or "ja"] = vname
            save_settings({"default_voices": dv})
    if data.get("script_approved") and (p.get("auto") or {}).get("state") == "waiting":
        from . import pipeline
        pipeline.kick()
    return p


def make_variants(pid: str, n, angles: list, auto: str | None) -> list[dict]:
    """Tạo biến thể; auto trống = "Chỉ viết content" → viết content các bản ngay."""
    from . import variants as V
    ps = V.make(pid, int(n), angles, auto)
    if not auto:
        from .script_gen import generate
        for q in ps:
            try:
                jobs.start(q["id"], "script", generate)
            except RuntimeError:
                pass
    return ps


@app.post("/api/projects/{pid}/variants")
def project_variants(pid: str, data: dict = Body(default={})):
    """🔀 Tạo biến thể: cùng câu chuyện, khác cách kể / ảnh / title (đăng ở nhiều kênh)."""
    from . import variants as V
    try:
        ps = make_variants(pid, data.get("n") or 3, [str(x) for x in data.get("angles") or []], data.get("auto") or None)
        return {"ids": [p["id"] for p in ps], "angles": [V.ANGLE[p["variant_angle"]][0] for p in ps]}
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.get("/api/variant_angles")
def variant_angles():
    from . import variants as V
    return [{"key": k, "vi": vi} for k, vi, _ in V.ANGLES]


@app.post("/api/projects/{pid}/auto")
def project_auto(pid: str, data: dict = Body(default={})):
    """🤖 Bật tự chạy (mode: review = dừng ở bước duyệt content / full = chạy thẳng ra video) hoặc tắt (mode: off)."""
    from . import pipeline
    return pipeline.set_auto(pid, data.get("mode") if data.get("mode") in pipeline.MODES else None)


@app.post("/api/projects/{pid}/export")
def project_export(pid: str):
    """📦 Chép video + file .txt (title, hashtag, bình luận ghim) vào thư mục chờ đăng."""
    from . import pipeline
    try:
        return pipeline.export(pid)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.get("/api/board")
def board():
    """📋 Bảng tổng quan: mọi video, đang ở bước nào, việc đang chạy, trạng thái tự chạy."""
    out = []
    for f in P.all_files():
        try:
            x = P.summary(f, "board", _board_item)
        except Exception:  # noqa: BLE001
            continue
        j = jobs.get(x["id"])
        a, st = x["auto"], x["stage"]
        if j.get("status") == "running":
            status = "running"
        elif a.get("state") in ("queued", "running"):
            status = "queued" if a.get("state") == "queued" else "running"
        elif a.get("state") == "error" or (j.get("status") == "error" and st != "done"):
            status = "error"
        elif st == "approve":
            status = "review"
        elif st in ("export", "done"):
            status = "posted" if x["posted"] else "checked" if x["check"] == "seen" else "ready"   # chờ đăng: 👀 đã xem / chưa xem
        else:
            status = "todo"
        x["status"] = status
        x["job"] = {"name": j.get("name"), "status": j.get("status"), "progress": j.get("progress", 0),
                    "error": j.get("error", ""), "last": (j.get("log") or [""])[-1]}
        out.append(x)
    return out


def _board_item(p: dict) -> dict:
    """Phần của 1 dòng bảng tổng quan chỉ phụ thuộc file project.json (giữ trong bộ nhớ đệm tới khi file đổi)."""
    from . import pipeline
    from .script_gen import STORY_TYPES_BY_SPORT, story_type
    st = pipeline.stage(p)
    typed = (p.get("sport") or "other") in STORY_TYPES_BY_SPORT and (p.get("genre") or "sports") in ("sports", "biography")
    return {"id": p["id"], "title": p.get("title") or p.get("topic", ""), "lang": p.get("lang") or "ja",
            "sport": p.get("sport") or "other", "genre": p.get("genre") or "sports", "platform": PF.of(p),
            "story_type": p.get("story_type") or "auto", "duration": p.get("duration"),
            "kind": story_type(p) if typed else "",
            "created": p.get("created"), "stage": st, "scenes": len(p.get("scenes") or []),
            "output": p.get("output", ""), "exported": p.get("exported", ""),
            "posted": bool(p.get("posted")), "auto": p.get("auto") or {}, "check": P.check_state(p),
            "script_at": p.get("script_at"),
            "fresh": {k: (p.get("fresh") or {}).get(k) for k in ("status", "note_vi", "at", "rewritten", "script_at")}
            if p.get("fresh") else None,
            "missing": pipeline.missing_media(p) if st in ("render", "tiktok", "export", "done") or
            any(s.get("media_error") for s in p.get("scenes") or []) else [], **P.variant_info(p)}


@app.get("/api/stats")
def stats_get(platform: str = "tiktok"):
    """📊 Số liệu TikTok đã nhập + kiểu nào đang ăn / yếu theo từng ngôn ngữ."""
    from . import stats
    try:
        items = [x for x in stats.items_view() if PF.of(x) == PF.norm(platform)]
        recs = stats.load()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(500, f"Không đọc được số liệu (library/video_stats*.json): {e}") from e
    langs = dict.fromkeys(x["lang"] for x in items)
    return {"items": items, "reports": {k: stats.report(k, recs, platform) for k in langs}, "learn": load_settings().get("learn_stats", True),
            "names": {"hook": stats.HOOK_VI, "length": stats.LEN_VI, "cover": {"ai": "🤖 Ảnh AI sửa", "real": "📷 Ảnh thật"}}}


@app.put("/api/stats/{pid}")
def stats_put(pid: str, data: dict = Body(...)):
    from . import stats
    try:
        return stats.save(pid, data)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.get("/api/pause")
def pause_status():
    from . import pause
    return pause.status()


@app.post("/api/pause")
def pause_set(data: dict = Body(...)):
    """⏸ Tạm dừng khẩn cấp mọi thứ đang chạy / ▶ Tiếp tục đúng chỗ đó."""
    from . import pause, pipeline
    if data.get("on"):
        return pause.pause()
    st = pause.resume()
    pipeline.kick()
    return st


@app.post("/api/board/bulk")
def board_bulk(data: dict = Body(...)):
    """Thao tác hàng loạt trên bảng tổng quan."""
    from . import pipeline
    ids, act = [str(x) for x in (data.get("ids") or [])], data.get("action")
    done, errs, rer, pending = [], [], [], []
    turn_on = True
    if act == "checked":
        ps = []
        for i in ids:
            try:
                ps.append(P.load(i))
            except Exception:  # noqa: BLE001
                pass
        turn_on = not all(P.check_state(x) == "seen" for x in ps if x.get("output")) if any(x.get("output") for x in ps) else True
    made = []
    for pid in ids:
        try:
            if act == "variants":       # 🔀 tạo biến thể cho từng video đã tích
                made += [q["id"] for q in make_variants(pid, data.get("n") or 2, [], data.get("auto") or None)]
            elif act in pipeline.MODES:
                pipeline.set_auto(pid, act)
            elif act == "stop":         # ⏹ bỏ khỏi hàng đợi + tắt luôn bước đang chạy
                pipeline.set_auto(pid, None)
                jobs.cancel(pid)
            elif act == "retry":
                a = (P.load(pid).get("auto") or {}).get("mode") or "review"
                pipeline.set_auto(pid, a)
            elif act == "export":
                pipeline.export(pid)
            elif act == "fiximg":       # 🩺 kiểm tra & sửa ảnh (video đã xuất, chưa đăng → xuất lại)
                pipeline.start_fix(pid)
            elif act in ("layout", "bg"):     # 🎨 đổi bố cục / 🌫️ nền cho nhiều video; đã xuất (chưa đăng) → tự xuất lại
                from .layouts import LAYOUTS
                val = str(data.get("value") or "")
                if act == "layout" and val not in ("auto", *LAYOUTS):
                    raise ValueError("bố cục không hợp lệ")
                if act == "bg" and val not in ("white", "blur"):
                    raise ValueError("nền không hợp lệ")
                old = P.load(pid).get(act) or ("auto" if act == "layout" else "white")
                P.update(pid, lambda pp, k=act, v=val: pp.__setitem__(k, v))
                if old != val and pipeline.start_rerender(pid):
                    rer.append(pid)
            elif act == "bgm_volume":   # 🔊 đổi âm lượng nhạc nền cho nhiều video (video đã xuất → xuất lại mới có hiệu lực)
                vol = min(0.6, max(0.0, float(data.get("volume", 0.15))))
                P.update(pid, lambda pp, vol=vol: pp.setdefault("bgm", {"file": "__auto__"}).__setitem__("volume", vol))
            elif act == "voice":        # 🎙️ đổi giọng cho nhiều video (đã đọc giọng cũ → đánh dấu cần đọc lại)
                name = str(data.get("voice") or "")
                from .tts import apply_choice
                apply_choice({}, name)      # kiểm tra trước: sai → báo lỗi, không sửa video nào

                def setv(pp, name=name):
                    changed = apply_choice(pp.setdefault("voice", {}), name)
                    if changed:
                        for s in pp.get("scenes") or []:
                            if s.get("audio"):
                                s["audio_stale"] = True
                P.update(pid, setv)
            elif act == "posted":
                P.update(pid, lambda pp: pp.__setitem__("posted", not pp.get("posted")))
            elif act == "checked":      # 👀 đánh dấu đã xem (các video chọn đều đã xem rồi → bấm lại để bỏ dấu)
                P.set_checked(pid, turn_on)
            elif act == "delete":        # 🗑️ vào thùng rác; video đang chạy → dừng hẳn rồi xóa
                if jobs.running(pid):
                    jobs.cancel(pid)     # tắt trước, xóa sau (các video sau không phải chờ lần lượt)
                pending.append(pid)
            else:
                raise ValueError("thao tác không hợp lệ")
            done.append(pid)
        except Exception as e:  # noqa: BLE001
            errs.append(f"{pid}: {e}")
    later = 0
    for pid in pending:
        try:
            later += pipeline.remove(pid) == "later"
        except Exception as e:  # noqa: BLE001
            errs.append(f"{pid}: {e}")
            if pid in done:
                done.remove(pid)
    return {"ok": len(done), "errors": errs, "rerender": len(rer), "later": later, "made": len(made), "made_ids": made}


@app.post("/api/stop_all")
def stop_all():
    """⏹ Dừng hẳn tất cả việc đang chạy / đang xếp hàng tự chạy."""
    from . import pipeline
    return pipeline.stop_all()


@app.post("/api/ready/open")
def ready_open():
    """Mở thư mục chờ đăng."""
    import os
    import subprocess
    import sys
    from . import pipeline
    d = pipeline.ready_dir()
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer", str(d)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(d)])
        else:
            subprocess.Popen(["xdg-open", str(d)])
    except Exception as e:  # noqa: BLE001
        _err(RuntimeError(f"Không mở được thư mục: {e}"))
    return {"ok": True, "path": str(d)}


@app.get("/api/presets")
def presets_list():
    from . import pipeline
    return pipeline.presets()


@app.post("/api/presets")
def presets_save(data: dict = Body(...)):
    from . import pipeline
    try:
        src = data.get("data") or {}
        if data.get("from_project"):        # lưu cài đặt của 1 video đang mở thành mẫu
            src = P.load(data["from_project"])
        return pipeline.save_preset(data.get("name", ""), src)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.delete("/api/presets")
def presets_delete(name: str):
    from . import pipeline
    return pipeline.delete_preset(name)


# ---------------------------------------------------------------- 💾 sao lưu & chuyển máy
@app.post("/api/backup")
def backup_create(data: dict = Body(default={})):
    from . import backup
    f = backup.create(bool(data.get("full")), log=lambda *a: None)
    return {"name": f.name, "size": f.stat().st_size, "path": str(f)}


@app.get("/api/backup/download/{name}")
def backup_download(name: str):
    from . import backup
    f = backup.BACKUPS / Path(name).name
    if not f.exists() or f.suffix != ".zip":
        _err(FileNotFoundError("Không thấy file sao lưu"))
    return FileResponse(f, filename=f.name, media_type="application/zip")


@app.post("/api/backup/restore")
async def backup_restore(file: UploadFile = File(...)):
    import shutil as _sh
    from . import backup
    backup.BACKUPS.mkdir(parents=True, exist_ok=True)
    tmp = backup.BACKUPS / "_restore_upload.zip"
    with tmp.open("wb") as out:
        _sh.copyfileobj(file.file, out, 1024 * 1024)
    try:
        return backup.restore(tmp)
    except Exception as e:  # noqa: BLE001
        _err(e)
    finally:
        tmp.unlink(missing_ok=True)


@app.get("/api/hot_news")
def hot_news_get():
    from . import hot_news
    d = hot_news.state()
    d["running"] = hot_news._running.locked()
    return d


@app.post("/api/hot_news/run")
def hot_news_run():
    """⚡ Quét tin nóng ngay (không chờ tới lượt)."""
    import threading
    from . import hot_news
    if not (load_settings().get("news_auto_jobs") or []):
        _err(ValueError("Chưa thêm lĩnh vực nào ở 📰 Tự làm video từ báo"))
    if hot_news._running.locked():
        _err(RuntimeError("Đang quét tin nóng rồi, đợi chút nhé"))
    threading.Thread(target=hot_news.run, kwargs={"force": True}, daemon=True).start()
    return {"ok": True}


@app.get("/api/news_auto")
def news_auto_get():
    from . import news_auto
    return news_auto.state()


@app.post("/api/news_auto/run")
def news_auto_run():
    """📰 Chạy ngay (không chờ tới giờ hẹn)."""
    import threading
    from . import news_auto
    jobs = load_settings().get("news_auto_jobs") or []
    if not jobs:
        _err(ValueError("Chưa thêm lĩnh vực nào cho 📰 Tự làm video từ báo"))
    if news_auto._running.locked():
        _err(RuntimeError("Đang chạy rồi"))
    threading.Thread(target=news_auto.run, args=(jobs,), daemon=True).start()
    return {"ok": True}


@app.get("/api/daily")
def daily_get():
    from . import pipeline
    return pipeline.daily_state()


@app.post("/api/daily/run")
def daily_run():
    """Chạy gợi ý ý tưởng mỗi ngày ngay bây giờ (cho các ngách đã lưu)."""
    import threading
    from . import pipeline
    niches = load_settings().get("daily_niches") or []
    if not niches:
        _err(ValueError("Chưa lưu ngách nào cho gợi ý mỗi ngày"))
    threading.Thread(target=pipeline.run_daily, args=(niches,), daemon=True).start()
    return {"ok": True}


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    from . import pipeline
    # 🗑️ vào thùng rác (giữ 30 ngày, khôi phục được); video đang chạy → dừng hẳn rồi xóa
    return {"ok": True, "when": pipeline.remove(pid)}


# ---------------------------------------------------------------- 🗑️ thùng rác
@app.get("/api/trash")
def trash_list():
    from . import trash
    return {"items": trash.items(), "keep_days": trash.KEEP_DAYS}


@app.post("/api/trash/restore")
def trash_restore(data: dict = Body(...)):
    from . import trash
    done, errs = [], []
    for pid in data.get("ids") or []:
        try:
            done.append(trash.restore(str(pid)))
        except Exception as e:  # noqa: BLE001
            errs.append(f"{pid}: {e}")
    return {"restored": done, "errors": errs}


@app.post("/api/trash/remove")
def trash_remove(data: dict = Body(...)):
    """Xóa hẳn (không lấy lại được): ids = [...] hoặc all = true (dọn sạch thùng rác)."""
    from . import trash
    if data.get("all"):
        return {"removed": trash.remove()}
    return {"removed": sum(trash.remove(str(pid)) for pid in data.get("ids") or [])}


@app.post("/api/projects/{pid}/rebalance")
def rebalance(pid: str):
    from .script_gen import story_type
    return P.update(pid, lambda p: P.rebalance(p["scenes"], P.video_ratio(p),
                                               first_video=story_type(p) == "incident"))


@app.get("/api/projects/{pid}/job")
def job(pid: str):
    return jobs.get(pid)


# ---------------------------------------------------------------- các bước
@app.post("/api/projects/{pid}/retention")
def retention_job(pid: str):
    from .script_gen import retention_edit
    try:
        return jobs.start(pid, "script", retention_edit)
    except RuntimeError as e:
        _err(e)


@app.post("/api/projects/{pid}/hook")
def use_hook(pid: str, data: dict = Body(...)):
    """Đổi câu mở đầu (cảnh 1) sang 1 trong các hook AI đã đề xuất."""
    def apply(p):
        hooks = (p.get("retention") or {}).get("hooks") or []
        i = int(data.get("index", 0))
        if not (0 <= i < len(hooks)) or not p.get("scenes"):
            return
        s = p["scenes"][0]
        s["chunks"] = hooks[i]["chunks"]
        if hooks[i].get("tts"):
            s["tts"] = hooks[i]["tts"]
        for k in ("audio", "duration", "audio_text"):
            s.pop(k, None)
        if s.get("fact"):
            s["fact"]["status"] = "edited"
        p["retention"]["chosen"] = i
    return P.update(pid, apply)


@app.post("/api/projects/{pid}/factcheck")
def fact_check_job(pid: str):
    from .script_gen import fact_check
    try:
        return jobs.start(pid, "script", fact_check)
    except RuntimeError as e:
        _err(e)


@app.post("/api/projects/{pid}/script")
def gen_script(pid: str, data: dict = Body(default={})):
    from .script_gen import generate
    try:
        return jobs.start(pid, "script", generate, feedback=data.get("feedback", ""))
    except RuntimeError as e:
        _err(e)


@app.get("/api/news/regions")
def news_regions():
    from .languages import LANGS
    from .script_gen import NEWS_REGIONS, NEWS_CATEGORIES, SPORTS
    return {"regions": NEWS_REGIONS, "categories": NEWS_CATEGORIES,
            "sports": [{"id": k, "vi": v["vi"]} for k, v in SPORTS.items()],
            "langs": [{"id": k, "vi": v["vi"], "flag": v.get("flag", "")} for k, v in LANGS.items() if not v.get("youtube_only")]}


@app.post("/api/news/suggest")
def news_suggest(data: dict = Body(...)):
    """Quét tin mới nhất của quốc gia / thế giới (mất khoảng 1–2 phút)."""
    from .script_gen import suggest_news
    try:
        return suggest_news(data.get("region") or "world", float(data.get("days") or 3),
                            data.get("category") or "all", data.get("custom_region") or "",
                            data.get("lang") or "ja")
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/news/make")
def news_make(data: dict = Body(...)):
    """📰 Tab Tin tức: làm video từ các tin đã quét (mỗi tin 1 video thể loại Tin tức, viết theo đúng bài báo)."""
    from . import hot_news, news_auto
    lang = data.get("lang") or "ja"
    job = {"sport": "news", "lang": lang, "mode": data.get("mode") or "review", "preset": data.get("preset") or None,
           "platform": PF.norm(data.get("platform")),
           "duration": data.get("duration") or None, "news_days": float(data.get("days") or 1)}
    made, errs = [], []
    for x in data.get("items") or []:
        if not isinstance(x, dict) or not (x.get("headline") or x.get("headline_vi")):
            continue
        h = x.get("headline") or x.get("headline_vi")
        art = {"title": h, "title_vi": x.get("headline_vi", ""), "source": x.get("source", ""), "date": x.get("date", ""),
               "url": x.get("url", ""), "summary": "", "summary_vi": x.get("summary_vi", "")}
        idea = {"title": h, "genre": "news", "topic": f"{h}（{x.get('source', '')} {x.get('date', '')}）"}
        try:
            p = news_auto._create(job, art, idea)
            made.append({"id": p["id"], "title": p.get("title") or h})
            if str(art["url"]).startswith("http"):
                hot_news._mark_used(news_auto.ukey(art["url"], job))     # ⚡ tin nóng / 📰 buổi sáng không làm lại tin này
        except Exception as e:  # noqa: BLE001
            errs.append(f"{h}: {e}")
    return {"made": made, "errors": errs}


@app.post("/api/projects/{pid}/fresh")
def news_fresh_check(pid: str):
    """🔄 Tin tức: tra lại xem tin đã có diễn biến mới chưa (Claude + WebSearch, khoảng 1–2 phút)."""
    from .news_fresh import check
    try:
        return jobs.start(pid, "fresh", check)
    except RuntimeError as e:
        _err(e)


@app.post("/api/projects/{pid}/twin")
def make_twin(pid: str, data: dict = Body(...)):
    """Tạo bản ngôn ngữ khác của video này, dùng lại ảnh/video."""
    from .extras import create_twin, localize
    try:
        p = create_twin(pid, data.get("lang") or "ko")
    except Exception as e:  # noqa: BLE001
        _err(e)
    jobs.start(p["id"], "script", localize)
    return {"id": p["id"]}


@app.post("/api/stories")
def stories(data: dict = Body(...)):
    """Claude tìm các chuyện đời thú vị của 1 nhân vật (mất khoảng 2–4 phút)."""
    from .extras import find_stories
    try:
        return find_stories(data.get("lang") or "ja", data.get("person") or "", int(data.get("count") or 8),
                            data.get("audience") or "all", platform=PF.norm(data.get("platform")))
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/ideas")
def ideas(data: dict = Body(...)):
    """Claude gợi ý ý tưởng video (mất khoảng 1–2 phút)."""
    from .extras import suggest_ideas
    try:
        req = str(data.get("request") or "").strip()
        info: dict = {}
        ideas = suggest_ideas(data.get("lang") or "ja", data.get("niche") or req, data.get("genre") or "any",
                              int(data.get("count") or 10), data.get("audience") or "all", data.get("story") or "any",
                              request=req, platform=PF.norm(data.get("platform")), info=info,
                              layout=str(data.get("layout") or ""))
        return {"ideas": ideas, "info": info}      # info: mấy lượt hỏi, quá giờ mấy lần, bỏ bao nhiêu ý tưởng vì sao
    except Exception as e:  # noqa: BLE001
        _err(e)


# ---------------------------------------------------------------- 📺 YouTube video dài 16:9 tiếng Việt (youtube.py)
@app.get("/api/yt/settings")
def yt_settings_get():
    from . import youtube as YT
    try:
        import rembg  # noqa: F401
        has_rembg = True
    except Exception:  # noqa: BLE001
        has_rembg = False
    return dict(YT.settings(), rembg=has_rembg, rembg_job=jobs.get("yt_rembg"))


@app.put("/api/yt/settings")
def yt_settings_put(data: dict = Body(...)):
    from . import youtube as YT
    if "yt_voice" in data:
        data["yt_voice"] = YT.clean_voice(data["yt_voice"])
    save_settings({k: data[k] for k in ("yt_channel", "yt_subs", "yt_ab", "yt_greeting", "yt_minutes", "yt_voice") if k in data})
    return YT.settings()


@app.post("/api/yt/voice_reset")
def yt_voice_reset():
    """↺ Trả cài đặt giọng YouTube về mặc định: giọng video mới + bảng 🗣️ Cách đọc tên riêng (bỏ các dòng tool / bạn đã thêm)."""
    from . import youtube as YT
    save_settings({"yt_voice": {}, "vi_reading": None})
    from .languages import vi_reading
    return {"voice": YT.settings()["voice"], "reading": vi_reading()}


@app.get("/api/yt/reading")
def yt_reading_get():
    from .languages import vi_reading
    return {"items": vi_reading()}


@app.put("/api/yt/reading")
def yt_reading_put(data: dict = Body(...)):
    """🗣️ Lưu bảng cách đọc tên riêng (ghi đè cả bảng; xóa dòng nào là bỏ dòng đó)."""
    items = data.get("items") if isinstance(data.get("items"), dict) else {}
    clean = {str(k).strip()[:60]: str(v).strip()[:80] for k, v in items.items() if str(k).strip() and str(v).strip()}
    save_settings({"vi_reading": dict(list(clean.items())[:500])})
    return {"items": clean}


@app.post("/api/yt/ideas")
def yt_ideas(data: dict = Body(...)):
    """💡 Gợi ý ý tưởng video YouTube dài – chỉ bóng đá, tiếng Việt (mất vài phút)."""
    from . import youtube as YT
    try:
        return {"ideas": YT.suggest_ideas(int(data.get("count") or 6), str(data.get("request") or ""))}
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/yt/projects")
def yt_create(data: dict = Body(...)):
    from . import youtube as YT
    try:
        p = YT.create(data)
    except Exception as e:  # noqa: BLE001
        _err(e)
    if data.get("run"):
        jobs.start(p["id"], "yt_all", YT.run, step="all")
    return p


@app.post("/api/yt/{pid}/run")
def yt_run(pid: str, data: dict = Body(...)):
    from . import youtube as YT
    step = data.get("step") or "all"
    if step not in YT.STEPS + ("all",):
        raise HTTPException(400, "bước không hợp lệ")
    try:
        return jobs.start(pid, "yt_" + step, YT.run, step=step)
    except RuntimeError as e:
        _err(e)


@app.post("/api/yt/{pid}/tts")
def yt_tts(pid: str, data: dict = Body(...)):
    """🎙️ Đọc lại đúng các lời thoại được chọn (VD vừa sửa 1 câu) – các câu khác giữ nguyên."""
    from . import youtube as YT
    only = [str(x) for x in data.get("only") or [] if x]
    if not only:
        raise HTTPException(400, "chưa chọn lời thoại")
    try:
        return jobs.start(pid, "yt_tts", YT.reread, only)
    except RuntimeError as e:
        _err(e)


@app.post("/api/yt/{pid}/audio/{sid}")
async def yt_upload_audio(pid: str, sid: str, file: UploadFile = File(...)):
    """📤 Tải giọng đọc làm ở nơi khác cho 1 câu."""
    from . import youtube as YT
    if (jobs.get(pid) or {}).get("status") == "running":
        raise HTTPException(409, "Video đang chạy 1 bước – đợi xong rồi tải giọng nhé")
    data = await file.read()
    try:
        return YT.upload_audio(pid, sid, file.filename or "", data)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.delete("/api/yt/{pid}/audio/{sid}")
def yt_drop_audio(pid: str, sid: str):
    from . import youtube as YT
    return YT.drop_upload(pid, sid)


@app.post("/api/yt/{pid}/fix_names")
def yt_fix_names(pid: str):
    """🗣️ Video cũ đọc sai tên nước ngoài → chỉ đọc lại các câu có tên + dựng lại."""
    from . import youtube as YT
    try:
        return jobs.start(pid, "yt_names", YT.fix_names)
    except RuntimeError as e:
        _err(e)


@app.post("/api/yt/{pid}/stop")
def yt_stop(pid: str):
    jobs.cancel(pid)
    return {"ok": True}


@app.put("/api/yt/{pid}")
def yt_save(pid: str, data: dict = Body(...)):
    """Lưu chỉnh sửa: tiêu đề, chữ thumbnail, tùy chọn, lời / hình từng cảnh (JSON hình gõ sai → giữ bản cũ)."""
    from . import youtube as YT

    def apply(pp):
        y = pp.setdefault("yt", {})
        if data.get("title"):
            pp["title"] = str(data["title"]).strip()[:90]
        for k in ("subs", "ab"):
            if k in data:
                y[k] = bool(data[k])
        if "channel" in data:
            y["channel"] = str(data["channel"] or "").strip()[:24]
        if "minutes" in data:
            try:
                y["minutes"] = max(4, min(20, int(data["minutes"])))
            except (TypeError, ValueError):
                pass
        if isinstance(data.get("voice"), dict):       # đổi giọng → các cảnh đã đọc cần đọc lại
            nv = YT.clean_voice(data["voice"]) if data["voice"] else YT.default_voice()   # {} = ↺ đặt lại về mặc định
            ov = pp.get("voice") or {}
            if any(nv.get(k) != ov.get(k) for k in ("mode", "voice", "instruct", "speed")):
                pp["voice"] = nv
                for sc in pp.get("scenes") or []:
                    if sc.get("audio") and sc.get("audio_src") != "upload":     # 📤 câu dùng giọng tải lên giữ nguyên
                        sc["audio_stale"] = True
                if any(sc.get("audio") and sc.get("audio_src") != "upload" for sc in pp.get("scenes") or []):
                    pp["output"] = ""
        if isinstance(data.get("thumb"), dict):
            o = y.setdefault("outline", {})
            th = o.setdefault("thumb", {})
            for k in ("line1", "line2", "who"):
                if k in data["thumb"]:
                    th[k] = str(data["thumb"][k] or "").strip()[:40].upper() if k != "who" else str(data["thumb"][k] or "").strip()[:40]
            y["thumb_file"] = ""
        if isinstance(data.get("scenes"), list):
            by = {s.get("id"): s for s in data["scenes"] if isinstance(s, dict)}
            for sc in pp.get("scenes") or []:
                n = by.get(sc["id"])
                if not n:
                    continue
                old_text, old_tts = sc.get("text", ""), sc.get("tts", "")
                new_text = str(n.get("text", old_text) or "").strip() or old_text
                new_tts = str(n.get("tts", old_tts) or "").strip()
                if new_text != old_text and new_tts == old_tts:
                    new_tts = new_text       # sửa lời mà không sửa "lời máy đọc" → máy đọc đúng lời mới
                if new_text != old_text or new_tts != old_tts:
                    sc.update(text=new_text, tts=new_tts or new_text, chunks=[new_text])
                    if sc.get("audio"):
                        sc["audio_stale"] = True
                    pp["output"] = ""
                if "pause" in n:                     # ⏸ nghỉ sau câu (giây); trống = tự động theo dấu câu
                    try:
                        pv = None if n["pause"] in (None, "") else round(max(0.0, min(3.0, float(n["pause"]))), 2)
                    except (TypeError, ValueError):
                        pv = sc.get("pause")
                    if pv != sc.get("pause"):
                        if pv is None:
                            sc.pop("pause", None)
                        else:
                            sc["pause"] = pv
                        pp["output"] = ""
                if "visual" in n:
                    v = YT.clean_visual(n["visual"])
                    if v and v != sc.get("visual"):
                        if v.get("query") != (sc.get("visual") or {}).get("query"):
                            sc["items"] = []
                            sc.pop("media_error", None)
                        sc["visual"] = v
                        pp["output"] = ""
        if pp.get("output") == "":
            y["desc"] = ""
    try:
        return P.update(pid, apply)
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/yt/rembg")
def yt_rembg():
    """🧩 Cài bộ tách nền (rembg) 1 lần để thumbnail tách người khỏi nền như video mẫu."""
    import sys

    def install(_pid, log):
        log("🧩 Đang cài rembg (bộ tách nền, ~200 MB, vài phút)...")
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "rembg[cpu]"], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("Cài không được: " + (r.stderr or r.stdout)[-300:])
        log("✅ Đã cài rembg. Lần tạo thumbnail đầu tiên sẽ tải thêm mô hình tách nền (~170 MB).")
    try:
        return jobs.start("yt_rembg", "rembg", install)
    except RuntimeError as e:
        _err(e)


# ---------------------------------------------------------------- 🖼️ bài viết ảnh Facebook (1 ảnh có chữ to)
@app.get("/api/fbposts")
def fbposts_list():
    from . import fb_posts as FP
    return [dict(p, text=FP.post_text(p)) for p in FP.list_all()]


@app.post("/api/fbposts")
def fbposts_create(data: dict = Body(...)):
    from . import fb_posts as FP
    try:
        return FP.create(data.get("ideas") or [], data.get("lang") or "ja", data.get("writer") or "")
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/fbposts/{pid}")
def fbposts_update(pid: str, data: dict = Body(...)):
    from . import fb_posts as FP
    try:
        p = FP.set_fields(pid, data)
        return dict(p, text=FP.post_text(p))
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/fbposts/{pid}/retry")
def fbposts_retry(pid: str, data: dict = Body(default={})):
    from . import fb_posts as FP
    try:
        if data.get("rewrite"):                      # ✍️ viết lại bài từ đầu (giữ ảnh đã tìm)
            FP.update(pid, headline=[], body="")
        p = FP.retry(pid)
        FP._start()
        return p
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/fbposts/{pid}/images")
def fbposts_images(pid: str, data: dict = Body(default={})):
    """🔎 Tìm ảnh khác (từ khóa bạn gõ, bỏ trống = từ khóa của bài) – chạy nền."""
    import threading
    from . import fb_posts as FP

    def run():
        try:
            FP.update(pid, state="running", step="images", error="")
            FP.find_images(pid, (data.get("query") or "").strip())
            FP.render(pid)
            FP.update(pid, state="done", step="")
        except Exception as e:  # noqa: BLE001
            FP._log(pid, f"❌ {e}")
            FP.update(pid, state="error", step="", error=str(e)[:500])
    FP.load(pid)
    threading.Thread(target=run, daemon=True).start()
    return {"ok": True}


@app.post("/api/fbposts/{pid}/upload")
async def fbposts_upload(pid: str, file: UploadFile = File(...)):
    from . import fb_posts as FP
    try:
        p = FP.add_upload(pid, file.filename or "x.jpg", await file.read())
        return dict(p, text=FP.post_text(p))
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.delete("/api/fbposts/{pid}")
def fbposts_delete(pid: str):
    from . import fb_posts as FP
    FP.delete(pid)
    return {"ok": True}


@app.get("/fbposts/{pid}/{path:path}")
def fbposts_file(pid: str, path: str):
    from . import fb_posts as FP
    try:
        base = FP.pdir(pid).resolve()
    except ValueError:
        raise HTTPException(404)
    f = (base / path).resolve()
    if base not in f.parents or not f.is_file() or f.suffix.lower() not in (".jpg", ".jpeg", ".png"):
        raise HTTPException(404)
    return FileResponse(f, headers={"Cache-Control": "no-store"})


@app.post("/api/articles")
def articles(data: dict = Body(...)):
    """📰 Quét bài báo mới nhất của lĩnh vực → ý tưởng theo từng bài (mất khoảng 3–6 phút)."""
    from .extras import article_ideas
    try:
        return article_ideas(data.get("lang") or "ja", data.get("sport") or "basketball", int(data.get("days") or 3),
                             int(data.get("count") or 6), data.get("audience") or "all", platform=PF.norm(data.get("platform")))
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/hotness")
def hotness_api(data: dict = Body(...)):
    """🌡️ Chấm độ hot cho danh sách ý tưởng (tin 48h, Google Trends, YouTube tuần này)."""
    from . import hotness
    items = [x for x in (data.get("items") or []) if isinstance(x, dict)]
    return {"results": hotness.score(items, data.get("lang") or "ja")}


@app.get("/api/calendar")
def calendar_list(lang: str = "ja", sport: str = "baseball", days: int = 30):
    """📅 Dịp sắp tới của lĩnh vực + nước (lịch có sẵn, trả về ngay)."""
    from .calendar_events import upcoming
    return {"events": upcoming(lang, sport, days=max(7, min(90, days)))}


@app.post("/api/calendar/ideas")
def calendar_ideas_api(data: dict = Body(...)):
    """📅 Ý tưởng cho 1 dịp (event) hoặc mọi dịp sắp tới + 🎂 ngày này năm xưa (Claude, 2–4 phút)."""
    from .extras import calendar_ideas
    try:
        return calendar_ideas(data.get("lang") or "ja", data.get("sport") or "baseball", data.get("event") or None,
                              int(data.get("count") or 8), data.get("audience") or "all", platform=PF.norm(data.get("platform")))
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/trending")
def trending(data: dict = Body(...)):
    """🔥 [lĩnh vực] đang hot: tra chủ đề đang hot của lĩnh vực rồi gợi ý ý tưởng bám vào đó (mất khoảng 2–4 phút)."""
    from .extras import trending_ideas
    try:
        return trending_ideas(data.get("lang") or "ja", data.get("sport") or "baseball", int(data.get("count") or 10),
                              data.get("audience") or "all", platform=PF.norm(data.get("platform")))
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/projects/{pid}/fiximg")
def fix_imgs(pid: str):
    """🩺 Kiểm tra & sửa ảnh của 1 video (ảnh trùng, ảnh không thấy mặt, cảnh trống). Không tự xuất lại."""
    from .media import fix_images
    try:
        return jobs.start(pid, "fiximg", fix_images)
    except RuntimeError as e:
        _err(e)


@app.post("/api/projects/{pid}/tts")
def gen_tts(pid: str, data: dict = Body(default={})):
    from .tts import synth
    try:
        return jobs.start(pid, "tts", synth, only=data.get("only"))
    except RuntimeError as e:
        _err(e)


def _analysis_fields(base: dict, s: dict) -> None:
    """🔍 Cảnh của bố cục Dừng hình phân tích: chuẩn hóa JSON gõ tay (hỏng → giữ bản cũ), lưu chỗ vẽ bạn kéo chỉnh."""
    from . import analysis as A
    for k, fn in (("freeze", A.clean_freeze), ("summary", A.clean_summary), ("badge", A.clean_badge)):
        if k not in s:
            continue
        if s[k] in (None, "", {}):
            base.pop(k, None)
        else:
            v = fn(s[k])
            if v:
                base[k] = v
    if "slow" in s:
        if s["slow"]:
            base["slow"] = True
        else:
            base.pop("slow", None)
    fp = s.get("freeze_pos")
    if isinstance(fp, dict) and isinstance(fp.get("marks"), list) and isinstance(base.get("freeze_pos"), dict):
        old = base["freeze_pos"].get("marks") or []
        keys = {"x", "y", "r", "rx", "ry", "x0", "y0", "x1", "y1"}
        changed = False
        for m, q in zip(old, fp["marks"]):
            if isinstance(q, dict):
                for k2 in keys & set(m):
                    try:
                        v = max(0.0, min(1.0, float(q.get(k2, m[k2]))))
                    except (TypeError, ValueError):
                        continue
                    if abs(v - float(m[k2])) > 1e-4:
                        m[k2], changed = round(v, 4), True
                if "found" in q and bool(q["found"]) != bool(m.get("found")):
                    m["found"], changed = bool(q["found"]), True
        if changed:
            base["freeze_pos"]["manual"] = True


@app.post("/api/projects/{pid}/freeze")
def gen_freeze(pid: str):
    """🔍 Nhờ AI xem ảnh chọn lại lúc dừng hình + chỗ vẽ (bố cục Dừng hình phân tích)."""
    from .analysis import job
    try:
        return jobs.start(pid, "freeze", job)
    except RuntimeError as e:
        _err(e)


@app.get("/api/projects/{pid}/freeze_frame/{sid}")
def freeze_frame(pid: str, sid: str):
    """Khung hình dừng của 1 cảnh (ô kéo chỉnh chỗ vẽ)."""
    from .analysis import editor_frame
    f = editor_frame(pid, sid)
    if not f:
        raise HTTPException(404, "Cảnh này chưa có video để dừng hình")
    return FileResponse(f, headers={"Cache-Control": "no-store"})


@app.post("/api/projects/{pid}/marks")
def gen_marks(pid: str):
    """🎯 AI khoanh lại vị trí (vòng tròn / mũi tên / ?) cho kiểu ⚡ sự cố."""
    from .marks import job
    try:
        return jobs.start(pid, "marks", job)
    except RuntimeError as e:
        _err(e)


@app.post("/api/projects/{pid}/media")
def gen_media(pid: str, data: dict = Body(default={})):
    try:
        return jobs.start(pid, "media", M.fill_all, only=data.get("only"),
                          query=data.get("query") or None, url=data.get("url") or None)
    except RuntimeError as e:
        _err(e)


@app.post("/api/projects/{pid}/tiktok")
def gen_tiktok(pid: str):
    from .script_gen import gen_tiktok as fn
    try:
        return jobs.start(pid, "tiktok", fn)
    except RuntimeError as e:
        _err(e)


@app.post("/api/projects/{pid}/render")
def gen_render(pid: str):
    from .render import render
    try:
        return jobs.start(pid, "render", render)
    except RuntimeError as e:
        _err(e)


@app.post("/api/projects/{pid}/scenes/{sid}/pick")
def pick(pid: str, sid: str, data: dict = Body(...)):
    """Chọn ảnh/đoạn video ứng viên. data = {index, mode: 'replace'|'toggle'}"""
    def apply(p):
        s = next(x for x in p["scenes"] if x["id"] == sid)
        items = s.get("items") or []
        cands = list(s.get("candidates") or [])
        for it in items:  # giống giao diện: mục đã chọn mà không có trong ứng viên thì đưa lên đầu
            if not any(c["file"] == it["file"] and c.get("start") == it.get("start") for c in cands):
                cands.insert(0, it)
        s["candidates"] = cands
        c = cands[int(data["index"])]
        s["picked"] = True          # bạn đã tự chọn → khi xuất video chỉ dùng đúng những gì đã chọn
        if c["kind"] == "video" or not items or items[0]["kind"] == "video" or data.get("mode") == "replace":
            s["items"] = [c]
        else:
            files = [i["file"] for i in items]
            if c["file"] in files:
                if len(items) > 1:
                    s["items"] = [i for i in items if i["file"] != c["file"]]
            else:
                s["items"] = items + [c]
    return P.update(pid, apply)


@app.post("/api/projects/{pid}/scenes/{sid}/crop")
def crop_image(pid: str, sid: str, data: dict = Body(...)):
    """Cắt ảnh: data = {file, x, y, w, h} (tỉ lệ 0–1 theo ảnh gốc). Ảnh gốc được giữ lại."""
    import hashlib
    from PIL import Image
    base = P.pdir(pid)
    p = P.load(pid)
    sc = next((x for x in p["scenes"] if x["id"] == sid), None)
    if not sc:
        _err(ValueError("Không thấy cảnh"))
    old = data.get("file", "")
    if data.get("kind") == "video":
        return _crop_video(pid, sid, sc, old, data)
    cand = next((c for c in (sc.get("candidates") or []) + (sc.get("items") or [])
                 if c.get("file") == old and c.get("kind") == "image"), None)
    if not cand:
        _err(ValueError("Không thấy ảnh này trong cảnh"))
    # luôn cắt từ ảnh GỐC (cắt lại nhiều lần không bị mờ dần)
    src_rel = cand.get("cropped_from") or old
    src = (base / src_rel).resolve()
    if base.resolve() not in src.parents or not src.exists():
        _err(ValueError("Không thấy file ảnh gốc"))
    im = Image.open(src).convert("RGB")
    fx = max(0.0, min(1.0, float(data.get("x", 0))))
    fy = max(0.0, min(1.0, float(data.get("y", 0))))
    fw = max(0.02, min(1.0 - fx, float(data.get("w", 1))))
    fh = max(0.02, min(1.0 - fy, float(data.get("h", 1))))
    box = (round(fx * im.width), round(fy * im.height), round((fx + fw) * im.width), round((fy + fh) * im.height))
    out = im.crop(box)
    if out.width < 200 or out.height < 120:
        _err(ValueError("Vùng cắt quá nhỏ, kéo rộng ra một chút nhé"))
    tag = hashlib.md5(f"{src_rel}{box}".encode()).hexdigest()[:8]
    new_rel = f"media/{sid}/crop_{tag}.jpg"
    (base / "media" / sid).mkdir(parents=True, exist_ok=True)
    out.save(base / new_rel, "JPEG", quality=93)

    def apply(pp):
        s = next(x for x in pp["scenes"] if x["id"] == sid)
        for lst in ("candidates", "items"):
            s[lst] = [dict(c, file=new_rel, cropped_from=src_rel) if c.get("file") == old else c
                      for c in (s.get(lst) or [])]
    return P.update(pid, apply)


def _crop_video(pid: str, sid: str, sc: dict, file: str, data: dict):
    """Cắt khung video: lưu vùng giữ lại (tỉ lệ 0–1) cho MỌI đoạn của cùng file video trong cảnh.
    Không tạo file mới – lúc xuất video FFmpeg cắt khung rồi mới phóng vào khung hình."""
    if not any(c.get("file") == file and c.get("kind") == "video"
               for c in (sc.get("candidates") or []) + (sc.get("items") or [])):
        _err(ValueError("Không thấy video này trong cảnh"))
    fx = max(0.0, min(0.98, float(data.get("x", 0))))
    fy = max(0.0, min(0.98, float(data.get("y", 0))))
    fw = max(0.02, min(1.0 - fx, float(data.get("w", 1))))
    fh = max(0.02, min(1.0 - fy, float(data.get("h", 1))))
    if fw < 0.15 or fh < 0.15:
        _err(ValueError("Vùng cắt quá nhỏ, kéo rộng ra một chút nhé"))
    crop = {"x": round(fx, 4), "y": round(fy, 4), "w": round(fw, 4), "h": round(fh, 4)}

    def apply(pp):
        s = next(x for x in pp["scenes"] if x["id"] == sid)
        for lst in ("candidates", "items"):
            s[lst] = [dict(c, crop=crop) if c.get("file") == file and c.get("kind") == "video" else c
                      for c in (s.get(lst) or [])]
    return P.update(pid, apply)


@app.post("/api/projects/{pid}/scenes/{sid}/vframe")
def video_frame(pid: str, sid: str, data: dict = Body(...)):
    """Khung hình lớn (rộng 1280) của video tại giây start – để chọn vùng cắt cho rõ."""
    import hashlib
    from .highlight import frame_at
    base = P.pdir(pid)
    rel = data.get("file", "")
    src = (base / rel).resolve()
    if base.resolve() not in src.parents or not src.exists():
        _err(ValueError("Không thấy file video"))
    t = max(0.0, float(data.get("start") or 0) + 1.0)
    out_rel = f"media/{sid}/vcrop_{hashlib.md5(f'{rel}{t:.1f}'.encode()).hexdigest()[:8]}.jpg"
    (base / "media" / sid).mkdir(parents=True, exist_ok=True)
    if not (base / out_rel).exists():
        frame_at(src, t, base / out_rel, 1280)
    if not (base / out_rel).exists():
        _err(ValueError("Không lấy được khung hình của video"))
    return {"file": out_rel}


@app.post("/api/projects/{pid}/scenes/{sid}/uncrop")
def uncrop_image(pid: str, sid: str, data: dict = Body(...)):
    """Trả ảnh đã cắt về ảnh gốc (video: bỏ vùng cắt)."""
    old = data.get("file", "")
    if data.get("kind") == "video":
        def apply_v(pp):
            s = next(x for x in pp["scenes"] if x["id"] == sid)
            for lst in ("candidates", "items"):
                s[lst] = [{k: v for k, v in c.items() if k != "crop"} if c.get("file") == old else c
                          for c in (s.get(lst) or [])]
        return P.update(pid, apply_v)

    def apply(pp):
        s = next(x for x in pp["scenes"] if x["id"] == sid)
        for lst in ("candidates", "items"):
            s[lst] = [({k: v for k, v in c.items() if k != "cropped_from"} | {"file": c["cropped_from"]})
                      if c.get("file") == old and c.get("cropped_from") else c for c in (s.get(lst) or [])]
    return P.update(pid, apply)


@app.post("/api/projects/{pid}/scenes/{sid}/ai")
def ai_scene(pid: str, sid: str, data: dict = Body(default={})):
    """🤖 Ảnh AI / 🎬 Video AI cho 1 cảnh (Antigravity)."""
    from .aigen import run_scene
    if not any(s["id"] == sid for s in P.load(pid).get("scenes") or []):
        raise HTTPException(404, "Không có cảnh này")
    try:
        return jobs.start(pid, "media", run_scene, sid=sid, kind=data.get("kind") or "image", note=str(data.get("note") or ""))
    except RuntimeError as e:
        raise HTTPException(409, str(e))


@app.post("/api/projects/{pid}/scenes/{sid}/upload")
async def upload_scene(pid: str, sid: str, file: UploadFile = File(...)):
    data = await file.read()
    res = M.save_upload(pid, sid, file.filename or "x.jpg", data)
    if res["kind"] == "video_source":
        def job_fn(pid_, log):
            p = P.load(pid_)
            s = next(x for x in p["scenes"] if x["id"] == sid)
            s["kind"] = "video"
            s["locked_kind"] = True
            M.choose_clip(pid_, s, res["path"], "upload", {}, log)
            s["picked"] = True
            P.update(pid_, lambda pp: [pp["scenes"].__setitem__(i, s) for i, x in enumerate(pp["scenes"])
                                       if x["id"] == sid])
        return jobs.start(pid, "media", job_fn)

    def apply(p):
        s = next(x for x in p["scenes"] if x["id"] == sid)
        s.setdefault("candidates", []).insert(0, res)
        if s.get("kind") == "video":
            s["kind"] = "image"
            s["locked_kind"] = True
        s["items"] = [res]
        s["picked"] = True
    return P.update(pid, apply)


# ---------------------------------------------------------------- thư viện giọng & nhạc
@app.get("/api/voices")
def voices():
    from .tts import list_voices, VOICE_DESIGN_OPTIONS
    return {"voices": list_voices(), "design": VOICE_DESIGN_OPTIONS}


@app.post("/api/voices")
async def add_voice(name: str = Form(...), ref_text: str = Form(""), file: UploadFile = File(...)):
    n = _safe_name(name)
    ext = Path(file.filename or "a.wav").suffix.lower() or ".wav"
    for old in VOICES.glob(f"{n}.*"):
        old.unlink()
    (VOICES / f"{n}{ext}").write_bytes(await file.read())
    if ref_text.strip():
        (VOICES / f"{n}.txt").write_text(ref_text.strip(), encoding="utf-8")
    return {"name": n}


@app.delete("/api/voices/{name}")
def del_voice(name: str):
    for f in VOICES.glob(f"{_safe_name(name)}.*"):
        f.unlink()
    return {"ok": True}


@app.get("/api/bgm")
def bgm_list():
    files = [f.name for f in sorted(BGM.iterdir()) if f.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac")]
    # nhạc của tool lên đầu, nhạc bạn upload ở sau
    return sorted(files, key=lambda x: (not x.endswith("(tool).m4a"), x))


@app.post("/api/bgm")
async def add_bgm(file: UploadFile = File(...)):
    p = Path(file.filename or "bgm.mp3")
    name = _safe_name(p.stem) + p.suffix.lower()
    (BGM / name).write_bytes(await file.read())
    return {"name": name}


@app.delete("/api/bgm/{name}")
def del_bgm(name: str):
    """Xóa 1 bài nhạc bạn upload (nhạc tool soạn thì không xóa)."""
    f = (BGM / name).resolve()
    if BGM.resolve() not in f.parents or name.endswith("(tool).m4a") or not f.exists():
        raise HTTPException(404)
    f.unlink()
    return {"ok": True}


@app.get("/library/{kind}/{name}")
def library_file(kind: str, name: str):
    base = {"voices": VOICES, "bgm": BGM}.get(kind)
    f = (base / name).resolve() if base else None
    if not f or base.resolve() not in f.parents or not f.exists():
        raise HTTPException(404)
    return FileResponse(f)


# ---------------------------------------------------------------- cài đặt & kiểm tra
@app.post("/api/google/verify")
def google_verify():
    """Mở Google trong cửa sổ Chrome thật để bạn tích "Tôi không phải robot" (chạy nền)."""
    import threading
    from . import google_images as GI
    from . import image_sources as S

    def run():
        if GI.open_for_verify() == "ok":
            S._paused_until.pop("google", None)     # xác minh xong → bỏ tạm nghỉ Google
    threading.Thread(target=run, daemon=True).start()
    return {"ok": True}


@app.post("/api/projects/{pid}/reveal")
def reveal_output(pid: str, dry: int = 0):
    """Mở thư mục chứa video đã xuất trong File Explorer (chọn sẵn file video). dry=1: chỉ trả đường dẫn."""
    import os
    import subprocess
    import sys
    p = P.load(pid)
    if not p.get("output"):
        _err(ValueError("Video chưa được xuất"))
    path = (P.pdir(pid) / p["output"]).resolve()
    if not path.exists():
        _err(ValueError("Không thấy file video (có thể đã bị xóa / di chuyển)"))
    if dry:
        return {"ok": True, "path": str(path)}
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path.parent)])
    except Exception as e:  # noqa: BLE001
        _err(RuntimeError(f"Không mở được thư mục: {e}"))
    return {"ok": True, "path": str(path)}


@app.post("/api/google/login")
def google_login():
    """Mở trang đăng nhập Google trong CHÍNH cửa sổ Chrome tool dùng để tìm ảnh (chạy nền, chờ bạn đăng nhập)."""
    import threading
    from . import google_images as GI
    from . import image_sources as S

    def run():
        if GI.open_for_login() == "ok":
            S._paused_until.pop("google", None)     # đăng nhập xong → bỏ tạm nghỉ Google
    threading.Thread(target=run, daemon=True).start()
    return {"ok": True}


@app.get("/api/google/status")
def google_status():
    from . import google_images as GI
    return {"logged_in": GI.logged_in()}


# ---------------------------------------------------------------- thư viện kịch bản mẫu
@app.get("/api/refs")
def refs_list():
    from . import refs as REFS
    return REFS.load()


@app.post("/api/refs")
def refs_add(data: dict = Body(...)):
    from . import refs as REFS
    try:
        return REFS.add(data)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.delete("/api/refs/{rid}")
def refs_delete(rid: str):
    from . import refs as REFS
    REFS.delete(rid)
    return {"ok": True}


@app.post("/api/claude/test")
def claude_test(data: dict = Body(default={})):
    """🔍 Kiểm tra model Claude đang chọn ở Cài đặt."""
    from .claude_cli import test_model
    try:
        return test_model(str(data.get("model") or ""))
    except Exception as e:  # noqa: BLE001
        _err(e)


@app.post("/api/vision/test")
def vision_test():
    """Thử AI xem ảnh đang chọn: vẽ 1 ảnh (hình tròn đỏ + số 7) rồi hỏi."""
    from . import vision as VIS
    from .config import ROOT
    return VIS.self_test(ROOT / "library" / "_vision_test")


@app.get("/api/settings")
def settings():
    return load_settings()


@app.put("/api/settings")
def put_settings(data: dict = Body(...)):
    from . import render
    from . import tts
    render.encoder.cache_clear()
    if "auto_tts_slots" in data:
        tts._gate.oom = False           # lưu lại cài đặt → cho thử lại số luồng đọc giọng
    return save_settings(data)


@app.get("/api/check")
def check():
    out = {"ffmpeg": bool(shutil.which("ffmpeg")), "claude": bool(shutil.which("claude")),
           "font": any(FONTS.glob("*.otf")) or any(FONTS.glob("*.ttf"))}
    try:
        import torch
        out["cuda"] = torch.cuda.is_available()
        out["gpu"] = torch.cuda.get_device_name(0) if out["cuda"] else ""
    except Exception:
        out["cuda"], out["gpu"] = False, ""
    try:
        import omnivoice  # noqa: F401
        out["omnivoice"] = True
    except Exception:
        out["omnivoice"] = False
    return out


class NoCacheFiles(StaticFiles):
    """Ảnh/video của dự án hay bị thay (tìm lại, cắt ảnh…) → bắt trình duyệt hỏi lại mỗi lần,
    không hiện nhầm bản cũ trong bộ nhớ đệm (file không đổi thì trả 304, vẫn nhanh)."""
    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


def _version() -> str:
    """Bản tool đang chạy: mã commit git (nếu tải bằng git clone) + ngày sửa file mới nhất của tool."""
    import subprocess
    import time
    from .config import ROOT
    newest = max((f.stat().st_mtime for f in (ROOT / "app").rglob("*") if f.is_file() and "__pycache__" not in f.parts),
                 default=0)
    day = time.strftime("%d/%m/%Y", time.localtime(newest)) if newest else ""
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                             timeout=5).stdout.strip()
    except Exception:  # noqa: BLE001
        sha = ""
    return " · ".join(x for x in (sha, day) if x)


VERSION = _version()


@app.get("/api/version")
def version():
    return {"version": VERSION, "app": "shorts-maker"}


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def index_page():
    """Trang chính: gắn số phiên bản vào đường dẫn app.js / style.css → mỗi lần cập nhật tool, trình duyệt BẮT BUỘC
    tải file mới (không dùng bản cũ đã lưu, khỏi phải Ctrl+F5 / xóa cache)."""
    from fastapi.responses import HTMLResponse
    import hashlib
    # mã theo NỘI DUNG file giao diện → file đổi là mã đổi (kể cả khi tải ZIP, không có git)
    tag = hashlib.md5((STATIC / "app.js").read_bytes() + (STATIC / "style.css").read_bytes()).hexdigest()[:8]
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    html = html.replace('src="app.js"', f'src="app.js?v={tag}"').replace('href="style.css"', f'href="style.css?v={tag}"')
    return HTMLResponse(html, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


@app.get("/thumb/{pid}/{path:path}")
def thumb(pid: str, path: str):
    """Ảnh nhỏ (rộng 360px) cho ô ứng viên ở bước Ảnh & video: ảnh gốc vài MB × hàng trăm ô làm trình duyệt rất nặng.
    Tạo 1 lần, lưu ở projects/<id>/.thumbs/, ảnh gốc đổi (cắt lại…) thì tạo lại."""
    import hashlib
    from fastapi.responses import FileResponse
    base = PROJECTS.resolve()
    src = (PROJECTS / pid / path).resolve()
    if base not in src.parents or not src.is_file():
        raise HTTPException(404, "Không có ảnh")
    dst = PROJECTS / pid / ".thumbs" / (hashlib.md5(path.encode()).hexdigest()[:16] + ".jpg")
    try:
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            from PIL import Image
            dst.parent.mkdir(exist_ok=True)
            with Image.open(src) as im:
                im.draft("RGB", (720, 1280))     # JPEG: giải mã sẵn ở cỡ nhỏ → nhanh hơn nhiều lần với ảnh lớn
                im.thumbnail((360, 640))
                tmp = dst.with_suffix(".tmp")
                im.convert("RGB").save(tmp, "JPEG", quality=80)
                tmp.replace(dst)
    except Exception:  # noqa: BLE001
        return FileResponse(src, headers={"Cache-Control": "no-cache"})     # không đọc được bằng PIL → gửi ảnh gốc
    return FileResponse(dst, headers={"Cache-Control": "no-cache"})


app.mount("/files", NoCacheFiles(directory=PROJECTS), name="files")
# giao diện cũng không cache: cập nhật tool xong là trình duyệt lấy ngay bản mới (không cần Ctrl+F5)
app.mount("/", NoCacheFiles(directory=STATIC, html=True), name="static")


def _free_port(port: int) -> int:
    """Cổng đang bị chiếm (thường là tool BẢN CŨ vẫn chạy ở cửa sổ khác) → báo rõ và mở bản mới ở cổng kế tiếp,
    để trình duyệt không mở nhầm giao diện cũ."""
    import json
    import socket
    import urllib.request
    for p in range(port, port + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                if p != port:
                    print("\n  " + "!" * 70)
                    print(f"  ⚠️  Cổng {port} đang bị chiếm – rất có thể TOOL BẢN CŨ vẫn đang chạy ở một cửa sổ khác.")
                    try:
                        old = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2).read())
                        print(f"     Bản đang chạy ở cổng {port}: {old.get('version', '?')}  ·  bản mới: {VERSION}")
                    except Exception:  # noqa: BLE001
                        print(f"     (bản ở cổng {port} quá cũ, chưa có số phiên bản)")
                    print(f"     → Bản mới mở ở cổng {p}. Nên đóng cửa sổ tool cũ (cửa sổ đen run.bat) để khỏi nhầm.")
                    print("  " + "!" * 70 + "\n")
                return p
    return port


CRASH_DIR = PROJECTS.parent / "library" / "_crash"
_crash_file = None


def crash_guard() -> str:
    """💥 Tool bị sập ở tầng thư viện (card đồ họa, FFmpeg, OpenCV…) thì Python tắt mà không kịp báo lỗi.
    faulthandler ghi lại mỗi luồng đang chạy dòng nào lúc sập vào library/_crash/<giờ>.log → biết sửa chỗ nào.
    Trả về đường dẫn file log của LẦN SẬP TRƯỚC (nếu có) để báo cho bạn."""
    global _crash_file
    import faulthandler
    CRASH_DIR.mkdir(parents=True, exist_ok=True)
    logs = sorted(CRASH_DIR.glob("*.log"))
    prev = ""
    for f in logs:
        if f.stat().st_size == 0:
            f.unlink(missing_ok=True)          # lần chạy trước tắt bình thường → file trống, xóa
        else:
            prev = str(f)
    for f in sorted(CRASH_DIR.glob("*.log"))[:-10]:
        f.unlink(missing_ok=True)              # giữ 10 lần sập gần nhất
    _crash_file = open(CRASH_DIR / (time.strftime("%Y%m%d-%H%M%S") + ".log"), "w", encoding="utf-8")
    faulthandler.enable(file=_crash_file, all_threads=True)
    return prev if prev and prev != _crash_file.name else ""


def main():
    import argparse
    import threading
    import uvicorn
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=7860)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    try:
        from .relocate import fix
        n = fix()          # 📁 vừa copy tool sang folder khác → đổi đường dẫn cũ đã lưu
        if n:
            print(f"  📁 Tool đã sang folder mới → đổi {n} đường dẫn cũ.")
    except Exception as e:  # noqa: BLE001
        print("  ⚠️ Không đổi được đường dẫn cũ:", e)
    try:
        prev = crash_guard()
        if prev:
            print(f"  💥 Lần trước tool bị tắt đột ngột. Chi tiết ở: {prev}\n     (gửi file này cho người sửa tool nếu bị lặp lại)")
    except Exception as e:  # noqa: BLE001
        print("  ⚠️ Không bật được ghi lỗi sập:", e)
    port = _free_port(a.port)
    url = f"http://127.0.0.1:{port}"
    print(f"\n  Shorts Maker – bản {VERSION}\n  Mở trình duyệt: {url}\n")
    def make_bgm():
        try:
            from .bgm_gen import ensure_all
            n = ensure_all(log=lambda msg: print(msg, flush=True))
            if n:
                print(f"  Đã soạn xong {n} bài nhạc nền.", flush=True)
        except Exception as e:  # noqa: BLE001
            print("  Không tạo được nhạc nền:", e, flush=True)
    threading.Thread(target=make_bgm, daemon=True).start()   # lần đầu mất ~2 phút, chạy nền
    if not a.no_browser:
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()

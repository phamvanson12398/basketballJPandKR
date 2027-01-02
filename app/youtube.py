"""📺 Chế độ YouTube: video dài 16:9 tiếng Việt (8–15 phút), kênh phân tích bóng đá.

Phong cách học từ 2 video mẫu bạn gửi (kênh phân tích bóng đá Việt):
- Mở đầu kể như phim 1 trận có thật (chính xác tới phút, tỉ số) → con số sốc → câu hỏi lớn của cả video.
- Kể LIỀN 1 MẠCH như kể chuyện (không chia chương, không thẻ chương, không đánh số) – chuyển ý bằng câu nối tự nhiên.
- So sánh đời thường, "anh em thử đặt mình vào…", "nói cho công bằng", "theo góc nhìn của mình".
- Kết: trả lời câu hỏi đầu video + câu chốt + hỏi A/B (bật / tắt được).
- Hình: ảnh thật lia chậm, sa bàn nghiêng có mặt thật cầu thủ, dựng lại pha bóng, số chạy, cột so sánh, chuỗi kết quả…
  đổi hình ~4–6 giây; thumbnail nền sa bàn neon + mặt thật tách nền + chữ 2 dòng trắng / vàng.

Quy trình (mỗi bước bấm riêng được, hoặc ▶ Làm hết):
  write  → AI viết dàn ý (mạch kể) rồi viết nối tiếp từng đoạn (có tra web) – người xem thấy 1 mạch liền
  voice  → đọc giọng (OmniVoice, tiếng Việt) – dùng chung tts.synth
  media  → tìm ảnh cho cảnh ảnh, cắt mặt thật cho sa bàn / thẻ đối đầu / câu nói, ảnh cho thumbnail
  render → dựng từng cảnh 1920x1080 (chạy song song) → ghép giọng → render/youtube.mp4
  thumb  → render/thumbnail.jpg (tách nền bằng rembg nếu đã cài, không thì cắt mềm quanh mặt)
  desc   → render/description.txt (mô tả + hashtag)
"""
from __future__ import annotations

import json
import math
import random
import re
import subprocess
import time
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config as C
from . import project as P

W, H, FPS = 1920, 1080, 30
PAD_SEC = 0.25                      # (cũ) nghỉ đều sau mỗi cảnh – nay nghỉ theo dấu câu: xem pause_after()
GOLD, WHITE, INK, RED, GREEN, BLUE = (255, 204, 51), (245, 245, 245), (12, 13, 18), (228, 60, 60), (60, 220, 130), (110, 170, 255)
VISUALS = ("photo", "replay", "board", "counter", "bars", "streak", "ladder", "versus", "quote", "question", "choice")   # không có thẻ chương: kể liền 1 mạch
CHAPTER_WORDS = re.compile(r"^\s*(chương|phần|đoạn|chapter)\s+(\d+|[ivxlc]+|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|cuối|kết)\b[\s.:,–-]*", re.I)
FACE_VISUALS = ("board", "versus", "quote")
STEPS = ("write", "voice", "media", "render", "thumb", "desc")


def ask(prompt: str, tools=None, timeout: int = 900) -> str:
    from .claude_cli import ask as _ask
    return _ask(prompt, tools=tools, timeout=timeout)


def _json(text: str):
    from .claude_cli import extract_json
    return extract_json(text)


def _s(v, n: int) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _num(v, lo=None, hi=None, default=None):
    try:
        x = float(str(v).replace(",", ".").strip())
    except (TypeError, ValueError):
        return default
    if lo is not None:
        x = max(lo, x)
    if hi is not None:
        x = min(hi, x)
    return x


def slug(name: str) -> str:
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "x"


def settings() -> dict:
    s = C.load_settings()
    return {"channel": _s(s.get("yt_channel"), 24), "subs": bool(s.get("yt_subs", False)), "ab": bool(s.get("yt_ab", True)),
            "greeting": _s(s.get("yt_greeting"), 200), "minutes": int(_num(s.get("yt_minutes"), 4, 20, 10)),
            "voice": clean_voice(s.get("yt_voice")) if s.get("yt_voice") else {}}


def default_voice() -> dict:
    """Giọng mặc định video YouTube: giọng trong Cài đặt kênh → giọng mặc định tiếng Việt (⚙️ Cài đặt) → mô tả giọng nam trẻ.
    Giọng mẫu không còn file → mô tả giọng."""
    from . import tts
    st = settings()
    if st["voice"]:
        v = dict(st["voice"])
    else:
        dv = tts.default_voice("vi")
        v = clean_voice({"mode": "clone", "voice": dv} if dv else {"mode": "design"})
    if v["mode"] == "clone" and not tts.voice_file(v["voice"]):
        v = clean_voice({"mode": "design", "speed": v["speed"]})
    return v


def clean_voice(v) -> dict:
    """Giọng đọc YouTube: 🎤 giọng mẫu (clone, file bạn upload) hoặc 🎛️ mô tả giọng (design). Không tự chỉnh tốc độ (video dài)."""
    v = v if isinstance(v, dict) else {}
    mode = "design" if v.get("mode") == "design" else "clone"
    return {"mode": mode, "voice": _s(v.get("voice"), 80) if mode == "clone" else "",
            "instruct": _s(v.get("instruct"), 120) or "male, young adult, moderate pitch",
            "speed": round(_num(v.get("speed"), 0.8, 1.3, 1.0), 2), "auto_speed": False}


# ================================================================== dữ liệu hình của cảnh
def _pt(v, default=(50, 50)):
    if isinstance(v, (list, tuple)) and len(v) >= 2:
        x, y = _num(v[0], 0, 100), _num(v[1], 0, 100)
        if x is not None and y is not None:
            return [round(x, 1), round(y, 1)]
    return list(default) if default else None


def clean_visual(v) -> dict | None:
    """Chuẩn hóa dữ liệu hình của 1 cảnh (AI viết / bạn sửa tay). Sai kiểu / thiếu → None."""
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return None
    if not isinstance(v, dict) or v.get("type") not in VISUALS:
        return None
    t = v["type"]
    o: dict = {"type": t}
    if t == "photo":
        o["query"] = _s(v.get("query"), 120)
        if not o["query"]:
            return None
        for k, n in (("who", 40), ("label", 40), ("sub", 70), ("big", 12), ("big_label", 40)):
            if v.get(k):
                o[k] = _s(v[k], n)
        if v.get("old"):
            o["old"] = True
    elif t == "replay":
        o.update(home=_s(v.get("home") or "ĐỘI NHÀ", 14).upper(), away=_s(v.get("away") or "ĐỘI KHÁCH", 14).upper(),
                 minute=_s(v.get("minute"), 8), scorer=_s(v.get("scorer"), 20), assist=_s(v.get("assist"), 20))
        sb, sa = _s(v.get("score_before"), 7), _s(v.get("score_after"), 7)
        if not re.fullmatch(r"\d{1,2}\s*-\s*\d{1,2}", sa or ""):
            return None
        o["score_after"] = re.sub(r"\s", "", sa)
        o["score_before"] = re.sub(r"\s", "", sb) if re.fullmatch(r"\d{1,2}\s*-\s*\d{1,2}", sb or "") else ""
        o["side"] = v.get("side") if v.get("side") in ("left", "right", "center") else "right"
        o["finish"] = v.get("finish") if v.get("finish") in ("shot", "header", "penalty", "tap") else "shot"
    elif t == "board":
        pl = []
        for x in (v.get("players") or [])[:14]:
            if not isinstance(x, dict):
                continue
            q = {"x": _pt([x.get("x"), x.get("y")])[0], "y": _pt([x.get("x"), x.get("y")])[1],
                 "team": "b" if x.get("team") == "b" else "a"}
            if x.get("name"):
                q["name"] = _s(x["name"], 20)
            if x.get("hl"):
                q["hl"] = True
            to = _pt(x.get("to"), None)
            if to:
                q["to"] = to
            pl.append(q)
        if not pl:
            return None
        o["players"] = pl
        ar = []
        for a in (v.get("arrows") or [])[:4]:
            if isinstance(a, dict) and _pt(a.get("from"), None) and _pt(a.get("to"), None):
                ar.append({"from": _pt(a["from"]), "to": _pt(a["to"]), "kind": "run" if a.get("kind") == "run" else "pass"})
        if ar:
            o["arrows"] = ar
        z = v.get("zone")
        if isinstance(z, dict) and all(_num(z.get(k)) is not None for k in ("x0", "y0", "x1", "y1")):
            o["zone"] = {k: _num(z[k], 0, 100) for k in ("x0", "y0", "x1", "y1")}
            o["zone"]["label"] = _s(z.get("label"), 30)
        if v.get("label"):
            o["label"] = _s(v["label"], 40)
    elif t == "counter":
        o["value"] = _s(v.get("value"), 9)
        if not re.search(r"\d", o["value"]):
            return None
        o["label"], o["note"] = _s(v.get("label"), 40), _s(v.get("note"), 60)
    elif t == "bars":
        items = []
        for x in (v.get("items") or [])[:4]:
            if isinstance(x, dict) and _num(re.sub(r"[^\d.,-]", "", str(x.get("value") or ""))) is not None:
                items.append({"label": _s(x.get("label"), 18), "value": _s(x.get("value"), 10)})
        if len(items) < 2:
            return None
        o.update(title=_s(v.get("title"), 40), items=items, note=_s(v.get("note"), 40))
    elif t == "streak":
        n = int(_num(v.get("n"), 1, 16, 0) or 0)
        if not n:
            return None
        o.update(n=n, total=int(_num(v.get("total"), n, 16, n)), label=_s(v.get("label"), 40), note=_s(v.get("note"), 60))
    elif t == "ladder":
        st = [{"label": _s(x.get("label"), 18), "sub": _s(x.get("sub"), 26)} for x in (v.get("steps") or [])[:5]
              if isinstance(x, dict) and x.get("label")]
        if len(st) < 2:
            return None
        o.update(title=_s(v.get("title"), 40), steps=st)
    elif t == "versus":
        a, b = v.get("a") or {}, v.get("b") or {}
        if not (isinstance(a, dict) and isinstance(b, dict) and a.get("name") and b.get("name")):
            return None
        o.update(title=_s(v.get("title"), 40), a={"name": _s(a["name"], 20), "note": _s(a.get("note"), 30)},
                 b={"name": _s(b["name"], 20), "note": _s(b.get("note"), 30)})
    elif t == "quote":
        o.update(text=_s(v.get("text"), 160), who=_s(v.get("who"), 30), sub=_s(v.get("sub"), 50))
        if not o["text"]:
            return None
    elif t == "question":
        o.update(line1=_s(v.get("line1"), 50), line2=_s(v.get("line2"), 40))
        if not (o["line1"] or o["line2"]):
            return None
    elif t == "chapter":
        o.update(n=int(_num(v.get("n"), 1, 20, 1)), title=_s(v.get("title"), 34))
        if not o["title"]:
            return None
    elif t == "choice":
        o.update(a=_s(v.get("a"), 60), b=_s(v.get("b"), 60), title=_s(v.get("title") or "ANH EM CHỌN GÌ?", 30))
        if not (o["a"] and o["b"]):
            return None
    return o


def face_names(scenes: list) -> list[str]:
    """Tên các cầu thủ / HLV cần ảnh mặt thật (sa bàn, thẻ đối đầu, câu nói)."""
    out = []
    for s in scenes:
        v = s.get("visual") or {}
        if v.get("type") == "board":
            out += [x["name"] for x in v["players"] if x.get("name")]
        elif v.get("type") == "versus":
            out += [v["a"]["name"], v["b"]["name"]]
        elif v.get("type") == "quote" and v.get("who"):
            out.append(v["who"])
    return list(dict.fromkeys(n for n in out if n))


def needs_photo(s: dict) -> bool:
    return (s.get("visual") or {}).get("type") == "photo"


# ================================================================== 💡 gợi ý ý tưởng (chỉ bóng đá)
THUMB_RULE = """## Chữ trên thumbnail (quyết định người ta có bấm vào hay không)
- CUỐN HÚT + DỄ HIỂU: người lướt qua đọc trong 1 giây là hiểu ngay video nói gì và muốn biết thêm.
- 2 dòng ghép lại thành 1 ý TRỌN VẸN, tự đứng được (không cần đọc tiêu đề mới hiểu). Dòng 1 trắng (vào đề), dòng 2 vàng (điểm nhấn / cú twist).
- Mỗi dòng 2–4 chữ, tối đa ~14 ký tự, viết HOA, tiếng Việt có dấu đầy đủ, không viết tắt, không kí hiệu khó hiểu.
- Phải có 1 "móc câu" CỤ THỂ: con số gây sốc, tên / biệt danh quen thuộc, hoặc sự trái ngược ("41 TUỔI / VẪN GHI 30 BÀN", "5000 ĂN 1 / VẪN VÔ ĐỊCH",
  "BỊ MU LOẠI / THÀNH HUYỀN THOẠI", "RONALDO CHẬM / NHƯNG NGUY HIỂM HƠN").
- Bổ sung cho tiêu đề, KHÔNG chép lại tiêu đề. Khẳng định mạnh hoặc gợi tò mò, nhưng đúng sự thật.
- TRÁNH chữ chung chung, mơ hồ, ai cũng dùng được: "KHÔNG THỂ TIN", "SỐC", "QUÁ ĐỈNH", "SỰ THẬT", "BÍ MẬT" đứng một mình, "KHÔNG AI / TIN NỔI".
"""

IDEA_PROMPT = """Hôm nay là {date}. Bạn là biên tập viên của một kênh YouTube phân tích bóng đá tiếng Việt (video dài 10–14 phút, khán giả Việt Nam, xưng "mình", gọi "anh em").
Hãy đề xuất {count} ý tưởng video. CHỈ BÓNG ĐÁ.

## Kiểu video đang ăn nhất của kênh (học theo)
- Video thắng nhất (gấp 3,3 lần video khác): "Ronaldo Càng Già Càng Chậm, Vì Sao Vẫn Ghi Nhiều Bàn Đến Thế?"
  → 1 siêu sao / 1 HLV / 1 đội cụ thể, tiêu đề là MỘT NGHỊCH LÝ hoặc câu hỏi "vì sao", kể theo dòng thời gian, có số liệu thật, có tranh cãi, có cảm xúc.
- Video khác: "Mourinho Đang 'Độ' Lại Real Madrid Và Mbappé Đáng Sợ Ra Sao?" → giải mã chiến thuật của 1 HLV đang được bàn tán.
- Ưu tiên chủ đề ĐANG HOT (tra WebSearch: tin tuần này, tháng này) – trận lớn vừa đá, kỷ lục vừa lập, HLV mới, ngôi sao đang bùng nổ hoặc sa sút.
  Khoảng 3/10 ý tưởng có thể là chuyện kinh điển (Leicester 2016, Barca của Pep, Ferguson…) nhưng phải có góc nhìn mới.
- Nhân vật / đội người Việt quen thuộc: Premier League, La Liga, Champions League, Serie A, World Cup, đội tuyển Việt Nam.
{request}
## Điều kiện
- Mỗi ý tưởng 1 nhân vật / 1 đội / 1 trận khác nhau. Không lặp lại các ý tưởng đã có:
{avoid}
- Số liệu, sự kiện phải có thật, kiểm tra được (WebSearch). Không tin đồn, không bôi nhọ.
- title tiếng Việt ≤ 70 ký tự, dạng nghịch lý / "vì sao" / "đang … ra sao". Không giật tít sai sự thật.
- thumb: 2 dòng chữ thumbnail theo đúng quy tắc dưới đây.
{thumb_rule}
- chapters: 4–6 ý chính theo mạch kể liền (mở đầu kể như phim → nguồn gốc → thay đổi / bí mật → tranh cãi → hiện tại → kết). Đây chỉ là mạch kể, video KHÔNG chia chương.

## Trả về JSON (chỉ JSON):
{{"ideas": [{{"title": "...", "subject": "nhân vật / đội chính", "angle": "góc nhìn 1–2 câu", "question": "câu hỏi lớn của video",
  "opening": "trận / khoảnh khắc thật dùng để mở đầu (ngày, phút, tỉ số)", "thumb": {{"line1": "...", "line2": "...", "who": "người trên thumbnail"}},
  "chapters": ["...", "..."], "hot": "vì sao đang hot (tin gì, ngày nào)", "sources": ["url", "..."]}}]}}
"""
HISTORY = "yt_ideas.json"


def thumb_line(v) -> str:
    """1 dòng chữ thumbnail: HOA, có dấu, mở chữ viết tắt (hlv → HUẤN LUYỆN VIÊN); dài quá thì cắt ở dấu cách, không cắt giữa chữ."""
    from .languages import expand_abbr
    t = expand_abbr(_s(v, 60).upper()).upper()
    if len(t) > 24:
        t = t[:25].rsplit(" ", 1)[0]
    return t


def thumb_options(data: dict) -> list[dict]:
    """Các phương án chữ thumbnail (phương án chính đứng đầu, bỏ trùng)."""
    out, seen = [], set()
    for x in [data.get("thumb")] + list(data.get("thumb_options") or [])[:5]:
        if not isinstance(x, dict):
            continue
        o = {"line1": thumb_line(x.get("line1")), "line2": thumb_line(x.get("line2"))}
        k = (o["line1"], o["line2"])
        if (o["line1"] or o["line2"]) and k not in seen:
            seen.add(k)
            out.append(o)
    return out[:4]


def _grams(s: str) -> set:
    s = re.sub(r"[^\w]+", " ", unicodedata.normalize("NFKC", s or "").lower()).strip()
    return {s[i:i + 3] for i in range(max(0, len(s) - 2))}


def _similar(a: str, b: str, limit: float = 0.55) -> bool:
    ga, gb = _grams(a), _grams(b)
    return bool(ga and gb) and len(ga & gb) / len(ga | gb) >= limit


def _history() -> list[dict]:
    f = C.LIBRARY / HISTORY
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _made() -> list[dict]:
    out = []
    for f in P.all_files():
        try:
            p = P.summary(f, "yt_made", lambda p: {"title": p.get("title", ""), "subject": (p.get("yt") or {}).get("subject", ""),
                                                   "yt": p.get("platform") == "youtube"})
        except (OSError, ValueError):
            continue
        if p.get("yt"):
            out.append(p)
    return out


def suggest_ideas(count: int = 6, request: str = "", log=None) -> list[dict]:
    from .script_gen import today_ja
    old = _history() + _made()
    avoid = "\n".join(f"  - {x.get('title', '')} ({x.get('subject', '')})" for x in old[-80:]) or "  (chưa có)"
    req = f"\n## Yêu cầu riêng của bạn (ưu tiên)\n{request.strip()[:800]}\n" if request.strip() else ""
    prompt = IDEA_PROMPT.format(date=today_ja(), count=count + 2, avoid=avoid, request=req, thumb_rule=THUMB_RULE)
    from .claude_cli import ask_writer_json
    data = ask_writer_json(None, prompt, log, ["WebSearch", "WebFetch"], 900, key="ideas").get("ideas") or []
    out = []
    for x in data if isinstance(data, list) else []:
        if not isinstance(x, dict) or not x.get("title"):
            continue
        t, sub = _s(x["title"], 90), _s(x.get("subject"), 60)
        if any(_similar(t, o.get("title", "")) or (sub and sub.lower() == str(o.get("subject", "")).lower()
                                                   and _similar(t, o.get("title", ""), 0.35)) for o in old + out):
            continue
        th = x.get("thumb") if isinstance(x.get("thumb"), dict) else {}
        out.append({"title": t, "subject": sub, "angle": _s(x.get("angle"), 300), "question": _s(x.get("question"), 160),
                    "opening": _s(x.get("opening"), 300), "hot": _s(x.get("hot"), 200),
                    "thumb": {"line1": thumb_line(th.get("line1")), "line2": thumb_line(th.get("line2")),
                              "who": _s(th.get("who") or sub, 40)},
                    "chapters": [_s(c, 50) for c in (x.get("chapters") or [])[:7] if c],
                    "sources": [_s(u, 300) for u in (x.get("sources") or [])[:5] if u]})
        if len(out) >= count:
            break
    f = C.LIBRARY / HISTORY
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps((_history() + [{"title": x["title"], "subject": x["subject"], "at": time.strftime("%Y-%m-%d")}
                                           for x in out])[-400:], ensure_ascii=False, indent=1), encoding="utf-8")
    return out


# ================================================================== ✍️ viết content
STYLE = """## Giọng kể (rất quan trọng – học từ kênh mẫu)
- Xưng "mình", gọi người xem là "anh em". Giọng kể chuyện cuốn hút như kể cho bạn bè nghe, câu ngắn, dễ đọc thành tiếng.
- NÓI ĐỦ, TRÒN VÀNH RÕ CHỮ (rất quan trọng): mỗi câu là 1 câu HOÀN CHỈNH, đủ chủ ngữ – vị ngữ, đủ ý, người nghe không cần đoán.
  Không câu cụt / câu chỉ có 1–2 chữ ("Và rồi… Vardy." ✗ → "Và rồi, người ghi bàn chính là Jamie Vardy." ✓).
  KHÔNG viết tắt, không teencode, không kí hiệu: "huấn luyện viên" (không "HLV"), "câu lạc bộ" (không "CLB"), "cổ động viên" (không "CĐV"),
  "Manchester United" (không "MU"), "Ngoại hạng Anh" (không "NHA"), "đội tuyển quốc gia", "không" (không "ko"), "được" (không "đc"), "gặp" (không "vs").
  Tên cầu thủ lần đầu nhắc thì nói đủ họ tên (Jamie Vardy, Claudio Ranieri), sau đó mới gọi tên ngắn quen thuộc.
  Không nuốt chữ, không bỏ lửng ("thì cũng…", "kiểu như là…"), không từ lóng khó hiểu.
- VIẾT ĐỂ ĐỌC THÀNH TIẾNG (máy đọc ngắt nghỉ theo dấu câu): đặt dấu phẩy ở chỗ người kể lấy hơi;
  trước 1 con số / tên / tiết lộ quan trọng dùng "…" NGAY TRONG CÂU để ngừng tạo kịch tính ("Tỉ lệ nhà cái cho Leicester là… năm nghìn ăn một.");
  dùng câu hỏi tu từ, câu cảm thán ở chỗ cần nhấn. Tránh câu dài liệt kê nhiều vế liền nhau không có dấu phẩy.
- Mở đầu KỂ NHƯ PHIM 1 khoảnh khắc thật: địa điểm, ngày, phút, tỉ số, ai làm gì ("Sân Camp Nou, đêm 25/10… phút 87, tỉ số vẫn 1-1…").
  Dừng ở cao trào → tung 2–3 con số sốc → nêu định kiến / nghịch lý → đặt CÂU HỎI LỚN của cả video.
- KỂ LIỀN 1 MẠCH như đang nói chuyện với bạn bè, KHÔNG chia chương: không nói "chương", "phần 1", "phần tiếp theo", "đầu tiên / thứ hai / cuối cùng",
  không tiêu đề, không tóm tắt kiểu liệt kê. Chuyển ý bằng câu nối tự nhiên của người kể ("Nhưng chuyện chưa dừng ở đó…", "Mà khoan…",
  "Nghe thì vô lý, nhưng…", "Nhiều anh em sẽ bảo…") – mỗi lần một kiểu, không lặp công thức. Thỉnh thoảng mới gợi tò mò cho đoạn sau, đừng đoạn nào cũng hỏi.
- Mỗi ý lớn có ít nhất: 1 so sánh đời thường dễ hình dung (VD "bán biệt thự ngoại ô để mua căn hộ nhỏ ngay trung tâm – nhỏ nhưng đúng chỗ đắt nhất"),
  1 lần kéo người xem vào cuộc ("Anh em thử đặt mình vào vị trí trung vệ đang kèm anh ấy xem…"), 1–3 con số thật.
- Có đoạn "nói cho công bằng" (phản biện, số liệu hai chiều) và "theo góc nhìn của mình" (quan điểm riêng, có lý do).
- Có 1 khoảnh khắc cảm xúc thật nếu có (giọt nước mắt, câu nói, cái ôm) – kể ngắn, không sến.
- Kết: quay lại trả lời câu hỏi đầu video, 1 câu chốt đáng nhớ kiểu đối xứng ("Năm 17 tuổi anh phải chạy qua cả hàng thủ… Năm 41 tuổi anh chỉ cần đứng yên…").
- Số liệu, ngày, tỉ số, câu nói: CHỈ dùng điều đã kiểm tra bằng WebSearch (nguồn chính thống: UEFA, FIFA, giải đấu, báo lớn). Không bịa, không tin đồn.
- Tên cầu thủ viết theo cách báo Việt hay viết (Mbappé, Vinícius, Bellingham…). Không chửi bới, không bôi nhọ."""

OUTLINE_PROMPT = """Hôm nay là {date}. Bạn là biên kịch của một kênh YouTube phân tích bóng đá tiếng Việt.
Hãy lên DÀN Ý cho 1 video dài khoảng {minutes} phút.

## Chủ đề
- Tiêu đề dự kiến: {title}
- Nội dung / góc nhìn: {topic}
{extra}
{style}

## Việc cần làm
1. Tra WebSearch kỹ (ít nhất 6 lần): số liệu, ngày, tỉ số, câu nói thật, bối cảnh mới nhất. Ghi lại các sự thật dùng được kèm nguồn.
2. Lên mạch kể {n_ch} đoạn nối liền (chỉ để chia việc viết – người xem KHÔNG thấy ranh giới, KHÔNG có chương): đoạn đầu kể như phim + câu hỏi lớn,
   đoạn cuối trả lời + câu chốt, ở giữa là các ý theo dòng chảy câu chuyện. "title" của mỗi đoạn chỉ là ghi chú ngắn cho người viết.
3. Viết tiêu đề YouTube cuối cùng (≤ 70 ký tự, nghịch lý / "vì sao"), mô tả YouTube,
   và 3 PHƯƠNG ÁN chữ thumbnail khác hẳn nhau (1 cái dùng con số, 1 cái dùng sự trái ngược, 1 cái gợi tò mò) – "thumb" là phương án hay nhất.
{thumb_rule}

## Trả về JSON (chỉ JSON):
{{"title": "...", "subject": "nhân vật / đội chính", "question": "câu hỏi lớn", "answer": "câu trả lời ở cuối (1–2 câu) + câu chốt",
  "thumb": {{"line1": "...", "line2": "...", "who": "người trên thumbnail (tên thật)"}},
  "thumb_options": [{{"line1": "...", "line2": "..."}}, {{"line1": "...", "line2": "..."}}, {{"line1": "...", "line2": "..."}}],
  "chapters": [{{"title": "ghi chú ngắn ý của đoạn", "goal": "đoạn này kể gì, nối sang đoạn sau thế nào", "facts": ["sự thật dùng ở đoạn này + số liệu"]}}],
  "facts": [{{"fact": "...", "source": "url"}}],
  "choice": {{"a": "đáp án A (1 câu)", "b": "đáp án B (1 câu)"}},
  "description": "mô tả YouTube 3–5 câu", "tags": ["tag", "..."]}}
"""

VISUAL_GUIDE = """## Hình của mỗi cảnh ("visual") – chọn 1 kiểu hợp nhất với lời của cảnh đó
- photo: ảnh thật lia chậm. {"type":"photo","query":"từ khóa tìm ảnh (tên + sự kiện + năm, tiếng Anh hoặc tiếng Việt)","who":"người trong ảnh",
  "label":"khung tên góc dưới (VD Hansi Flick)","sub":"dòng nhỏ (VD HLV Barcelona)","big":"số to giữa ảnh (VD 992, không bắt buộc)","big_label":"chữ dưới số","old":true nếu là chuyện quá khứ (ảnh đen trắng)}
- replay: dựng lại 1 bàn thắng / pha bóng trên sân nhìn nghiêng có bảng tỉ số.
  {"type":"replay","home":"BARCELONA","away":"REAL MADRID","score_before":"1-1","score_after":"1-2","minute":"87'","scorer":"Mbappé","assist":"Camavinga",
   "side":"left|right|center (cánh tấn công)","finish":"shot|header|penalty|tap"}
- board: sa bàn chiến thuật (nửa sân tấn công nhìn nghiêng). Tọa độ 0–100: x trái→phải, y 0 = khung thành đối phương (xa), 100 = vạch giữa sân (gần).
  {"type":"board","label":"tiêu đề nhỏ (VD KHOẢNG TRỐNG SAU LƯNG)","players":[{"name":"Mbappé","team":"a","x":50,"y":60,"hl":true,"to":[50,20]},{"team":"b","x":40,"y":40}],
   "arrows":[{"from":[20,90],"to":[48,22],"kind":"pass|run"}],"zone":{"x0":20,"y0":5,"x1":80,"y1":35,"label":"khoảng trống"}}
  team a = đội đang nói tới (vàng), b = đối thủ (xanh). Cầu thủ có "name" sẽ hiện ảnh mặt thật. Tối đa 12 người, chỉ người liên quan.
- counter: số chạy kiểu đồng hồ. {"type":"counter","value":"5000:1","label":"TỈ LỆ NHÀ CÁI ĐẦU MÙA","note":"cho chức vô địch của Leicester"}
- bars: cột so sánh 2–4 cột. {"type":"bars","title":"HAI NỬA SỰ NGHIỆP","items":[{"label":"Trước tuổi 30","value":"463"},{"label":"Từ tuổi 30","value":"529"}],"note":"..."}
- streak: chuỗi dấu tích. {"type":"streak","n":6,"total":6,"label":"6/6 TRẬN THẮNG","note":"Champions League 2026/27"}
- ladder: bậc thang sự nghiệp 2–5 bậc. {"type":"ladder","title":"LEO TỪNG BẬC","steps":[{"label":"Sporting","sub":"2002 · 17 tuổi"},{"label":"Man United","sub":"2003"}]}
- versus: thẻ đối đầu 2 người (ảnh mặt thật). {"type":"versus","title":"PELÉ & ROMÁRIO","a":{"name":"Pelé","note":"bàn 1000 · 1969"},"b":{"name":"Romário","note":"bàn 1000 · 2007"}}
- quote: câu nói thật (có nguồn). {"type":"quote","text":"…","who":"José Mourinho","sub":"họp báo, 12/2026"}
- question: câu hỏi lớn. {"type":"question","line1":"Làm sao một đội suýt xuống hạng","line2":"lại vô địch nước Anh?"}
- choice: hỏi A/B cuối video. {"type":"choice","title":"ANH EM CHỌN GÌ?","a":"…","b":"…"}
Gợi ý tỉ lệ: ảnh ~40%, sa bàn / dựng lại pha bóng ~25%, đồ họa số liệu ~25%, còn lại question / quote. KHÔNG dùng thẻ chương. Không để 3 cảnh liền nhau cùng kiểu (trừ ảnh)."""

CHAPTER_PROMPT = """Bạn là biên kịch của một kênh YouTube phân tích bóng đá tiếng Việt. Video: "{title}" (~{minutes} phút).
Câu hỏi lớn: {question}

## Dàn ý cả video
{outline}

## Sự thật đã kiểm tra (chỉ dùng những điều này, hoặc tự tra thêm bằng WebSearch nếu thiếu)
{facts}

{style}

## Nhiệm vụ: viết đoạn {idx}/{n} của mạch kể (ý: {chapter})
- Nội dung đoạn này: {goal}
- Đây là 1 đoạn trong câu chuyện kể liền: KHÔNG mở bằng tiêu đề, KHÔNG nói "chương / phần", KHÔNG chào lại, KHÔNG tóm tắt lại đoạn trước.
{prev}
- Độ dài lời đọc: khoảng {chars} ký tự (≈ {sec} giây). Không ngắn hơn {min_chars} ký tự.
- Chia thành các cảnh, mỗi cảnh ĐÚNG 1 câu (30–160 ký tự, ≈ 2–9 giây đọc) – tool tự nghỉ giữa các câu theo dấu câu;
  câu nào cũng phải đủ ý khi đứng một mình (không tách nửa câu sang cảnh sau). "tts" giữ nguyên dấu câu của "text" (dấu phẩy, "…", "?").
{special}
- "text": lời đọc đúng chính tả tiếng Việt (cũng dùng làm phụ đề).
- "tts": lời đọc cho máy đọc – giống "text" nhưng số, tỉ số, ký hiệu viết thành chữ (VD "2-1" → "hai một", "phút 87" → "phút tám mươi bảy",
  "5000:1" → "năm nghìn ăn một", "2015/16" → "hai không mười lăm mười sáu", "UEFA" → "u-ê-pha"),
  tên riêng nước ngoài viết theo cách người Việt hay đọc (VD "Barca" → "Bát xa", "Mbappé" → "Em-báp-pê", "Chelsea" → "Chen-xi").
  Không có số / tên nước ngoài thì bỏ trống.

{visuals}

## Trả về JSON (chỉ JSON):
{{"scenes": [{{"text": "...", "tts": "...", "visual": {{...}}}}]}}
"""


def _prev(scenes: list) -> str:
    """Câu cuối của đoạn trước → đoạn sau viết nối tiếp liền mạch (không có ranh giới chương)."""
    if not scenes:
        return "- Đây là đoạn mở đầu của video."
    tail = " ".join(s["text"] for s in scenes[-3:])
    return f"- Đoạn trước vừa kết thúc bằng: “…{tail[-400:]}” → viết NỐI TIẾP ngay sau câu đó, mạch lạc như cùng 1 hơi kể."


def _plan(minutes: int, n_ch: int) -> list[float]:
    """Số giây cho từng phần: mở đầu ~13%, kết ~9%, các chương còn lại chia đều."""
    total = minutes * 60
    if n_ch <= 2:
        return [total / max(1, n_ch)] * n_ch
    first, last = total * 0.13, total * 0.09
    mid = (total - first - last) / (n_ch - 2)
    return [first] + [mid] * (n_ch - 2) + [last]


def outline(pid: str, log) -> dict:
    from .script_gen import today_ja
    p = P.load(pid)
    y = p.get("yt") or {}
    minutes = int(_num(y.get("minutes"), 4, 20, 10))
    n_ch = 6 if minutes >= 9 else 5 if minutes >= 6 else 4
    extra = "\n".join(f"- {k}: {y[k]}" for k in ("question", "opening", "hot", "angle") if y.get(k))
    if y.get("chapters"):
        extra += "\n- Gợi ý chương: " + " / ".join(y["chapters"])
    prompt = OUTLINE_PROMPT.format(date=today_ja(), minutes=minutes, title=p.get("title", ""), topic=p.get("topic", ""),
                                   extra=extra, style=STYLE, n_ch=n_ch, thumb_rule=THUMB_RULE)
    log(f"✍️ Lên dàn ý {n_ch} phần cho video ~{minutes} phút (AI tra web, mất vài phút)...", 0.02)
    from .claude_cli import ask_writer_json
    data = ask_writer_json(p, prompt, log, ["WebSearch", "WebFetch"], 1200, key="chapters")
    chs = [c for c in data.get("chapters") or [] if isinstance(c, dict) and c.get("title")][:8]
    if len(chs) < 3:
        raise RuntimeError("AI chưa lên được dàn ý (thiếu chương) – bấm ✍️ Viết content lại.")
    th = data.get("thumb") if isinstance(data.get("thumb"), dict) else {}
    o = {"title": _s(data.get("title") or p.get("title"), 90), "subject": _s(data.get("subject") or y.get("subject"), 60),
         "question": _s(data.get("question") or y.get("question"), 200), "answer": _s(data.get("answer"), 400),
         "thumb": {"line1": thumb_line(th.get("line1") or (y.get("thumb") or {}).get("line1")),
                   "line2": thumb_line(th.get("line2") or (y.get("thumb") or {}).get("line2")),
                   "who": _s(th.get("who") or (y.get("thumb") or {}).get("who") or data.get("subject"), 40)},
         "thumb_options": thumb_options(data),
         "chapters": [{"title": _s(c["title"], 60), "goal": _s(c.get("goal"), 400),
                       "facts": [_s(f, 300) for f in (c.get("facts") or [])[:12] if f]} for c in chs],
         "facts": [{"fact": _s(f.get("fact"), 300), "source": _s(f.get("source"), 300)}
                   for f in (data.get("facts") or [])[:40] if isinstance(f, dict) and f.get("fact")],
         "choice": {"a": _s((data.get("choice") or {}).get("a"), 120), "b": _s((data.get("choice") or {}).get("b"), 120)},
         "description": _s(data.get("description"), 1500),
         "tags": [_s(t, 40) for t in (data.get("tags") or [])[:25] if t]}
    P.update(pid, lambda pp: (pp.__setitem__("title", o["title"]), pp.setdefault("yt", {}).__setitem__("outline", o)))
    log(f"📋 Dàn ý: {len(o['chapters'])} phần · {len(o['facts'])} sự thật có nguồn · tiêu đề “{o['title']}”")
    return o


def write(pid: str, log) -> None:
    """AI viết dàn ý → viết từng phần (mỗi phần 1 lượt hỏi, có tra web) → ghép thành các cảnh."""
    from .claude_cli import ask_writer_json
    o = outline(pid, log)
    p = P.load(pid)
    st = settings()
    y = p.get("yt") or {}
    minutes = int(_num(y.get("minutes"), 4, 20, 10))
    ab = y.get("ab", st["ab"])
    secs = _plan(minutes, len(o["chapters"]))
    cps = 15.0
    ol = "\n".join(f"{i + 1}. {c['title']} – {c['goal']}" for i, c in enumerate(o["chapters"]))
    facts = "\n".join(f"- {f['fact']} ({f['source']})" for f in o["facts"]) or "(chưa có – tự tra)"
    scenes = []
    for i, c in enumerate(o["chapters"]):
        first, last = i == 0, i == len(o["chapters"]) - 1
        special = []
        if first:
            special.append("- Đây là MỞ ĐẦU: kể như phim khoảnh khắc thật (có thể dùng 'replay' cho bàn thắng), rồi số liệu sốc, rồi cảnh 'question' với câu hỏi lớn.")
            if y.get("greeting", st["greeting"]):
                special.append(f"- Ngay sau câu hỏi lớn, thêm 1 cảnh câu chào riêng của kênh: “{y.get('greeting') or st['greeting']}” (hình: photo hoặc question).")
        if last:
            special.append(f"- Đây là PHẦN KẾT: quay lại câu hỏi lớn, trả lời ({o['answer']}), câu chốt đáng nhớ.")
            if ab and o["choice"]["a"]:
                special.append(f'- Cảnh gần cuối: hỏi anh em chọn A hay B, visual {{"type":"choice","a":"{o["choice"]["a"]}","b":"{o["choice"]["b"]}"}}; '
                               "rồi 1 câu xin like / đăng ký ngắn và hẹn gặp lại.")
            else:
                special.append("- Không hỏi người xem chọn A/B. Kết bằng câu chốt + 1 câu xin like / đăng ký ngắn và hẹn gặp lại.")
        chars = int(secs[i] * cps)
        prompt = CHAPTER_PROMPT.format(title=o["title"], minutes=minutes, question=o["question"], outline=ol, facts=facts, style=STYLE,
                                       idx=i + 1, n=len(o["chapters"]), chapter=c["title"],
                                       goal=c["goal"] + ("\n- Sự thật cho phần này: " + " / ".join(c["facts"]) if c["facts"] else ""),
                                       prev=_prev(scenes), chars=chars, sec=int(secs[i]), min_chars=int(chars * 0.8), special="\n".join(special),
                                       visuals=VISUAL_GUIDE)
        log(f"✍️ Viết phần {i + 1}/{len(o['chapters'])}: {c['title']}", 0.1 + 0.85 * i / len(o["chapters"]))
        data = ask_writer_json(p, prompt, log, ["WebSearch", "WebFetch"], 900)
        got = 0
        for sc in data.get("scenes") or []:
            if not isinstance(sc, dict) or not _s(sc.get("text"), 10):
                continue
            from .languages import expand_abbr
            text = expand_abbr(CHAPTER_WORDS.sub("", _s(sc["text"], 400)).strip())   # bỏ "Chương 1. …", mở chữ viết tắt (HLV → huấn luyện viên)
            if not text:
                continue
            text = text[0].upper() + text[1:]
            vis = clean_visual(sc.get("visual"))
            if not vis:                                   # kiểu hình lạ / thẻ chương → ảnh
                vis = {"type": "photo", "query": f"{o['subject']} football"}
            tts_ = expand_abbr(CHAPTER_WORDS.sub("", _s(sc.get("tts"), 600)).strip())
            scenes.append({"text": text, "tts": tts_ or text, "visual": vis, "chapter": i})
            got += 1
        if not got:
            raise RuntimeError(f"AI chưa viết được phần {i + 1} – bấm ✍️ Viết content lại.")
    for k, sc in enumerate(scenes):
        sc["id"] = f"s{k + 1:03d}"
        sc["chunks"] = [sc["text"]]
    chars = sum(len(s["text"]) for s in scenes)

    def apply(pp):
        pp["scenes"] = scenes
        pp["script_approved"] = True
        pp["output"] = ""
        pp.setdefault("yt", {}).update(thumb_file="", desc="")
    P.update(pid, apply)
    log(f"✅ Viết xong {len(scenes)} cảnh, {chars} ký tự (≈ {chars / cps / 60:.1f} phút đọc). Kiểu hình: "
        + ", ".join(f"{t} {n}" for t, n in _count_types(scenes)))


def _count_types(scenes) -> list:
    c: dict = {}
    for s in scenes:
        t = (s.get("visual") or {}).get("type", "?")
        c[t] = c.get(t, 0) + 1
    return sorted(c.items(), key=lambda x: -x[1])


# ================================================================== 🎙️ giọng đọc
READING_PROMPT = """Bạn là bình luận viên bóng đá người Việt. Máy đọc tiếng Việt không đọc được tên / từ nước ngoài (nó đánh vần theo chữ Việt,
VD "Southampton" thành "sô-u-tham-tôn"). Hãy viết CÁCH ĐỌC kiểu người Việt hay nói cho từng từ dưới đây.

## Quy tắc
- Viết bằng âm tiết tiếng Việt có dấu, các âm tiết của 1 từ nối bằng dấu gạch ngang, đọc lên nghe giống cách bình luận viên / người hâm mộ Việt Nam nói.
  VD: Southampton → Xao-thăm-tơn, Leicester → Lét-xtơ, Ranieri → Ra-ni-ê-ri, Vardy → Va-đi, Chelsea → Chen-xi, Barca → Bát xa,
  Mbappé → Em-báp-pê, Guardiola → Goa-đi-ô-la, Arteta → Ác-tê-ta, UEFA → u-ê-pha, Premier → Prê-mi-ơ, League → Lích.
- Từ viết tắt tiếng Anh đọc theo cách người Việt quen (VAR → va, PSG → pê ét giê).
- ĐỌC LIỀN, NHANH như bình luận viên nói (không đánh vần từng chữ): càng ÍT âm tiết càng tốt, gộp phụ âm cuối vào âm tiết
  (Leicester → Lét-xtơ, không phải Lê-i-xét-tơ; Southampton → Xao-thăm-tơn, không phải Sâu-tham-tôn), bỏ âm câm.
- Ưu tiên thanh ngang hoặc thanh sắc (đọc nhanh, nhẹ); hạn chế dấu nặng, hỏi, ngã (làm giọng chậm và nặng).
- Chỉ viết cách đọc, không giải thích.

## Các từ cần cách đọc (ngữ cảnh: video bóng đá "{title}")
{words}

## Trả về JSON (chỉ JSON): {{"items": {{"Southampton": "Xao-thăm-tơn", "...": "..."}}}}
"""


def ensure_readings(pid: str, log, only: list[str] | None = None) -> dict:
    """🗣️ Trước khi đọc: tìm từ nước ngoài chưa có cách đọc → hỏi AI 1 lần → tự thêm vào bảng Cách đọc tên riêng (sửa lại được)."""
    from . import languages as LG
    p = P.load(pid)
    words = []
    for s in p.get("scenes") or []:
        if only and s["id"] not in only:
            continue
        for w in LG.foreign_words(LG.fix_reading("vi", s.get("tts") or s.get("text") or "")):
            if w not in words:
                words.append(w)
    if not words:
        return {}
    words = words[:150]
    log(f"🗣️ {len(words)} từ nước ngoài chưa có cách đọc → hỏi AI cách người Việt hay đọc: {', '.join(words[:12])}{'…' if len(words) > 12 else ''}")
    try:
        from .claude_cli import ask_writer_json
        data = ask_writer_json(p, READING_PROMPT.format(title=p.get("title", ""), words="\n".join(f"- {w}" for w in words)),
                               log, None, 300, key="items")
    except Exception as e:  # noqa: BLE001 – không hỏi được thì vẫn đọc (có thể đọc sai tên)
        log(f"  ⚠️ Chưa hỏi được cách đọc ({str(e)[:120]}) → đọc như chữ viết; sửa tay ở 🗣️ Cách đọc tên riêng")
        return {}
    items = data.get("items") if isinstance(data.get("items"), dict) else {}
    want = {w.lower(): w for w in words}
    ok = {}
    for k, v in items.items():
        k, v = _s(k, 60), _s(v, 80)
        if k.lower() in want and v and LG.is_reading(v) and v.lower() != k.lower():   # cách đọc phải là âm tiết kiểu Việt
            ok[want[k.lower()]] = v
    added = LG.add_readings(ok)
    if added:
        log("  ✅ Đã thêm cách đọc: " + ", ".join(f"{k} → {v}" for k, v in list(added.items())[:15])
            + (" …" if len(added) > 15 else "") + " (sửa được ở 🗣️ Cách đọc tên riêng)")
    miss = [w for w in words if w not in ok]
    if miss:
        log(f"  ⚠️ Chưa có cách đọc cho: {', '.join(miss[:15])} → máy đọc như chữ viết")
    return added


def voice(pid: str, log) -> None:
    from . import tts
    p = P.load(pid)
    if not p.get("scenes"):
        raise RuntimeError("Chưa có content – bấm ✍️ Viết content trước.")
    todo = [s["id"] for s in p["scenes"] if not s.get("audio") or s.get("audio_stale")]
    if not todo:
        log("🎙️ Các cảnh đã có giọng đọc → bỏ qua")
        return
    ensure_readings(pid, log, todo)
    tts.synth(pid, log, only=todo if len(todo) < len(p["scenes"]) else None)
    _mark_read(pid, todo)


def _read_as(s: dict) -> str:
    from .languages import fix_reading
    return fix_reading("vi", s.get("tts") or s.get("text") or "")


def _mark_read(pid: str, ids: list[str]) -> None:
    """Ghi nhớ câu đã được đọc theo cách đọc nào (để sau này sửa bảng cách đọc thì biết câu nào cần đọc lại)."""
    def apply(pp):
        for s in pp.get("scenes") or []:
            if s["id"] in ids and s.get("audio") and not s.get("audio_stale"):
                s["read_as"] = _read_as(s)
    P.update(pid, apply)


def names_todo(p: dict) -> list[str]:
    """Câu đã đọc nhưng tên nước ngoài có thể đọc sai: video cũ (chưa ghi nhớ) có tên nước ngoài / tên trong bảng,
    hoặc bảng 🗣️ Cách đọc đã đổi so với lúc đọc."""
    from .languages import foreign_words
    out = []
    for s in p.get("scenes") or []:
        if not s.get("audio") or s.get("audio_stale") or s.get("audio_src") == "upload":   # 📤 giọng bạn tải lên: không đọc đè
            continue
        now, raw = _read_as(s), s.get("tts") or s.get("text") or ""
        if s.get("read_as") is None:
            if now != raw or foreign_words(raw):
                out.append(s["id"])
        elif now != s["read_as"]:
            out.append(s["id"])
    return out


def fix_names(pid: str, log) -> None:
    """🗣️ Video cũ đọc sai tên nước ngoài: thêm cách đọc → chỉ đọc lại các câu có tên → dựng lại video + mô tả (nếu đã dựng)."""
    from . import tts
    p = P.load(pid)
    if not any(s.get("audio") for s in p.get("scenes") or []):
        raise RuntimeError("Video chưa đọc giọng – bấm 🎙️ Đọc giọng (tool tự lo cách đọc tên).")
    ensure_readings(pid, log, [s["id"] for s in p["scenes"] if s.get("audio")])
    ids = names_todo(P.load(pid))
    if not ids:
        log("✅ Không có câu nào cần đọc lại tên – mọi câu đã đọc đúng theo bảng 🗣️ Cách đọc tên riêng")
        return
    log(f"🗣️ Đọc lại {len(ids)} câu có tên nước ngoài: {', '.join(ids[:20])}{'…' if len(ids) > 20 else ''}", 0.05)
    tts.synth(pid, log, only=ids)
    _mark_read(pid, ids)
    had_video = bool(p.get("output"))

    def apply(pp):
        pp["output"] = ""
        pp.setdefault("yt", {})["desc"] = ""
    P.update(pid, apply)
    if had_video:
        log("🎬 Dựng lại video với giọng mới...")
        render(pid, log)
        description(pid, log)
    log(f"✅ Đã sửa {len(ids)} câu đọc sai tên")


AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac", ".webm", ".mp4")


def upload_audio(pid: str, sid: str, filename: str, data: bytes) -> dict:
    """📤 Giọng đọc làm ở nơi khác (ElevenLabs, CapCut, tự thu…) cho 1 câu: đổi về wav mono 24 kHz, cắt lặng đầu / cuối,
    cân âm lượng như giọng tool đọc. Câu này giữ file tải lên (đổi giọng / sửa bảng cách đọc không đọc đè)."""
    import subprocess
    import tempfile

    import numpy as np
    import soundfile as sf

    from . import audio_check as AC, tts
    from .config import ffmpeg_bin
    ext = Path(filename or "").suffix.lower()
    if ext not in AUDIO_EXT:
        raise RuntimeError(f"File âm thanh phải là {', '.join(e[1:] for e in AUDIO_EXT)}")
    if not data or len(data) > 60 * 1024 * 1024:
        raise RuntimeError("File rỗng hoặc quá 60 MB")
    p = P.load(pid)
    if not any(s["id"] == sid for s in p.get("scenes") or []):
        raise RuntimeError("Không thấy câu này")
    adir = P.pdir(pid) / "audio"
    adir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        src, wav = Path(td) / f"in{ext}", Path(td) / "out.wav"
        src.write_bytes(data)
        r = subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", str(tts.SR), str(wav)],
                           capture_output=True, text=True)
        if r.returncode or not wav.exists():
            raise RuntimeError(f"Không đọc được file âm thanh ({(r.stderr or '').strip()[:150]})")
        a, _ = sf.read(str(wav), dtype="float32", always_2d=False)
    a = tts._trim(np.asarray(a, dtype=np.float32))
    if len(a) < tts.SR * 0.2:
        raise RuntimeError("File âm thanh gần như im lặng / quá ngắn")
    a = AC.level(a, tts.SR)
    a = np.concatenate([a, np.zeros(int(tts.SR * tts.PAUSE_SEC), dtype=np.float32)])
    f = adir / f"{sid}.wav"
    sf.write(str(f), a, tts.SR)

    def apply(pp):
        for s in pp.get("scenes") or []:
            if s["id"] == sid:
                s.update(audio=f"audio/{f.name}", duration=round(len(a) / tts.SR, 3), audio_src="upload",
                         audio_file=_s(Path(filename).name, 120), audio_text=P.scene_plain_text(s))
                s.pop("audio_stale", None)
                s["read_as"] = _read_as(s)
        pp["output"] = ""
        pp.setdefault("yt", {})["desc"] = ""
    return P.update(pid, apply)


def drop_upload(pid: str, sid: str) -> dict:
    """↩ Bỏ giọng tải lên của 1 câu → câu đó cần 🎙️ đọc lại bằng giọng của tool."""
    def apply(pp):
        for s in pp.get("scenes") or []:
            if s["id"] == sid and s.get("audio_src") == "upload":
                s.pop("audio_src", None)
                s.pop("audio_file", None)
                s["audio_stale"] = True
    return P.update(pid, apply)


def reread(pid: str, log, only: list[str]) -> None:
    """Đọc lại chỉ vài lời thoại; video đã dựng thì cần 🎬 Dựng lại (giọng đã đổi)."""
    from . import tts
    p = P.load(pid)
    ids = [s["id"] for s in p.get("scenes") or [] if s["id"] in only]
    if not ids:
        raise RuntimeError("Không thấy lời thoại cần đọc lại")
    log(f"🎙️ Đọc lại {len(ids)} lời thoại: {', '.join(ids)}")
    ensure_readings(pid, log, ids)
    tts.synth(pid, log, only=ids)
    _mark_read(pid, ids)

    def apply(pp):
        pp["output"] = ""
        pp.setdefault("yt", {})["desc"] = ""
    P.update(pid, apply)
    log("✅ Đọc lại xong → bấm 🎬 Dựng video để cập nhật video")


# ================================================================== 🖼️ ảnh + mặt thật
def _search(query: str, log) -> list[dict]:
    from .media import search_images
    try:
        return search_images(query, log, lang="vi")
    except Exception as e:  # noqa: BLE001
        log(f"  ⚠️ Tìm ảnh “{query}” lỗi: {str(e)[:120]}")
        return []


def _download(url: str, dest: Path, page: str = "", min_size=(800, 450)) -> bool:
    from .media import download_image
    return download_image(url, dest, loose=True, min_size=min_size, page=page)


def _faces(im: Image.Image) -> list:
    try:
        from .face import main_faces
        return main_faces(im)
    except Exception:  # noqa: BLE001
        return []


def face_file(pid: str, name: str) -> Path:
    return P.pdir(pid) / "faces" / f"{slug(name)}.png"


def fetch_face(pid: str, name: str, log) -> bool:
    """Ảnh mặt thật (vuông, có tóc + cằm) của 1 cầu thủ / HLV → faces/<tên>.png. Đã có thì thôi."""
    out = face_file(pid, name)
    if out.exists():
        return True
    tmp = P.pdir(pid) / "faces" / "_tmp.jpg"
    for q in (f"{name} footballer", f"{name} football", name):
        for r in _search(q, log)[:8]:
            if not _download(r["url"], tmp, r.get("page", ""), (300, 300)):
                continue
            im = Image.open(tmp).convert("RGB")
            fs = _faces(im)
            if not fs:
                continue
            x, y, w, h = fs[0][:4]
            if w < 60:
                continue
            cx, cy, side = x + w / 2, y + h * 0.48, max(w, h) * 1.9
            box = (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2)
            im.crop(tuple(int(v) for v in box)).resize((400, 400), Image.LANCZOS).save(out)
            tmp.unlink(missing_ok=True)
            return True
    tmp.unlink(missing_ok=True)
    log(f"  ⚠️ Không tìm được ảnh mặt rõ của {name} → dùng hình người chung")
    return False


def media(pid: str, log) -> None:
    p = P.load(pid)
    scenes = p.get("scenes") or []
    if not scenes:
        raise RuntimeError("Chưa có content – bấm ✍️ Viết content trước.")
    used = {it.get("url") for s in scenes for it in s.get("items") or [] if it.get("url")}
    todo = [s for s in scenes if needs_photo(s) and not s.get("items")]
    log(f"🖼️ Tìm ảnh cho {len(todo)} cảnh ảnh · {len(face_names(scenes))} người cần ảnh mặt thật", 0.02)
    res: dict = {}
    for i, s in enumerate(todo):
        v = s["visual"]
        log(f"  🔎 Cảnh {s['id']}: {v['query']}", 0.05 + 0.6 * i / max(1, len(todo)))
        dest = P.pdir(pid) / "media" / s["id"] / "a.jpg"
        ok = None
        for q in dict.fromkeys([v["query"], f"{v.get('who', '')} {p.get('yt', {}).get('subject', '')}".strip()]):
            if not q:
                continue
            for r in _search(q, log)[:12]:
                if r["url"] in used:
                    continue
                if _download(r["url"], dest, r.get("page", "")):
                    ok = r
                    break
            if ok:
                break
        if ok:
            used.add(ok["url"])
            res[s["id"]] = {"items": [{"kind": "image", "file": f"media/{s['id']}/a.jpg", "url": ok["url"]}], "media_error": ""}
        else:
            res[s["id"]] = {"items": [], "media_error": "không tìm được ảnh"}
    names = face_names(scenes)
    for i, n in enumerate(names):
        log(f"  🙂 Ảnh mặt: {n}", 0.65 + 0.25 * i / max(1, len(names)))
        fetch_face(pid, n, log)
    o = (p.get("yt") or {}).get("outline") or {}
    who = (o.get("thumb") or {}).get("who") or (p.get("yt") or {}).get("subject")
    src = P.pdir(pid) / "render" / "thumb_src.jpg"
    if who and not src.exists():
        log(f"  🖼️ Ảnh cho thumbnail: {who}", 0.92)
        best = None
        for r in _search(f"{who} portrait", log)[:10]:
            if _download(r["url"], src, r.get("page", ""), (700, 700)):
                fs = _faces(Image.open(src).convert("RGB"))
                if fs:
                    best = r
                    break
        if not best:
            src.unlink(missing_ok=True)

    def apply(pp):
        for sc in pp["scenes"]:
            if sc["id"] in res:
                sc.update(res[sc["id"]])
    P.update(pid, apply)
    miss = [k for k, v in res.items() if not v["items"]]
    log(f"✅ Ảnh xong: {len(res) - len(miss)}/{len(res)} cảnh" + (f" · ⚠️ thiếu ảnh: {', '.join(miss)} (sẽ dùng nền tối)" if miss else ""))


# ================================================================== 🎨 vẽ khung hình
_fc: dict = {}


def F(size, kind="m"):
    size = max(8, int(size))
    k = (size, kind)
    if k not in _fc:
        names = {"m": ["Montserrat-Black.ttf", "NotoSansCJKjp-Black.otf"], "s": ["NotoSansCJKjp-Black.otf"],
                 "serif": ["NotoSerifCJKjp-Black.otf", "NotoSansCJKjp-Black.otf"]}[kind]
        for n in names:
            f = C.FONTS / n
            if f.exists():
                _fc[k] = ImageFont.truetype(str(f), size)
                break
        else:
            _fc[k] = ImageFont.load_default()
    return _fc[k]


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def pop(t):
    t = max(0.0, min(1.0, t))
    return ease(t) * (1 + 0.10 * math.sin(t * math.pi))


def lerp(a, b, t):
    return a + (b - a) * t


def text(d, xy, s, size, fill=WHITE, anchor="mm", kind="m", stroke=0):
    d.text(xy, s, font=F(size, kind), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0))


def fit(s: str, size: float, maxw: float, kind="m") -> float:
    while size > 14:
        bb = F(size, kind).getbbox(s)
        if bb[2] - bb[0] <= maxw:
            break
        size *= 0.92
    return size


def layer_text(img, xy, s, size, fill=WHITE, kind="m", scale=1.0, alpha=1.0, stroke=0, anchor="mm", glow=None, maxw=None):
    if scale <= 0.02 or alpha <= 0.02 or not s:
        return
    if maxw:
        size = fit(s, size, maxw, kind)
    f = F(size * scale, kind)
    bb = f.getbbox(s, stroke_width=stroke)
    pad = 40
    lay = Image.new("RGBA", (bb[2] - bb[0] + pad * 2, bb[3] - bb[1] + pad * 2), (0, 0, 0, 0))
    dd = ImageDraw.Draw(lay)
    if glow:
        dd.text((pad - bb[0], pad - bb[1]), s, font=f, fill=glow, stroke_width=stroke + 6, stroke_fill=glow)
        lay = lay.filter(ImageFilter.GaussianBlur(14))
        dd = ImageDraw.Draw(lay)
    dd.text((pad - bb[0], pad - bb[1]), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))
    if alpha < 1:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
    x, y = xy
    if anchor == "mm":
        x, y = x - lay.width / 2, y - lay.height / 2
    elif anchor == "lm":
        x, y = x - pad, y - lay.height / 2
    img.alpha_composite(lay, (int(x), int(y)))


_vig = None


def VIG():
    global _vig
    if _vig is None:
        v = Image.new("L", (W, H), 0)
        ImageDraw.Draw(v).ellipse([-W * 0.25, -H * 0.35, W * 1.25, H * 1.35], fill=255)
        v = v.filter(ImageFilter.GaussianBlur(180))
        _vig = Image.new("RGBA", (W, H), (0, 0, 0, 255))
        _vig.putalpha(v.point(lambda p: int(170 * (1 - p / 255))))
    return _vig


def dark_bg(c=(14, 16, 22)):
    im = Image.new("RGBA", (W, H), c + (255,))
    im.alpha_composite(VIG())
    return im


def wrap(s: str, size: float, maxw: float, kind="s") -> list[str]:
    words, lines, cur = s.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        bb = F(size, kind).getbbox(t)
        if bb[2] - bb[0] > maxw and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def circle(im: Image.Image, d: int) -> Image.Image:
    im = im.convert("RGBA").resize((d, d), Image.LANCZOS)
    m = Image.new("L", (d * 3, d * 3), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d * 3, d * 3], fill=255)
    im.putalpha(m.resize((d, d), Image.LANCZOS))
    return im


class Painter:
    """Vẽ 1 cảnh. ctx: photo (Image | None), faces {tên: Image}, sub (phụ đề), channel, total (số khung)."""

    def __init__(self, scene: dict, dur: float, ctx: dict):
        self.s, self.v, self.dur, self.ctx = scene, scene.get("visual") or {}, dur, ctx
        self.t = self.v.get("type", "photo")
        self._photo = None
        ph = ctx.get("photo")
        if ph is not None:
            self._photo = self._prep_photo(ph)
        self._stars = None

    # ---- ảnh: cắt 16:9 giữ mặt, to hơn khung 12% để lia
    def _prep_photo(self, im: Image.Image) -> Image.Image:
        im = im.convert("RGB")
        tw, th = int(W * 1.14), int(H * 1.14)
        r = max(tw / im.width, th / im.height)
        im = im.resize((max(tw, int(im.width * r)), max(th, int(im.height * r))), Image.LANCZOS)
        fs = self.ctx.get("faces_in_photo")
        if fs is None:
            fs = _faces(im)
        x, y = (im.width - tw) // 2, (im.height - th) // 2
        if fs:
            fx = sum(f[0] + f[2] / 2 for f in fs[:2]) / min(2, len(fs))
            fy = sum(f[1] + f[3] / 2 for f in fs[:2]) / min(2, len(fs))
            x = int(min(max(0, fx - tw / 2), im.width - tw))
            y = int(min(max(0, fy - th * 0.4), im.height - th))
        im = im.crop((x, y, x + tw, y + th))
        if self.v.get("old"):
            g = im.convert("L")
            im = Image.merge("RGB", [g.point(lambda v: int(min(255, v * 1.02 + 8))), g.point(lambda v: int(v * 0.97 + 4)), g.point(lambda v: int(v * 0.86))])
        return im.convert("RGBA")

    def frame(self, t: float) -> Image.Image:
        fn = getattr(self, "v_" + self.t, None) if self.t in VISUALS else None     # thẻ chương cũ → ảnh / nền tối
        fn = fn or self.v_photo
        im = fn(t)
        self._chrome(im, t)
        return im

    def _chrome(self, im, t):
        d = ImageDraw.Draw(im, "RGBA")
        ch = self.ctx.get("channel")
        if ch:
            w = F(20).getbbox(ch)[2] + 40
            d.rounded_rectangle([W - 60 - w, 40, W - 60, 84], radius=22, outline=(255, 255, 255, 110), width=2)
            text(d, (W - 60 - w / 2, 62), ch, 20, fill=(255, 255, 255, 170))
        sub = self.ctx.get("sub")
        if sub:
            lines = wrap(sub, 38, W - 360)[-2:]
            a = ease(t / 0.2)
            for k, ln in enumerate(lines):
                y = 1030 - (len(lines) - 1 - k) * 56
                bb = F(38, "s").getbbox(ln)
                w = bb[2] - bb[0]
                d.rounded_rectangle([W / 2 - w / 2 - 22, y - 30, W / 2 + w / 2 + 22, y + 28], radius=10, fill=(0, 0, 0, int(150 * a)))
                text(d, (W / 2, y), ln, 38, kind="s", fill=(255, 255, 255, int(255 * a)))

    def _lower(self, im, title, sub, t):
        a = ease(t / 0.4)
        if a <= 0 or not title:
            return
        d = ImageDraw.Draw(im)
        x = 90
        d.rectangle([x, 860, x + 8, 860 + int(110 * a)], fill=GOLD)
        layer_text(im, (x + 34, 892), title, 46, kind="serif", alpha=a, anchor="lm", maxw=900)
        if sub:
            layer_text(im, (x + 34, 946), sub, 28, kind="s", fill=(210, 210, 210), alpha=a, anchor="lm", maxw=900)

    # ---------------- kiểu hình
    def v_photo(self, t):
        p = t / max(0.1, self.dur)
        if self._photo is None:
            im = dark_bg((20, 24, 32))
        else:
            src = self._photo
            z = lerp(1.0, 1.10, p)
            cw, chh = src.width / z, src.height / z
            dx = (src.width - cw) * (0.5 + 0.35 * math.sin(p * math.pi - math.pi / 2) * (1 if hash(self.s.get("id", "")) % 2 else -1))
            dy = (src.height - chh) * 0.45
            im = src.transform((W, H), Image.EXTENT, (dx, dy, dx + cw, dy + chh), Image.BILINEAR)
            im.alpha_composite(VIG())
        if self.v.get("big"):
            layer_text(im, (W / 2, 470), self.v["big"], 190, fill=GOLD, scale=pop((t - 0.3) / 0.6), glow=(255, 190, 40, 150), stroke=4)
            if self.v.get("big_label"):
                layer_text(im, (W / 2, 610), self.v["big_label"].upper(), 44, alpha=ease((t - 0.7) / 0.4), stroke=3, maxw=1400)
        self._lower(im, self.v.get("label"), self.v.get("sub"), t - 0.4)
        return im

    def _score_bug(self, im, score, minute, flash=False, a=1.0):
        v = self.v
        d = ImageDraw.Draw(im, "RGBA")
        y = 46 - int((1 - a) * 40)
        if minute:
            d.rounded_rectangle([60, y, 132, y + 58], radius=8, fill=GOLD)
            text(d, (96, y + 29), minute, 26, fill=INK)
        hw, aw = F(28).getbbox(v["home"])[2], F(28).getbbox(v["away"])[2]
        x0 = 140
        d.rounded_rectangle([x0, y, x0 + hw + aw + 210, y + 58], radius=8, fill=(14, 15, 20, 230))
        text(d, (x0 + 22, y + 29), v["home"], 28, anchor="lm")
        sx = x0 + 44 + hw + 52
        d.rounded_rectangle([sx - 46, y + 8, sx + 46, y + 50], radius=6, fill=GOLD if flash else (40, 42, 50))
        text(d, (sx, y + 29), score.replace("-", " - "), 26, fill=INK if flash else WHITE)
        text(d, (sx + 68, y + 29), v["away"], 28, anchor="lm")

    def _stars_layer(self):
        if self._stars is None:
            self._stars = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(self._stars)
            r = random.Random(7)
            for _ in range(260):
                x, y = r.randint(0, W), r.randint(0, 330)
                d.ellipse([x, y, x + 2, y + 2], fill=(255, 255, 255, r.randint(60, 200)))
        return self._stars

    def v_replay(self, t):
        v = self.v
        im = dark_bg((6, 8, 12))
        im.alpha_composite(self._stars_layer())
        kw = {"top": 330, "bot": 1150, "wt": 1300, "wb": 2600}
        Pj = draw_pitch(im, "pitch", kw)
        p_goal = 0.58
        bt = (t / self.dur - 0.28) / (p_goal - 0.28)
        side = {"left": 0.28, "right": 0.72, "center": 0.5}[v["side"]]
        fin = v["finish"]
        scorer = Pj(side if fin != "penalty" else 0.5, 0.40 if fin in ("shot",) else 0.24 if fin in ("header", "tap") else 0.33)
        for (x, y, k) in [(0.5, 0.05, (240, 200, 40)), (0.42, 0.20, (240, 240, 245)), (0.57, 0.22, (240, 240, 245)),
                          (0.64, 0.33, (240, 240, 245)), (0.36, 0.31, (240, 240, 245))]:
            figure(im, Pj(x, y), 1.2 + y, k)
        figure(im, scorer, 1.9, (20, 60, 160), v["scorer"])
        goal_pt = Pj(0.545 if side >= 0.5 else 0.455, 0)
        goal_pt = (goal_pt[0], goal_pt[1] - 28)
        if fin == "header" or fin == "tap":
            wing = Pj(0.92 if side >= 0.5 else 0.08, 0.10 if fin == "tap" else 0.30)
            if v.get("assist"):
                figure(im, wing, 1.5, (20, 60, 160), v["assist"])
            path = bezier(wing, ((wing[0] + scorer[0]) / 2, min(wing[1], scorer[1]) - (160 if fin == "header" else 10)), (scorer[0], scorer[1] - 60)) + \
                bezier((scorer[0], scorer[1] - 60), ((scorer[0] + goal_pt[0]) / 2, goal_pt[1] - 20), goal_pt, 20)
        elif fin == "penalty":
            path = bezier((scorer[0], scorer[1] - 10), ((scorer[0] + goal_pt[0]) / 2, goal_pt[1] - 40), goal_pt)
        else:
            far = Pj(0.82 if side >= 0.5 else 0.18, 0.05)
            path = bezier((scorer[0] - 20, scorer[1] - 30), (far[0], far[1] - 260), goal_pt)
        if bt > 0:
            arrow(im, path, (255, 230, 120, 230), w=5, dashed=True, prog=min(1, bt))
            bx, by = path[min(len(path) - 1, int(min(1, bt) * (len(path) - 1)))]
            ImageDraw.Draw(im).ellipse([bx - 9, by - 9, bx + 9, by + 9], fill=WHITE)
        goal = t / self.dur >= p_goal
        self._score_bug(im, v["score_after"] if goal else (v["score_before"] or v["score_after"]), v["minute"], flash=goal, a=ease(t / 0.3))
        if goal:
            layer_text(im, (W / 2, 190), v["score_after"].replace("-", " - "), 150, fill=GOLD,
                       scale=pop((t - p_goal * self.dur) / 0.5), glow=(255, 190, 40, 160))
        return im

    def v_board(self, t):
        v = self.v
        im = dark_bg((10, 12, 18))
        Pj = draw_pitch(im, "board")
        q = lambda x, y: Pj(x / 100, y / 100)  # noqa: E731
        a = ease(t / 0.5)
        mv = ease((t - 0.35 * self.dur) / (0.4 * self.dur))
        z = v.get("zone")
        if z:
            za = ease((t - 0.6) / 0.6)
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(lay).polygon([q(z["x0"], z["y0"]), q(z["x1"], z["y0"]), q(z["x1"], z["y1"]), q(z["x0"], z["y1"])],
                                        fill=(255, 204, 51, int(60 * za)), outline=(255, 204, 51, int(200 * za)))
            im.alpha_composite(lay)
            if z.get("label"):           # góc trên trái của vùng (giữa vùng hay có cầu thủ chạy vào)
                x0, y0 = q(min(z["x0"], z["x1"]), min(z["y0"], z["y1"]))
                layer_text(im, (x0 + 18, y0 + 30), z["label"].upper(), 30, fill=GOLD, alpha=za, stroke=3, anchor="lm", maxw=600)
        for ar in v.get("arrows") or []:
            pr = ease((t - 0.25 * self.dur) / (0.45 * self.dur))
            if pr > 0:
                (x0, y0), (x1, y1) = ar["from"], ar["to"]
                mid = ((x0 + x1) / 2 + (6 if ar["kind"] == "pass" else 0), (y0 + y1) / 2)
                pts = [q(*pp) for pp in bezier((x0, y0), mid, (x1, y1), 30)]
                arrow(im, pts, (255, 255, 255, 220) if ar["kind"] == "pass" else (255, 204, 51, 230), w=5, dashed=ar["kind"] == "pass", prog=pr)
        faces = self.ctx.get("faces") or {}
        for pl in sorted(v["players"], key=lambda x: x["y"]):
            x, y = pl["x"], pl["y"]
            if pl.get("to"):
                x, y = lerp(x, pl["to"][0], mv), lerp(y, pl["to"][1], mv)
            pt = q(x, y)
            r = (30 + 16 * (y / 100)) * (1.25 if pl.get("hl") else 1)
            chip(im, pt, r, GOLD if pl["team"] == "a" else BLUE, pl.get("name", ""), glow=bool(pl.get("hl")),
                 face=faces.get(pl.get("name", "")), alpha=a)
        if v.get("label"):
            d = ImageDraw.Draw(im, "RGBA")
            s = v["label"].upper()
            w = F(34).getbbox(s)[2]
            d.rounded_rectangle([W / 2 - w / 2 - 24, 200, W / 2 + w / 2 + 24, 256], radius=10, fill=(255, 204, 51, int(240 * a)))
            text(d, (W / 2, 228), s, 34, fill=INK)
        return im

    def v_counter(self, t):
        v = self.v
        im = dark_bg()
        layer_text(im, (W / 2, 230), v.get("label", "").upper(), 54, alpha=ease(t / 0.4), maxw=1600)
        odometer(im, W / 2, 540, v["value"], t, 210 if len(v["value"]) <= 6 else 160)
        if v.get("note"):
            layer_text(im, (W / 2, 820), v["note"], 44, kind="s", fill=(200, 200, 200), alpha=ease((t - 1.6) / 0.4), maxw=1600)
        return im

    def v_bars(self, t):
        v = self.v
        im = dark_bg()
        d = ImageDraw.Draw(im, "RGBA")
        layer_text(im, (W / 2, 150), v.get("title", "").upper(), 50, alpha=ease(t / 0.3), maxw=1600)
        vals = [_num(re.sub(r"[^\d.,-]", "", x["value"]), default=0) or 0 for x in v["items"]]
        top = max(vals) or 1
        n = len(vals)
        gap = 1500 / n
        base = 880
        for i, (it, val) in enumerate(zip(v["items"], vals)):
            x = W / 2 + (i - (n - 1) / 2) * gap
            p = ease((t - 0.4 - i * 0.25) / 1.0)
            h = 520 * val / top * p
            col = GOLD if val == top else (150, 160, 180)
            d.rounded_rectangle([x - 100, base - h, x + 100, base], radius=10, fill=col)
            if p > 0.05:
                text(d, (x, base - h - 50), it["value"] if p > 0.98 else str(int(round(val * p))), 64)
            text(d, (x, base + 50), it["label"].upper(), 32 if n <= 2 else 26)
        if v.get("note") and t > 1.8:
            layer_text(im, (W / 2, 1000 if not self.ctx.get("sub") else 960), v["note"], 34, kind="s", fill=(200, 200, 200), alpha=ease((t - 1.8) / 0.4))
        return im

    def v_streak(self, t):
        v = self.v
        im = dark_bg()
        d = ImageDraw.Draw(im, "RGBA")
        layer_text(im, (W / 2, 260), v.get("label", "").upper(), 72, fill=GOLD, scale=pop(t / 0.5), maxw=1700)
        tot, n = v["total"], v["n"]
        k = min(n, int(max(0, t - 0.6) / 0.2) + (1 if t > 0.6 else 0))
        step = min(120, 1600 / max(1, tot))
        x0 = W / 2 - (tot - 1) * step / 2
        r = min(44, step * 0.38)
        for i in range(tot):
            x, y = x0 + i * step, 560
            on = i < k
            d.ellipse([x - r, y - r, x + r, y + r], fill=(GREEN if on else (40, 44, 54)))
            if on:
                d.line([(x - r * 0.4, y), (x - r * 0.1, y + r * 0.36), (x + r * 0.5, y - r * 0.36)], fill=INK, width=max(4, int(r * 0.2)))
        if v.get("note"):
            layer_text(im, (W / 2, 780), v["note"], 40, kind="s", fill=(210, 210, 210), alpha=ease((t - 0.6 - n * 0.2) / 0.4), maxw=1600)
        return im

    def v_ladder(self, t):
        v = self.v
        im = dark_bg()
        d = ImageDraw.Draw(im, "RGBA")
        n = len(v["steps"])
        gap = 1480 / n
        for i, stp in enumerate(v["steps"]):
            p = ease((t - 0.3 - i * 0.5) / 0.5)
            if p <= 0:
                continue
            last = i == n - 1
            x = W / 2 + (i - (n - 1) / 2) * gap
            y = 820 - i * (480 / max(1, n - 1))
            bw = min(170, gap * 0.45)
            d.rounded_rectangle([x - bw, y - 70, x + bw, y + 70], radius=16, fill=(GOLD if last else (36, 40, 52)) + (int(255 * p),))
            text(d, (x, y - 18), stp["label"], fit(stp["label"], 36, bw * 2 - 20), fill=(INK if last else WHITE) + (int(255 * p),))
            text(d, (x, y + 30), stp["sub"], fit(stp["sub"], 24, bw * 2 - 20, "s"), kind="s",
                 fill=((40, 40, 40) if last else (190, 190, 190)) + (int(255 * p),))
            if i:
                px = W / 2 + (i - 1 - (n - 1) / 2) * gap
                py = 820 - (i - 1) * (480 / max(1, n - 1))
                arrow(im, [(px + bw * 0.6, py - 74), (x - bw * 0.6, y + 74)], (255, 255, 255, int(160 * p)), w=4, head=16)
        layer_text(im, (W / 2, 140), v.get("title", "").upper(), 50, alpha=ease(t / 0.3), maxw=1600)
        return im

    def _face_card(self, im, name, cx, cy, d_, a):
        f = (self.ctx.get("faces") or {}).get(name)
        lay = Image.new("RGBA", (d_ + 80, d_ + 80), (0, 0, 0, 0))
        g = ImageDraw.Draw(lay)
        g.ellipse([20, 20, d_ + 60, d_ + 60], fill=(255, 204, 51, 160))
        lay = lay.filter(ImageFilter.GaussianBlur(16))
        if f is not None:
            lay.alpha_composite(circle(f, d_), (40, 40))
        else:
            ph = Image.new("RGBA", (d_, d_), (40, 44, 56, 255))
            pd_ = ImageDraw.Draw(ph)
            pd_.ellipse([d_ * 0.32, d_ * 0.18, d_ * 0.68, d_ * 0.56], fill=(200, 200, 210))
            pd_.ellipse([d_ * 0.16, d_ * 0.6, d_ * 0.84, d_ * 1.2], fill=(200, 200, 210))
            lay.alpha_composite(circle(ph, d_), (40, 40))
        if a < 1:
            lay.putalpha(lay.getchannel("A").point(lambda x: int(x * a)))
        im.alpha_composite(lay, (int(cx - lay.width / 2), int(cy - lay.height / 2)))

    def v_versus(self, t):
        v = self.v
        im = dark_bg()
        layer_text(im, (W / 2, 150), v.get("title", "").upper(), 54, fill=GOLD, alpha=ease(t / 0.3), maxw=1600)
        for i, key in enumerate(("a", "b")):
            p = ease((t - 0.2 - i * 0.3) / 0.5)
            cx = W / 2 + (-1 if i == 0 else 1) * (420 + (1 - p) * 120)
            self._face_card(im, v[key]["name"], cx, 520, 380, p)
            layer_text(im, (cx, 790), v[key]["name"].upper(), 52, alpha=p, maxw=640)
            layer_text(im, (cx, 860), v[key]["note"], 34, kind="s", fill=(200, 200, 200), alpha=p, maxw=640)
        layer_text(im, (W / 2, 520), "VS", 90, fill=WHITE, scale=pop((t - 0.7) / 0.5), glow=(255, 190, 40, 120))
        return im

    def v_quote(self, t):
        v = self.v
        im = dark_bg((12, 12, 16))
        a = ease(t / 0.5)
        if v.get("who"):
            self._face_card(im, v["who"], 380, 470, 360, a)
            layer_text(im, (380, 720), v["who"], 40, kind="serif", alpha=a, maxw=560)
            if v.get("sub"):
                layer_text(im, (380, 778), v["sub"], 28, kind="s", fill=(190, 190, 190), alpha=a, maxw=560)
        x0 = 700 if v.get("who") else 260
        layer_text(im, (x0 - 10, 260), "“", 200, fill=GOLD, kind="serif", alpha=a, anchor="lm")
        lines = wrap(v["text"], 54, W - x0 - 160, "serif")[:5]
        for k, ln in enumerate(lines):
            layer_text(im, (x0, 400 + k * 84), ln, 54, kind="serif", alpha=ease((t - 0.3 - k * 0.25) / 0.5), anchor="lm")
        return im

    def v_question(self, t):
        v = self.v
        im = dark_bg((10, 11, 16))
        layer_text(im, (W / 2, 470), v.get("line1", ""), 64, kind="s", alpha=ease(t / 0.4), maxw=1700)
        layer_text(im, (W / 2, 590), v.get("line2", ""), 82, kind="s", fill=GOLD, scale=pop((t - 0.5) / 0.6), maxw=1700)
        return im

    def v_chapter(self, t):
        v = self.v
        im = dark_bg((8, 9, 12))
        draw_pitch(im, "board")
        im.alpha_composite(Image.new("RGBA", (W, H), (8, 9, 12, 210)))
        layer_text(im, (W / 2, 440), f"CHƯƠNG {v['n']}", 46, fill=GOLD, alpha=ease(t / 0.4))
        layer_text(im, (W / 2, 545), v["title"].upper(), 100, scale=pop((t - 0.2) / 0.6), glow=(255, 190, 40, 90), maxw=1700)
        return im

    def v_choice(self, t):
        v = self.v
        im = dark_bg()
        d = ImageDraw.Draw(im, "RGBA")
        layer_text(im, (W / 2, 170), v.get("title", "").upper(), 60, fill=GOLD, alpha=ease(t / 0.3), maxw=1600)
        for i, key in enumerate(("a", "b")):
            p = ease((t - 0.3 - i * 0.4) / 0.5)
            if p <= 0:
                continue
            y = 420 + i * 260
            d.rounded_rectangle([260, y - 100, W - 260, y + 100], radius=24, fill=(30, 34, 46, int(240 * p)), outline=(255, 204, 51, int(255 * p)), width=3)
            d.rounded_rectangle([290, y - 52, 394, y + 52], radius=14, fill=(255, 204, 51, int(255 * p)))
            text(d, (342, y), key.upper(), 64, fill=INK)
            lines = wrap(v[key], 40, W - 260 - 440, "s")[:2]
            for k, ln in enumerate(lines):
                text(d, (430, y + (k - (len(lines) - 1) / 2) * 52), ln, 40, kind="s", anchor="lm", fill=(255, 255, 255, int(255 * p)))
        return im


# ---- sân nhìn nghiêng + các nét vẽ
def proj(x, y, top=300, bot=1000, wt=900, wb=1700):
    return (W / 2 + (x - 0.5) * lerp(wt, wb, y), lerp(top, bot, y))


def draw_pitch(img, style, kw=None):
    kw = kw or {}
    d = ImageDraw.Draw(img, "RGBA")
    col = (255, 255, 255, 235) if style == "board" else (220, 255, 230, 120)
    lw = 5 if style == "board" else 3
    Pj = lambda x, y: proj(x, y, **kw)  # noqa: E731
    poly = [Pj(0, 0), Pj(1, 0), Pj(1, 1), Pj(0, 1)]
    if style == "pitch":
        d.polygon(poly, fill=(18, 70, 52, 255))
        for k in range(1, 8, 2):
            d.polygon([Pj(0, k / 8), Pj(1, k / 8), Pj(1, (k + 1) / 8), Pj(0, (k + 1) / 8)], fill=(22, 82, 60, 255))
    d.line(poly + [poly[0]], fill=col, width=lw)
    d.line([Pj(0.2, 0), Pj(0.2, 0.30), Pj(0.8, 0.30), Pj(0.8, 0)], fill=col, width=lw)
    d.line([Pj(0.37, 0), Pj(0.37, 0.11), Pj(0.63, 0.11), Pj(0.63, 0)], fill=col, width=lw)
    d.line([Pj(0.5 + 0.12 * math.cos(a), 0.30 + 0.06 * math.sin(a)) for a in [i / 20 * math.pi for i in range(21)]], fill=col, width=lw)
    if style == "board":
        d.line([Pj(0.5 + 0.16 * math.cos(a), 1 - 0.10 * math.sin(a)) for a in [i / 20 * math.pi for i in range(21)]], fill=col, width=lw)
    g0, g1 = Pj(0.44, 0), Pj(0.56, 0)
    d.rectangle([g0[0], g0[1] - 34, g1[0], g0[1]], outline=col, width=lw)
    return Pj


def chip(img, xy, r, ring, label="", glow=False, face=None, alpha=1.0):
    if alpha <= 0.02:
        return
    r = int(r)
    lay = Image.new("RGBA", (r * 6, r * 6 + 60), (0, 0, 0, 0))
    c = (lay.width / 2, r * 3)
    if glow:
        g = Image.new("RGBA", lay.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([c[0] - r * 1.8, c[1] - r * 1.8, c[0] + r * 1.8, c[1] + r * 1.8], fill=ring + (150,))
        lay.alpha_composite(g.filter(ImageFilter.GaussianBlur(r * 0.6)))
    d = ImageDraw.Draw(lay)
    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(30, 32, 40))
    if face is not None:
        lay.alpha_composite(circle(face, 2 * r - 6), (int(c[0] - r + 3), int(c[1] - r + 3)))
    else:
        d.ellipse([c[0] - r * 0.42, c[1] - r * 0.62, c[0] + r * 0.42, c[1] + r * 0.18], fill=(214, 178, 148))
        d.chord([c[0] - r * 0.62, c[1] + r * 0.15, c[0] + r * 0.62, c[1] + r * 1.2], 180, 360, fill=ring)
    d = ImageDraw.Draw(lay)
    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], outline=ring, width=max(3, int(r * 0.14)))
    if label:
        f = F(max(16, r * 0.5), "s")
        bb = f.getbbox(label)
        w = bb[2] - bb[0]
        d.rounded_rectangle([c[0] - w / 2 - 10, c[1] + r + 8, c[0] + w / 2 + 10, c[1] + r + 8 + r * 0.75], radius=8, fill=(0, 0, 0, 200))
        d.text((c[0], c[1] + r + 8 + r * 0.375), label, font=f, fill=WHITE, anchor="mm")
    if alpha < 1:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
    img.alpha_composite(lay, (int(xy[0] - c[0]), int(xy[1] - c[1])))


def figure(img, xy, s, kit, label=""):
    d = ImageDraw.Draw(img, "RGBA")
    x, y = xy
    d.ellipse([x - 34 * s, y - 9 * s, x + 34 * s, y + 9 * s], fill=(200, 255, 220, 70))
    d.rounded_rectangle([x - 7 * s, y - 34 * s, x - 1 * s, y], radius=3, fill=(30, 30, 30))
    d.rounded_rectangle([x + 1 * s, y - 34 * s, x + 7 * s, y], radius=3, fill=(30, 30, 30))
    d.rounded_rectangle([x - 13 * s, y - 72 * s, x + 13 * s, y - 32 * s], radius=int(6 * s), fill=kit)
    d.ellipse([x - 9 * s, y - 92 * s, x + 9 * s, y - 74 * s], fill=(214, 178, 148))
    if label:
        f = F(18 * max(1, s * 0.8), "s")
        bb = f.getbbox(label)
        w = bb[2] - bb[0]
        d.rounded_rectangle([x - w / 2 - 10, y - 130 * s, x + w / 2 + 10, y - 102 * s], radius=12, fill=(255, 255, 255, 235))
        d.text((x, y - 116 * s), label, font=f, fill=INK, anchor="mm")


def arrow(img, pts, col, w=6, head=22, dashed=False, prog=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    n = max(2, int(len(pts) * prog))
    seg = pts[:n]
    for i in range(len(seg) - 1):
        if dashed and i % 2:
            continue
        d.line([seg[i], seg[i + 1]], fill=col, width=w)
    if prog > 0.95 and len(seg) >= 2:
        (x0, y0), (x1, y1) = seg[-2], seg[-1]
        a = math.atan2(y1 - y0, x1 - x0)
        d.polygon([(x1, y1), (x1 - head * math.cos(a - 0.45), y1 - head * math.sin(a - 0.45)),
                   (x1 - head * math.cos(a + 0.45), y1 - head * math.sin(a + 0.45))], fill=col)


def bezier(p0, p1, p2, n=40):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in [i / n for i in range(n + 1)]]


def odometer(img, cx, cy, s, t, size=200):
    d = ImageDraw.Draw(img, "RGBA")
    cw, chh = size * 0.72, size * 1.15
    x0 = cx - len(s) * (cw + 14) / 2
    for i, ch in enumerate(s):
        x = x0 + i * (cw + 14)
        d.rounded_rectangle([x, cy - chh / 2, x + cw, cy + chh / 2], radius=14, fill=(24, 26, 34), outline=(70, 72, 82), width=3)
        if ch.isdigit():
            p = ease((t - i * 0.12) / 1.2)
            val = int(ch) + (1 - p) * (10 + i * 3)
            dig, frac = int(val) % 10, val - int(val)
            for k, off in ((dig, -frac), ((dig + 1) % 10, 1 - frac)):
                yy = cy + off * chh * 0.9
                if abs(yy - cy) < chh * 0.6:
                    text(d, (x + cw / 2, yy), str(k), size, fill=GOLD)
        else:
            text(d, (x + cw / 2, cy), ch, size * 0.8, fill=WHITE)
        d.rectangle([x, cy - chh / 2 - 2, x + cw, cy - chh / 2 + 18], fill=(24, 26, 34))
        d.rectangle([x, cy + chh / 2 - 18, x + cw, cy + chh / 2 + 2], fill=(24, 26, 34))


# ================================================================== 🎬 dựng video
def render_part(job: dict) -> str:
    """Dựng 1 cảnh → file mp4 không tiếng (chạy được trong tiến trình con)."""
    ctx = {"channel": job.get("channel", ""), "sub": job.get("sub", ""), "faces": {}}
    if job.get("photo"):
        try:
            ctx["photo"] = Image.open(job["photo"])
        except OSError:
            pass
    for n, f in (job.get("faces") or {}).items():
        try:
            ctx["faces"][n] = Image.open(f).convert("RGBA")
        except OSError:
            pass
    fps = job.get("fps", FPS)
    pa = Painter(job["scene"], job["dur"], ctx)
    n = max(1, int(round(job["dur"] * fps)))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-preset", job.get("preset", "veryfast"), "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(fps), job["out"]]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for i in range(n):
            pr.stdin.write(pa.frame(i / fps).convert("RGB").tobytes())
    finally:
        pr.stdin.close()
        pr.wait()
    if pr.returncode:
        raise RuntimeError(f"ffmpeg lỗi khi dựng cảnh {job['scene'].get('id')}")
    return job["out"]


def pause_after(scenes: list, i: int) -> float:
    """⏸ Nghỉ bao lâu sau câu thứ i – như người kể lấy hơi: phẩy ngắn, chấm vừa, câu hỏi / "…" lâu hơn, chuyển ý dài hơn.
    Bạn đặt riêng ("pause" của cảnh, giây) thì theo bạn."""
    s = scenes[i]
    if s.get("pause") is not None:
        v = _num(s.get("pause"), 0, 3)
        if v is not None:
            return v
    if i >= len(scenes) - 1:
        return 1.0                                  # hết video
    t = (s.get("text") or "").rstrip().rstrip('"”’)»').rstrip()
    if t.endswith(("…", "...")):
        d = 0.85                                    # ngừng trước tiết lộ
    elif t.endswith("?"):
        d = 0.7
    elif t.endswith("!"):
        d = 0.55
    elif t.endswith("."):
        d = 0.45
    elif t.endswith(":"):
        d = 0.4
    elif t.endswith((",", ";", "–", "-")):
        d = 0.18                                    # câu còn đang nói dở
    else:
        d = 0.3
    nxt = scenes[i + 1]
    if nxt.get("chapter") != s.get("chapter"):
        d += 0.45                                   # chuyển sang ý lớn khác → lấy hơi dài
    if (s.get("visual") or {}).get("type") in ("question", "choice") or (nxt.get("visual") or {}).get("type") in ("question", "choice"):
        d += 0.3                                    # câu hỏi lớn: để người xem kịp nghĩ
    return round(d, 2)


def timeline(p: dict) -> list[float]:
    """Độ dài mỗi cảnh (giọng đọc + nghỉ theo dấu câu), làm tròn theo khung hình."""
    fps = (p.get("yt") or {}).get("fps", FPS)
    sc = p["scenes"]
    out = []
    for i, s in enumerate(sc):
        d = float(s.get("duration") or max(1.0, len(s.get("text") or "") / 15)) + pause_after(sc, i)
        out.append(round(d * fps) / fps)
    return out


def render(pid: str, log) -> None:
    import numpy as np
    import soundfile as sf
    from . import jobs
    p = P.load(pid)
    scenes = p.get("scenes") or []
    if not scenes:
        raise RuntimeError("Chưa có content – bấm ✍️ Viết content trước.")
    if not all(s.get("audio") for s in scenes):
        raise RuntimeError("Còn cảnh chưa đọc giọng – bấm 🎙️ Đọc giọng trước.")
    from .languages import sub_font
    sub_font("vi", log)                  # tải font Montserrat 1 lần (chữ to tiếng Việt)
    base = P.pdir(pid)
    y = p.get("yt") or {}
    st = settings()
    fps = y.get("fps", FPS)
    durs = timeline(p)
    parts = base / "render" / "yt_parts"
    parts.mkdir(parents=True, exist_ok=True)
    faces = {n: str(face_file(pid, n)) for n in face_names(scenes) if face_file(pid, n).exists()}
    work = []
    for s, d in zip(scenes, durs):
        it = (s.get("items") or [{}])[0]
        ph = base / it["file"] if it.get("file") and (base / it["file"]).exists() else None
        work.append({"scene": s, "dur": d, "out": str(parts / f"{s['id']}.mp4"), "fps": fps,
                     "photo": str(ph) if ph else "", "faces": faces, "channel": y.get("channel", st["channel"]),
                     "sub": s.get("text", "") if y.get("subs", st["subs"]) else ""})
    total = sum(durs)
    log(f"🎬 Dựng {len(work)} cảnh, {total / 60:.1f} phút, khung 1920x1080 · {fps} khung/giây", 0.02)
    workers = int(y.get("workers") or max(1, min(6, (__import__("os").cpu_count() or 2) - 1)))
    done = 0
    if workers <= 1:
        for j in work:
            render_part(j)
            done += 1
            log(f"  🎞️ {done}/{len(work)} cảnh", 0.05 + 0.8 * done / len(work))
    else:
        # mỗi cảnh = 1 tiến trình Python riêng (python -m app.youtube --part …): chạy song song thật, an toàn trên Windows,
        # ⏹ Dừng hẳn tắt được (tiến trình con được ghi theo video)
        import sys
        from concurrent.futures import ThreadPoolExecutor, as_completed
        owner = getattr(jobs._tl, "pid", None)
        log(f"  ⚙️ Dựng song song {workers} cảnh một lúc")

        def one(j):
            jobs._tl.pid = owner
            jf = Path(j["out"]).with_suffix(".json")
            jf.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "app.youtube", "--part", str(jf)], cwd=str(Path(__file__).resolve().parent.parent),
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            jf.unlink(missing_ok=True)
            if r.returncode:
                raise RuntimeError(f"Dựng cảnh {j['scene'].get('id')} lỗi: {(r.stderr or '')[-300:]}")
            return j["out"]
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(one, j) for j in work]
            try:
                for f in as_completed(futs):
                    f.result()
                    done += 1
                    if done % max(1, len(work) // 20) == 0 or done == len(work):
                        log(f"  🎞️ {done}/{len(work)} cảnh", 0.05 + 0.8 * done / len(work))
            except BaseException:
                for f in futs:
                    f.cancel()
                raise
    jobs.check()
    # giọng đọc: nối các cảnh, mỗi cảnh kéo dài đúng bằng hình
    sr, chunks = None, []
    for s, d in zip(scenes, durs):
        a, r = sf.read(str(base / s["audio"]), dtype="float32", always_2d=False)
        if a.ndim > 1:
            a = a.mean(axis=1)
        sr = sr or r
        n = int(round(d * sr))
        chunks.append(np.pad(a[:n], (0, max(0, n - len(a)))))
    wav = base / "render" / "yt_voice.wav"
    sf.write(str(wav), np.concatenate(chunks), sr)
    lst = parts / "list.txt"
    lst.write_text("".join(f"file '{Path(j['out']).name}'\n" for j in work), encoding="utf-8")
    out = base / "render" / "youtube.mp4"
    log("🔗 Ghép các cảnh + giọng đọc...", 0.9)
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav),
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("Ghép video lỗi: " + r.stderr[-300:])
    starts, acc = [], 0.0
    for d in durs:
        starts.append(round(acc, 2))
        acc += d

    def apply(pp):
        pp["output"] = "render/youtube.mp4"
        pp.setdefault("yt", {})["starts"] = starts
    P.update(pid, apply)
    log(f"✅ Đã xuất video: {total / 60:.1f} phút → render/youtube.mp4", 1.0)


# ================================================================== 🖼️ thumbnail
def cutout(im: Image.Image) -> tuple[Image.Image, bool]:
    """Tách nền người: dùng rembg nếu đã cài (giống video mẫu); không thì cắt mềm hình bầu dục quanh mặt."""
    try:
        from rembg import remove
        out = remove(im.convert("RGB"))
        if isinstance(out, Image.Image) and out.getchannel("A").getextrema()[1] > 0:
            return out.convert("RGBA"), True
    except Exception:  # noqa: BLE001
        pass
    im = im.convert("RGBA")
    fs = _faces(im.convert("RGB"))
    if fs:
        x, y, w, h = fs[0][:4]
        cx, cy = x + w / 2, y + h / 2
        side = min(im.width, im.height, max(w, h) * 3.2)
        box = (int(max(0, cx - side / 2)), int(max(0, cy - side * 0.42)), int(min(im.width, cx + side / 2)), int(min(im.height, cy + side * 0.58)))
        im = im.crop(box)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).ellipse([im.width * 0.06, im.height * 0.02, im.width * 0.94, im.height * 1.25], fill=255)
    im.putalpha(m.filter(ImageFilter.GaussianBlur(max(4, im.width // 40))))
    return im, False


def thumb_rows(l1: str, l2: str, maxw: int = 650, big: int = 124, small: int = 80) -> list[tuple]:
    """Các hàng chữ thumbnail (chữ, màu, cỡ). Dòng dài (chữ nhỏ hơn `small` nếu để 1 hàng) → tự xuống 2 hàng, chữ vẫn to."""
    out = []
    for line, col in ((l1, WHITE), (l2, GOLD)):
        if not line:
            continue
        sz = fit(line, big, maxw)
        words = line.split()
        if sz < small and len(words) >= 2:
            best = min(range(1, len(words)), key=lambda k: abs(len(" ".join(words[:k])) - len(" ".join(words[k:]))))
            parts = [" ".join(words[:best]), " ".join(words[best:])]
            sz = min(fit(x, big, maxw) for x in parts)
            out += [(x, col, sz) for x in parts]
        else:
            out.append((line, col, sz))
    if sum(sz * 1.12 for _, _, sz in out) > 600:             # 4 hàng quá cao → thu đều cho vừa khung
        k = 600 / sum(sz * 1.12 for _, _, sz in out)
        out = [(t, c, sz * k) for t, c, sz in out]
    return out


def thumbnail(pid: str, log) -> None:
    p = P.load(pid)
    y = p.get("yt") or {}
    o = y.get("outline") or {}
    th = o.get("thumb") or y.get("thumb") or {}
    l1, l2 = th.get("line1") or "", th.get("line2") or ""
    if not (l1 or l2):
        words = (p.get("title") or "").upper().split()
        l1, l2 = " ".join(words[:2]), " ".join(words[2:4])
    from .languages import sub_font
    sub_font("vi", log)
    TW, TH = 1280, 720
    im = Image.new("RGBA", (TW, TH), (4, 10, 6, 255))
    g = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    ln = (60, 255, 120, 255)
    d.rectangle([30, 60, 900, 660], outline=ln, width=4)
    d.rectangle([30, 220, 190, 500], outline=ln, width=4)
    d.ellipse([380, 260, 560, 440], outline=ln, width=4)
    d.line([470, 60, 470, 660], fill=ln, width=4)
    for (x, yy) in [(150, 150), (300, 330), (620, 180), (700, 520)]:
        d.ellipse([x - 22, yy - 22, x + 22, yy + 22], outline=ln, width=5)
    for (x, yy) in [(260, 110), (420, 120), (690, 150)]:
        d.line([x - 14, yy - 14, x + 14, yy + 14], fill=ln, width=5)
        d.line([x - 14, yy + 14, x + 14, yy - 14], fill=ln, width=5)
    for i in range(18):
        x = 180 + i * 26
        d.line([x, 560 + math.sin(i / 3) * 24, x + 13, 560 + math.sin((i + 0.5) / 3) * 24], fill=ln, width=4)
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(8)))
    g.putalpha(g.getchannel("A").point(lambda v: int(v * 0.55)))
    im.alpha_composite(g)
    glow = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([700, -100, 1400, 800], fill=(40, 200, 90, 90))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(120)))
    src = P.pdir(pid) / "render" / "thumb_src.jpg"
    real = False
    if src.exists():
        person, real = cutout(Image.open(src))
        r = (TH * 1.02) / person.height
        person = person.resize((int(person.width * r), int(person.height * r)), Image.LANCZOS)
        if person.width > 600:
            person = person.crop(((person.width - 600) // 2, 0, (person.width + 600) // 2, person.height))
        edge = person.getchannel("A").filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(10))
        halo = Image.new("RGBA", person.size, (70, 255, 130, 0))
        halo.putalpha(edge)
        px = TW - person.width + 10
        im.alpha_composite(halo, (px, TH - person.height))
        im.alpha_composite(person, (px, TH - person.height))
    else:
        log("  ⚠️ Chưa có ảnh người cho thumbnail (bước 🖼️ Tìm ảnh) → thumbnail chỉ có chữ")
    rows = thumb_rows(l1, l2)                               # chữ ở nửa trái (rộng ≤ 640), không đè mặt người bên phải
    tl = Image.new("RGBA", (900, 720), (0, 0, 0, 0))
    td = ImageDraw.Draw(tl)
    total = sum(sz * 1.12 for _, _, sz in rows)
    y = max(10, (TH - total) / 2 - 20)
    for txt, col, sz in rows:
        # chữ nghiêng (affine bên dưới kéo hàng càng thấp càng sang trái) → bù lại để mọi hàng thẳng mép trái, không bị cắt
        td.text((0.16 * y, y), txt, font=F(sz), fill=col, stroke_width=max(4, int(sz / 20)), stroke_fill=(0, 0, 0))
        y += sz * 1.12
    tl = tl.transform(tl.size, Image.AFFINE, (1, 0.16, -40, 0, 1, 0), Image.BICUBIC)
    sh = Image.new("RGBA", tl.size, (0, 0, 0, 0))
    sh.putalpha(tl.getchannel("A").filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * 0.8)))
    im.alpha_composite(sh, (20, 10))
    im.alpha_composite(tl, (10, 0))         # sau affine: mép trái chữ ở x ≈ 50
    out = P.pdir(pid) / "render" / "thumbnail.jpg"
    im.convert("RGB").save(out, quality=93)
    P.update(pid, lambda pp: pp.setdefault("yt", {}).__setitem__("thumb_file", "render/thumbnail.jpg"))
    log("✅ Thumbnail: render/thumbnail.jpg" + ("" if real or not src.exists() else
        " (chưa cài bộ tách nền → cắt mềm quanh người; bấm 🧩 Cài bộ tách nền để giống video mẫu)"))


# ================================================================== 📄 mô tả YouTube
def _ts(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"


def chapters(p: dict) -> list[tuple[float, str]]:
    o = (p.get("yt") or {}).get("outline") or {}
    names = [c["title"] for c in o.get("chapters") or []]
    starts = (p.get("yt") or {}).get("starts") or []
    out, seen = [], set()
    for s, st in zip(p.get("scenes") or [], starts):
        c = s.get("chapter", 0)
        if c not in seen and c < len(names):
            seen.add(c)
            out.append((0.0 if not out else st, names[c]))
    return out


def description(pid: str, log=None) -> str:
    p = P.load(pid)
    y = p.get("yt") or {}
    o = y.get("outline") or {}
    lines = [o.get("description") or p.get("topic") or ""]
    ch = o.get("choice") or {}
    if y.get("ab", settings()["ab"]) and ch.get("a"):
        lines += ["", f"👉 Anh em chọn: A. {ch['a']} hay B. {ch['b']}? Bình luận A hoặc B nhé!"]
    tags = [t for t in o.get("tags") or []]
    if tags:
        lines += ["", " ".join("#" + re.sub(r"\s+", "", unicodedata.normalize("NFC", t)) for t in tags[:8])]
    txt = "\n".join(lines).strip() + "\n"
    out = P.pdir(pid) / "render" / "description.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"{p.get('title', '')}\n\n{txt}\nTags: {', '.join(tags)}\n", encoding="utf-8")
    P.update(pid, lambda pp: pp.setdefault("yt", {}).__setitem__("desc", txt))
    if log:
        log("✅ Mô tả YouTube: render/description.txt")
    return txt


# ================================================================== ▶ chạy các bước
def stage(p: dict) -> str:
    sc = p.get("scenes") or []
    y = p.get("yt") or {}
    if not sc:
        return "write"
    if not all(s.get("audio") and not s.get("audio_stale") for s in sc):
        return "voice"
    if any(needs_photo(s) and not s.get("items") and not s.get("media_error") for s in sc):
        return "media"
    if not p.get("output"):
        return "render"
    if not y.get("thumb_file"):
        return "thumb"
    if not y.get("desc"):
        return "desc"
    return "done"


def run(pid: str, log, step: str = "all") -> None:
    fns = {"write": write, "voice": voice, "media": media, "render": render, "thumb": thumbnail, "desc": description}
    if step != "all":
        fns[step](pid, log)
        return
    p = P.load(pid)
    start = STEPS.index(stage(p)) if stage(p) in STEPS else len(STEPS)
    for k in STEPS[start:]:
        log(f"▶ Bước: {k}")
        fns[k](pid, log)


def create(data: dict) -> dict:
    """Tạo video YouTube từ ý tưởng (hoặc chủ đề bạn gõ)."""
    idea = data.get("idea") if isinstance(data.get("idea"), dict) else {}
    title = _s(data.get("title") or idea.get("title"), 90)
    if not title:
        raise ValueError("Chưa có tiêu đề / chủ đề")
    st = settings()
    minutes = int(_num(data.get("minutes"), 4, 20, st["minutes"]))
    topic = _s(data.get("topic") or idea.get("angle") or title, 2000)
    p = P.create(title, topic, minutes * 60, genre="sports", video_pct=0, lang="vi", sport="soccer", platform="youtube")
    voice_ = clean_voice(data["voice"]) if isinstance(data.get("voice"), dict) and data["voice"] else default_voice()
    from . import tts
    if voice_["mode"] == "clone" and not tts.voice_file(voice_["voice"]):
        voice_ = clean_voice({"mode": "design", "speed": voice_["speed"]})   # giọng mẫu đã bị xóa → mô tả giọng
    yt = {k: idea.get(k) for k in ("subject", "question", "opening", "hot", "angle", "thumb", "chapters", "sources") if idea.get(k)}
    yt.update(minutes=minutes, subs=bool(data.get("subs", st["subs"])), ab=bool(data.get("ab", st["ab"])),
              channel=_s(data.get("channel") or st["channel"], 24))

    def apply(pp):
        pp["voice"] = voice_
        pp["bgm"] = {"file": "", "volume": 0}
        pp["yt"] = yt
    return P.update(p["id"], apply)


if __name__ == "__main__":         # tiến trình con dựng 1 cảnh: python -m app.youtube --part job.json
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "--part":
        render_part(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))

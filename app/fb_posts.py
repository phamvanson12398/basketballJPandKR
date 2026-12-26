"""🖼️ Bài viết ảnh Facebook: 1 ảnh có CHỮ TO + nội dung bài + hashtag + bình luận đầu – để đăng bài ảnh lên Page.

Từ 1 ý tưởng (gợi ý ý tưởng ở chế độ 📘 Facebook):
  1. AI viết bài: tiêu đề 2 dòng in lên ảnh, nội dung 5–10 dòng ngắn, hashtag, bình luận đầu, từ khóa tìm ảnh (có tra web).
  2. Tìm ảnh ứng viên (Google / Yahoo / Naver / ảnh báo / Wikipedia như video), AI xem ảnh chọn ảnh dừng tay lướt nhất.
  3. In chữ to lên ảnh → ảnh dọc 4:5 (1080×1350, khung Facebook hiện to nhất trên điện thoại).
Bạn duyệt: đổi ảnh khác, sửa chữ trên ảnh / nội dung, 📋 copy, ⬇️ tải ảnh rồi đăng.

Lưu ở fb_posts/<id>/ (post.json, cands/ ảnh ứng viên, final.jpg). Không đụng tới video.
"""
import json
import re
import threading
import time
import traceback
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import languages as LG
from .claude_cli import ask_writer, writer_name
from . import claude_cli as _CC
from .config import FONTS, ROOT

POSTS = ROOT / "fb_posts"
W, H = 1080, 1350              # 4:5 – ảnh dọc Facebook hiện to nhất trên bảng tin điện thoại
N_CANDS = 8
YELLOW = (255, 221, 51)

_lock = threading.Lock()
_wake = threading.Event()
_worker: threading.Thread | None = None



def _ask_json(*a, **k):
    """Viết + đọc JSON, hỏng thì hỏi lại 1 lần (dùng ask_writer của module này → test giả lập được)."""
    return _CC.ask_writer_json(*a, asker=lambda *x: ask_writer(*x), **k)


# ---------------------------------------------------------------- lưu trữ
def pdir(pid: str) -> Path:
    if not re.fullmatch(r"[0-9a-z_-]{6,40}", pid or ""):
        raise ValueError("id bài viết không hợp lệ")
    return POSTS / pid


def load(pid: str) -> dict:
    return json.loads((pdir(pid) / "post.json").read_text(encoding="utf-8"))


def save(p: dict) -> None:
    d = pdir(p["id"])
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / "post.json.tmp"
    tmp.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(d / "post.json")


def update(pid: str, **kw) -> dict:
    with _lock:
        p = load(pid)
        p.update(kw)
        save(p)
        return p


def list_all() -> list[dict]:
    out = []
    for f in POSTS.glob("*/post.json") if POSTS.exists() else []:
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            continue
    return sorted(out, key=lambda p: p.get("created") or 0, reverse=True)


def delete(pid: str) -> None:
    import shutil
    shutil.rmtree(pdir(pid), ignore_errors=True)


def _log(pid: str, msg: str) -> None:
    print(f"[🖼️ {pid}] {msg}", flush=True)
    with _lock:
        try:
            p = load(pid)
        except Exception:  # noqa: BLE001
            return
        p["log"] = (p.get("log") or [])[-40:] + [f"[{time.strftime('%H:%M:%S')}] {msg}"]
        save(p)


# ---------------------------------------------------------------- tạo & hàng đợi
def _norm_title(t: str) -> str:
    return re.sub(r"[\s　・、。,.!?！？「」『』【】()（）\"'#]", "", str(t or "")).lower()


def create(ideas: list[dict], lang: str = "ja", writer: str = "") -> dict:
    """Thêm các ý tưởng vào hàng đợi làm bài viết ảnh. Ý tưởng đã làm bài viết rồi (trùng tiêu đề) → bỏ qua."""
    done = {_norm_title(p.get("idea", {}).get("title")) for p in list_all()}
    made, skipped = [], []
    for x in ideas or []:
        if not isinstance(x, dict) or not str(x.get("title") or "").strip():
            continue
        if _norm_title(x["title"]) in done:
            skipped.append(x["title"])
            continue
        done.add(_norm_title(x["title"]))
        pid = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
        keep = ("title", "title_vi", "subject", "topic", "sport", "genre", "why_vi", "story_type", "niche")
        p = {"id": pid, "created": time.time(), "lang": x.get("lang") or lang, "writer": writer,
             "idea": {k: x.get(k) for k in keep if x.get(k) not in (None, "")},
             "state": "queued", "error": "", "log": [], "headline": [], "body": "", "hashtags": [], "first_comment": "",
             "who": "", "image_queries": [], "cands": [], "pick": 0, "posted": False}
        save(p)
        made.append(pid)
    if made:
        _start()
    return {"made": made, "skipped": skipped}


def retry(pid: str) -> dict:
    return update(pid, state="queued", error="")


def _start() -> None:
    global _worker
    with _lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_loop, daemon=True, name="fb-posts")
            _worker.start()
    _wake.set()


def resume_queue() -> None:
    """Mở lại tool: bài đang làm dở / đang chờ → chạy tiếp."""
    n = 0
    for p in list_all():
        if p.get("state") == "running":
            update(p["id"], state="queued")
        if p.get("state") in ("queued", "running"):
            n += 1
    if n:
        _start()


def _loop() -> None:
    while True:
        q = sorted((p for p in list_all() if p.get("state") == "queued"), key=lambda p: p.get("created") or 0)
        if not q:
            _wake.clear()
            if not _wake.wait(600):
                return
            continue
        make(q[0]["id"])


def make(pid: str) -> None:
    update(pid, state="running", error="", step="write")
    try:
        p = load(pid)
        if not p.get("headline"):
            write(pid)
        update(pid, step="images")
        if not load(pid).get("cands"):
            find_images(pid)
        update(pid, step="render")
        render(pid)
        update(pid, state="done", step="")
        _log(pid, "✅ Xong: duyệt ảnh & nội dung rồi đăng")
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        _log(pid, f"❌ Lỗi: {e}")
        update(pid, state="error", error=str(e)[:500])


# ---------------------------------------------------------------- 1. AI viết bài
PROMPT = """今日は{date}です。あなたは{country}の Facebook ページで「写真1枚＋文章」の投稿をバズらせる編集者です。
次の企画で、{people}向けの投稿を1本作ってください。文章はすべて{lang_name}で書く。

- 企画: {title}
- 主役: {subject}
- メモ: {topic}

## 調べ方
- WebSearch で事実（年・金額・本人の発言・出来事）を確認する（WebSearch は合計5回まで）。確認できないことは書かない。
- 推定の金額は「推定」と書く。うわさ・誹謗中傷・家族を責める書き方・試合中の事件や反則の話は書かない。

## 写真に大きく載せる見出し（headline）
- 2行。1行目は{h1}以内、2行目は{h2}以内。スマホで流し見している人の指を止める言葉にする。
- 1行目: 前振り・状況（誰が・何を）。2行目: 一番強い言葉・数字・意外なオチ（黄色の大きな文字になる）。
- 具体的な数字・金額・本人の短いセリフがあれば必ず使う。記号は「…」「！」「？」程度。

## 本文（body）
- 5〜10行の短い行（1行は{line}以内）。2〜3行ごとに空行を入れ、スマホで読みやすくする。
- 1行目は見出しをくり返さず、続きを読みたくなる一文。事実（年・数字・発言）で中身を語る。
- 最後の行は読者への質問1つ（コメントしたくなるもの）。絵文字は全体で2〜4個まで。URLは書かない。

## その他
- hashtags: 3〜5個（{lang_name}、#付き。主役の名前・競技・話題）。
- first_comment: 投稿者が最初に書くコメント（出典の媒体名・番組名・年などを1〜2行。URLは書かない）。
- who: 写真に写すべき人物の正式名（海外の人物・{country}以外の表記もあれば「 / 」で英語表記も）。
- image_queries: 写真検索のキーワード3〜5個（人物名＋場面・時代。海外の人物は英語のキーワードも）。

## 出力（JSONのみ）
```json
{{"headline": ["1行目", "2行目"], "body": "本文（改行は \\n）", "hashtags": ["#..."], "first_comment": "...",
  "who": "...", "image_queries": ["..."], "title_vi": "Tiêu đề in trên ảnh, dịch tiếng Việt",
  "body_vi": "Tóm tắt nội dung bài bằng tiếng Việt (1–2 câu)"}}
```
"""


def _limits(lang: str) -> tuple[str, str, str]:
    if LG.get(lang).get("latin"):
        return "32文字（半角）", "28文字（半角）", "60文字（半角）"
    return "全角14文字", "全角12文字", "全角30文字"


def write(pid: str) -> None:
    from .script_gen import today_ja
    p = load(pid)
    L = LG.get(p.get("lang"))
    idea = p.get("idea") or {}
    h1, h2, line = _limits(p.get("lang"))
    prompt = PROMPT.format(date=today_ja(), country=L["country"], people=L["people"], lang_name=L["name"],
                           title=idea.get("title", ""), subject=idea.get("subject", "") or "（企画から判断）",
                           topic=str(idea.get("topic") or "（なし）")[:1500], h1=h1, h2=h2, line=line)
    _log(pid, f"✍️ Đang nhờ {writer_name(p)} viết bài (tiêu đề in trên ảnh, nội dung, hashtag)...")
    data = _ask_json(p, prompt, lambda m: _log(pid, m), tools=["WebSearch", "WebFetch"], timeout=600, key="headline")
    hl = data.get("headline")
    if isinstance(hl, str):
        hl = [x for x in re.split(r"\s*(?:\n|／|/)\s*", hl) if x] or [hl]
    hl = [str(x).strip() for x in (hl or []) if str(x).strip()][:2]
    if not hl:
        raise RuntimeError("AI không viết được tiêu đề – bấm ↻ Làm lại")
    tags = []
    for t in data.get("hashtags") or []:
        t = "#" + str(t).strip().lstrip("#").replace(" ", "")
        if t != "#" and t not in tags:
            tags.append(t)
    qs = [str(q).strip() for q in (data.get("image_queries") or []) if str(q).strip()][:5]
    with _lock:
        p = load(pid)
        p.update(headline=hl, body=str(data.get("body") or "").strip(), hashtags=tags[:5],
                 first_comment=str(data.get("first_comment") or "").strip(), who=str(data.get("who") or "").strip(),
                 image_queries=qs, title_vi=str(data.get("title_vi") or ""), body_vi=str(data.get("body_vi") or ""))
        save(p)
    _log(pid, "✍️ Tiêu đề: " + " / ".join(hl))


# ---------------------------------------------------------------- 2. tìm ảnh
PICK_NOTE = ("これは Facebook の写真投稿の1枚画像です（縦4:5に切り抜き、下に大きな文字を重ねる）。"
             "スクロール中の人が思わず指を止める写真を1位に: 主役の顔がはっきり大きく写る・表情や感情が強い・画質が良い。"
             "文字やロゴが大きく入った画像、サムネイル画像、複数の写真を並べた画像、別人の写真は bad。"
             "同じ写真（トリミング違い）が複数あれば1枚だけ good にする。")


def find_images(pid: str, query: str = "") -> None:
    from . import highlight as HL
    from . import media as M
    from . import vision as VIS
    p = load(pid)
    names = M.split_people(p.get("who") or (p.get("idea") or {}).get("subject") or "")
    qs = [query] if query else list(dict.fromkeys((p.get("image_queries") or []) + names[:1]))
    if not qs:
        qs = [(p.get("idea") or {}).get("title", "")]
    d = pdir(pid) / "cands"
    d.mkdir(parents=True, exist_ok=True)
    old = {c["url"] for c in p.get("cands") or []}
    got, seen = [], set(old)
    for q in qs:
        if len(got) >= N_CANDS:
            break
        _log(pid, f"🔎 Tìm ảnh: {q}")
        try:
            res = M.rank_by_names(M.search_images(q, lang=p.get("lang") or ""), names)
        except Exception as e:  # noqa: BLE001
            _log(pid, f"    ⚠️ Không tìm được ({str(e)[:120]})")
            continue
        for r in res:
            if len(got) >= N_CANDS:
                break
            if r["url"] in seen:
                continue
            seen.add(r["url"])
            f = d / f"c{uuid.uuid4().hex[:8]}.jpg"
            if M.download_image(r["url"], f, loose=True, min_size=(500, 500), page=r.get("page") or ""):
                got.append({"file": f"cands/{f.name}", "url": r["url"], "page": r.get("page") or "",
                            "title": str(r.get("title") or "")[:200], "src": r.get("src") or ""})
    if not got and not p.get("cands"):
        raise RuntimeError("Không tìm được ảnh nào – bấm 🔎 Tìm ảnh khác với từ khóa khác, hoặc ⬆️ tải ảnh của bạn lên")
    if len(got) >= 2 and VIS.provider() != "off":
        _log(pid, f"🤖 {VIS.provider_name()} xem {len(got)} ảnh, chọn ảnh dừng tay lướt nhất...")
        try:
            text = " ".join(p.get("headline") or []) + "\n" + (p.get("body") or "")[:400]
            r = HL.pick_images([pdir(pid) / c["file"] for c in got], text, p.get("who") or "", "", d, PICK_NOTE)
        except Exception as e:  # noqa: BLE001
            r = None
            _log(pid, f"    ⚠️ Không chấm được ảnh ({str(e)[:120]}) → giữ thứ tự tìm được")
        if r:
            for i, box in (r.get("focus") or {}).items():
                got[i]["focus"] = box
            good = [got[i] for i in r["good"]]
            bad = [got[i] for i in r["bad"]]
            for c in bad:
                c["rejected"] = True
            got = good + [c for c in got if c not in good and c not in bad] + bad
    with _lock:
        p = load(pid)
        p["cands"] = got + [c for c in p.get("cands") or [] if c["url"] not in {g["url"] for g in got}]
        p["pick"] = 0
        save(p)
    _log(pid, f"🖼️ Có {len(got)} ảnh ứng viên")


def add_upload(pid: str, filename: str, data: bytes) -> dict:
    import io
    im = Image.open(io.BytesIO(data)).convert("RGB")
    d = pdir(pid) / "cands"
    d.mkdir(parents=True, exist_ok=True)
    name = f"u{uuid.uuid4().hex[:8]}.jpg"
    im.save(d / name, "JPEG", quality=92)
    with _lock:
        p = load(pid)
        p["cands"] = [{"file": f"cands/{name}", "url": f"upload:{name}", "title": filename[:120], "src": "upload"}] + (p.get("cands") or [])
        p["pick"] = 0
        save(p)
    render(pid)
    return load(pid)


# ---------------------------------------------------------------- 3. in chữ to lên ảnh
def _font(lang: str, size: int):
    names = (["Montserrat-Black.ttf"] if LG.get(lang).get("latin") else []) + ["NotoSansCJKjp-Black.otf", "NotoSansCJKjp-Bold.otf"]
    for n in names:
        f = FONTS / n
        if f.exists():
            return ImageFont.truetype(str(f), size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _largest(draw, lines: list[str], lang: str, max_w: int, start: int, low: int) -> int:
    """Cỡ chữ lớn nhất (≤ start) mà mọi dòng đều vừa bề ngang; 0 nếu cỡ nhỏ nhất vẫn không vừa."""
    for size in range(start, low - 1, -4):
        f = _font(lang, size)
        if all(draw.textlength(t, font=f) <= max_w for t in lines):
            return size
    return 0


def _split2(text: str) -> list[str]:
    """Tách 1 dòng thành 2 dòng cân nhau (chữ Latin / có dấu cách: tách theo từ)."""
    if " " in text.strip():
        words = text.split()
        best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
        return [" ".join(words[:best]), " ".join(words[best:])]
    n = len(text)          # chữ Nhật / Hàn: ngắt sau trợ từ / dấu câu hoặc trước con số, gần giữa nhất
    ok = [i for i in range(max(2, n // 4), min(n - 1, n - n // 4) + 1)
          if text[i - 1] in "がはのをにでともへや、。…！？!?" or (text[i].isdigit() and not text[i - 1].isdigit())]
    k = min(ok, key=lambda i: abs(i - n / 2)) if ok else n // 2
    return [text[:k], text[k:]]


def _layout(draw, text: str, lang: str, max_w: int, start: int) -> tuple[list[str], int]:
    """1 dòng nếu chữ vẫn to; dài quá thì xuống 2 dòng để chữ không bị thu nhỏ."""
    one = _largest(draw, [text], lang, max_w, start, 40)
    if len(text) < 4:
        return [text], one or 40
    two_lines = _split2(text)
    two = _largest(draw, two_lines, lang, max_w, start, 40)
    cjk = not LG.get(lang).get("latin")
    if one and (one >= two * 0.8 or (cjk and one >= 84)):     # chữ Nhật / Hàn còn to → giữ 1 dòng, không ngắt giữa từ
        return [text], one
    return (two_lines, two) if two else ([text], 40)


def compose(src: Path, lines: list[str], lang: str, out: Path, focus=None) -> Path:
    from .render import smart_offset
    im = Image.open(src).convert("RGB")
    sc = max(W / im.width, H / im.height)
    im = im.resize((max(W, round(im.width * sc)), max(H, round(im.height * sc))), Image.LANCZOS)
    x, y = smart_offset(im, W, H, focus)
    im = im.crop((x, y, x + W, y + H))
    # nền tối dần ở 45% dưới cho chữ nổi
    grad = Image.new("L", (1, H))
    for j in range(H):
        t = (j - H * 0.48) / (H * 0.52)
        grad.putpixel((0, j), int(235 * max(0.0, min(1.0, t)) ** 1.3))
    shade = Image.new("RGB", (W, H), (0, 0, 0))
    im = Image.composite(shade, im, grad.resize((W, H)))
    draw = ImageDraw.Draw(im)
    margin = 60
    max_w = W - margin * 2
    rows = []                                   # (chữ, font, màu)
    lines = [str(x).strip() for x in lines if str(x).strip()][:2]
    for i, t in enumerate(lines):
        big = i == 1 or len(lines) == 1          # dòng chốt: vàng, to nhất
        parts, size = _layout(draw, t, lang, max_w, 160 if big else 120)
        rows += [(part, _font(lang, size), YELLOW if big else (255, 255, 255)) for part in parts]
    gap = 18
    heights = [(draw.textbbox((0, 0), t, font=f)[3] - draw.textbbox((0, 0), t, font=f)[1]) for t, f, _ in rows]
    y = H - 110 - sum(heights) - gap * (len(rows) - 1)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    pos = []
    for (t, f, c), h in zip(rows, heights):
        bb = draw.textbbox((0, 0), t, font=f)
        tx = (W - (bb[2] - bb[0])) / 2 - bb[0]
        ty = y - bb[1]
        pos.append((tx, ty, t, f, c))
        gd.text((tx, ty), t, font=f, fill=(0, 0, 0, 200), stroke_width=max(6, f.size // 9), stroke_fill=(0, 0, 0, 200))
        y += h + gap
    im = Image.alpha_composite(im.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(10))).convert("RGB")
    draw = ImageDraw.Draw(im)
    for tx, ty, t, f, c in pos:
        draw.text((tx, ty), t, font=f, fill=c, stroke_width=max(4, f.size // 14), stroke_fill=(0, 0, 0))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "JPEG", quality=93)
    return out


def render(pid: str) -> None:
    p = load(pid)
    cands = [c for c in p.get("cands") or [] if (pdir(pid) / c["file"]).exists()]
    if not cands:
        raise RuntimeError("Chưa có ảnh – bấm 🔎 Tìm ảnh khác hoặc ⬆️ tải ảnh lên")
    i = min(max(0, int(p.get("pick") or 0)), len(cands) - 1)
    c = cands[i]
    if not any((FONTS / n).exists() for n in ("NotoSansCJKjp-Black.otf", "Montserrat-Black.ttf")):
        _log(pid, "⚠️ Chưa có font chữ đậm (thư mục fonts/) → chạy lại install.bat để tải font, chữ trên ảnh mới đẹp")
    compose(pdir(pid) / c["file"], p.get("headline") or [], p.get("lang") or "ja", pdir(pid) / "final.jpg", c.get("focus"))
    update(pid, pick=i, rendered=time.time())


def set_fields(pid: str, data: dict) -> dict:
    """Bạn sửa tay: chữ trên ảnh, nội dung, hashtag, bình luận đầu, chọn ảnh khác, đánh dấu đã đăng."""
    with _lock:
        p = load(pid)
        redo = False
        if isinstance(data.get("headline"), list):
            hl = [str(x).strip() for x in data["headline"] if str(x).strip()][:2]
            redo = redo or hl != p.get("headline")
            p["headline"] = hl
        for k in ("body", "first_comment"):
            if isinstance(data.get(k), str):
                p[k] = data[k].strip()
        if isinstance(data.get("hashtags"), list):
            p["hashtags"] = [("#" + str(t).strip().lstrip("#")).replace(" ", "") for t in data["hashtags"] if str(t).strip().lstrip("#")][:8]
        if isinstance(data.get("pick"), int) and data["pick"] != p.get("pick"):
            p["pick"], redo = data["pick"], True
        if isinstance(data.get("posted"), bool):
            p["posted"] = data["posted"]
        save(p)
    if redo and p.get("cands") and p.get("headline"):
        render(pid)
    return load(pid)


def post_text(p: dict) -> str:
    """Nội dung để dán lên Facebook: nội dung bài + hashtag."""
    return (p.get("body") or "").strip() + ("\n\n" + " ".join(p.get("hashtags") or []) if p.get("hashtags") else "")

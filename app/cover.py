"""🎯 Ảnh mở đầu (cảnh 1) – người xem quyết định xem tiếp hay lướt qua chỉ nhờ hình đầu tiên (số liệu TikTok của bạn:
rời đi nhiều nhất ở 0:01).

1. Claude viết cho cảnh 1 trường "cover": {"query": từ khóa ra ảnh cuốn nhất, "text": chữ to trên màn hình, "money": có phải
   chuyện tiền không}. Cảnh 1 tìm nhiều ảnh hơn, AI xem ảnh chọn tấm "làm người lướt phải dừng lại" (mặt cận, cảm xúc mạnh,
   1 người, rõ nét) lên đầu.
2. Chuyện tiền (💴 lương / 💸 chịu chơi / cover.money): ghép thêm TIỀN vào ảnh cầu thủ – nhờ Antigravity sửa ảnh (giữ nguyên
   người thật), lỗi thì Gemini (nếu có key), cuối cùng ghép tại chỗ bằng hình tiền (emoji Noto). Mặt người không bị AI vẽ lại.
3. Chữ to (cover.text) hiện ngay từ khung 0,0 s (xem layouts.cover_overlay) → ảnh hiện trên feed đã có ảnh + chữ.
"""
import base64
import random
import secrets
import shutil
import time
from pathlib import Path

import requests
from PIL import Image

from . import face as FACE
from . import project as P
from .config import load_settings

PROVIDERS = ("antigravity", "gemini", "local", "off")
GEMINI_IMAGE_MODEL = "gemini-2.5-flash-image"
CURRENCY = {"ja": ("日本円の1万円札", "💴"), "ko": ("韓国ウォンの5万ウォン札", "💵"), "en": ("US dollar bills", "💵"),
            "en_gb": ("British pound notes", "💷"), "fr": ("euro banknotes", "💶"), "de": ("euro banknotes", "💶")}

RULE = """
## 1シーン目の画像（最重要。視聴者は最初の1枚の写真だけで見るか飛ばすかを決める）
- 1つ目のシーンにだけ "cover" を入れる: {{"query": "...", "text": "...", "money": true/false}}
- query: スクロール中の人が思わず止まる「一番目を引く実在の写真」が出る検索語（2〜4語、image_query と同じ言語）。
  その人物の感情が一番出た瞬間・顔のアップが撮られやすい場面を選ぶ:
  お金の話 → 名前 + 契約更改 会見 / 入団会見 / 優勝賞金 / 賞金ボード / 豪邸 / 高級車
  事件・騒動 → 名前 + その瞬間（退場 / 乱闘 / 抗議 / 号泣）+ 年
  人生・苦労・家族 → 名前 + 号泣 / 引退会見 / 涙 / ガッツポーズ / 頭を下げる
  昔と今 → 名前 + 若い頃 / 現役時代
- text: 画面に大きく出す一言。{lang}で6〜10文字以内。数字があれば必ず数字（例:「年俸40億円」「借金3億円」「연봉 100억」）。
  ナレーション1文目と同じ事実で、矛盾させない。誇張・ウソは禁止。
- money: 年俸・賞金・借金・豪遊・買い物などお金が主題なら true、それ以外は false。
"""

PICK_NOTE = ("これは動画の1枚目（サムネイル）です。スクロール中の人が思わず指を止める写真を1位にする: 顔のアップ・強い感情"
             "（号泣・歓喜・怒り・驚き・ガッツポーズ）・写っている人物は1人・明るく鮮明・文字や透かしが少ない。"
             "{money}遠くから写した集合写真・顔が小さい写真・無表情の証明写真風は順位を下げる。")
MONEY_NOTE = "お金の話なので、契約会見・賞金ボード・札束・豪邸・高級車と一緒に写った写真があれば最優先。"


def settings_provider() -> str:
    v = load_settings().get("cover_ai") or "antigravity"
    return v if v in PROVIDERS else "antigravity"


def rule(lang_name: str) -> str:
    return RULE.format(lang=lang_name)


def clean(c) -> dict:
    """Chuẩn hóa trường "cover" Claude trả về."""
    if not isinstance(c, dict):
        return {}
    out = {"query": str(c.get("query") or "").strip()[:80], "text": str(c.get("text") or "").strip()[:20],
           "money": bool(c.get("money"))}
    return {k: v for k, v in out.items() if v}


def is_money(p: dict, scene: dict) -> bool:
    if (scene.get("cover") or {}).get("money"):
        return True
    try:
        from .script_gen import STORY_TYPES_BY_SPORT, story_type
        if p.get("sport") in STORY_TYPES_BY_SPORT and (p.get("genre") or "sports") in ("sports", "biography"):
            return story_type(p) in ("money", "spend")
    except Exception:  # noqa: BLE001
        pass
    return False


def pick_note(p: dict, scene: dict) -> str:
    return PICK_NOTE.format(money=MONEY_NOTE if is_money(p, scene) else "")


# ---------------------------------------------------------------- ghép tiền
def _agy(src: Path, out: Path, what: str, log) -> bool:
    from .claude_cli import run_agy
    work = out.parent / f"_cover_{secrets.token_hex(3)}"
    work.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copyfile(src, work / "cover_src.jpg")
        prompt = (f"画像編集の作業です。このフォルダの写真 @cover_src.jpg を編集し、結果を同じフォルダに cover_out.png として保存してください。"
                  "画像生成・画像編集のツールを使ってよい。\n"
                  "- 写っている人物の顔・髪型・体・ユニフォーム・表情は一切変えない（別人にしない、顔を描き直さない）。\n"
                  f"- 人物の手前や周りに{what}の札束・舞う紙幣を自然に加え、「この人とお金」の写真にする。顔は絶対に隠さない。\n"
                  "- 文字・ロゴ・透かしは加えない。縦横比は元の写真と同じ。写真としてリアルに。\n"
                  "保存できたら {\"ok\": true} だけを出力すること。")
        run_agy(prompt, work, timeout=420)
        got = work / "cover_out.png"
        if not got.exists():                        # tên khác / đuôi khác → lấy ảnh mới nhất agy vừa tạo
            new = [f for f in work.iterdir() if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and f.name != "cover_src.jpg"]
            got = max(new, key=lambda f: f.stat().st_mtime) if new else None
        if not got:
            log("    🎯 Antigravity không tạo được ảnh ghép tiền")
            return False
        Image.open(got).convert("RGB").save(out, "JPEG", quality=93)
        return True
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _gemini(src: Path, out: Path, what: str, log) -> bool:
    st = load_settings()
    key = (st.get("gemini_api_key") or "").strip()
    if not key:
        return False
    text = (f"Edit this photo: keep the person exactly the same (same face, hair, body, uniform and expression – do not redraw "
            f"or change the face). Add realistic stacks of {what} and flying banknotes in the foreground and around the person, "
            "never covering the face. No text, no logos. Keep the same aspect ratio. Photorealistic.")
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_IMAGE_MODEL}:generateContent",
                      headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                      json={"contents": [{"role": "user", "parts": [
                          {"text": text}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(src.read_bytes()).decode()}}]}],
                            "generationConfig": {"responseModalities": ["IMAGE"]}}, timeout=180)
    if r.status_code != 200:
        log(f"    🎯 Gemini không sửa được ảnh ({r.status_code})")
        return False
    for c in r.json().get("candidates", [])[:1]:
        for pt in c.get("content", {}).get("parts", []):
            d = pt.get("inline_data") or pt.get("inlineData")
            if d and d.get("data"):
                tmp = out.with_suffix(".tmp")
                tmp.write_bytes(base64.b64decode(d["data"]))
                Image.open(tmp).convert("RGB").save(out, "JPEG", quality=93)
                tmp.unlink(missing_ok=True)
                return True
    return False


CASH_COLORS = {"💴": ((232, 222, 196), (120, 84, 52)), "💵": ((206, 226, 196), (52, 100, 60)),
               "💶": ((214, 196, 226), (96, 60, 120)), "💷": ((236, 204, 184), (140, 70, 50))}


def _cash_stack(emoji: str, n: int = 9) -> Image.Image:
    """Cọc tiền giấy tự vẽ (dùng khi không tải được hình emoji): nhiều tờ chồng lệch nhau + đai giấy ở giữa."""
    from PIL import ImageDraw
    paper, ink = CASH_COLORS.get(emoji, CASH_COLORS["💵"])
    W_, H_ = 512, 512
    im = Image.new("RGBA", (W_, H_), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bw, bh = 400, 190
    x0, y0 = (W_ - bw) // 2, 150
    for i in range(n):
        y = y0 + (n - i) * 14
        shade = tuple(int(c * (0.82 + 0.18 * i / n)) for c in paper)
        d.rounded_rectangle([x0, y, x0 + bw, y + bh], 14, fill=shade + (255,), outline=ink + (255,), width=4)
    top = y0 + 14
    d.rounded_rectangle([x0 + 22, top + 20, x0 + bw - 22, top + bh - 20], 10, outline=ink + (255,), width=5)
    d.ellipse([x0 + bw // 2 - 52, top + bh // 2 - 52, x0 + bw // 2 + 52, top + bh // 2 + 52], outline=ink + (255,), width=6)
    d.rectangle([x0 + bw // 2 - 30, top - 4, x0 + bw // 2 + 30, y0 + n * 14 + bh + 4], fill=(250, 250, 245, 255),
                outline=(170, 160, 140, 255), width=3)          # đai giấy
    return im


def _local(src: Path, out: Path, emoji: str, fx: float | None, fy: float | None) -> bool:
    """Ghép tại chỗ: tiền giấy + túi tiền dọc mép dưới và 2 góc dưới, tránh vùng mặt."""
    from . import stickers
    im = Image.open(src).convert("RGB")
    w, h = im.size
    bills = [stickers.get(emoji), stickers.get("💰"), stickers.get("💸")]
    bills = [b for b in bills if b is not None] or [_cash_stack(emoji)]      # không tải được hình emoji → tự vẽ cọc tiền
    rnd = random.Random(f"{src.name}{w}{h}")
    base = min(w, h)
    fx = 0.5 if fx is None else fx
    spots = [(0.10, 0.88), (0.30, 0.95), (0.70, 0.95), (0.90, 0.88), (0.06, 0.62), (0.94, 0.62), (0.50, 1.0)]
    for i, (x, y) in enumerate(spots):
        if fy is not None and abs(x - fx) < 0.22 and abs(y - fy) < 0.30:
            continue                                   # không đè lên mặt
        b = bills[0] if i % 3 != 2 or len(bills) == 1 else bills[1 + i % (len(bills) - 1)]
        size = int(base * rnd.uniform(0.22, 0.32))
        s = b.resize((size, size), Image.LANCZOS).rotate(rnd.uniform(-28, 28), expand=True, resample=Image.BICUBIC)
        im.paste(s, (int(x * w - s.width / 2), int(y * h - s.height * 0.75)), s)
    im.save(out, "JPEG", quality=93)
    return True


def money_cover(pid: str, log) -> bool:
    """Cảnh 1 là chuyện tiền → ghép tiền vào ảnh đầu tiên. Ảnh gốc vẫn nằm trong danh sách ảnh ứng viên."""
    prov = settings_provider()
    if prov == "off":
        return False
    p = P.load(pid)
    if not p.get("scenes"):
        return False
    sc = p["scenes"][0]
    if sc.get("kind") != "image" or not sc.get("items") or sc.get("picked") or not is_money(p, sc):
        return False
    first = sc["items"][0]
    if first.get("cover") or first.get("kind") != "image":
        return False
    base = P.pdir(pid)
    src = base / first["file"]
    if not src.exists():
        return False
    what, emoji = CURRENCY.get(p.get("lang") or "ja", CURRENCY["ja"])
    out = src.with_name(f"cover_{secrets.token_hex(3)}.jpg")
    t0 = time.time()
    order = {"antigravity": ("antigravity", "gemini", "local"), "gemini": ("gemini", "local"), "local": ("local",)}[prov]
    used = ""
    for how in order:
        try:
            if how == "antigravity":
                log("  🎯 Ảnh mở đầu: nhờ Antigravity ghép tiền vào ảnh cầu thủ (1–5 phút)...")
                ok = _agy(src, out, what, log)
            elif how == "gemini":
                ok = _gemini(src, out, what, log)
            else:
                ok = _local(src, out, emoji, first.get("fx"), first.get("fy"))
        except Exception as e:  # noqa: BLE001
            log(f"    🎯 {how}: {str(e)[:140]}")
            ok = False
        if ok and how != "local" and not FACE.focus(out).get("face") and first.get("face"):
            log(f"    🎯 {how}: ảnh ghép không còn thấy rõ mặt → bỏ, dùng cách khác")
            out.unlink(missing_ok=True)
            ok = False
        if ok:
            used = how
            break
    if not used:
        return False
    item = {"kind": "image", "file": f"media/{sc['id']}/{out.name}", "url": first.get("url", ""), "page": first.get("page", ""),
            "src": f"cover-{used}", "cover": True, **FACE.focus(out)}

    def apply(pp):
        s0 = pp["scenes"][0]
        if s0.get("id") != sc["id"] or not s0.get("items"):
            return
        s0["items"] = [item] + s0["items"][1:]
        s0["candidates"] = [item] + [c for c in s0.get("candidates") or [] if not c.get("cover")]
    P.update(pid, apply)
    name = {"antigravity": "Antigravity", "gemini": "Gemini", "local": "ghép tại chỗ (hình tiền)"}[used]
    log(f"  🎯 Ảnh mở đầu: đã ghép tiền vào ảnh cầu thủ bằng {name} ({time.time() - t0:.0f}s). Ảnh gốc vẫn ở danh sách ảnh của cảnh 1.")
    return True

"""🎯 Ảnh mở đầu (cảnh 1) – người xem quyết định xem tiếp hay lướt qua chỉ nhờ hình đầu tiên (số liệu TikTok của bạn:
rời đi nhiều nhất ở 0:01).

1. Claude viết cho cảnh 1 trường "cover": {"query": từ khóa ra ảnh cuốn nhất, "text": chữ to trên màn hình, "money": có phải
   chuyện tiền không}. Cảnh 1 tìm nhiều ảnh hơn, AI xem ảnh chọn tấm "làm người lướt phải dừng lại" (mặt cận, cảm xúc mạnh,
   1 người, rõ nét) lên đầu.
2. Chuyện tiền (💴 lương / 💸 chịu chơi / cover.money): tiền phải là TIỀN THẬT (kiểu ảnh "ngồi sau núi tiền" nổ view):
   a) ưu tiên ảnh thật của chính người đó có tiền (tìm thêm "tên + 札束 / 現金 / 돈다발 / cash"), AI xem ảnh thấy đã có tiền → giữ nguyên;
   b) chưa có → Antigravity sửa ảnh: thêm núi cọc tiền thật phía trước như ảnh chụp thật (giữ nguyên người), lỗi thì Gemini;
   c) cuối cùng: ghép dải ẢNH CHỤP núi tiền thật ở phía dưới ảnh (library/cash/<ngôn ngữ>.jpg – tự tìm 1 lần, bạn thay bằng
      ảnh tiền của bạn được). Không dùng hình tiền vẽ / emoji (trông giả).
3. Chữ to (cover.text) hiện ngay từ khung 0,0 s (xem layouts.cover_overlay) → ảnh hiện trên feed đã có ảnh + chữ.
"""
import base64
import re
import secrets
import shutil
import time
from pathlib import Path

import requests
from PIL import Image

from . import face as FACE
from . import project as P
from .config import LIBRARY, load_settings

PROVIDERS = ("antigravity", "gemini", "local", "off")
GEMINI_IMAGE_MODEL = "gemini-2.5-flash-image"
CURRENCY = {"ja": "Japanese 10,000 yen notes", "ko": "Korean 50,000 won notes", "en": "US 100 dollar bills",
            "en_gb": "British 50 pound notes", "fr": "50 euro banknotes", "de": "50 euro banknotes"}
# từ khóa tìm ẢNH THẬT của chính người đó với tiền (thêm sau từ khóa ảnh mở đầu)
CASH_WORDS = {"ja": ("札束", "現金"), "ko": ("돈다발", "현금"), "en": ("cash", "money stacks"), "en_gb": ("cash", "money"),
              "fr": ("argent liquide", "billets"), "de": ("Bargeld", "Geldbündel")}
# từ khóa tìm ảnh chụp NÚI TIỀN (không người) để ghép ở cách cuối
CASH_PHOTO_Q = {"ja": ("札束 山積み 1万円札", "札束 積み上げ"), "ko": ("5만원권 돈다발 쌓인", "돈다발 더미"),
                "en": ("stacks of 100 dollar bills pile", "pile of cash stacks"), "en_gb": ("stacks of 50 pound notes pile",),
                "fr": ("pile of euro banknotes stacks",), "de": ("Stapel Geldscheine Euro Bündel", "pile of euro banknotes stacks")}
CASH_DIR = LIBRARY / "cash"

RULE = """
## 1シーン目の画像（最重要。視聴者は最初の1枚の写真だけで見るか飛ばすかを決める）
- 1つ目のシーンにだけ "cover" を入れる: {{"query": "...", "text": "...", "money": true/false, "flex": "..."}}
- query: スクロール中の人が思わず止まる「一番目を引く実在の写真」が出る検索語（2〜4語、image_query と同じ言語）。
  その人物の感情が一番出た瞬間・顔のアップが撮られやすい場面を選ぶ:
  お金の話 → 名前 + 札束 / 現金 / 賞金ボード / 優勝賞金 / 豪邸 / 高級車 / 契約会見（本物の現金が一緒に写った写真が最強）
  事件・騒動 → 名前 + その瞬間（退場 / 乱闘 / 抗議 / 号泣）+ 年
  人生・苦労・家族 → 名前 + 号泣 / 引退会見 / 涙 / ガッツポーズ / 頭を下げる
  昔と今 → 名前 + 若い頃 / 現役時代
- text: 画面に大きく出す一言。{lang}で6〜10文字以内。数字があれば必ず数字（例:「年俸40億円」「借金3億円」「연봉 100억」）。
  ナレーション1文目と同じ事実で、矛盾させない。誇張・ウソは禁止。
- money: 年俸・賞金・借金・豪遊・買い物などお金が主題なら true、それ以外は false。
- flex（money が true の時だけ）: 1枚目を「現金自慢」の豪華な写真に作り変える時の背景。英語で1文。物語の事実に合うものを選ぶ
  （豪邸を買った話 → 豪邸のリビング、車の話 → 高級車が並ぶガレージ、特になければ自家用ジェットの白い革シートの機内）。
  例: "inside a private jet cabin with white leather seats", "a luxury mansion living room at night with city view",
  "a garage full of supercars", "a penthouse suite of a luxury hotel", "on the deck of a luxury yacht"。
"""

PICK_NOTE = ("これは動画の1枚目（サムネイル）です。スクロール中の人が思わず指を止める写真を1位にする: 顔のアップ・強い感情"
             "（号泣・歓喜・怒り・驚き・ガッツポーズ）・写っている人物は1人・明るく鮮明・文字や透かしが少ない。"
             "{money}遠くから写した集合写真・顔が小さい写真・無表情の証明写真風は順位を下げる。")
MONEY_NOTE = ("お金の話なので、本人が本物の札束・現金の山と一緒に写った写真（例: 札束の山の前に座る）を最優先、"
              "次に賞金ボード・大きな小切手・豪邸・高級車と一緒の写真。イラスト・合成っぽい写真・別人は不可。")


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
           "money": bool(c.get("money")), "flex": str(c.get("flex") or "").strip()[:160]}
    return {k: v for k, v in out.items() if v}


def _nums(s: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)*", s or ""))


def sync_text(scene: dict, old: str, new: str, text: str | None = None) -> None:
    """Cảnh 1 đổi lời (old → new) → chữ to đi theo: có chữ mới thì dùng; chữ cũ mang con số không còn trong lời mới thì bỏ."""
    cv = scene.get("cover")
    if not cv or old == new:
        return
    if text is not None:                    # đổi hẳn câu mở đầu: chữ cũ viết cho câu khác → thay bằng chữ mới (không có thì bỏ)
        cv["text"] = str(text).strip()[:20]
    elif (_nums(cv.get("text", "")) & _nums(old)) - _nums(new):
        cv["text"] = ""
    cv.pop("checked", None)
    if not cv.get("text"):
        cv.pop("text", None)


def text_to_check(scene: dict) -> str:
    """Chữ to chưa được kiểm tra sự thật."""
    cv = scene.get("cover") or {}
    return "" if cv.get("checked") else str(cv.get("text") or "").strip()


def apply_fact(scene: dict, res) -> str:
    """Kết quả kiểm tra chữ to: đúng → giữ, sai → sửa, không xác nhận được / AI không trả lời → bỏ. Trả về dòng nhật ký."""
    cv = scene.get("cover")
    if not cv or not cv.get("text"):
        return ""
    old, res = cv["text"], res if isinstance(res, dict) else {}
    st, new = res.get("status"), str(res.get("text") or "").strip()[:20]
    if st == "ok":
        cv["checked"] = True
        return ""
    if st == "fixed" and new:
        cv.update(text=new, checked=True)
        return f"Chữ to trên ảnh mở đầu: “{old}” chưa đúng → sửa thành “{new}”"
    cv.pop("text")
    return f"Chữ to trên ảnh mở đầu “{old}” chưa xác nhận được → bỏ, không hiện"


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


def queries(p: dict, scene: dict) -> list[str]:
    """Từ khóa tìm ảnh cảnh 1: từ khóa ảnh mở đầu, rồi (chuyện tiền) ảnh thật của người đó với tiền."""
    out = []
    cv = scene.get("cover") or {}
    if cv.get("query"):
        out.append(cv["query"])
    if is_money(p, scene):
        from .media import split_people
        who = (split_people(scene.get("who") or "") or [""])[0]
        for w in CASH_WORDS.get(p.get("lang") or "ja", CASH_WORDS["ja"]) if who else ():
            out.append(f"{who} {w}")
    return out


def pick_note(p: dict, scene: dict) -> str:
    return PICK_NOTE.format(money=MONEY_NOTE if is_money(p, scene) else "")


# ---------------------------------------------------------------- ghép tiền
DEFAULT_FLEX = "inside a private jet cabin with white leather seats and warm cabin lights"
AI_LABEL = {"ja": "※AI加工イメージ", "ko": "※AI 편집 이미지", "en": "AI-edited image", "en_gb": "AI-edited image",
            "fr": "Image retouchée par IA", "de": "KI-bearbeitetes Bild"}


def flex_prompt(what: str, flex: str) -> str:
    """Prompt (tiếng Anh) sửa ảnh kiểu ảnh "khoe tiền" nổ view: đổi bối cảnh sang nơi sang chảnh + núi tiền thật phía trước."""
    return (f"Turn this photo into a luxury 'cash flex' photo. Keep the SAME person: identical face, facial features, skin tone, "
            f"hair and identity – they must be instantly recognizable as the same real person; do not beautify or change the face. "
            f"Replace the whole background with: {flex or DEFAULT_FLEX}. The person sits or leans relaxed and confident like a "
            f"rich star (casual luxury clothes or the original outfit are both fine). In front of them, a table piled high with "
            f"dozens of real, banded stacks of {what}, filling the lower third of the frame and clearly visible. "
            "Style: a real photo from a celebrity's Instagram – sharp, rich colors, cinematic lighting, shallow depth of field. "
            "Must look like a real photograph: real paper texture of banknotes, correct perspective, matching light and shadows. "
            "No illustration, no cartoon, no CGI look, no toy money, no text, no logos, no watermark. Vertical-friendly framing "
            "with the face in the upper half. Keep the same aspect ratio as the original.")


def _agy(src: Path, out: Path, what: str, log, flex: str = "") -> bool:
    from .aigen import IMG_EXT, _found, tool_note
    from .claude_cli import run_agy
    token, t0 = f"cover_{secrets.token_hex(4)}", time.time()
    work = out.parent / f"_cover_{secrets.token_hex(3)}"
    work.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copyfile(src, work / "cover_src.jpg")
        prompt = ("画像編集の作業です。このフォルダの写真 @cover_src.jpg を、画像生成・画像編集のツールで次の指示どおりに作り変え、"
                  f"結果を同じフォルダに {token}.png として保存してください。\n" + tool_note(token) + "\n" + flex_prompt(what, flex) +
                  "\n\n保存できたら {\"ok\": true} だけを出力すること。")
        run_agy(prompt, work, timeout=420)
        (work / "cover_src.jpg").unlink(missing_ok=True)
        got = _found(work, token, t0, IMG_EXT)      # trong thư mục làm việc, hoặc agy để lại trong thư mục riêng của nó
        if not got:
            log("    🎯 Antigravity không tạo được ảnh ghép tiền")
            return False
        Image.open(got).convert("RGB").save(out, "JPEG", quality=93)
        return True
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _gemini(src: Path, out: Path, what: str, log, flex: str = "") -> bool:
    return gemini_image([{"text": flex_prompt(what, flex)},
                         {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(src.read_bytes()).decode()}}], out, log)


def gemini_image(parts: list[dict], out: Path, log) -> bool:
    """Gemini tạo / sửa 1 ảnh theo parts (chữ, ảnh gốc) → lưu JPG."""
    st = load_settings()
    key = (st.get("gemini_api_key") or "").strip()
    if not key:
        return False
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_IMAGE_MODEL}:generateContent",
                      headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                      json={"contents": [{"role": "user", "parts": parts}],
                            "generationConfig": {"responseModalities": ["IMAGE"]}}, timeout=180)
    if r.status_code != 200:
        log(f"    🎯 Gemini không làm được ảnh ({r.status_code})")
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


def cash_photo(lang: str, log) -> Path | None:
    """Ảnh chụp núi tiền thật (không người) cho ngôn ngữ này: library/cash/<lang>.jpg. Chưa có → tìm 1 lần, AI xem ảnh chọn tấm
    chỉ có tiền (không người / chữ / logo) rồi lưu lại. Bạn muốn dùng ảnh tiền của mình → chép đè vào đúng file đó."""
    CASH_DIR.mkdir(parents=True, exist_ok=True)
    f = CASH_DIR / f"{lang}.jpg"
    if f.exists():
        return f
    from . import media
    from . import vision as VIS
    cands = []
    for q in CASH_PHOTO_Q.get(lang, CASH_PHOTO_Q["en"]):
        for res in media.search_images(q, log, lang=lang)[:10]:
            if len(cands) >= 6:
                break
            dst = CASH_DIR / f"_c{len(cands)}_{lang}.jpg"
            if media.download_image(res["url"], dst, loose=True, min_size=(800, 450), page=res.get("page", "")):
                if not FACE.focus(dst).get("face"):          # có mặt người → không phải ảnh "chỉ có tiền"
                    cands.append(dst)
                else:
                    dst.unlink(missing_ok=True)
        if len(cands) >= 6:
            break
    best = None
    if cands:
        try:
            r = VIS.ask_json("札束・紙幣だけが大量に写った本物の写真を選んでください。人物・文字・透かし・ロゴ・イラスト・CG が無く、"
                             "札束がはっきり見えて画面いっぱいのものが良い。一番良い写真の番号を JSON {\"best\": 番号} で答える"
                             "（良いものが無ければ 0）。", cands, CASH_DIR, timeout=240, log=log)
            n = int((r or {}).get("best") or 0)
            best = cands[n - 1] if 0 < n <= len(cands) else None
        except Exception:  # noqa: BLE001 – AI xem ảnh tắt / lỗi → lấy tấm đầu
            best = cands[0]
    if best:
        Image.open(best).convert("RGB").save(f, "JPEG", quality=93)
    for c in cands:
        c.unlink(missing_ok=True)
    if best:
        log(f"    🎯 Đã lưu ảnh núi tiền thật: {f} (muốn dùng ảnh tiền của bạn thì chép đè file này)")
    return f if f.exists() else None


def _local(src: Path, out: Path, cash: Path, fy: float | None) -> bool:
    """Ghép tại chỗ: dải ảnh chụp núi tiền thật ở 1/3 dưới ảnh (mép trên mờ dần), như ảnh "ngồi sau núi tiền"."""
    if fy is not None and fy > 0.58:
        return False                                   # mặt ở thấp → dải tiền sẽ che mặt → không ghép
    im = Image.open(src).convert("RGB")
    w, h = im.size
    bh = int(h * 0.34)
    c = Image.open(cash).convert("RGB")
    k = max(w / c.width, bh / c.height)
    c = c.resize((max(w, int(c.width * k + 1)), max(bh, int(c.height * k + 1))), Image.LANCZOS)
    x0, y0 = (c.width - w) // 2, (c.height - bh) // 2
    c = c.crop((x0, y0, x0 + w, y0 + bh))
    fade = max(1, int(bh * 0.18))
    mask = Image.new("L", (w, bh), 255)
    for y in range(fade):
        mask.paste(int(255 * y / fade), (0, y, w, y + 1))
    im.paste(c, (0, h - bh), mask)
    im.save(out, "JPEG", quality=93)
    return True


def has_cash(src: Path, log) -> bool:
    """AI xem ảnh: ảnh đã có tiền thật chưa (VD ảnh ngồi sau núi tiền) → có rồi thì giữ nguyên, không ghép."""
    from . import vision as VIS
    try:
        r = VIS.ask_json("この写真に本物の紙幣・札束・現金がはっきり写っていますか。JSON {\"cash\": true/false} で答える。",
                         [src], src.parent, timeout=180, log=log)
        return bool((r or {}).get("cash"))
    except Exception:  # noqa: BLE001
        return False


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
    if first.get("cover") or first.get("kind") != "image" or str(first.get("src") or "").startswith("ai-"):
        return False                  # ảnh do AI tạo không có mặt người thật → không ghép tiền
    base = P.pdir(pid)
    src = base / first["file"]
    if not src.exists():
        return False
    lang = p.get("lang") or "ja"
    what = CURRENCY.get(lang, CURRENCY["ja"])
    if has_cash(src, log):
        log("  🎯 Ảnh mở đầu: ảnh đầu tiên đã có tiền thật → giữ nguyên, không ghép")
        return False
    out = src.with_name(f"cover_{secrets.token_hex(3)}.jpg")
    t0 = time.time()
    order = {"antigravity": ("antigravity", "gemini"), "gemini": ("gemini",), "local": ("local",)}[prov]
    flex = (sc.get("cover") or {}).get("flex") or ""
    used = ""
    for how in order:
        try:
            if how == "antigravity":
                log(f"  🎯 Ảnh mở đầu: nhờ Antigravity làm ảnh “khoe tiền” – {flex or DEFAULT_FLEX} (1–5 phút)...")
                ok = _agy(src, out, what, log, flex)
            elif how == "gemini":
                ok = _gemini(src, out, what, log, flex)
            else:
                cash = cash_photo(lang, log)
                ok = bool(cash) and _local(src, out, cash, first.get("fy"))
                if not ok:
                    log("    🎯 không ghép dải tiền được (chưa có ảnh núi tiền, hoặc mặt nằm thấp sẽ bị che) → giữ ảnh gốc")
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
        log("  🎯 Ảnh mở đầu: AI chưa sửa được ảnh → giữ ảnh gốc (kiểm tra Antigravity / Gemini API key trong ⚙️ Cài đặt)")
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
    name = {"antigravity": "Antigravity", "gemini": "Gemini", "local": "ghép dải ảnh núi tiền thật"}[used]
    if used != "local":
        log("  🎯 Ảnh do AI sửa" + (" → góc ảnh có nhãn nhỏ “※AI加工イメージ”" if load_settings().get("ai_edit_label") else "")
            + "; khi đăng TikTok nhớ bật nhãn nội dung AI.")
    log(f"  🎯 Ảnh mở đầu: đã ghép tiền vào ảnh cầu thủ bằng {name} ({time.time() - t0:.0f}s). Ảnh gốc vẫn ở danh sách ảnh của cảnh 1.")
    return True

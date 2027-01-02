"""Tìm và tải ảnh / video cho từng cảnh.

Ảnh : DuckDuckGo + Bing + Yahoo! JAPAN (miễn phí, không cần key). Nếu vẫn thiếu ảnh 16:9,
       tool chụp khung hình nét nhất từ video YouTube liên quan (luôn đúng 16:9).
Video: YouTube (yt-dlp tìm kiếm). Bạn cũng có thể dán link YouTube / X / TikTok /
       Instagram / Facebook... cho từng cảnh, yt-dlp tải được hầu hết các nền tảng.
"""
import hashlib
import secrets
import io
import re
from pathlib import Path

import requests
from PIL import Image

from . import highlight as HL
from . import project as P
from . import face as FACE
from .config import IMAGE_RATIO, IMAGE_RATIO_TOL, SWITCH_SEC, load_settings, switch_sec

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
N_CANDIDATES = 8


# ---------------------------------------------------------------- ẢNH
def is_16_9(w: int, h: int) -> bool:
    return h > 0 and abs((w / h) / IMAGE_RATIO - 1) <= IMAGE_RATIO_TOL


def search_images(query: str, log=None, recent: str | None = None, history: str = "", lang: str = "") -> list[dict]:
    """history="main": ảnh nhân vật/sử liệu của video lịch sử → thêm Wikipedia/Commons, bỏ ảnh báo (toàn ảnh thời nay).
    history="object": ảnh minh họa đồ vật của video lịch sử → bỏ ảnh báo."""
    from .image_sources import search_all
    from .image_sources import ALL_SOURCES
    st = load_settings()
    sources = st.get("image_sources") or [s for s in ALL_SOURCES if s != "wiki"]
    if not st.get("sources_v2"):      # cài đặt cũ (chưa có Naver / ảnh từ báo) → tự bật nguồn mới
        sources = list(dict.fromkeys(list(sources) + ["naver", "news"]))
    if not st.get("sources_v3"):      # cài đặt cũ (chưa có Google) → tự bật Google
        sources = list(dict.fromkeys(list(sources) + ["google"]))
    if history:
        sources = (["wiki"] if history == "main" else []) + [s for s in sources if s not in ("news", "wiki")]
        recent = None
    from .languages import get as _lang
    if lang and _lang(lang).get("latin"):
        # 🇺🇸 🇬🇧 🇫🇷 🇩🇪: Naver (Hàn), Yahoo Japan, ảnh báo (Yahoo!ニュース) gần như không có ảnh hợp → bỏ cho nhanh;
        # thêm Wikipedia / Wikimedia Commons (ảnh vận động viên, người nổi tiếng chất lượng cao, miễn phí)
        sources = [s for s in sources if s not in ("naver", "yahoo", "news")] or sources
        if "wiki" not in sources:
            sources = sources + ["wiki"]
    out = search_all(query, sources, log, recent)
    if recent and len(out) < 15:   # tin mới mà ít ảnh → lấy thêm ảnh không lọc thời gian
        out += search_all(query, sources, log)

    seen, uniq = set(), []
    for x in out:
        # nhận MỌI tỉ lệ ảnh (ngang, vuông, dọc) – khi dựng video tự cắt vào chỗ có người cho kín khung
        if x["url"] and x["url"] not in seen:
            seen.add(x["url"])
            uniq.append(x)
    # ưu tiên ảnh ngang (ít bị cắt nhất) → ảnh chưa rõ kích thước → ảnh vuông/dọc; giữ thứ tự xen kẽ giữa các nguồn
    def order(x):
        if not x["w"]:
            return 1
        return 0 if x["w"] / max(1, x["h"]) >= 1.3 else 2
    return sorted(uniq, key=order)


# ---------------------------------------------------------------- ĐÚNG NGƯỜI / ĐÚNG CHỦ ĐỀ
def _norm(s: str) -> str:
    import urllib.parse
    s = urllib.parse.unquote(s or "").lower()
    return re.sub(r"[\s　・･·\-_/.,()（）「」\[\]'\"]+", "", s)


KATAKANA = re.compile(r"^[\u30a0-\u30ffー]+$")


def split_people(who: str) -> list[str]:
    """Tách nhiều người trong "who". Ngăn cách chuẩn: 「、」.
    「・」 chỉ dùng để tách khi KHÔNG phải tên nước ngoài viết katakana (マリアノ・リベラ là 1 người)."""
    who = (who or "").strip()
    if not who:
        return []
    if re.search(r"[、,/|／]", who):
        parts = re.split(r"[、,/|／]+", who)
    else:
        bits = who.split("・")
        parts = [who] if all(KATAKANA.match(b) for b in bits if b) else bits
    return [x.strip() for x in parts if x.strip()]


def names_of(scene: dict) -> list[str]:
    """Tên người/đối tượng của cảnh (field "who" do AI ghi, bạn sửa được ở bước Content)."""
    out = []
    for person in split_people(scene.get("who") or ""):
        out.append(_norm(person))
        bits = person.split("・")
        if len(bits) > 1 and len(bits[-1]) >= 3:     # マリアノ・リベラ → cũng nhận "リベラ"
            out.append(_norm(bits[-1]))
    return [n for n in dict.fromkeys(out) if len(n) >= 2]


def relevance(res: dict, names: list[str]) -> int:
    """2 = tiêu đề/link có tên → chắc đúng người · 1 = không có tiêu đề để biết · 0 = có tiêu đề mà không nhắc tên."""
    if not names:
        return 1
    text = _norm(" ".join(str(res.get(k) or "") for k in ("title", "page", "url", "channel")))
    if any(n in text for n in names):
        return 2
    return 1 if not (res.get("title") or "").strip() else 0


# Lịch sử: tiêu đề có những từ này = ảnh người / chuyện THỜI NAY (diễn viên, idol, thể thao, tin tức…) → bỏ
MODERN_WORDS = ("女優", "俳優", "アイドル", "グラビア", "タレント", "モデル", "芸人", "歌手", "声優", "選手", "ゴルフ", "野球",
                "サッカー", "結婚", "熱愛", "不倫", "離婚報道", "逮捕", "事故", "事件", "速報", "ニュース", "インスタ",
                "instagram", "tiktok", "youtube", "写真集", "コスプレ", "ファッション", "メイク", "ヘアアレンジ", "コーデ",
                "airbnb", "ホテル", "レストラン", "ランキング", "グルメ", "株価", "決算", "スマホ", "アプリ", "ゲーム", "アニメ",
                "漫画", "マンガ", "配役", "キャスト", "演じる", "役者",
                "배우", "아이돌", "가수", "선수", "결혼", "열애", "사고", "사건", "속보", "뉴스", "화보", "게임", "애니", "웹툰")
HISTORY_GENERIC = ("肖像画", "肖像", "浮世絵", "錦絵", "絵巻", "屏風", "古文書", "写本", "史料", "史跡", "跡", "城", "古写真",
                   "写真", "画像", "イラスト", "絵", "像", "銅像", "木像", "墓", "墓所", "博物館", "展示", "甲冑", "刀", "空撮",
                   "초상화", "그림", "사진", "유적", "박물관", "일러스트")


def is_history(p: dict) -> bool:
    return p.get("genre") == "history" or (p.get("sport") == "history" and p.get("genre") not in ("news", "brand"))


def modern(res: dict) -> bool:
    t = f"{res.get('title') or ''} {res.get('page') or ''}".lower()
    return any(w.lower() in t for w in MODERN_WORDS)


def query_names(q: str) -> list[str]:
    """Lịch sử, cảnh không ghi người: lấy chủ đề trong từ khóa (bỏ các từ chung như 肖像画, 写本) làm "tên" để lọc ảnh."""
    return [n for n in (_norm(w) for w in re.split(r"[\s　]+", q or "") if w and w not in HISTORY_GENERIC)
            if len(n) >= 2]


POLITICS_WORDS = ("首相", "総理", "政府", "内閣", "国会", "議員", "選挙", "自民党", "立憲", "大臣", "知事", "外交", "政権",
                  "政治", "大統領", "대통령", "국회", "의원", "선거", "정부", "장관", "정당", "정치", "총리")
SPORT_WORDS = {
    "baseball": ("野球", "投手", "打者", "本塁打", "ホームラン", "プロ野球", "NPB", "MLB", "甲子園", "야구", "투수", "타자", "홈런", "KBO"),
    "sumo": ("大相撲", "相撲", "横綱", "大関", "関脇", "力士", "土俵", "씨름", "스모"),
    "soccer": ("サッカー", "Jリーグ", "W杯", "ワールドカップ", "축구", "K리그", "월드컵"),
    "basketball": ("バスケ", "NBA", "Bリーグ", "농구", "KBL"),
    "esports": ("eスポーツ", "e스포츠", "LCK", "LJL", "Worlds", "월즈", "MSI", "EVO", "리그 오브 레전드", "LoL",
                "格闘ゲーム", "スト6", "VALORANT"),
    # không dùng KO / WBC (bóng chày cũng dùng: ピッチャーKO, WBC = World Baseball Classic)
    "boxing": ("ボクシング", "ボクサー", "WBA", "IBF", "WBO", "복싱", "권투", "boxing", "Boxing",
               "RIZIN", "総合格闘技", "格闘技", "라이진", "격투기", "MMA"),       # 🥋 RIZIN dùng chung khung boxing
    "horse": ("競馬", "JRA", "騎手", "厩舎", "ダービー", "有馬記念", "天皇賞", "ジャパンカップ", "G1", "GI", "牝馬", "牡馬",
              "경마"),
}


def off_topic(res: dict, p: dict, names: list[str]) -> str:
    """Kết quả lạc đề (thể loại thể thao): tiêu đề nói về chính trị / môn thể thao khác mà không nhắc tên người
    của cảnh → trả về lý do, rỗng nếu ổn."""
    if (p.get("genre") or "sports") != "sports":
        return ""
    t = f"{res.get('title') or ''} {res.get('page') or ''}"
    if not t.strip() or relevance(res, names) == 2:
        return ""
    if any(w in t for w in POLITICS_WORDS):
        return "chính trị"
    sport = p.get("sport") or ""
    if sport in SPORT_WORDS:
        for other, words in SPORT_WORDS.items():
            if other != sport and any(w in t for w in words) and not any(w in t for w in SPORT_WORDS[sport]):
                return "môn khác"
    return ""


SRC_NAMES = {"google": "Google", "yahoo.co.jp": "Yahoo", "bing": "Bing", "duckduckgo": "DuckDuckGo",
             "naver": "Naver", "news-photo": "Ảnh báo", "video-frame": "Khung hình video", "wiki": "Wikipedia"}
SRC_RANK = {"wiki": -1, "news-photo": 0, "google": 0, "naver": 1, "yahoo.co.jp": 1, "bing": 1, "duckduckgo": 2}


def rank_by_names(results: list[dict], names: list[str]) -> list[dict]:
    """Kết quả nhắc đúng tên lên trước; cùng mức thì Google / ảnh báo trước các nguồn khác
    (giữ thứ tự xen kẽ gốc trong cùng nhóm)."""
    return sorted(results, key=lambda r: (-relevance(r, names), SRC_RANK.get(r.get("src"), 1)))


# ---------------------------------------------------------------- CHỈ LẤY VIDEO THI ĐẤU (thể thao)
# Video talkshow / phỏng vấn / kênh bình luận của cựu cầu thủ… → bỏ qua; ưu tiên highlight, cảnh trận đấu.
TALK_WORDS = ("計量", "公開練習", "フェイスオフ", "記者会見", "トーク", "対談", "鼎談", "ラジオ", "雑談", "語る", "語った", "激白", "告白", "本音", "暴露", "切り抜き",
              "反応", "ゆっくり", "考察", "予想", "インタビュー", "会見", "密着", "ドキュメント", "チャンネル", "ちゃんねる",
              "OB", "YouTuber", "ライブ配信", "生配信", "podcast", "ポッドキャスト", "番組", "スタジオ", "ワイドショー",
              "토크", "인터뷰", "라디오", "썰", "반응", "예능", "기자회견", "분석", "예측", "다큐", "방송", "채널",
              "talk", "interview", "podcast", "reaction")
GAME_WORDS = ("ハイライト", "試合", "vs", "対", "投球", "奪三振", "本塁打", "ホームラン", "全球", "打席", "名場面",
              "好プレー", "サヨナラ", "完封", "ノーヒット", "ゴール", "得点", "取組", "優勝決定",
              "하이라이트", "경기", "홈런", "삼진", "골", "득점", "결승", "highlights", "game", "match",
              "レース", "競馬", "ダービー", "有馬記念", "天皇賞", "ジャパンカップ", "引退式", "G1", "GI",
              "スーパープレー", "슈퍼플레이", "명장면", "매드무비", "決勝", "優勝", "우승", "Worlds", "월즈", "LCK", "EVO",
              "play", "VS", "vs", "KO", "TKO", "ノックアウト", "ダウン", "世界戦", "タイトルマッチ", "넉아웃", "KO승",
              "fight", "knockout")
from . import fields as FIELDS  # noqa: E402
SPORT_WORDS.update(FIELDS.WORDS)   # golf, bóng chuyền, trượt băng… (lọc ảnh lạc đề sang môn khác)
GAME_WORDS += ("ショット", "バーディー", "イーグル", "パット", "演技", "フリー", "ショートプログラム", "スパイク", "ラリー",
               "トライ", "区間", "襷", "オーバーテイク", "オンボード", "決勝", "샷", "버디", "연기", "스파이크", "랠리", "트라이",
               "구간", "추월", "birdie", "spike", "rally", "try", "overtake", "onboard", "free skate")
TITLE_FILTER_SPORTS = ("baseball", "soccer", "basketball", "sumo", "horse", "esports", "boxing", *FIELDS.SPORT_FIELDS)
FIELD_SPORTS = ("baseball", "soccer")      # sân cỏ → kiểm tra bằng màu sân trong hình


def video_mode(p: dict) -> tuple[bool, bool]:
    """(lọc tiêu đề talkshow?, kiểm tra hình có sân cỏ?) theo môn thể thao của dự án."""
    if (p.get("genre") or "sports") != "sports":
        return False, False
    sport = p.get("sport") or "other"
    return sport in TITLE_FILTER_SPORTS, sport in FIELD_SPORTS


def game_score(res: dict, query: str = "") -> int:
    """-1 = video nói chuyện (bỏ) · 1 = có dấu hiệu video trận đấu · 0 = không rõ."""
    t = (res.get("title") or "").lower()
    q = (query or "").lower()
    if any(w.lower() in t and w.lower() not in q for w in TALK_WORDS):
        return -1
    return 1 if any(w.lower() in t for w in GAME_WORDS) else 0


def scene_queries(scene: dict, kind: str, query: str | None = None) -> list[str]:
    """Danh sách từ khóa thử lần lượt: từ khóa chính → dự phòng → tên người."""
    if query:
        return [query]
    main = [scene.get("video_query"), scene.get("image_query")] if kind == "video" \
        else [scene.get("image_query")]
    qs = main + [scene.get("query_alt"), (split_people(scene.get("who") or "") or [""])[0]]
    out = []
    for q in qs:
        q = (q or "").strip()
        if q and q not in out:
            out.append(q)
    return out or [P.scene_plain_text(scene)[:30]]


def _fetch_image(url: str, page: str = "") -> bytes:
    """Tải ảnh như trình duyệt: gửi kèm trang chứa ảnh (nhiều báo chặn ảnh không đến từ trang của họ),
    bị chặn thì thử lại kiểu khác (gốc trang web của ảnh / không gửi gì)."""
    from urllib.parse import urlsplit
    u = urlsplit(url)
    origin = f"{u.scheme}://{u.netloc}/" if u.netloc else ""
    tries, last = [], None
    for ref in (page, origin, None):
        if ref is not None and (not ref or ref in tries):
            continue
        tries.append(ref)
        h = {"User-Agent": UA, "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
             "Accept-Language": "ja,ko;q=0.9,en;q=0.8"}
        if ref:
            h["Referer"] = ref
        try:
            r = requests.get(url, headers=h, timeout=20)
            r.raise_for_status()
            if r.content[:15].lstrip().lower().startswith((b"<!doctype", b"<html")):
                raise ValueError("trang web, không phải ảnh")
            return r.content
        except Exception as e:  # noqa: BLE001
            last = e
    raise last or ValueError("không tải được")


def query_ladder(queries: list[str], scene: dict, proj: dict, limit: int = 5) -> list[str]:
    """Từ khóa dự phòng khi vẫn thiếu ảnh: rút gọn dần (bỏ chữ ở cuối), "tên + môn", tên rút gọn (họ)."""
    out = []

    def add(q):
        q = re.sub(r"\s+", " ", (q or "")).strip()
        if q and q not in queries and q not in out:
            out.append(q)
    for q in queries[:2]:
        toks = [t for t in re.split(r"[\s　]+", q.strip())      # bỏ năm / số trận (2024, 第5戦, 5회…) – hay làm ra 0 ảnh
                if t and not re.fullmatch(r"(第)?\d+(年|月|日|戦|回|試合|회|차|년|번째)?", t)]
        add(" ".join(toks))                   # bỏ năm / số trận ra thôi
        if len(toks) > 2:
            add(" ".join(toks[:2]))
        if len(toks) > 1:
            add(toks[0])
    who = split_people(scene.get("who") or "")
    sport = proj.get("sport") or ""
    if who:
        words = SPORT_WORDS.get(sport) or ()
        from .extras import scope_of
        if sport == "boxing" and scope_of(proj) == "rizin":      # 🥋 tìm "朝倉未来 RIZIN", không phải "… ボクシング"
            words = ("RIZIN", "라이진")
        ko = proj.get("lang") == "ko"
        from .languages import get as _lg, is_latin
        if _lg(proj.get("lang")).get("latin"):     # Anh / Pháp / Đức: từ khóa Latin (NBA, MLB…), không trộn chữ Nhật
            sw = next((w for w in words if is_latin(w)), "")
        else:
            sw = next((w for w in words if bool(re.search(r"[\uac00-\ud7a3]", w)) == ko), "")
        if sw:
            add(f"{who[0]} {sw}")
        parts = re.split(r"[\s　・]+", who[0])
        if len(parts) > 1 and len(parts[0]) >= 2:
            add(f"{parts[0]} {sw}".strip())
    if sport == "horse":
        out = [x if "競走馬" in x or "競馬" in x else f"{x} 競走馬" for x in out]
    return out[:limit]


def download_image(url: str, dest: Path, loose: bool = False, min_size: tuple = (640, 360), page: str = "") -> bool:
    """loose=True (ảnh báo chí): nhận cả ảnh ngang 3:2, 4:3… vì khung video tự cắt vừa (ưu tiên giữ người)."""
    try:
        im = Image.open(io.BytesIO(_fetch_image(url, page)))
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            im = im.convert("RGBA")          # PNG trong suốt (いらすとや…) → nền trắng, không bị nền đen
            bg = Image.new("RGB", im.size, "white")
            bg.paste(im, mask=im.split()[-1])
            im = bg
        im = im.convert("RGB")
        if im.width < min_size[0] or im.height < min_size[1]:
            return False   # ảnh quá nhỏ → mờ khi phóng to
        dest.parent.mkdir(parents=True, exist_ok=True)
        im.save(dest, "JPEG", quality=92)
        return True
    except Exception:
        return False


def n_images_for(dur: float, sec: float = SWITCH_SEC) -> int:
    """Số ảnh cho 1 cảnh: cứ ~3 giây (lịch sử ~2,5 giây) đổi ảnh một lần."""
    return max(1, round(dur / sec))


def no_image_reason(queries: list[str], stat: dict, dropped: dict, weak: list) -> str:
    """Câu báo lỗi nói rõ vì sao không có ảnh: nguồn bị chặn / tìm ra 0 / tải về bị web chặn / bị lọc."""
    from . import image_sources as IS
    why = []
    paused = IS.describe_paused()
    if paused:
        why.append(f"nguồn đang bị chặn tạm thời: {paused}")
    if not stat.get("found"):
        why.append("các nguồn tìm ra 0 ảnh" + (f" ({' · '.join(IS._last_counts)})" if IS._last_counts else ""))
    else:
        why.append(f"tìm ra {stat['found']} ảnh")
    if stat.get("dl_fail"):
        why.append(f"{stat['dl_fail']} ảnh tải về bị web chặn / quá nhỏ")
    dr = ", ".join(f"{k} {v}" for k, v in dropped.items() if v)
    if dr:
        why.append(f"bỏ vì lạc đề: {dr}")
    if weak:
        why.append(f"{len(weak)} ảnh không nhắc tên người trong cảnh")
    tried = " / ".join(f"“{x}”" for x in queries[:6])
    return f"Không tìm được ảnh: {'; '.join(why)}. Đã thử: {tried}. Thử từ khóa khác hoặc thêm ảnh tay."


def fill_images(pid: str, scene: dict, used: set, log, query: str | None = None,
                recent: str | None = None) -> None:
    queries = scene_queries(scene, "image", query)
    proj = P.load(pid)
    if proj.get("sport") == "horse" and not query:
        # tên ngựa hay trùng từ thường (モーリス, ゴールドシップ…) → thêm 競走馬 để không ra ảnh khác
        horse_words = ("競走馬", "競馬", "JRA", "レース", "G1", "GI", "記念", "賞", "ダービー", "ステークス", "牧場", "厩舎")
        queries = [x if any(w in x for w in horse_words) else f"{x} 競走馬" for x in queries]
    hist = is_history(proj)
    if hist and not query:
        # lịch sử: thêm từ khóa dự phòng chắc chắn ra tranh cổ (chân dung / tranh) trước khi dùng tên trần
        who0 = (split_people(scene.get("who") or "") or [""])[0]
        if who0:
            extra = [f"{who0} 肖像画" if not re.search(r"[\uac00-\ud7a3]", who0) else f"{who0} 초상화"]
            queries = queries[:-1] + [x for x in extra if x not in queries] + queries[-1:]
    cover = (scene.get("cover") or {}) if not query and not hist else {}
    if cover:                                        # 🎯 cảnh 1: từ khóa ra ảnh cuốn nhất (+ ảnh thật có tiền) trước
        from .cover import queries as cover_queries
        cq = [x for x in cover_queries(proj, scene) if x not in queries]
        queries = cq + queries
    q = queries[0]
    n_main = len(queries)
    queries = queries + query_ladder(queries, scene, proj)      # chỉ dùng khi vẫn thiếu ảnh
    names = names_of(scene)
    dropped = {"chính trị": 0, "môn khác": 0, "báo không nhắc tên": 0, "ảnh thời nay": 0}
    stat = {"found": 0, "dl_fail": 0, "dup": 0}       # để báo rõ lý do khi không có ảnh nào
    thumbs = []                              # ảnh thu nhỏ (Bing / DuckDuckGo) – dùng tạm khi bí
    d = P.pdir(pid) / "media" / scene["id"]
    if d.exists():
        for pat in ("c*.jpg", "f*.jpg"):   # c*.jpg gồm cả c2_*.jpg
            for f in d.glob(pat):
                f.unlink()
    d.mkdir(parents=True, exist_ok=True)
    # tên file mới mỗi lần tìm (không dùng lại c1.jpg…) → trình duyệt không hiện nhầm ảnh cũ còn trong bộ nhớ đệm
    tok = secrets.token_hex(3)
    cands = []
    k = n_images_for(P.scene_est_sec(scene), switch_sec(proj))
    want = max(N_CANDIDATES, k + 2, 12 if cover else 0)     # 🎯 cảnh 1: nhiều ảnh hơn để chọn tấm cuốn nhất
    weak = []     # ảnh có tiêu đề nhưng KHÔNG nhắc tên người → chỉ dùng khi thiếu
    for qi, qq in enumerate(queries):
        if len(cands) >= want or (qi >= n_main and len(cands) >= k):
            break
        if qi >= n_main:
            log(f"    vẫn thiếu ảnh → thử từ khóa ngắn hơn “{qq}”")
        elif qi:
            log(f"    ít ảnh đúng → thử từ khóa dự phòng “{qq}”")
        tried = 0
        qnames = names or (query_names(qq) if hist else [])
        found = search_images(qq, log, recent, history="main" if hist else "", lang=proj.get("lang") or "")
        stat["found"] += len(found)
        for res in rank_by_names(found, qnames):
            if res["url"] in used or len(cands) >= want:
                continue
            why = off_topic(res, proj, qnames)
            if not why and hist and res.get("src") != "wiki" and modern(res):
                why = "ảnh thời nay"
            if not why and names and res.get("src") == "news-photo" and relevance(res, names) < 2:
                why = "báo không nhắc tên"    # ảnh đại diện bài báo không nhắc tên người → hay lạc đề
            if why:
                dropped[why] += 1
                continue
            if res.get("thumb") and relevance(res, qnames) > 0 and len(thumbs) < 12:
                thumbs.append(res)
            if relevance(res, qnames) == 0:
                weak.append(res)
                continue
            tried += 1
            if tried > 40:
                break
            f = d / f"c{len(cands) + 1}_{tok}.jpg"
            if download_image(res["url"], f, loose=True, page=res.get("page", "")):
                used.add(res["url"])
                if FACE.is_dup(f, used):
                    stat["dup"] += 1
                    continue
                cands.append({"kind": "image", "file": f"media/{scene['id']}/{f.name}", "url": res["url"],
                              "page": res.get("page", ""), "src": res.get("src", "")})
            else:
                stat["dl_fail"] += 1
    if names and weak:
        log(f"    bỏ {len(weak)} ảnh không nhắc tới “{scene.get('who')}” (dễ sai người)")
    if any(dropped.values()):
        log("    bỏ ảnh lạc đề: " + ", ".join(f"{k} {v}" for k, v in dropped.items() if v))
    if hist and weak:
        log(f"    lịch sử: bỏ {len(weak)} ảnh có tiêu đề không nhắc tới chủ đề (hay ra người thời nay)")
        weak = weak[:3] if not cands else []    # chỉ dùng tạm khi không có ảnh nào khác
    if len(cands) < k:
        for res in weak[:20]:      # vẫn thiếu → dùng tạm ảnh “không chắc”, xếp sau cùng
            if len(cands) >= k + 1 or res["url"] in used:
                continue
            f = d / f"c{len(cands) + 1}_{tok}.jpg"
            if download_image(res["url"], f, loose=True, page=res.get("page", "")):
                used.add(res["url"])
                if FACE.is_dup(f, used):
                    stat["dup"] += 1
                    continue
                cands.append({"kind": "image", "file": f"media/{scene['id']}/{f.name}", "url": res["url"],
                              "page": res.get("page", ""), "src": res.get("src", ""), "unsure": True})
            else:
                stat["dl_fail"] += 1
    if len(cands) < k + 2 and not hist:   # lịch sử: khung hình YouTube hay ra người thời nay → không dùng
        # Thiếu ảnh 16:9 → chụp khung hình nét từ video liên quan (luôn đúng 16:9)
        try:
            cands += stills_from_video(pid, scene, k + 2 - len(cands) + 2, log, recent)
        except Exception as e:  # noqa: BLE001
            log(f"    không lấy được ảnh từ video: {str(e)[:100]}")
    if stat["dup"]:
        log(f"    bỏ {stat['dup']} ảnh trùng với ảnh đã có (cùng 1 tấm, khác link / khác cỡ)")
    cands = [c for c in cands if c.get("src") != "video-frame" or not FACE.is_dup(P.pdir(pid) / c["file"], used)]
    person = bool(names) and not hist and proj.get("sport") != "horse"
    for c in cands:
        c.update(FACE.focus(P.pdir(pid) / c["file"]))
    if not cands:
        # bí quá → dùng tạm ảnh thu nhỏ của Bing / DuckDuckGo (hơi mờ, xếp sau cùng, bạn đổi được)
        for res in thumbs + [w for w in weak if w.get("thumb")][:6]:
            if len(cands) >= k or res["url"] in used:
                continue
            f = d / f"c{len(cands) + 1}_{tok}.jpg"
            if download_image(res["thumb"], f, loose=True, min_size=(300, 170)) and not FACE.is_dup(f, used):
                cands.append({"kind": "image", "file": f"media/{scene['id']}/{f.name}", "url": res["url"],
                              "page": res.get("page", ""), "src": res.get("src", ""), "unsure": True, "thumb": True})
                used.add(res["url"])
        if cands:
            log(f"    ⚠️ không tải được ảnh gốc → dùng tạm {len(cands)} ảnh thu nhỏ (hơi mờ) – nên đổi ảnh khác cho cảnh này")
    if not cands:
        raise RuntimeError(no_image_reason(queries, stat, dropped, weak))
    if cover:
        from .cover import pick_note
        cands = smart_order(pid, scene, cands, log, person=person, extra_note=pick_note(proj, scene))
    else:
        cands = smart_order(pid, scene, cands, log, person=person)
    if person:
        # cảnh có người: ảnh thấy rõ mặt lên trước (giữ thứ tự AI chọn trong mỗi nhóm), ảnh bị loại vẫn ở cuối
        cands = sorted(cands, key=lambda c: (bool(c.get("rejected")), not c.get("face") or bool(c.get("cut"))))
        nf = sum(1 for c in cands if not c.get("face"))
        if nf:
            log(f"    {nf} ảnh không thấy rõ mặt → xếp sau")
    scene["candidates"] = cands
    scene["items"] = [c for c in cands if not c.get("rejected")][:k] or cands[:k]
    scene["picked"] = False     # tool tự chọn
    # ảnh "đồ vật / cảnh" của câu chuyện (VD: ふじりんご, ギネスビール) xen kẽ với ảnh nhân vật – kiểu video đua ngựa mẫu
    if scene.get("image_query2") and not scene.get("split"):
        c2 = []
        for res in search_images(scene["image_query2"], log, recent, history="object" if hist else "", lang=proj.get("lang") or ""):
            if res["url"] in used or len(c2) >= 6:
                continue
            if hist and modern(res):
                continue
            f = d / f"c2_{len(c2) + 1}_{tok}.jpg"
            # lịch sử: hình いらすとや thường chỉ ~400px – vẫn nhận (hiện trọn giữa nền trắng, không phóng kín khung)
            if download_image(res["url"], f, loose=True, min_size=(300, 300) if hist else (640, 360)) \
                    and not FACE.is_dup(f, used):
                c2.append({"kind": "image", "file": f"media/{scene['id']}/{f.name}", "url": res["url"],
                           "page": res.get("page", ""), "src": res.get("src", ""), "role": "object"})
                used.add(res["url"])
        if c2:
            c2 = smart_order(pid, dict(scene, who="", uniform=""), c2, log, role="object")
            good1 = [c for c in cands if not c.get("rejected")] or cands
            good2 = [c for c in c2 if not c.get("rejected")] or c2
            mixed = [x for pair in zip(good1, good2) for x in pair] + good1[len(good2):] + good2[len(good1):]
            scene["items"] = mixed[:max(2, k)]
            scene["candidates"] = mixed + [c for c in cands + c2 if c not in mixed]
            log(f"    + ảnh đồ vật/cảnh: “{scene['image_query2']}” ({len(c2)} ảnh, xen kẽ với ảnh nhân vật)")
    # cảnh so sánh 2 người (bố cục Hàn): tìm thêm ảnh người thứ hai
    if scene.get("split") and scene.get("image_query2"):
        q2 = scene["image_query2"]
        c2 = []
        for res in search_images(q2, log, recent, lang=proj.get("lang") or ""):
            if res["url"] in used:
                continue
            f = d / f"c2_{len(c2) + 1}_{tok}.jpg"
            if download_image(res["url"], f, loose=True) and not FACE.is_dup(f, used):
                c2.append({"kind": "image", "file": f"media/{scene['id']}/{f.name}", "url": res["url"],
                           "page": res.get("page", ""), "src": res.get("src", "")})
                used.add(res["url"])
            if len(c2) >= 4:
                break
        if c2:
            scene["candidates"] = cands[:4] + c2 + cands[4:]
            scene["items"] = [cands[0], c2[0]]
            log(f"    chia đôi khung: {q} | {q2}")
    from collections import Counter
    srcs = Counter(SRC_NAMES.get(c.get("src"), c.get("src") or "?") for c in cands)
    log(f"  {scene['id']}: {len(cands)} ảnh ứng viên, dùng {len(scene['items'])} ảnh · nguồn: "
        + " · ".join(f"{k} {v}" for k, v in srcs.most_common()))


def smart_order(pid: str, scene: dict, cands: list[dict], log, role: str = "", person: bool = False,
                extra_note: str = "") -> list[dict]:
    """Claude xem ảnh ứng viên: ảnh hợp nội dung lên trước, ảnh sai người / không liên quan đánh dấu "rejected" (xuống cuối)."""
    from . import vision as VIS
    if not load_settings().get("smart_image_pick", True) or len(cands) < 2 or VIS.provider() == "off":
        return cands
    head = cands[:12]
    base = P.pdir(pid)
    d = base / "media" / scene["id"]
    note = ""
    if is_history(P.load(pid)):
        note = ("これは歴史の動画です。現代の写真（芸能人・俳優・アイドル・スポーツ選手・現代人のポートレート・"
                "現代の街や店・ニュース写真・スマホやゲーム画面）はすべて bad。"
                + ("ナレーションに出てくる物・動物・場所・気持ちの、白い背景のかわいいイラスト（いらすとや風）が一番 good。"
                   "地図のイラスト、物の写真も good。"
                   if role == "object" else
                   "肖像画・絵巻・浮世絵・錦絵・屏風・古文書・古写真・城や史跡・仏像・博物館の甲冑や刀などは good。"
                   "時代劇・大河ドラマの場面写真は、他に良い候補が無い時だけ低い順位で good。"))
    if person:
        note += ("人物の顔がはっきり見える写真を上位に。顔が隠れている・後ろ姿・顔が画面の外に切れている写真は順位を下げる。"
                 "同じ写真（トリミング違い・サイズ違い）が複数あれば1枚だけ good にする。")
    note += extra_note
    r = HL.pick_images([base / c["file"] for c in head], P.scene_plain_text(scene), scene.get("who", ""),
                       scene.get("uniform", ""), d, note)
    if not r:
        return cands
    good = [head[i] for i in r["good"]]
    bad = [head[i] for i in r["bad"]]
    for i, box in (r.get("focus") or {}).items():
        head[i]["focus"] = box          # 🤖 chỗ cần giữ khi cắt ảnh vào khung
    rest = [c for c in head if c not in good and c not in bad]
    for c in bad:
        c["rejected"] = True
    if r["good"]:
        log(f"    {VIS.provider_name()} chọn ảnh hợp nội dung: {len(good)} ảnh tốt"
            + (f" (#1: {r['why'].get(r['good'][0], '')})" if r["why"].get(r["good"][0]) else "")
            + (f" · loại {len(bad)} ảnh sai / không liên quan" if bad else ""))
    elif bad:
        log(f"    ⚠️ {VIS.provider_name()} thấy {len(bad)}/{len(head)} ảnh không hợp nội dung – nên bấm 🔎 Tìm lại với từ khóa khác")
    return good + rest + cands[12:] + bad


def stills_from_video(pid: str, scene: dict, count: int, log, recent: str | None = None) -> list[dict]:
    q = scene_queries(scene, "video")[0]
    sources = P.pdir(pid) / "sources"
    sources.mkdir(exist_ok=True)
    d = P.pdir(pid) / "media" / scene["id"]
    log(f"    ảnh 16:9 chưa đủ → chụp khung hình từ video YouTube “{q}”")
    talk_filter, field_check = video_mode(P.load(pid))
    vids = search_videos(q, 5, recent)
    if talk_filter:
        vids = [r for r in vids if game_score(r, q) >= 0]
    for r in rank_by_names(vids, names_of(scene))[:2]:
        try:
            v = download_video(r["url"], sources, log)
        except Exception:
            continue
        if field_check and HL.game_share(HL.analyze(v, need_field=True)) < 0.3:
            continue
        w, h = HL.video_size(v)
        if not is_16_9(w, h):
            continue
        out = []
        for i, t in enumerate(HL.best_stills(HL.analyze(v), count)):
            f = HL.frame_at(v, t, d / f"f{len(out) + 1}_{int(t)}_{secrets.token_hex(3)}.jpg", width=1920)
            if f.exists():
                out.append({"kind": "image", "file": f"media/{scene['id']}/{f.name}",
                            "url": f"{r['url']}&t={int(t)}", "page": r["url"], "src": "video-frame"})
        if out:
            return out
    return []


# ---------------------------------------------------------------- VIDEO
BOT_MSG = ("Sign in to confirm", "not a bot", "confirm you're not a bot", "cookies-from-browser")


# Chrome / Edge bản mới mã hóa cookie kiểu "app-bound" → yt-dlp báo "Failed to decrypt with DPAPI" (không đọc được).
# Gặp lỗi này 1 lần thì cả lần chạy này không đọc cookie từ trình duyệt nữa, chuyển sang cookie của cửa sổ Chrome của tool.
COOKIE_ERR = ("dpapi", "failed to decrypt", "could not copy chrome cookie", "could not copy", "cookie database",
              "could not find chrome cookies", "could not find edge cookies", "app-bound", "unable to get key")
BROWSER_COOKIE_BROKEN = {"why": ""}


def _is_cookie_err(e: Exception) -> bool:
    return any(m in str(e).lower() for m in COOKIE_ERR)


def _yt(opts: dict, refresh: bool = False) -> dict:
    """Thêm cookie đăng nhập YouTube cho yt-dlp theo Cài đặt → Cookie YouTube:
    auto = lấy từ cửa sổ Chrome của tool (cần 🔑 Đăng nhập Google) · firefox / chrome / edge = đọc từ trình duyệt đó ·
    off = không dùng. Có file cookies.txt riêng (youtube_cookies_file) thì dùng file đó."""
    st = load_settings()
    mode = st.get("youtube_cookies") or "auto"
    path = (st.get("youtube_cookies_file") or "").strip().strip('"')
    out = dict(opts)
    from . import jobs as _jobs
    out["progress_hooks"] = list(out.get("progress_hooks") or []) + [lambda d: _jobs.check()]   # ⏹ dừng hẳn → ngừng tải
    if path and Path(path).exists():
        out["cookiefile"] = path
    elif mode in ("firefox", "chrome", "edge") and not BROWSER_COOKIE_BROKEN["why"]:
        out["cookiesfrombrowser"] = (mode,)
    elif mode in ("auto", "chrome", "edge", "firefox"):   # trình duyệt không đọc được cookie → dùng cookie cửa sổ Chrome của tool
        from .google_images import youtube_cookie_file
        f = youtube_cookie_file(refresh)
        if f:
            out["cookiefile"] = f
    return out


def _is_bot_check(e: Exception) -> bool:
    return any(m.lower() in str(e).lower() for m in BOT_MSG)


def _ydl_run(opts: dict, fn, log=None):
    """Chạy yt-dlp; YouTube hỏi "not a bot" → làm mới cookie đăng nhập rồi thử lại 1 lần."""
    import yt_dlp
    try:
        with yt_dlp.YoutubeDL(_yt(opts)) as ydl:
            return fn(ydl)
    except Exception as e:  # noqa: BLE001
        if _is_cookie_err(e) and not BROWSER_COOKIE_BROKEN["why"]:
            BROWSER_COOKIE_BROKEN["why"] = str(e)[:120]
            mode = load_settings().get("youtube_cookies") or "auto"
            if log:
                log(f"    🔐 Không đọc được cookie của {mode.title()} (Chrome/Edge bản mới khóa cookie, lỗi DPAPI) → "
                    "bỏ cookie trình duyệt, dùng cookie cửa sổ Chrome của tool rồi thử lại. "
                    "Đỡ gặp lại: ⚙️ Cài đặt → Cookie YouTube = Tự động (cửa sổ Chrome của tool) hoặc Firefox")
            return _ydl_run(opts, fn, log)
        if not _is_bot_check(e):
            raise
        if log:
            log("    🔐 YouTube hỏi “xác nhận không phải bot” → lấy lại cookie đăng nhập YouTube rồi thử lại")
        try:
            with yt_dlp.YoutubeDL(_yt(opts, refresh=True)) as ydl:
                return fn(ydl)
        except Exception as e2:  # noqa: BLE001
            if _is_bot_check(e2):
                raise RuntimeError("YouTube bắt đăng nhập (“not a bot”). Cách gỡ: ⚙️ Cài đặt → 🔑 Đăng nhập Google "
                                   "(dùng chung cho YouTube), hoặc chọn Cookie YouTube = Firefox / file cookies.txt") from e2
            raise


def search_videos(query: str, n: int = 8, recent: str | None = None) -> list[dict]:
    """recent != None (tin tức) → tìm theo video MỚI NHẤT."""
    import urllib.parse
    import yt_dlp
    opts = {"quiet": True, "skip_download": True, "extract_flat": True, "noplaylist": True,
            "playlistend": n}
    # yt-dlp đã bỏ "ytsearchdate" → dùng link tìm kiếm YouTube có bộ lọc "ngày tải lên" + "chỉ video"
    sp = {"day": "EgQIAhAB", "week": "EgQIAxAB", "month": "EgQIBBAB"}.get(recent or "")
    target = (f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}&sp={sp}"
              if sp else f"ytsearch{n}:{query}")
    info = _ydl_run(opts, lambda ydl: ydl.extract_info(target, download=False))
    if sp and not (info or {}).get("entries"):
        return search_videos(query, n)   # lọc thời gian quá chặt → tìm bình thường
    out = []
    for e in list(info.get("entries", []) or [])[:n]:
        dur = e.get("duration") or 0
        if e.get("live_status") in ("is_live", "is_upcoming"):
            continue
        if dur and not (15 <= dur <= 1800):
            continue
        if "/shorts/" in (e.get("url") or ""):
            continue   # bỏ YouTube Shorts (video dọc)
        ch = e.get("channel") or e.get("uploader") or ""
        out.append({"id": e.get("id"), "title": e.get("title", ""), "duration": dur, "channel": ch,
                    "official": is_official(ch),
                    "url": e.get("url") or f"https://www.youtube.com/watch?v={e.get('id')}"})
    # kênh chính thức (giải đấu, đội bóng, đài truyền hình) lên trước – video nét, đúng trận
    out.sort(key=lambda r: not r["official"])
    if re.search(r"[\uac00-\ud7a3]", query):
        try:
            out = naver_tv_search(query) + out   # clip KBO / KBL… chủ yếu nằm trên Naver
        except Exception:
            pass
    if load_settings().get("facebook_video", True):
        try:
            out += facebook_video_search(query, recent=recent)
        except Exception:
            pass
    return out


# ---------------------------------------------------------------- FACEBOOK
FB_VIDEO = re.compile(r"https?://(?:www\.|m\.|web\.)?(?:facebook\.com/(?:[^/?#]+/videos/|watch/?\?v=|video\.php\?v=)"
                      r"[^\s\"'<>&]*(?:&[^\s\"'<>]*)?|fb\.watch/[\w-]+)")


def _fb_clean(u: str) -> str:
    import html as _html
    import urllib.parse
    u = urllib.parse.unquote(_html.unescape(u))
    u = u.replace("://m.", "://www.").replace("://web.", "://www.")
    if "watch" in u or "video.php" in u:
        v = re.search(r"[?&]v=(\d+)", u)
        return f"https://www.facebook.com/watch/?v={v.group(1)}" if v else u
    return u.split("?")[0].rstrip("/")


def facebook_video_search(query: str, n: int = 4, recent: str | None = None) -> list[dict]:
    """Facebook không cho tìm khi chưa đăng nhập → tìm qua DuckDuckGo / Bing với "site:facebook.com".
    Chỉ lấy video công khai (trang báo, đội bóng, đài TV); bỏ Reels (video dọc)."""
    q = f"site:facebook.com {query} video"
    found: list[tuple[str, str]] = []
    pages = []
    try:
        r = requests.post("https://html.duckduckgo.com/html/", data={"q": q, "df": {"week": "w", "month": "m"}.get(recent or "", "")},
                          headers={"User-Agent": UA, "Accept-Language": "ja,ko;q=0.9,en;q=0.8"}, timeout=15)
        pages.append(r.text)
    except Exception:
        pass
    try:
        r = requests.get("https://www.bing.com/search", params={"q": q, "count": 20},
                         headers={"User-Agent": UA, "Accept-Language": "ja,ko;q=0.9,en;q=0.8"}, timeout=15)
        pages.append(r.text)
    except Exception:
        pass
    seen = set()
    for page in pages:
        import html as _html
        import urllib.parse
        # DuckDuckGo bọc link thật trong uddg=...
        text = page + " " + " ".join(urllib.parse.unquote(m) for m in re.findall(r"uddg=([^&\"']+)", page))
        for m in FB_VIDEO.finditer(text):
            u = _fb_clean(m.group(0))
            if "/reel" in u or u in seen:
                continue
            seen.add(u)
            # tiêu đề: đoạn chữ gần link nhất (để lọc đúng tên người)
            i = page.find(m.group(0)[:60])
            title = re.sub(r"<[^>]+>", " ", page[i:i + 600]) if i >= 0 else ""
            found.append((u, _html.unescape(re.sub(r"\s+", " ", title))[:200]))
            if len(found) >= n:
                break
    return [{"id": u, "title": t, "duration": 0, "channel": "Facebook", "official": False, "url": u, "src": "facebook"}
            for u, t in found[:n]]


OFFICIAL_HINTS = ("公式", "official", "공식", "jra", "lol esports", "lck", "riot", "라이엇", "evo", "ljl", "グリーンチャンネル", "netkeiba", "パ・リーグ", "パーソル", "npb", "dazn", "nhk", "日本相撲協会",
                  "jリーグ", "j.league", "b.league", "bリーグ", "kbo", "kbl", "k리그", "k league", "spotv", "tving",
                  "쿠팡플레이", "sbs", "kbs", "mbc", "jtbc", "ytn", "tbs", "日テレ", "テレ朝", "フジテレビ", "テレビ東京")


def is_official(channel: str) -> bool:
    c = (channel or "").lower()
    return any(h.lower() in c for h in OFFICIAL_HINTS)


# yt-dlp không đọc được Naver TV (Naver đổi cách trả dữ liệu → "KeyError('result')") → tải bằng Chrome của tool
NAVER_BROKEN = {"why": ""}
BROWSER_SITES = ("tv.naver.com", "naver.me", "sports.naver.com", "m.sports.naver.com", "chzzk.naver.com")


def _naver_vod_sources(vid: str, key: str, referer: str) -> list[dict]:
    """Bước 2 của yt-dlp cho Naver: play.rmcnmv.naver.com/vod/play/v2.0/{videoId}?key={inKey} → link mp4 / HLS."""
    import urllib.parse
    r = requests.get(f"https://play.rmcnmv.naver.com/vod/play/v2.0/{vid}", params={"key": key},
                     headers={"User-Agent": UA, "Referer": referer}, timeout=20)
    r.raise_for_status()
    data = r.json()

    def h(s):
        try:
            return int((s.get("encodingOption") or {}).get("height") or 0)
        except (TypeError, ValueError):
            return 0
    out = []
    vids = [s for s in ((data.get("videos") or {}).get("list") or []) if s.get("source")]
    vids.sort(key=lambda s: (h(s) <= 1080, h(s)), reverse=True)        # nét nhất nhưng ≤1080p
    out += [{"url": s["source"], "kind": "mp4"} for s in vids]
    for st in data.get("streams") or []:
        q = urllib.parse.urlencode({k["name"]: k["value"] for k in st.get("keys") or [] if k.get("name")})
        add = (lambda u: u + ("&" if "?" in u else "?") + q) if q else (lambda u: u)
        sv = [s for s in st.get("videos") or [] if s.get("source")]
        sv.sort(key=lambda s: (h(s) <= 1080, h(s)), reverse=True)
        out += [{"url": add(s["source"]), "kind": "hls" if st.get("type") == "HLS" else "mp4"} for s in sv]
        if not sv and st.get("source"):
            out.append({"url": add(st["source"]), "kind": "hls" if st.get("type") == "HLS" else "mp4"})
    return out


def _browser_download(url: str, out: Path, log) -> Path:
    """Cách riêng: mở trang trong Chrome của tool, bắt link video trình phát tải về (HLS / DASH / mp4), tải bằng FFmpeg."""
    import subprocess
    from .config import ffmpeg_bin
    from .google_images import UA, sniff_media
    log("    🌐 tải bằng cửa sổ Chrome của tool (bắt link video của trình phát)...")
    media = sniff_media(url)
    if not media:
        raise RuntimeError("không bắt được link video trên trang (video cần đăng nhập / đã bị xóa?)")
    last = ""
    expanded = []
    for m in media:
        if m["kind"] == "naver_vod":      # có videoId + inKey → tự gọi API phát của Naver lấy link mp4 / HLS
            try:
                expanded += _naver_vod_sources(m["vid"], m["key"], url)
            except Exception as e:  # noqa: BLE001
                last = f"API phát của Naver lỗi: {e}"
        else:
            expanded.append(m)
    if not expanded:
        raise RuntimeError(f"không lấy được link video ({last or 'không có video'})")
    for m in expanded[:4]:
        tmp = out.with_suffix(".part.mp4")
        cmd = [ffmpeg_bin(), "-v", "error", "-y", "-user_agent", UA, "-headers", f"Referer: {url}\r\n",
               "-i", m["url"], "-t", "900", "-map", "0:v:0?", "-map", "0:a:0?", "-c", "copy"]
        if m["kind"] == "hls":
            cmd += ["-bsf:a", "aac_adtstoasc"]
        r = subprocess.run(cmd + [str(tmp)], capture_output=True, text=True, timeout=900)
        if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 200_000 and HL.probe_duration(tmp) >= 5:
            tmp.replace(out)
            return out
        tmp.unlink(missing_ok=True)
        last = (r.stderr or "").strip()[-200:]
    raise RuntimeError(f"tải video từ trang thất bại ({last or 'không có video'})")


def naver_tv_search(query: str, n: int = 5) -> list[dict]:
    """Tìm clip trên Naver TV (네이버 동영상). yt-dlp tải được link dạng tv.naver.com/v/…"""
    r = requests.get("https://search.naver.com/search.naver", timeout=20,
                     headers={"User-Agent": UA, "Accept-Language": "ko"}, params={"where": "video", "query": query})
    ids = []
    for vid in re.findall(r'tv\.naver\.com/v/(\d+)', r.text):
        if vid not in ids:
            ids.append(vid)
    return [{"id": v, "title": f"Naver TV {v}", "duration": 0, "channel": "Naver TV", "official": True,
             "url": f"https://tv.naver.com/v/{v}"} for v in ids[:n]]


_DENO_WARNED = {"done": False}


def _pytubefix_download(url: str, out: Path, log) -> Path:
    """Thư viện riêng cho YouTube (pytubefix) – dùng khi yt-dlp không tải được.
    Lấy luồng hình ≤1080p + luồng tiếng tốt nhất rồi ghép bằng FFmpeg; không có thì lấy luồng có sẵn cả hình lẫn tiếng."""
    import subprocess
    from pytubefix import YouTube
    from .config import ffmpeg_bin
    last = None
    for client in ("WEB", "MWEB", "TV", "ANDROID_VR"):
        try:
            yt = YouTube(url, client=client)
            vids = [s for s in yt.streams.filter(adaptive=True, only_video=True)
                    if s.resolution and int(s.resolution.rstrip("p")) <= 1080]
            vids.sort(key=lambda s: (int(s.resolution.rstrip("p")), s.mime_type == "video/mp4"), reverse=True)
            aud = yt.streams.get_audio_only()
            if vids and aud:
                vf = vids[0].download(output_path=str(out.parent), filename=out.stem + ".v")
                af = aud.download(output_path=str(out.parent), filename=out.stem + ".a")
                r = subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-i", vf, "-i", af, "-map", "0:v:0", "-map", "1:a:0",
                                    "-c:v", "copy", "-c:a", "aac", str(out)], capture_output=True, text=True)
                for f in (vf, af):
                    Path(f).unlink(missing_ok=True)
                if r.returncode == 0 and out.exists():
                    return out
            prog = yt.streams.get_highest_resolution()
            if prog:
                prog.download(output_path=str(out.parent), filename=out.name)
                if out.exists():
                    return out
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError(f"pytubefix cũng không tải được ({str(last)[:120] if last else 'không có luồng video'})")


def _retry_formats(url: str, opts: dict, log, first_err: Exception) -> None:
    """YouTube chỉ trả ảnh xem trước, không có file video ("Requested format is not available"):
    - yt-dlp bản mới cần Deno (chương trình chạy JavaScript) để giải mã link video → thiếu thì báo cách cài
    - thử kiểu trình phát khác (tv / web_safari / mweb) và nhận mọi định dạng; rồi thử không dùng cookie."""
    import shutil
    import yt_dlp
    if not shutil.which("deno") and not _DENO_WARNED["done"]:
        _DENO_WARNED["done"] = True
        log("    ⚠️ Máy chưa có Deno – yt-dlp bản mới cần nó để lấy video YouTube. Tắt tool, chạy lại run.bat "
            "(tự cài) hoặc chạy:  .venv\\Scripts\\python -m pip install -U \"yt-dlp[default]\" deno")
    loose = dict(opts, format="bv*[height<=1080]+ba/b[height<=1080]/bv*+ba/b")
    tries = [_yt(dict(loose, extractor_args={"youtube": {"player_client": ["tv", "web_safari", "mweb"]}})),
             _yt(loose),
             dict(loose, extractor_args={"youtube": {"player_client": ["default", "tv", "web_safari"]}})]   # không cookie
    last = first_err
    for o in tries:
        try:
            with yt_dlp.YoutubeDL(o) as ydl:
                ydl.download([url])
            log("    ✅ lấy được video sau khi đổi kiểu trình phát")
            return
        except Exception as e:  # noqa: BLE001
            last = e
    raise last


GOOGLE_REDIRECT = re.compile(r"^https?://(?:www\.)?google\.[a-z.]+/(?:url|goto|aclk|imgres)\b", re.I)
VIDEO_LINK = re.compile(r"https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?v=|shorts/|embed/)[\w-]+|youtu\.be/[\w-]+|"
                        r"(?:www\.|m\.)?facebook\.com/[^\s\"'<>]+|fb\.watch/[\w-]+|tv\.naver\.com/[^\s\"'<>]+|"
                        r"(?:www\.)?tiktok\.com/[^\s\"'<>]+|(?:www\.)?nicovideo\.jp/watch/\w+|(?:www\.)?dailymotion\.com/video/\w+|"
                        r"(?:www\.)?x\.com/[^\s\"'<>]+/status/\d+|(?:www\.)?twitter\.com/[^\s\"'<>]+/status/\d+)")


def unwrap_link(url: str, log=None) -> str:
    """Link copy từ kết quả tìm kiếm Google (google.com.vn/goto?url=… , google.com/url?q=…) chỉ là link CHUYỂN HƯỚNG,
    yt-dlp không tải được → lấy ra link video thật. Không lấy được thì báo cách copy đúng link."""
    import html as _html
    import urllib.parse
    url = (url or "").strip()
    if not GOOGLE_REDIRECT.match(url):
        return url
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    for k in ("q", "url", "imgrefurl", "adurl"):
        v = (qs.get(k) or [""])[0]
        if v.startswith("http"):
            if log:
                log(f"    link chuyển hướng của Google → link thật: {v}")
            return v
    try:   # link mã hóa (goto?url=CAES…) → mở thử để Google chuyển tới link thật
        r = requests.get(url, headers={"User-Agent": UA}, timeout=15, allow_redirects=True)
        if not GOOGLE_REDIRECT.match(r.url) and "google." not in urllib.parse.urlparse(r.url).netloc:
            if log:
                log(f"    link chuyển hướng của Google → link thật: {r.url}")
            return r.url
        m = VIDEO_LINK.search(urllib.parse.unquote(_html.unescape(r.text)))
        if m:
            if log:
                log(f"    link chuyển hướng của Google → link thật: {m.group(0)}")
            return m.group(0)
    except Exception:  # noqa: BLE001
        pass
    raise RuntimeError("đây là link chuyển hướng của Google (google.com…/goto?url=…), không phải link video. "
                       "Bấm vào kết quả để mở trang video, rồi copy link trên thanh địa chỉ (VD https://www.youtube.com/watch?v=…) và dán lại")


def download_video(url: str, sources: Path, log) -> Path:
    import yt_dlp
    url = unwrap_link(url, log)
    key = hashlib.md5(url.encode()).hexdigest()[:12]
    existing = list(sources.glob(f"{key}.mp4"))
    if existing:
        return existing[0]
    opts = {
        "quiet": True, "noplaylist": True, "outtmpl": str(sources / f"{key}.%(ext)s"),
        "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b",
        "merge_output_format": "mp4", "max_filesize": 800 * 1024 * 1024,
    }
    log(f"  tải video: {url}")
    browser_site = any(d in url for d in BROWSER_SITES)
    if browser_site and NAVER_BROKEN["why"]:   # yt-dlp đã hỏng với Naver trong lần chạy này → đi thẳng cách riêng
        return _browser_download(url, sources / f"{key}.mp4", log)
    youtube = bool(re.search(r"youtube\.com|youtu\.be", url))
    try:
        try:
            _ydl_run(opts, lambda ydl: ydl.download([url]), log)
        except Exception as e:  # noqa: BLE001
            if browser_site:
                NAVER_BROKEN["why"] = str(e)[:120]
                log(f"    yt-dlp không đọc được Naver ({str(e)[:80]}) → dùng cách riêng")
                return _browser_download(url, sources / f"{key}.mp4", log)
            if "format is not available" not in str(e).lower():
                raise
            _retry_formats(url, opts, log, e)
    except Exception as e:  # noqa: BLE001
        if not youtube:
            raise
        # YouTube: yt-dlp hết cách → thử thư viện riêng của YouTube (pytubefix)
        log(f"    yt-dlp không tải được ({str(e)[:80]}) → thử pytubefix (thư viện riêng cho YouTube)")
        try:
            return _pytubefix_download(url, sources / f"{key}.mp4", log)
        except Exception as e2:  # noqa: BLE001
            raise RuntimeError(f"{str(e)[:150]} · {e2}") from e
    files = list(sources.glob(f"{key}.mp4")) or list(sources.glob(f"{key}.*"))
    files = [f for f in files if f.suffix not in (".json", ".part")]
    if not files:
        raise RuntimeError("Tải video thất bại")
    return files[0]


# ---------------------------------------------------------------- PHỤ ĐỀ: lúc bình luận viên gọi tên
def _parse_vtt(text: str) -> list[tuple[float, float, str]]:
    def ts(s):
        p = s.strip().replace(",", ".").split(":")
        p = [0.0] * (3 - len(p)) + [float(x) for x in p]
        return p[0] * 3600 + p[1] * 60 + p[2]
    cues, cur = [], None
    for line in text.splitlines():
        m = re.match(r"\s*([\d:.,]+)\s+-->\s+([\d:.,]+)", line)
        if m:
            cur = [ts(m.group(1)), ts(m.group(2)), ""]
            cues.append(cur)
        elif cur is not None and line.strip():
            cur[2] += re.sub(r"<[^>]+>", "", line).strip()
    out, last = [], ""
    for a, b, t in cues:          # phụ đề tự động hay lặp lại dòng trước → bỏ trùng
        if t and t != last:
            out.append((a, b, t))
        last = t
    return out


def fetch_subs(url: str, sources: Path, log=None) -> list[tuple[float, float, str]]:
    """Tải phụ đề (tự động) tiếng Nhật/Hàn của video YouTube – không tải lại video."""
    if not re.search(r"youtube\.com|youtu\.be", url or ""):
        return []
    import yt_dlp
    key = hashlib.md5(url.encode()).hexdigest()[:12]
    found = list(sources.glob(f"{key}*.vtt"))
    if not found and not (sources / f"{key}.nosubs").exists():
        opts = {"quiet": True, "skip_download": True, "writesubtitles": True, "writeautomaticsub": True,
                "subtitleslangs": ["ja", "ko", "en", "fr", "de", "ja-orig", "ko-orig", "en-orig", "fr-orig", "de-orig"], "subtitlesformat": "vtt",
                "outtmpl": str(sources / f"{key}.%(ext)s"), "noplaylist": True}
        try:
            _ydl_run(opts, lambda ydl: ydl.download([url]))
        except Exception:  # noqa: BLE001
            pass
        found = list(sources.glob(f"{key}*.vtt"))
        if not found:
            (sources / f"{key}.nosubs").write_text("", encoding="utf-8")
    cues = []
    for f in found:
        cues += _parse_vtt(f.read_text(encoding="utf-8", errors="ignore"))
    return sorted(cues)


def call_names(scene: dict) -> list[str]:
    """Tên bình luận viên hay gọi: field "call" (AI ghi, VD 田畑・タバタ) + họ trong "who"."""
    out = [x.strip() for x in re.split(r"[・,、/|]+", scene.get("call") or "") if len(x.strip()) >= 2]
    for n in split_people(scene.get("who") or ""):
        if len(n) >= 2:
            out.append(n)
            if "・" in n:
                out.append(n.split("・")[-1])           # マリアノ・リベラ → リベラ
            if re.fullmatch(r"[\u4e00-\u9fff]{3,4}", n):      # 田畑一也 → 田畑 (họ 2 chữ Hán)
                out.append(n[:2])
            if re.fullmatch(r"[\uac00-\ud7a3]{3}", n):        # 이승엽 → 승엽 (gọi tên) / 이승엽
                out.append(n[1:])
    return list(dict.fromkeys(out))


def name_hits(cues: list[tuple[float, float, str]], names: list[str]) -> list[float]:
    names = [re.sub(r"\s+", "", n) for n in names if n]
    return [a for a, b, t in cues if any(n in re.sub(r"\s+", "", t) for n in names)]


# ---------------------------------------------------------------- ẢNH CHÂN DUNG THAM CHIẾU (để AI so người)
def reference_photo(pid: str, scene: dict, log) -> Path | None:
    who = (split_people(scene.get("who") or "") or [""])[0]
    if not who:
        return None
    d = P.pdir(pid) / "refs"
    d.mkdir(exist_ok=True)
    f = d / f"{hashlib.md5(who.encode()).hexdigest()[:10]}.jpg"
    if f.exists():
        return f
    try:
        names = names_of({"who": who})
        for r in search_images(who, None, lang=P.load(pid).get("lang") or ""):
            if relevance(r, names) == 2 and download_image(r["url"], f, loose=True):
                return f
    except Exception:  # noqa: BLE001
        pass
    return None


def choose_clip(pid: str, scene: dict, video: Path, url: str, used_windows: dict, log,
                need_field: bool = False, strict: bool = True) -> None:
    """strict=False (link bạn tự dán): không loại video vì không thấy người, chỉ ưu tiên đoạn đúng người."""
    d = P.pdir(pid) / "media" / scene["id"]
    d.mkdir(parents=True, exist_ok=True)
    dur = P.scene_est_sec(scene)
    an = HL.analyze(video, need_field=need_field)
    # (1) phụ đề: lúc bình luận viên gọi tên nhân vật → ưu tiên các đoạn quanh đó
    focus = []
    if url and url != "upload" and (scene.get("who") or scene.get("call")):
        try:
            hits = name_hits(fetch_subs(url, video.parent, log), call_names(scene))
            if hits:
                focus = hits
                log(f"    phụ đề: bình luận viên nhắc tên {len(hits)} lần → ưu tiên các đoạn quanh "
                    + ", ".join(f"{t:.0f}s" for t in hits[:6]))
        except Exception:  # noqa: BLE001
            pass
    wins = HL.best_windows(an, dur, k=6, exclude=used_windows.get(str(video), []), need_field=need_field,
                           focus=focus)
    if not wins and need_field:
        raise RuntimeError("Video không có đoạn nào là cảnh trên sân")
    if not wins:
        raise RuntimeError("Video quá ngắn")
    pick = 0
    verified = False
    # (2) Claude xem hình + ảnh chân dung → chỉ giữ đoạn có ĐÚNG nhân vật
    proj_sport = P.load(pid).get("sport")
    from . import vision as VIS
    ai = VIS.provider_name()
    if (load_settings().get("verify_person_video", True) and scene.get("who") and url != "upload"
            and proj_sport != "esports" and VIS.provider() != "off"):
        log(f"  {scene['id']}: nhờ {ai} xem {len(wins)} đoạn để xác nhận đúng “{scene.get('who')}”...")
        v = HL.verify_person(video, wins, P.scene_plain_text(scene), scene.get("who", ""),
                             scene.get("uniform", ""), reference_photo(pid, scene, log), d)
        if v.get("checked"):
            if not v["ok"]:
                if strict:
                    raise RuntimeError(f"không thấy “{scene.get('who')}” trong video này")
                log(f"    ⚠️ {ai} không thấy “{scene.get('who')}” trong link bạn dán – vẫn dùng theo ý bạn")
                v["ok"] = list(range(len(wins)))
            log(f"    đúng người ở {len(v['ok'])}/{len(wins)} đoạn"
                + (f" – chọn đoạn {v['best'] + 1}: {v['why'].get(v['best'], '')}" if v.get("best") is not None else ""))
            keep = sorted(v["ok"], key=lambda i: (i != v.get("best"), i))
            wins = [wins[i] for i in keep]
            verified = True
        else:
            log(f"    (không xác nhận được bằng {ai}: {v.get('error', '')} → chọn như bình thường)")
    if not verified and load_settings().get("use_claude_for_highlight") and len(wins) > 1 and VIS.provider() != "off":
        log(f"  {scene['id']}: nhờ {ai} xem {len(wins)} đoạn hay nhất để chọn đoạn hợp nội dung...")
        pick = HL.ask_claude_pick(video, wins, P.scene_plain_text(scene), d)
    rel = video.relative_to(P.pdir(pid)).as_posix()
    cands = []
    for f in d.glob("v*.jpg"):
        f.unlink()
    tok = secrets.token_hex(3)
    for i, w in enumerate(wins):
        th = HL.frame_at(video, w["start"] + w["dur"] / 2, d / f"v{i + 1}_{tok}.jpg", 480)
        cands.append({"kind": "video", "file": rel, "start": w["start"], "url": url,
                      "thumb": f"media/{scene['id']}/{th.name}", "score": w["score"]})
    scene["candidates"] = cands
    scene["items"] = [cands[pick]]
    scene["picked"] = url in ("upload",)
    used_windows.setdefault(str(video), []).append((wins[pick]["start"], wins[pick]["start"] + dur))
    log(f"  {scene['id']}: dùng đoạn {wins[pick]['start']:.1f}s–{wins[pick]['start'] + dur:.1f}s")


def fill_video(pid: str, scene: dict, used_urls: set, used_windows: dict, log,
               query: str | None = None, url: str | None = None, recent: str | None = None) -> None:
    sources = P.pdir(pid) / "sources"
    sources.mkdir(exist_ok=True)
    if url:
        results = [{"url": url, "title": url}]
    else:
        names = names_of(scene)
        results = []
        talk_filter, _ = video_mode(P.load(pid))
        for qi, q in enumerate(scene_queries(scene, "video", query)):
            if qi:
                log(f"    chưa có video nhắc đúng tên → thử “{q}”")
            got = search_videos(q, recent=recent)
            proj = P.load(pid)
            got = [r for r in got if not off_topic(r, proj, names)]
            if talk_filter:
                drop = [r for r in got if game_score(r, q) < 0]
                if drop:
                    log(f"    bỏ {len(drop)} video kiểu talkshow/phỏng vấn: " +
                        " · ".join(r["title"][:25] for r in drop[:3]))
                got = [r for r in got if game_score(r, q) >= 0]
            results += [r for r in got if r["url"] not in {x["url"] for x in results}]
            if any(relevance(r, names) == 2 for r in results):
                break
        # đúng tên lên trước → kênh chính thức → video chưa dùng
        results.sort(key=lambda r: (-relevance(r, names), -(game_score(r) if talk_filter else 0),
                                    not r.get("official"), r["url"] in used_urls))
        scene["video_results"] = results
    last_err = None
    _, field_check = video_mode(P.load(pid))
    budget = 5 if field_check else 3      # số video TẢI ĐƯỢC tối đa để thử (video tải lỗi không tính vào đây)
    tried = 0
    for r in results[:12]:
        if budget <= 0 or tried >= 8:
            break
        tried += 1
        try:
            v = download_video(r["url"], sources, log)
            budget -= 1
            if HL.probe_duration(v) < P.scene_est_sec(scene) + 1:
                continue
            if field_check and not url:
                share = HL.game_share(HL.analyze(v, need_field=True))
                if share < 0.3:
                    log(f"    bỏ “{r.get('title', '')[:30]}”: chỉ {share:.0%} là cảnh trên sân (talkshow / phòng thu?)")
                    continue
            choose_clip(pid, scene, v, r["url"], used_windows, log, need_field=field_check and not url,
                        strict=not url)
            scene["picked"] = bool(url)     # link bạn tự dán → coi như bạn đã chọn
            used_urls.add(r["url"])
            return
        except Exception as e:  # noqa: BLE001
            last_err = e
            log(f"  bỏ qua {r['url']}: {e}")
    raise RuntimeError(f"Không lấy được video: {last_err}")


# ---------------------------------------------------------------- JOB
def news_recency(p: dict) -> str | None:
    """Với tin tức: chỉ ưu tiên ảnh/video mới theo khoảng thời gian của tin."""
    if p.get("genre") != "news":
        return None
    days = float((p.get("news") or {}).get("days") or 3)
    return "week" if days <= 7 else "month"

def fill_all(pid: str, log, only: list[str] | None = None, query: str | None = None,
             url: str | None = None) -> None:
    p = P.load(pid)
    scenes = p["scenes"]
    recent = news_recency(p)
    used = {it.get("url") for s in scenes for it in s.get("items", []) if it.get("kind") == "image"}
    for s in scenes:      # dấu vân tay ảnh đang dùng ở các cảnh khác → cảnh sau không lấy lại cùng tấm ảnh
        if not only or s["id"] not in only:
            for it in s.get("items", []):
                if it.get("kind") == "image":
                    h = FACE.dhash(P.pdir(pid) / it["file"])
                    if h is not None:
                        used.add(("dh", h))
    used_urls: set = set()
    from .variants import used_media                 # 🔀 biến thể: không dùng lại ảnh / video của các bản cùng nhóm
    v_urls, v_files = used_media(p)
    if v_urls or v_files:
        used |= v_urls
        used_urls |= v_urls
        for f in v_files:
            h = FACE.dhash(f)
            if h is not None:
                used.add(("dh", h))
        log(f"🔀 Biến thể: tránh {len(v_urls)} ảnh / video các bản cùng nhóm đã dùng")
    used_windows: dict = {}
    for s in scenes:
        for it in s.get("items", []):
            if it.get("kind") == "video" and (not only or s["id"] not in only):
                f = str(P.pdir(pid) / it["file"])
                used_windows.setdefault(f, []).append((it["start"], it["start"] + P.scene_est_sec(s)))
    todo = [s for s in scenes if not only or s["id"] in only]

    from .layouts import resolve as _resolve
    analysis = _resolve(p) == "analysis"
    if _resolve(p) == "dohyo":                    # ⚪ cảnh võ đài tool tự vẽ → không cần tìm ảnh / video
        from .dohyo import has_bout
        skip = [s for s in todo if has_bout(s)]
        if skip:
            log(f"⚪ {len(skip)} cảnh võ đài tool tự vẽ → không tìm ảnh/video cho các cảnh đó")
        todo = [s for s in todo if not has_bout(s)]
        if not todo:
            return

    def one(s, again=False):
        try:
            same = next((x for x in scenes if analysis and s.get("play") and x is not s and x.get("play") == s.get("play")
                         and (x.get("items") or [{}])[0].get("kind") == "video"), None)
            if same and s["kind"] == "video" and not again:
                # 🔍 cùng một pha bóng → dùng chung đoạn video (mỗi cảnh dừng ở một khoảnh khắc khác)
                s["items"] = [dict(same["items"][0])]
                s["candidates"] = list(same.get("candidates") or [])
                s["picked"] = False
                log(f"  {s['id']}: cùng pha bóng “{s['play']}” với {same['id']} → dùng chung đoạn video")
            elif s["kind"] == "video" and not again:
                try:
                    fill_video(pid, s, used_urls, used_windows, log, query=query, url=url, recent=recent)
                except Exception as e:  # noqa: BLE001
                    if url:
                        raise
                    log(f"  ⚠️ {e} → dùng ảnh thay thế")
                    fill_images(pid, s, used, log, recent=recent)
            else:
                fill_images(pid, s, used, log, query=query, recent=recent)
            s.pop("media_error", None)
        except Exception as e:  # noqa: BLE001
            if url:
                raise
            s["media_error"] = str(e)
            log(f"  ⚠️ {s['id']}: {e}")
        # lưu sau mỗi cảnh để giao diện thấy tiến độ
        P.update(pid, lambda pp, s=s: _replace_scene(pp, s))

    for i, s in enumerate(todo):
        log(f"Cảnh {s['id']} ({'video' if s['kind'] == 'video' else 'ảnh'}) {i + 1}/{len(todo)}",
            0.9 * i / len(todo))
        one(s)
    miss = [s for s in todo if P.needs_media(s)]
    if miss and not url:
        # 🔁 tìm lại các cảnh thiếu ảnh sau khi làm xong cảnh khác (nguồn bị chặn lúc nãy có thể đã mở lại)
        from .image_sources import wait_available
        from .config import load_settings as _ls
        st = _ls()
        wait_available(st.get("image_sources") or ["google", "bing", "duckduckgo", "yahoo", "naver", "news"], "", log)
        log(f"🔁 Tìm lại {len(miss)} cảnh còn thiếu ảnh: {', '.join(s['id'] for s in miss)}", 0.92)
        for s in miss:
            one(s, again=True)
        left = [s["id"] for s in todo if not s.get("items")]
        if left and not query:                       # 🤖 hết nguồn ảnh thật → AI tạo hình minh họa
            try:
                from .aigen import fill_missing
                left = fill_missing(pid, left, log)
            except Exception as e:  # noqa: BLE001
                log(f"  🤖 tạo hình AI lỗi: {str(e)[:120]}")
        if left:
            log(f"⚠️ Vẫn thiếu ảnh ở {len(left)} cảnh ({', '.join(left)}) – thêm ảnh tay ở bước Ảnh & video "
                "hoặc tìm lại sau ít phút.")
    if scenes and any(s is scenes[0] for s in todo) and not url and scenes[0].get("items"):
        try:   # 🎯 ảnh mở đầu: chuyện tiền → ghép tiền vào ảnh cầu thủ (Antigravity → Gemini → ghép tại chỗ)
            from .cover import money_cover
            money_cover(pid, log)
        except Exception as e:  # noqa: BLE001
            log(f"  🎯 ảnh mở đầu lỗi: {str(e)[:120]}")
    try:   # 🔍 dừng hình phân tích: AI xem ảnh chọn lúc dừng + chỗ vẽ
        from .analysis import locate
        locate(pid, log)
    except Exception as e:  # noqa: BLE001
        log(f"  🔍 tìm chỗ vẽ lỗi: {str(e)[:120]}")
    try:   # ⚡ kiểu sự cố: AI tìm chỗ khoanh (vòng tròn / mũi tên / ?) trên đúng khung hình vừa chọn
        from .marks import locate_marks
        locate_marks(pid, log)
    except Exception as e:  # noqa: BLE001
        log(f"  🎯 khoanh vùng lỗi: {str(e)[:120]}")


def fix_images(pid: str, log) -> dict:
    """🩺 Kiểm tra & sửa ảnh của video đã làm:
    - ảnh trùng (cùng 1 tấm, trong cảnh hoặc giữa các cảnh) → thay bằng ảnh ứng viên khác;
    - cảnh có người mà ảnh đầu không thấy mặt / mặt bị cắt mép → đưa ảnh thấy rõ mặt lên đầu;
    - không có ảnh thay / cảnh trống → tìm lại riêng cảnh đó.
    Cảnh bạn đã tự chọn ảnh (picked) thì giữ nguyên, chỉ báo. Cắt ảnh theo mặt tự áp dụng khi xuất lại video."""
    p = P.load(pid)
    base = P.pdir(pid)
    hist = is_history(p)
    scenes = p.get("scenes") or []
    seen: list[int] = []            # dấu vân tay ảnh đã dùng ở các cảnh trước
    research, fixed, kept = [], [], []

    def h_of(c):
        if "dh" not in c:
            h = FACE.dhash(base / c["file"])
            c["dh"] = h if h is not None else -1
        return c["dh"] if c["dh"] != -1 else None

    def dup(h, pool):
        return h is not None and any(FACE.same(h, x) for x in pool)

    def good_face(c):
        return bool(c.get("face")) and not c.get("cut")

    for i, s in enumerate(scenes):
        log(f"Kiểm tra cảnh {s['id']} ({i + 1}/{len(scenes)})", 0.6 * i / max(1, len(scenes)))
        items = s.get("items") or []
        if not items:
            research.append(s["id"])
            continue
        if items[0].get("kind") == "video":
            continue
        cands = [c for c in s.get("candidates") or [] if c.get("kind") == "image" and (base / c["file"]).exists()]
        for c in cands + items:
            if c.get("kind") == "image" and "face" not in c and (base / c["file"]).exists():
                c.update(FACE.focus(base / c["file"]))
        person = bool(names_of(s)) and not hist and p.get("sport") != "horse" and not s.get("split")
        keep, hs, ndup = [], [], 0
        for it in items:
            h = h_of(it) if it.get("kind") == "image" else None
            if dup(h, seen + hs):
                ndup += 1
                continue
            keep.append(it)
            if h is not None:
                hs.append(h)
        noface = person and bool(keep) and keep[0].get("kind") == "image" and not good_face(keep[0])
        if not ndup and not noface:
            seen += hs
            continue
        why = " · ".join(x for x in (f"{ndup} ảnh trùng" if ndup else "", "ảnh đầu không thấy rõ mặt" if noface else "") if x)
        if s.get("picked"):
            kept.append(s["id"])
            log(f"  {s['id']}: {why} – bạn đã tự chọn ảnh cảnh này nên giữ nguyên")
            seen += hs
            continue
        need = len(items)
        pool = [c for c in cands if not c.get("rejected") and c not in keep and c.get("role") != "object"]
        if person:
            pool.sort(key=lambda c: not good_face(c))
        for c in pool:
            if len(keep) >= need and (not person or any(good_face(x) for x in keep)):
                break
            h = h_of(c)
            if dup(h, seen + hs):
                continue
            keep.append(c)
            if h is not None:
                hs.append(h)
        if person:
            keep.sort(key=lambda c: not good_face(c))
        keep = keep[:need]
        if len(keep) < need or (person and keep and not good_face(keep[0])) or not keep:
            research.append(s["id"])
            log(f"  {s['id']}: {why} → không có ảnh thay phù hợp, tìm lại cảnh này")
        else:
            s["items"] = keep[:need]
            fixed.append(s["id"])
            log(f"  {s['id']}: {why} → đã thay bằng ảnh khác trong các ảnh ứng viên")
        seen += hs

    def save(pp):
        for s in scenes:
            for sc in pp["scenes"]:
                if sc["id"] == s["id"]:
                    sc["items"] = s.get("items", [])
                    sc["candidates"] = s.get("candidates", [])
    P.update(pid, save)
    if research:
        log(f"🔎 Tìm lại ảnh cho {len(research)} cảnh: {', '.join(research)}", 0.6)
        fill_all(pid, log, only=research)
    # 🤖 AI xem từng ảnh đang dùng → chỗ cần giữ khi cắt (người, cúp, ngựa, bảng tỉ số…) – không phải ảnh nào cũng có mặt người
    from . import vision as VIS
    nfocus = 0
    if VIS.provider() != "off":
        p2 = P.load(pid)
        todo = [(s, it) for s in p2.get("scenes") or [] for it in s.get("items") or []
                if it.get("kind") == "image" and not it.get("focus") and (base / it["file"]).exists()]
        if todo:
            log(f"🤖 {VIS.provider_name()} xem {len(todo)} ảnh để chọn chỗ cắt hợp lý…", 0.85)
            got = HL.ai_focus([base / it["file"] for _, it in todo], [P.scene_plain_text(s) for s, _ in todo],
                              base / "media")
            if got:
                boxes = {(s["id"], it["file"]): got[i] for i, (s, it) in enumerate(todo) if i in got}

                def put(pp):
                    for sc in pp["scenes"]:
                        for c in (sc.get("items") or []) + (sc.get("candidates") or []):
                            if (sc["id"], c.get("file")) in boxes:
                                c["focus"] = boxes[(sc["id"], c["file"])]
                P.update(pid, put)
                nfocus = len(boxes)
            else:
                log("  (AI không trả lời → cắt theo khuôn mặt / chỗ có người như trước)")
    left = [s["id"] for s in P.load(pid).get("scenes") or [] if P.needs_media(s)]
    msg = (f"🩺 Xong: sửa {len(fixed)} cảnh bằng ảnh có sẵn, tìm lại {len(research)} cảnh"
           + (f", giữ nguyên {len(kept)} cảnh bạn tự chọn ({', '.join(kept)})" if kept else "")
           + (f" · ⚠️ vẫn thiếu ảnh: {', '.join(left)}" if left else "")
           + (f", AI chọn chỗ cắt cho {nfocus} ảnh" if nfocus else "")
           + ("" if fixed or research or nfocus else " – không thấy ảnh nào cần sửa")
           + ". Ảnh được cắt theo chỗ AI chọn (không có thì theo khuôn mặt) khi xuất video.")
    log(msg, 1.0)
    return {"fixed": fixed, "research": research, "kept": kept, "left": left}


def _replace_scene(pp: dict, s: dict) -> None:
    for i, sc in enumerate(pp["scenes"]):
        if sc["id"] == s["id"]:
            sc["candidates"] = s.get("candidates", [])
            sc["items"] = s.get("items", [])
            sc["picked"] = bool(s.get("picked"))
            if "video_results" in s:
                sc["video_results"] = s["video_results"]
            if s.get("media_error"):
                sc["media_error"] = s["media_error"]      # lý do không tìm được ảnh (hiện ở cảnh / Tổng quan)
            else:
                sc.pop("media_error", None)


def save_upload(pid: str, sid: str, filename: str, data: bytes) -> dict:
    ext = Path(filename).suffix.lower()
    d = P.pdir(pid) / "media" / sid
    d.mkdir(parents=True, exist_ok=True)
    if ext in (".mp4", ".mov", ".webm", ".mkv", ".m4v"):
        f = P.pdir(pid) / "sources" / f"upload_{hashlib.md5(data).hexdigest()[:10]}{ext}"
        f.write_bytes(data)
        return {"kind": "video_source", "path": f}
    im = Image.open(io.BytesIO(data)).convert("RGB")
    f = d / f"u{hashlib.md5(data).hexdigest()[:8]}.jpg"
    im.save(f, "JPEG", quality=92)
    return {"kind": "image", "file": f"media/{sid}/{f.name}", "url": "upload"}

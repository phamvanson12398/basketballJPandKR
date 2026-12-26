"""⚡ Tin nóng giữa ngày: cứ vài tiếng quét tiêu đề báo (Google News, không tốn Claude) của các lĩnh vực trong
📰 Tự làm video từ báo → chuyện nào được NHIỀU báo cùng đưa trong vài giờ qua = tin nóng → Claude đọc bài, kiểm tra,
viết ý tưởng → tự tạo video theo đúng bài đó và cho vào hàng đợi tự chạy (giống autopilot buổi sáng).

Cài đặt (settings.json):
  news_hot        – bật / tắt
  news_hot_every  – quét mỗi bao nhiêu phút (60 / 120 / 180)
  news_hot_from / news_hot_to – chỉ quét trong khung giờ này
  news_hot_max    – tối đa bao nhiêu video tin nóng / ngày
  news_hot_min    – tối thiểu bao nhiêu báo khác nhau cùng đưa tin thì mới coi là nóng
Lĩnh vực: dùng danh sách news_auto_jobs (bỏ tích ⚡ ở lĩnh vực nào thì lĩnh vực đó không quét tin nóng).
"""
import datetime as _dt
import email.utils
import json
import re
import threading
import time
import traceback
import urllib.parse
import xml.etree.ElementTree as ET

from . import platforms as PF
from .config import LIBRARY, load_settings

STATE_FILE = LIBRARY / "hot_news.json"
_running = threading.Lock()
_stop = threading.Event()

# Google News: ngôn ngữ / nước
GN = {"ja": ("ja", "JP", "JP:ja"), "ko": ("ko", "KR", "KR:ko"), "en": ("en-US", "US", "US:en"),
      "en_gb": ("en-GB", "GB", "GB:en"), "fr": ("fr", "FR", "FR:fr"), "de": ("de", "DE", "DE:de")}

# từ khóa tìm tin theo lĩnh vực × ngôn ngữ (en dùng cho cả en_gb)
Q = {
    "baseball": {"ja": "プロ野球 OR 大谷 OR MLB", "ko": "프로야구 OR KBO OR MLB", "en": "MLB", "fr": "baseball MLB", "de": "Baseball MLB"},
    "basketball": {"ja": "NBA OR Bリーグ OR 八村", "ko": "농구 OR NBA OR KBL", "en": "NBA", "fr": "NBA", "de": "NBA"},
    "soccer": {"ja": "サッカー OR Jリーグ OR 日本代表", "ko": "축구 OR 손흥민 OR K리그", "en": "Premier League OR soccer transfer",
               "fr": "Ligue 1 OR football mercato", "de": "Bundesliga OR Fußball Transfer"},
    "sumo": {"ja": "大相撲 OR 力士 OR 横綱", "en": "sumo"},
    "idol": {"ja": "アイドル OR ジャニーズ OR 坂道"},
    "kpop": {"ja": "K-POP OR 韓国アイドル", "ko": "아이돌 OR 케이팝 OR 컴백", "en": "K-pop", "fr": "K-pop", "de": "K-Pop"},
    "owarai": {"ja": "お笑い芸人 OR 吉本"},
    "horse": {"ja": "競馬 OR 騎手", "en": "horse racing", "fr": "turf hippisme", "de": "Pferderennen"},
    "esports": {"ja": "eスポーツ", "ko": "e스포츠 OR 페이커", "en": "esports", "fr": "esport", "de": "E-Sport"},
    "boxing": {"ja": "ボクシング OR 井上尚弥 OR RIZIN OR ヘビー級", "ko": "복싱 OR UFC OR 헤비급", "en": "boxing OR UFC", "fr": "boxe OR UFC", "de": "Boxen OR UFC"},
    "golf": {"ja": "ゴルフ 選手", "ko": "골프 선수", "en": "golf PGA", "fr": "golf", "de": "Golf PGA"},
    "volleyball": {"ja": "バレーボール", "ko": "배구", "en": "volleyball", "fr": "volley-ball", "de": "Volleyball"},
    "figure": {"ja": "フィギュアスケート", "ko": "피겨스케이팅", "en": "figure skating", "fr": "patinage artistique", "de": "Eiskunstlauf"},
    "tabletennis": {"ja": "卓球", "ko": "탁구", "en": "table tennis", "fr": "tennis de table", "de": "Tischtennis"},
    "tennis": {"ja": "テニス 選手", "ko": "테니스", "en": "tennis ATP OR WTA", "fr": "tennis ATP", "de": "Tennis ATP"},
    "rugby": {"ja": "ラグビー", "en": "rugby", "fr": "rugby Top 14 OR XV de France", "de": "Rugby"},
    "ekiden": {"ja": "駅伝 OR 箱根駅伝"},
    "motorsport": {"ja": "F1 OR 角田", "en": "Formula 1", "fr": "Formule 1", "de": "Formel 1"},
    "tycoon": {"ja": "社長 年収 OR 富豪", "ko": "재벌 OR 회장", "en": "billionaire", "fr": "milliardaire", "de": "Milliardär"},
    "nfl": {"en": "NFL", "fr": "NFL", "de": "NFL", "ja": "NFL"},
    "cricket": {"en": "cricket", "ja": "クリケット"},
    "badminton": {"ja": "バドミントン", "ko": "배드민턴 OR 안세영", "en": "badminton BWF", "fr": "badminton", "de": "Badminton"},
    "archery": {"ja": "アーチェリー", "ko": "양궁", "en": "archery", "fr": "tir à l'arc", "de": "Bogenschießen"},
    "shorttrack": {"ja": "ショートトラック", "ko": "쇼트트랙", "en": "short track speed skating", "fr": "short-track", "de": "Shorttrack"},
    "cycling": {"fr": "cyclisme", "en": "cycling Tour de France", "de": "Radsport", "ja": "自転車ロードレース"},
    "train_car": {"ja": "鉄道 OR 新幹線 OR 新型車両"},
    "jp_tech": {"ja": "新技術 日本企業"},
    "prowres": {"ja": "プロレス OR 新日本プロレス OR レスラー", "ko": "프로레슬링", "en": "pro wrestling WWE", "fr": "catch WWE", "de": "Wrestling WWE"},
    "keirin": {"ja": "競輪 選手 OR ボートレーサー", "ko": "경륜 선수"},
    "shogi": {"ja": "将棋 棋士 OR 藤井聡太 OR 囲碁 棋士", "ko": "바둑 기사 OR 신진서 OR 이세돌"},
    "celeb": {"ja": "芸能人 下積み OR 俳優 告白 年収", "ko": "연예인 무명 시절 OR 배우 고백"},
    "trot": {"ko": "트로트 OR 임영웅 OR 송가인", "ja": "韓国 トロット 歌手"},
    "chaebol": {"ko": "재벌가 OR 그룹 회장 OR 재벌 3세", "ja": "韓国 財閥"},
    "lottery": {"ja": "宝くじ 当せん", "ko": "로또 당첨", "en": "lottery winner", "fr": "gagnant loto", "de": "Lottogewinner"},
}

# từ khiến tin "nóng" hơn (chuyển đội, tiền, giải nghệ, kỷ lục…)
HOT_WORDS = {
    "ja": ("速報", "電撃", "引退", "移籍", "契約", "年俸", "億", "結婚", "史上", "初", "記録", "復帰", "退団", "発表"),
    "ko": ("속보", "전격", "은퇴", "이적", "계약", "연봉", "억", "결혼", "최초", "기록", "복귀", "발표"),
    "en": ("breaking", "retire", "trade", "traded", "signs", "contract", "record", "first", "million", "billion", "returns", "announces"),
    "fr": ("officiel", "retraite", "transfert", "contrat", "record", "premier", "millions", "annonce", "signe"),
    "de": ("offiziell", "karriereende", "wechsel", "vertrag", "rekord", "erstmals", "millionen", "verkündet"),
}


# 📰 Thời sự: lĩnh vực đặc biệt "news" – đọc mục Tin hàng đầu của Google News nước đó (mọi chủ đề)
NEWS = "news"
REGION = {"ja": "jp", "ko": "kr", "de": "de", "en": "us", "en_gb": "gb", "fr": "fr"}


def query(lang: str, sport: str) -> str:
    if sport == NEWS:
        return "*"
    q = Q.get(sport) or {}
    return q.get(lang) or q.get("en" if lang == "en_gb" else lang) or ""


# ---------------------------------------------------------------- tiêu đề báo
def fetch(lang: str, sport: str, hours: int = 3) -> list[dict]:
    """Tiêu đề báo của lĩnh vực trong `hours` giờ qua (Google News RSS). Lỗi mạng → []."""
    import requests
    q = query(lang, sport)
    if not q:
        return []
    hl, gl, ceid = GN.get(lang, GN["ja"])
    if sport == NEWS:           # tin hàng đầu: mỗi mục kèm danh sách các báo cùng đưa tin
        url = f"https://news.google.com/rss?hl={hl}&gl={gl}&ceid={urllib.parse.quote(ceid)}"
        r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                                                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"})
        r.raise_for_status()
        return parse(r.content, hours, related=True)
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(f"{q} when:{max(1, int(hours))}h")
           + f"&hl={hl}&gl={gl}&ceid={urllib.parse.quote(ceid)}")
    r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                                              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"})
    r.raise_for_status()
    return parse(r.content, hours)


_REL = re.compile(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>(?:&nbsp;|\s)*<font[^>]*>(.*?)</font>', re.S)


def _related(desc: str) -> list[tuple[str, str, str]]:
    """Mô tả của 1 mục Tin hàng đầu: các bài cùng chuyện (link, tiêu đề, báo)."""
    import html
    return [(html.unescape(u), html.unescape(re.sub(r"<[^>]+>", "", t)).strip(), html.unescape(s).strip())
            for u, t, s in _REL.findall(html.unescape(desc or "") if "&lt;" in (desc or "") else (desc or ""))]


def parse(xml: bytes | str, hours: int = 3, now: float | None = None, related: bool = False) -> list[dict]:
    now = now or time.time()
    out = []
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        src_el = it.find("source")
        src = (src_el.text or "").strip() if src_el is not None and src_el.text else ""
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3].strip()
        elif " - " in title and not src:
            title, src = title.rsplit(" - ", 1)
        try:
            ts = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "").timestamp()
        except Exception:  # noqa: BLE001
            ts = now
        if now - ts > hours * 3600 + 600:
            continue
        if title:
            out.append({"title": title, "url": (it.findtext("link") or "").strip(), "source": src or "?", "ts": ts})
            if related:          # các báo khác cùng đưa chuyện này → cùng nhóm (đếm số báo = độ nóng)
                for u, t, s in _related(it.findtext("description") or ""):
                    if s and s != src and t:
                        out.append({"title": title, "alt": t, "url": u, "source": s, "ts": ts})
    return out


# ---------------------------------------------------------------- gom tin cùng 1 chuyện
def _norm(s: str) -> str:
    return re.sub(r"[\s　・、。,.!！?？「」『』（）()〔〕【】《》\-—:：|｜\"'“”‘’]+", "", (s or "").lower())


def _grams(s: str) -> set:
    s = _norm(s)
    return {s[i:i + 2] for i in range(max(1, len(s) - 1))}


def similar(a: str, b: str, th: float = 0.3) -> bool:
    ga, gb = _grams(a), _grams(b)
    if not ga or not gb:
        return False
    return len(ga & gb) / min(len(ga), len(gb)) >= th + 0.25 or len(ga & gb) / len(ga | gb) >= th


def cluster(items: list[dict], lang: str = "ja") -> list[dict]:
    """Gom tiêu đề cùng 1 chuyện → [{title, items, sources, heat}], nóng nhất trước."""
    groups: list[list[dict]] = []
    for it in sorted(items, key=lambda x: -x["ts"]):
        for g in groups:
            if any(similar(it["title"], o["title"]) for o in g[:6]):
                g.append(it)
                break
        else:
            groups.append([it])
    words = HOT_WORDS.get("en" if lang == "en_gb" else lang, ())
    out = []
    for g in groups:
        srcs = list(dict.fromkeys(x["source"] for x in g))
        bonus = 1 if any(w.lower() in x["title"].lower() for x in g for w in words) else 0
        out.append({"title": g[0]["title"], "items": g[:8], "sources": srcs, "n": len(srcs), "heat": len(srcs) + bonus,
                    "ts": max(x["ts"] for x in g)})
    out.sort(key=lambda c: (-c["heat"], -c["ts"]))
    return out


# ---------------------------------------------------------------- trạng thái
def state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"date": "", "made_today": 0, "last_check": 0, "status": "", "seen": [], "runs": []}


def _save(d: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    d["seen"] = (d.get("seen") or [])[-500:]
    d["runs"] = (d.get("runs") or [])[-40:]
    STATE_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _hm(s: str, default: str) -> tuple[int, int]:
    try:
        h, m = (str(s or default).split(":") + ["0"])[:2]
        return int(h), int(m)
    except ValueError:
        h, m = default.split(":")
        return int(h), int(m)


def check(now: _dt.datetime | None = None) -> bool:
    """Gọi mỗi phút: đến lượt quét (trong khung giờ, đủ giãn cách, chưa đủ số video hôm nay) → quét ở luồng nền."""
    s = load_settings()
    if not s.get("news_hot") or not (s.get("news_auto_jobs") or []):
        return False
    now = now or _dt.datetime.now()
    h1, m1 = _hm(s.get("news_hot_from"), "07:00")
    h2, m2 = _hm(s.get("news_hot_to"), "23:00")
    if not (h1 * 60 + m1 <= now.hour * 60 + now.minute <= h2 * 60 + m2):
        return False
    d = state()
    every = max(30, int(s.get("news_hot_every") or 120))
    if now.timestamp() - float(d.get("last_check") or 0) < every * 60:
        return False
    if d.get("date") == now.date().isoformat() and int(d.get("made_today") or 0) >= int(s.get("news_hot_max") or 3):
        return False
    if _running.locked():
        return False
    threading.Thread(target=run, daemon=True, name="hot-news").start()
    return True


# ---------------------------------------------------------------- Claude: đọc tin nóng → ý tưởng
HOT_PROMPT = """今日は{date}です。あなたは{country}のTikTok / YouTube Shorts チャンネルのリサーチャー兼プロデューサーです。
分野「{field}」で、ここ数時間に複数のメディアが一斉に報じているニュースがあります（下の見出し）。
これを**今すぐ**縦型ショート動画（60〜90秒）にする価値があるかを判断し、価値があれば企画を2本作ってください。

## 見出し（同じ出来事を報じた記事。リンクは Google ニュース経由）
{heads}

## 手順
1. WebSearch / WebFetch で、この出来事を報じた**元の記事**（媒体の公式ページ）を開いて読む。事実・発言・数字を確認する。
2. 判断: 視聴者（{people}）が「詳しく知りたい」と思う出来事か。試合結果だけ・小さな話題・事件事故の被害・政治対立・
   未確認の噂・誹謗中傷につながるものは worth=false。
3. worth=true なら、記事の出来事を中心に、背景（お金・家族・過去の記録・意外な裏話）で深くする企画を2本。
   タイトルは{lang_name}で、最初の15文字で気になるように。
{avoid}
## 出力（JSONのみ）
```json
{{"worth": true, "reason_vi": "Vì sao nên / không nên làm ngay (1 câu tiếng Việt)",
  "article": {{"title": "元記事の見出し", "title_vi": "Tiêu đề tiếng Việt", "source": "媒体名", "date": "YYYY-MM-DD",
               "url": "https://元記事のURL（Googleニュースのリンクではなく媒体のページ）", "summary": "要点（{lang_name}）", "summary_vi": "Tóm tắt (tiếng Việt)"}},
  "ideas": [{{"title": "{lang_name}のタイトル", "title_vi": "Tiêu đề tiếng Việt", "genre": "sports / biography / general / ranking / brand / history のどれか",
              "subject": "主役の正式名", "story_type": "zatsugaku か money", "ranking_n": null,
              "topic": "台本作成AIへのメモ（{lang_name}。記事の要点・数字・発言・切り口）", "angle_vi": "Góc khai thác (tiếng Việt)", "score": 8}}]}}
```
"""


NEWS_PROMPT = """今日は{date}、現在時刻は{now}です。あなたは{country}向けのTikTok / YouTube Shorts ニュースチャンネルのデスクです。
ここ数時間に{country}の複数のメディアが一斉に報じている出来事があります（下の見出し）。
これを**今すぐ**縦型ショートニュース（60〜90秒）にする価値があるかを判断し、価値があれば企画を1本作ってください。

## 見出し（同じ出来事を報じた記事。リンクは Google ニュース経由）
{heads}

## 手順
1. WebSearch / WebFetch で、この出来事を報じた**元の記事**（媒体の公式ページ）を開いて読み、**一番新しい続報**も確認する。
   日時（時刻まで）・場所・人数・金額・固有名詞は、複数の信頼できる報道機関で一致するものだけを使う。
2. 判断: {people}の多くが「今知りたい」と思う出来事か（社会・事件事故・災害・気象・経済・政治・国際・科学・芸能・スポーツの大きな出来事）。
   worth=false: 地域だけの小さな話題、未確認の噂・SNSの憶測だけ、個人を晒す・誹謗中傷につながるもの、宣伝・PR記事、
   同じ出来事をこのチャンネルが既に扱った（下の「既に作った動画」と同じ出来事）もの。
   政治の話題は中立に事実だけを伝えられるものに限る（一方の主張だけを広める企画にしない）。
3. worth=true なら企画を1本: 何が起きたか → 経緯 → 背景 → 影響・今後、のニュース形式。タイトルは{lang_name}で、
   事実を先に（煽り言葉・「衝撃」などは使わない）。亡くなった方がいる出来事は落ち着いた言葉で。
{avoid}
## 出力（JSONのみ）
```json
{{"worth": true, "reason_vi": "Vì sao nên / không nên làm ngay (1 câu tiếng Việt)",
  "article": {{"title": "元記事の見出し", "title_vi": "Tiêu đề tiếng Việt", "source": "媒体名", "date": "YYYY-MM-DD HH:MM",
               "url": "https://元記事のURL（Googleニュースのリンクではなく媒体のページ）", "summary": "要点（{lang_name}。最新の続報まで）", "summary_vi": "Tóm tắt (tiếng Việt)"}},
  "ideas": [{{"title": "{lang_name}のタイトル", "title_vi": "Tiêu đề tiếng Việt", "genre": "news", "subject": "出来事の名前",
              "topic": "台本作成AIへのメモ（{lang_name}。最新の事実・数字・発表の時刻・出典の媒体名、まだ確定していない点）",
              "angle_vi": "Góc khai thác (tiếng Việt)", "score": 8}}]}}
```
"""


def hot_ideas(lang: str, sport: str, cl: dict, platform: str = "tiktok") -> dict:
    from .claude_cli import ask, extract_json
    from .extras import _avoid_block, used_material, BASEBALL_NAT, BOXING_WORLD, GENRES, LG, NO_INCIDENT, nat_ok, no_incident
    from .script_gen import SPORTS, today_ja
    L = LG.get(lang)
    f = SPORTS.get(sport) or SPORTS["other"]
    heads = "\n".join(f"- {x['title']}（{x['source']}）{x['url']}" for x in cl["items"][:8])
    titles, subjects = used_material(platform)
    if sport == NEWS:
        heads = "\n".join(f"- {x.get('alt') or x['title']}（{x['source']}）{x['url']}" for x in cl["items"][:8])
        prompt = NEWS_PROMPT.format(date=today_ja(), now=_dt.datetime.now().strftime("%H:%M"), country=L["country"],
                                    people=L["people"], lang_name=L["name"], heads=heads, avoid=_avoid_block(titles, subjects, platform, lang))
    else:
        prompt = HOT_PROMPT.format(date=today_ja(), country=L["country"], people=L["people"], lang_name=L["name"],
                                   field=f"{f.get('ja') or sport}（{f.get('vi', '')}）", heads=heads, avoid=_avoid_block(titles, subjects, platform, lang))
    from . import western as W
    if sport == "baseball" and lang in BASEBALL_NAT:
        prompt += BASEBALL_NAT[lang] + "- 見出しの出来事の主役がこの条件に合わない時は worth=false。\n"
    if sport == "boxing":
        prompt += BOXING_WORLD.get(lang, "")
    prompt += W.addon(lang) + NO_INCIDENT        # ⚡ không gợi ý sự cố trên sân
    data = extract_json(ask(PF.idea_prompt(prompt, platform), tools=["WebSearch", "WebFetch"], timeout=900))
    if not isinstance(data, dict):
        return {"worth": False, "reason_vi": "Claude không trả lời đúng dạng"}
    for x in data.get("ideas") or []:
        if isinstance(x, dict) and sport == NEWS:
            x["genre"] = "news"
        elif isinstance(x, dict) and x.get("genre") not in GENRES:
            x["genre"] = "general"
    data["ideas"] = [x for x in data.get("ideas") or [] if isinstance(x, dict) and x.get("title")
                     and (sport != "baseball" or nat_ok(x, lang)) and no_incident(x)]
    return data


# ---------------------------------------------------------------- 1 lượt quét
def run(force: bool = False) -> dict:
    if not _running.acquire(blocking=False):
        return state()
    from . import jobs as _jobs
    from . import news_auto
    _stop.clear()
    _jobs.bind("__hot_news__")
    d = state()
    try:
        s = load_settings()
        today = _dt.date.today().isoformat()
        if d.get("date") != today:
            d.update(date=today, made_today=0)
        d.update(last_check=time.time(), status="running")
        _save(d)
        hours = max(2, round(max(30, int(s.get("news_hot_every") or 120)) / 60) + 1)
        min_src = max(2, int(s.get("news_hot_min") or 3))
        left = max(0, int(s.get("news_hot_max") or 3) - int(d.get("made_today") or 0))
        seen = [(x.get("t", ""), PF.of(x)) for x in d.get("seen") or []]
        cands = []
        for job in s.get("news_auto_jobs") or []:
            if job.get("hot") is False or _stop.is_set():
                continue
            lang, sp = job.get("lang") or "ja", job.get("sport") or "other"
            try:
                cls = cluster(fetch(lang, sp, hours), lang)
            except Exception as e:  # noqa: BLE001
                d["runs"].append({"at": time.time(), "lang": lang, "sport": sp, "error": f"không đọc được tin: {str(e)[:120]}"})
                continue
            for c in cls:
                if c["heat"] < min_src:
                    break
                if any(similar(c["title"], t) for t, pf in seen if pf == PF.of(job)):
                    continue
                cands.append((c, job))
                break                    # mỗi lĩnh vực lấy chuyện nóng nhất chưa làm
        cands.sort(key=lambda t: -t[0]["heat"])
        if not cands:
            d["runs"].append({"at": time.time(), "note": f"Không có tin nào được ≥ {min_src} báo cùng đưa trong {hours} giờ qua."})
        for c, job in cands[:min(2, left)]:
            if _stop.is_set():
                break
            lang, sp = job.get("lang") or "ja", job.get("sport") or "other"
            r = {"at": time.time(), "lang": lang, "sport": sp, "title": c["title"], "n": c["n"], "sources": c["sources"][:6], "platform": PF.of(job)}
            d["seen"].append({"t": c["title"], "at": time.time(), "platform": PF.of(job)})
            d["seen"].extend({"t": x["title"], "at": time.time(), "platform": PF.of(job)} for x in c["items"][1:4])
            try:
                res = hot_ideas(lang, sp, c, PF.of(job))
                art = res.get("article") or {}
                if not res.get("worth") or not res.get("ideas"):
                    r["skip"] = res.get("reason_vi") or "Claude thấy tin này không đáng làm video"
                elif not str(art.get("url", "")).startswith("http"):
                    r["skip"] = "Không tìm được bài báo gốc"
                elif _norm_url(news_auto.ukey(art["url"], job)) in {_norm_url(u) for u in news_auto.state().get("used_urls") or []}:
                    r["skip"] = "Bài này đã làm video rồi"
                else:
                    idea = max(res["ideas"], key=lambda i: float(i.get("score") or 0))
                    p = news_auto._create(dict(job, count=1, news_days=0.25), art, idea)
                    r["made"] = {"id": p["id"], "title": p.get("title", ""), "url": art.get("url", ""), "source": art.get("source", "")}
                    d["made_today"] = int(d.get("made_today") or 0) + 1
                    _mark_used(news_auto.ukey(art["url"], job))
            except _jobs.Cancelled:
                raise
            except Exception as e:  # noqa: BLE001
                if not _stop.is_set():
                    traceback.print_exc()
                r["error"] = "⏹ Đã dừng tất cả" if _stop.is_set() else str(e)[:300]
            d["runs"].append(r)
            _save(d)
        d["status"] = "stopped" if _stop.is_set() else "done"
    except _jobs.Cancelled:
        d["status"] = "stopped"
    finally:
        _save(d)
        _jobs.unbind()
        _running.release()
    return d


def _norm_url(u: str) -> str:
    return (u or "").split("#")[0].split("?")[0].rstrip("/").lower()


def _mark_used(url: str) -> None:
    """Ghi bài vào danh sách đã làm của 📰 autopilot buổi sáng (để sáng mai không làm lại)."""
    from . import news_auto
    for _ in range(60):                 # autopilot buổi sáng đang chạy → đợi nó ghi xong (tối đa 1 phút) rồi mới ghi
        if not news_auto._running.locked():
            break
        time.sleep(1)
    d = news_auto.state()
    d.setdefault("used_urls", []).append(url)
    news_auto._save(d)

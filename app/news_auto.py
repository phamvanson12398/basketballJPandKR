"""📰 Tự làm video từ bài báo mới nhất mỗi sáng.

Cài đặt (⚙ lưu trong settings.json):
  news_auto       – bật / tắt
  news_auto_time  – giờ chạy (mặc định 06:30; mở tool muộn hơn thì chạy ngay khi mở)
  news_auto_jobs  – danh sách: {sport, lang, count (số video / ngày), mode (review | full), preset (tên mẫu kênh), days, duration?, video_pct?, platform?}

Mỗi việc: Claude quét bài báo mới nhất của lĩnh vực đó (giống 📰 Ý tưởng từ bài báo) → mỗi bài lấy ý tưởng điểm cao nhất →
tạo video viết theo đúng bài báo → cho vào hàng đợi tự chạy (dừng ở duyệt content, hoặc chạy thẳng ra video).
Bài báo đã làm rồi (theo link) không làm lại.
"""
import datetime as _dt
import json
import threading
import time
import traceback

from . import platforms as PF
from .config import LIBRARY, load_settings

STATE_FILE = LIBRARY / "news_auto.json"
_running = threading.Lock()
_stop = threading.Event()        # ⏹ Dừng tất cả → không tạo thêm video nào trong lượt đang chạy


def state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"date": "", "status": "", "runs": [], "used_urls": []}


def _save(d: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    d["used_urls"] = (d.get("used_urls") or [])[-800:]
    STATE_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def _norm_url(u: str) -> str:
    return (u or "").split("#")[0].split("?")[0].rstrip("/").lower()


def ukey(url: str, job: dict | None) -> str:
    """Bài báo đã làm được ghi riêng từng nền tảng: đã làm cho TikTok vẫn làm được cho 📘 Facebook."""
    return ("fb:" if PF.is_fb(job) else "") + (url or "")


def check(now=None) -> bool:
    """Đến giờ mà hôm nay chưa chạy → chạy (gọi mỗi phút từ vòng lặp tự chạy)."""
    s = load_settings()
    jobs = s.get("news_auto_jobs") or []
    if not s.get("news_auto") or not jobs:
        return False
    now = now or _dt.datetime.now()
    hh, mm = (str(s.get("news_auto_time") or "06:30").split(":") + ["0"])[:2]
    try:
        due = now.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
    except ValueError:
        due = now.replace(hour=6, minute=30, second=0, microsecond=0)
    if now < due or state().get("date") == now.date().isoformat() or _running.locked():
        return False
    threading.Thread(target=run, args=(jobs,), daemon=True, name="news-auto").start()
    return True


def _pick(articles: list[dict], used: set, count: int, job: dict | None = None) -> list[tuple[dict, dict]]:
    """Mỗi bài báo chưa làm → ý tưởng điểm cao nhất; xếp theo điểm, lấy `count` bài."""
    best = []
    for a in articles:
        if _norm_url(ukey(a.get("url"), job)) in used or not a.get("ideas"):
            continue
        x = max(a["ideas"], key=lambda i: float(i.get("score") or 0))
        best.append((a, x))
    best.sort(key=lambda t: -float(t[1].get("score") or 0))
    return best[:count]


def news_articles(lang: str) -> list[dict]:
    """📰 Thời sự buổi sáng: tin nổi bật 24 giờ qua của nước đó → dạng bài báo + 1 ý tưởng (thể loại Tin tức)."""
    from .hot_news import REGION
    from .script_gen import suggest_news
    out = []
    for x in suggest_news(REGION.get(lang, "world"), 1, "all", lang=lang):
        if not str(x.get("url", "")).startswith("http"):
            continue
        art = {"title": x.get("headline", ""), "title_vi": x.get("headline_vi", ""), "source": x.get("source", ""),
               "date": x.get("date", ""), "url": x["url"], "summary": "", "summary_vi": x.get("summary_vi", "")}
        art["ideas"] = [{"title": x.get("headline", ""), "genre": "news", "score": x.get("score") or 5,
                         "topic": f"{x.get('headline', '')}（{x.get('source', '')} {x.get('date', '')}）"}]
        out.append(art)
    return out


def _create(job: dict, art: dict, idea: dict) -> dict:
    from . import pipeline
    from .main import create_project
    preset = next((x for x in pipeline.presets() if x.get("name") == job.get("preset")), {}) if job.get("preset") else {}
    data = {k: v for k, v in preset.items() if k != "name"}
    if PF.of(preset) != PF.of(job):                     # mẫu lưu từ nền tảng kia → không lấy thời lượng của nó
        data.pop("duration", None)
    data["platform"] = PF.of(job)
    a = {k: art.get(k, "") for k in ("title", "title_vi", "source", "date", "url", "summary", "summary_vi")}
    if job.get("sport") == "news":       # 📰 Thời sự: video thể loại Tin tức của đúng nước đó (⚡ tin nóng: khung 6 giờ, buổi sáng: 24 giờ)
        from .hot_news import REGION
        lg = job.get("lang") or "ja"
        idea = dict(idea, genre="news")
        data["news"] = {"region": REGION.get(lg, "world"), "category": "all", "days": float(job.get("news_days") or 1), "count": 1}
    data.update(title=idea.get("title", ""), topic=idea.get("topic", ""), genre=idea.get("genre") or "sports",
                sport="other" if job.get("sport") == "news" else (job.get("sport") or "other"), lang=job.get("lang") or "ja", article=a,
                story_type=idea.get("story_type") or "auto", auto=job.get("mode") if job.get("mode") in ("review", "full") else "review")
    if idea.get("genre") == "ranking" and idea.get("ranking_n"):
        data["ranking_n"] = idea["ranking_n"]
    if job.get("voice"):
        data["voice_name"] = job["voice"]
    if job.get("duration"):                             # ⏱️ thời lượng chọn riêng cho lĩnh vực này (thắng mẫu kênh)
        data["duration"] = max(10, min(600, int(job["duration"])))
    if job.get("video_pct") not in (None, ""):          # 🖼️ tỉ lệ ảnh/video chọn riêng cho lĩnh vực này (thắng mẫu kênh)
        data["video_pct"] = max(0, min(100, int(job["video_pct"])))
        data["ratio_locked"] = True                    # bạn đã chọn tỉ lệ → giữ đúng, kể cả ý tưởng kiểu lịch sử
    return create_project(data)


def run(jobs: list[dict]) -> dict:
    if not _running.acquire(blocking=False):
        return state()
    _stop.clear()
    from . import jobs as _jobs
    _jobs.bind("__news_auto__")
    try:
        from .extras import article_ideas
        from .script_gen import SPORTS
        d = state()
        d.update(date=_dt.date.today().isoformat(), status="running", started=time.time(), runs=[])
        _save(d)
        used = {_norm_url(u) for u in d.get("used_urls") or []}
        for job in jobs:
            if _stop.is_set():
                break
            count = max(1, min(5, int(job.get("count") or 1)))
            sp = job.get("sport") or "other"
            r = {"label": job.get("label") or f"{(SPORTS.get(sp) or {}).get('vi', sp)}", "lang": job.get("lang") or "ja",
                 "sport": sp, "platform": PF.of(job), "made": [], "error": ""}
            try:
                if sp == "news":       # 📰 Thời sự: quét tin hàng đầu 24 giờ qua của nước đó
                    res = {"articles": news_articles(r["lang"])}
                else:
                    res = article_ideas(r["lang"], sp, int(job.get("days") or 1), n_articles=min(12, count + 3),
                                        audience=job.get("audience") or "all", platform=PF.of(job))
                picks = _pick(res.get("articles") or [], used, count, job)
                if not picks:
                    r["error"] = "Không có bài báo mới (hoặc bài mới đều đã làm rồi)."
                for art, idea in picks:
                    if _stop.is_set():
                        r["error"] = "⏹ Đã dừng tất cả"
                        break
                    try:
                        p = _create(job, art, idea)
                        r["made"].append({"id": p["id"], "title": p.get("title", ""), "url": art.get("url", ""),
                                          "source": art.get("source", "")})
                        used.add(_norm_url(ukey(art.get("url"), job)))
                        d.setdefault("used_urls", []).append(ukey(art.get("url", ""), job))
                    except Exception as e:  # noqa: BLE001
                        r["error"] = f"tạo video lỗi: {str(e)[:200]}"
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                r["error"] = str(e)[:300]
            d["runs"].append(r)
            _save(d)
        d.update(status="stopped" if _stop.is_set() else "done", finished=time.time())
        _save(d)
        return d
    except _jobs.Cancelled:
        d.update(status="stopped", finished=time.time())
        _save(d)
        return d
    finally:
        _jobs.unbind()
        _running.release()

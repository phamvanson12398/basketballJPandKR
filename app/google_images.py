"""Tìm ảnh trên Google Images bằng trình duyệt chạy ẩn (Playwright).

Từ 2025 Google bắt trang tìm kiếm phải chạy JavaScript → không đọc thẳng bằng requests được.
Tool mở Chrome ẩn (không thấy cửa sổ), vào Google Images giống người dùng thật, rồi lấy link ẢNH GỐC
từ dữ liệu trong trang. Không cần khóa API.

Trình duyệt dùng theo thứ tự: Chromium của Playwright (install.bat cài) → Microsoft Edge → Google Chrome
(Windows nào cũng có Edge nên vẫn chạy được kể cả khi chưa cài Chromium).
"""
import json
import queue
import re
import threading
import urllib.parse

from .config import ROOT

PROFILE = ROOT / "library" / "google_profile"     # giữ cookie như người dùng thật → ít bị hỏi "robot"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")
SEARCH_URL = "https://www.google.{tld}/search?q={q}&udm=2&tbm=isch&hl={hl}&gl={gl}&tbs={tbs}"
EXECUTABLE = None                 # (thử nghiệm) đường dẫn Chromium riêng

_TUPLE = re.compile(r'\["(https?://(?:[^"\\]|\\.)+?)",(\d+),(\d+)\]')
_META = re.compile(r'"2003":\[null,"(?:[^"\\]|\\.)*","((?:[^"\\]|\\.)+)","((?:[^"\\]|\\.)*)"')


def _unescape(s: str) -> str:
    try:
        return json.loads(f'"{s}"')
    except Exception:  # noqa: BLE001
        return s.encode().decode("unicode_escape", errors="ignore")


def parse(html: str) -> list[dict]:
    """Lấy (ảnh gốc, kích thước, trang nguồn, tiêu đề) từ dữ liệu JS trong trang Google Images."""
    hits = [m for m in _TUPLE.finditer(html)
            if not re.search(r"(gstatic\.com|google\.com|googleusercontent\.com/[a-z]+/)", m.group(1))]
    out, seen = [], set()
    for i, m in enumerate(hits):
        url = _unescape(m.group(1))
        if url in seen or not re.match(r"https?://", url):
            continue
        seen.add(url)
        # thông tin trang nguồn nằm ngay sau ảnh, trước kết quả tiếp theo
        end = hits[i + 1].start() if i + 1 < len(hits) else m.end() + 4000
        meta = _META.search(html, m.end(), min(end, m.end() + 4000))
        out.append({"url": url, "h": int(m.group(2)), "w": int(m.group(3)),
                    "page": _unescape(meta.group(1)) if meta else "",
                    "title": _unescape(meta.group(2)) if meta else "", "src": "google"})
    return out


OFFSCREEN = ["--window-position=-32000,-32000", "--window-size=1366,900"]
CAPTCHA_WAIT_SEC = 180
IDLE_CLOSE_SEC = 20 * 60          # không tìm gì 20 phút → đóng Chrome (cookie đã lưu lại)
COOKIES = PROFILE.parent / "google_cookies.json"


MODE = {"headless": False}


def _launch(p):
    """Ưu tiên Chrome / Edge THẬT trên máy, chạy cửa sổ bình thường nhưng đặt ngoài màn hình
    (Google ít nghi "robot" hơn nhiều so với headless). Máy không có màn hình (server) → headless."""
    args = ["--disable-blink-features=AutomationControlled", "--lang=ja-JP", "--no-first-run",
            "--no-default-browser-check"] + OFFSCREEN
    PROFILE.mkdir(parents=True, exist_ok=True)
    errors = []
    opts = ([{"executable_path": EXECUTABLE}] if EXECUTABLE else []) + [{"channel": "chrome"}, {"channel": "msedge"}, {}]
    for headless in (False, True):
        for opt in opts:
            try:
                ctx = p.chromium.launch_persistent_context(
                    str(PROFILE), headless=headless, args=args, locale="ja-JP", no_viewport=not headless,
                    ignore_default_args=["--enable-automation"],
                    **({"user_agent": UA} if headless else {}), **opt)
                _load_cookies(ctx)
                MODE["headless"] = headless
                return ctx
            except Exception as e:  # noqa: BLE001
                errors.append(str(e).splitlines()[0][:100])
    raise RuntimeError("chưa có trình duyệt cho Google – chạy lại install.bat (" + " | ".join(errors[:3]) + ")")


# ---- giữ "giấy thông hành" của Google (cookie sau khi xác minh) qua các lần mở Chrome
def _save_cookies(ctx) -> None:
    try:
        ck = [c for c in ctx.cookies() if "google" in c.get("domain", "")]
        COOKIES.write_text(json.dumps(ck, ensure_ascii=False), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def _load_cookies(ctx) -> None:
    try:
        if COOKIES.exists():
            ctx.add_cookies(json.loads(COOKIES.read_text(encoding="utf-8")))
    except Exception:  # noqa: BLE001
        pass


def _show(page, visible: bool) -> None:
    """Kéo cửa sổ Chrome vào giữa màn hình (để bạn xác minh) hoặc đẩy ra ngoài màn hình."""
    try:
        cdp = page.context.new_cdp_session(page)
        wid = cdp.send("Browser.getWindowForTarget")["windowId"]
        cdp.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
        b = {"left": 120, "top": 60, "width": 1100, "height": 850} if visible else {"left": -32000, "top": -32000}
        cdp.send("Browser.setWindowBounds", {"windowId": wid, "bounds": b})
        if visible:
            page.bring_to_front()
    except Exception:  # noqa: BLE001
        pass


def _is_captcha(page) -> bool:
    try:
        html = page.content()
    except Exception:  # noqa: BLE001
        return False
    return ("/sorry/" in page.url or "unusual traffic" in html or "通常と異なるトラフィック" in html
            or "비정상적인 트래픽" in html or 'id="captcha-form"' in html)


def _wait_human(page, log, why: str) -> bool:
    """Hiện cửa sổ cho bạn tích “Tôi không phải robot”, chờ tối đa CAPTCHA_WAIT_SEC. True = đã qua."""
    if log:
        log(f"    🤖 {why} → cửa sổ Chrome đã hiện lên: bạn tích ô xác minh giúp "
            f"(tool chờ tối đa {CAPTCHA_WAIT_SEC // 60} phút rồi tự tìm tiếp)")
    _show(page, True)
    waited = 0
    while _is_captcha(page) and waited < CAPTCHA_WAIT_SEC:
        page.wait_for_timeout(2000)
        waited += 2
    ok = not _is_captcha(page)
    if ok:
        page.wait_for_timeout(1500)
        if log:
            log("    ✅ Đã xác minh Google – tìm tiếp")
    _show(page, False)
    return ok


# ---- đăng nhập tài khoản Google (khi Google bắt đăng nhập mới cho tìm, hoặc để ít bị hỏi "robot" hơn)
LOGIN_WAIT_SEC = 6 * 60
LOGIN_URL = "https://accounts.google.com/ServiceLogin?hl={hl}&continue={cont}"


def _is_login(page) -> bool:
    return "accounts.google.com" in (page.url or "")


def _logged_in(ctx) -> bool:
    try:
        return any(c.get("name") in ("SID", "__Secure-1PSID") and "google" in c.get("domain", "") for c in ctx.cookies())
    except Exception:  # noqa: BLE001
        return False


def logged_in() -> bool:
    """Đã có cookie đăng nhập Google đã lưu chưa (không cần mở Chrome)."""
    try:
        return any(c.get("name") in ("SID", "__Secure-1PSID") for c in json.loads(COOKIES.read_text(encoding="utf-8")))
    except Exception:  # noqa: BLE001
        return False


def _wait_login(page, log, back_url: str = "") -> bool:
    """Hiện cửa sổ Chrome ở trang đăng nhập, chờ bạn đăng nhập xong (tối đa LOGIN_WAIT_SEC). True = đã đăng nhập."""
    if log:
        log(f"    🔑 Google yêu cầu đăng nhập → cửa sổ Chrome đã hiện lên: bạn đăng nhập tài khoản Google giúp "
            f"(tool chờ tối đa {LOGIN_WAIT_SEC // 60} phút rồi tự tìm tiếp)")
    _show(page, True)
    waited = 0
    while waited < LOGIN_WAIT_SEC:
        if _logged_in(page.context) and not _is_login(page):
            break
        page.wait_for_timeout(2000)
        waited += 2
    ok = _logged_in(page.context)
    _save_cookies(page.context)
    if ok:
        if log:
            log("    ✅ Đã đăng nhập Google – tìm tiếp")
        if back_url:
            page.goto(back_url, wait_until="domcontentloaded", timeout=30000)
        else:
            page.wait_for_timeout(1500)
    _show(page, False)
    return ok


def _login_on(page):
    page.goto(LOGIN_URL.format(hl="ja", cont=urllib.parse.quote("https://www.google.co.jp/imghp?hl=ja")),
              wait_until="domcontentloaded", timeout=30000)
    if _logged_in(page.context) and not _is_login(page):
        _show(page, True)              # đã đăng nhập sẵn → hiện 3 giây cho bạn thấy rồi ẩn
        page.wait_for_timeout(3000)
        _show(page, False)
        return "ok"
    return "ok" if _wait_login(page, None) else "chưa đăng nhập"


def open_for_login() -> str:
    """Nút 🔑 Đăng nhập Google: đăng nhập NGAY TRÊN cửa sổ Chrome mà tool dùng để tìm ảnh (cookie được lưu lại)."""
    try:
        return BROWSER.call(_login_on, timeout=LOGIN_WAIT_SEC + 120)
    except Exception:  # noqa: BLE001
        return "lỗi"


# ---- cookie YouTube cho yt-dlp (YouTube hay bắt "Sign in to confirm you're not a bot" khi tải video)
YT_COOKIES = PROFILE.parent / "youtube_cookies.txt"
YT_SIGNIN = ("https://accounts.google.com/ServiceLogin?service=youtube&passive=true&continue="
             + urllib.parse.quote("https://www.youtube.com/signin?action_handle_signin=true&app=desktop&next=%2F", safe=""))


def _netscape(cookies: list[dict]) -> str:
    lines = ["# Netscape HTTP Cookie File", "# tạo bởi Shorts Maker từ cửa sổ Chrome của tool", ""]
    for c in cookies:
        dom = c.get("domain", "")
        exp = int(c.get("expires") or 0)
        lines.append("\t".join([dom, "TRUE" if dom.startswith(".") else "FALSE", c.get("path", "/"),
                                "TRUE" if c.get("secure") else "FALSE", str(max(exp, 0)), c["name"], c.get("value", "")]))
    return "\n".join(lines) + "\n"


def _export_yt_on(page):
    # tài khoản Google đã đăng nhập → đi qua trang đăng nhập YouTube (không cần gõ mật khẩu) để có cookie của youtube.com
    page.goto(YT_SIGNIN, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_timeout(2500)
    if "youtube.com" not in page.url:
        page.goto("https://www.youtube.com/", wait_until="domcontentloaded", timeout=40000)
        page.wait_for_timeout(2000)
    ck = [c for c in page.context.cookies() if any(d in c.get("domain", "") for d in ("youtube.com", "google.com"))]
    if not any(c.get("name") in ("SID", "__Secure-1PSID", "__Secure-3PSID") and "youtube" in c.get("domain", "")
               for c in ck):
        return ""
    YT_COOKIES.write_text(_netscape(ck), encoding="utf-8")
    return str(YT_COOKIES)


def youtube_cookie_file(refresh: bool = False) -> str:
    """Đường dẫn file cookie YouTube cho yt-dlp ("" nếu chưa đăng nhập Google trong tool).
    File được làm mới khi cũ hơn 12 giờ hoặc khi yt-dlp vừa bị YouTube hỏi "not a bot"."""
    import time
    if YT_COOKIES.exists() and not refresh and time.time() - YT_COOKIES.stat().st_mtime < 12 * 3600:
        return str(YT_COOKIES)
    if not logged_in():
        return str(YT_COOKIES) if YT_COOKIES.exists() else ""
    try:
        return BROWSER.call(_export_yt_on, timeout=120) or ""
    except Exception:  # noqa: BLE001
        return str(YT_COOKIES) if YT_COOKIES.exists() else ""


# ---- bắt link video của trang (Naver TV…): mở trang như người xem, cho video phát, ghi lại file video trình phát tải
_MEDIA_RE = re.compile(r"\.(m3u8|mpd|mp4)(\?|$)", re.I)
_AD_RE = re.compile(r"(^|[./_-])(ad|ads|adv|veta|doubleclick|imasdk|preroll|advert)([./_-]|$)", re.I)


def _find_vid_key(obj, depth: int = 0):
    """Tìm cặp (videoId, inKey) trong dữ liệu JSON của Naver (không phụ thuộc cấu trúc cụ thể)."""
    if depth > 8:
        return None, None
    if isinstance(obj, dict):
        vid, key = obj.get("videoId"), obj.get("inKey")
        if isinstance(vid, str) and isinstance(key, str) and vid and key:
            return vid, key
        vid_only = vid if isinstance(vid, str) and len(vid or "") > 10 else None
        key_only = key if isinstance(key, str) and key else None
        for v in obj.values():
            a, b = _find_vid_key(v, depth + 1)
            vid_only, key_only = vid_only or a, key_only or b
            if vid_only and key_only:
                return vid_only, key_only
        return vid_only, key_only
    if isinstance(obj, list):
        vid_only = key_only = None
        for v in obj:
            a, b = _find_vid_key(v, depth + 1)
            vid_only, key_only = vid_only or a, key_only or b
        return vid_only, key_only
    return None, None


def _find_sources(obj, depth: int = 0) -> list[str]:
    """Mọi link video (mp4 / m3u8) nằm trong dữ liệu JSON."""
    out = []
    if depth > 8:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and v.startswith("http") and re.search(r"\.(mp4|m3u8)(\?|$)", v):
                out.append(v)
            else:
                out += _find_sources(v, depth + 1)
    elif isinstance(obj, list):
        for v in obj:
            out += _find_sources(v, depth + 1)
    return out


def _sniff_on(page, url: str, wait_sec: int = 25) -> list[dict]:
    found: list[dict] = []
    json_resps = []      # dữ liệu JSON của Naver (play-info, vod/play…) – đọc sau, không đọc trong lúc trang đang chạy

    def on_resp(r):
        try:
            u = r.url
            ct = (r.headers.get("content-type") or "").lower()
            if "json" in ct and "naver" in u.split("?")[0]:
                json_resps.append(r)
                return
            if u.startswith("blob:") or _AD_RE.search(u.split("?")[0]):
                return
            kind = ("hls" if ("mpegurl" in ct or ".m3u8" in u.lower()) else
                    "dash" if ("dash+xml" in ct or ".mpd" in u.lower()) else
                    "mp4" if ("video/mp4" in ct or _MEDIA_RE.search(u) and ".mp4" in u.lower()) else "")
            if kind and r.status < 400 and u not in {f["url"] for f in found}:
                found.append({"url": u, "kind": kind, "size": int(r.headers.get("content-length") or 0)})
        except Exception:  # noqa: BLE001
            pass

    page.on("response", on_resp)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=40000)
        for i in range(wait_sec):
            try:   # bấm phát (tắt tiếng) – trình phát chỉ tải video khi đang phát
                page.evaluate("() => { for (const v of document.querySelectorAll('video')) { v.muted = true;"
                              " const p = v.play(); if (p) p.catch(() => {}); } }")
                if i in (2, 6):
                    for sel in ("button[class*='play']", "[aria-label*='재생']", "[aria-label*='Play']",
                                ".pzp-playback-switch", ".u_rmc_play"):
                        loc = page.locator(sel)
                        if loc.count():
                            loc.first.click(timeout=800)
                            break
            except Exception:  # noqa: BLE001
                pass
            if any(f["kind"] in ("hls", "dash") for f in found) and i >= 3:
                break
            if i >= 4 and any("play-info" in r.url or "vod/play" in r.url for r in json_resps):
                break     # đã có dữ liệu để tự lấy link video – khỏi chờ video phát
            page.wait_for_timeout(1000)
        for r in json_resps:      # trang đã tự gọi API (đúng chữ ký) → lấy videoId + inKey / link video từ kết quả
            try:
                data = r.json()
            except Exception:  # noqa: BLE001
                continue
            vid, key = _find_vid_key(data)
            if vid and key and not any(f.get("vid") == vid for f in found):
                found.append({"url": "", "kind": "naver_vod", "vid": vid, "key": key, "size": 0})
            for src in _find_sources(data):
                if src not in {f["url"] for f in found} and not _AD_RE.search(src.split("?")[0]):
                    found.append({"url": src, "kind": "hls" if ".m3u8" in src else "mp4", "size": 0})
        try:       # video phát thẳng bằng link http (không phải blob:)
            src = page.evaluate("() => { const v = document.querySelector('video'); return v ? v.currentSrc : '' }")
            if src and src.startswith("http") and src not in {f["url"] for f in found}:
                found.append({"url": src, "kind": "hls" if ".m3u8" in src else "mp4", "size": 0})
        except Exception:  # noqa: BLE001
            pass
    finally:
        page.remove_listener("response", on_resp)
        try:
            page.goto("about:blank")
        except Exception:  # noqa: BLE001
            pass
    # HLS / DASH (danh sách chính) trước, rồi mp4 lớn nhất (mp4 nhỏ thường là quảng cáo / ảnh động)
    order = {"naver_vod": -1, "hls": 0, "dash": 1, "mp4": 2}
    found.sort(key=lambda f: (order[f["kind"]], "master" not in f["url"].lower() and "playlist" not in f["url"].lower(),
                              -f["size"]))
    return found


def sniff_media(url: str) -> list[dict]:
    """Link file video thật của 1 trang video (Naver TV…), lấy bằng cửa sổ Chrome của tool."""
    return BROWSER.call(_sniff_on, url, timeout=120)


def _collect(page, n: int) -> list[dict]:
    if "consent.google" in page.url:      # trang đồng ý cookie (hiếm khi gặp ở châu Á)
        for label in ("すべて受け入れる", "Accept all", "모두 수락"):
            btn = page.get_by_role("button", name=label)
            if btn.count():
                btn.first.click()
                page.wait_for_load_state("domcontentloaded")
                break
    results = parse(page.content())
    for _ in range(3):                    # cuộn để Google tải thêm ảnh
        if len(results) >= n:
            break
        page.mouse.wheel(0, 6000)
        page.wait_for_timeout(1200)
        more = parse(page.content())
        if len(more) <= len(results):
            break
        results = more
    return results[:n]


# ---- 1 cửa sổ Chrome dùng chung cho mọi lần tìm (chạy trong 1 luồng riêng – Playwright yêu cầu vậy)
class _Browser:
    def __init__(self):
        self.q: queue.Queue = queue.Queue()
        self.thread = None
        self.start_lock = threading.Lock()

    def call(self, fn, *args, timeout: float = LOGIN_WAIT_SEC + 120):
        with self.start_lock:
            if not (self.thread and self.thread.is_alive()):
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()
        from . import jobs as _jobs
        box: dict = {}
        done = threading.Event()
        self.q.put((fn, args, box, done))
        try:
            ok = _jobs.wait_event(done, timeout)
        except BaseException:
            box["cancel"] = True        # ⏹ dừng hẳn → cửa sổ Chrome bỏ qua việc này nếu chưa làm tới
            raise
        if not ok:
            raise RuntimeError("Google không phản hồi")
        if "error" in box:
            raise box["error"]
        return box["result"]

    def _run(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self._fail_all(RuntimeError("chưa cài Playwright – chạy lại install.bat"))
            return
        with sync_playwright() as p:
            ctx = None
            while True:
                try:
                    fn, args, box, done = self.q.get(timeout=IDLE_CLOSE_SEC)
                except queue.Empty:
                    if ctx:
                        _save_cookies(ctx)
                        ctx.close()
                        ctx = None
                    continue
                if box.get("cancel"):
                    done.set()
                    continue
                try:
                    if ctx is None or not ctx.pages and not _alive(ctx):
                        ctx = _launch(p)
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()
                    box["result"] = fn(page, *args)
                    _save_cookies(ctx)
                except Exception as e:  # noqa: BLE001
                    box["error"] = e
                    if ctx is not None and not _alive(ctx):
                        ctx = None          # bạn đã đóng cửa sổ Chrome → lần sau mở lại
                finally:
                    done.set()

    def _fail_all(self, err):
        while True:
            try:
                _, _, box, done = self.q.get_nowait()
            except queue.Empty:
                return
            box["error"] = err
            done.set()


def _alive(ctx) -> bool:
    try:
        ctx.cookies()
        return True
    except Exception:  # noqa: BLE001
        return False


BROWSER = _Browser()


# ---- Google trả 403 / 429 (chặn lượt tìm): thường do cookie theo dõi bị đánh dấu, tìm quá dồn dập, VPN / IP lạ
_KEEP_COOKIES = {"SID", "HSID", "SSID", "APISID", "SAPISID", "__Secure-1PSID", "__Secure-3PSID", "__Secure-1PAPISID",
                 "__Secure-3PAPISID", "__Secure-1PSIDTS", "__Secure-3PSIDTS", "__Secure-1PSIDCC", "__Secure-3PSIDCC",
                 "SIDCC", "LSID", "__Host-GAPS", "ACCOUNT_CHOOSER"}   # cookie đăng nhập → giữ lại
_blocks = {"n": 0}        # số lần bị chặn liên tiếp → giãn cách các lượt tìm sau


def _is_blocked(page, resp) -> bool:
    if resp is not None and resp.status in (403, 429):
        return True
    try:
        html = page.content()
    except Exception:  # noqa: BLE001
        return False
    return ("Error 403" in html or "403. That" in html or "does not have permission" in html
            or "アクセスする権限がありません" in html or "Error 429" in html)


def _reset_tracking_cookies(ctx) -> None:
    """Bỏ cookie theo dõi của Google (NID, AEC…) – hay là thứ bị đánh dấu "robot" – nhưng GIỮ cookie đăng nhập."""
    try:
        keep = [c for c in ctx.cookies() if "google" not in c.get("domain", "") or c.get("name") in _KEEP_COOKIES]
        ctx.clear_cookies()
        if keep:
            ctx.add_cookies(keep)
        _save_cookies(ctx)
    except Exception:  # noqa: BLE001
        pass


def gap_seconds() -> float:
    """Giãn cách giữa 2 lượt tìm Google: bình thường 4–8 giây ngẫu nhiên; vừa bị chặn thì giãn thêm."""
    import random
    return random.uniform(4, 8) * (1 + min(_blocks["n"], 3))


def _search_on(page, url: str, n: int, log, retry: bool = True):
    resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
    if _is_blocked(page, resp):
        _blocks["n"] += 1
        code = resp.status if resp is not None else 403
        if log:
            log(f"    ⛔ Google chặn lượt tìm ({code}) → xóa cookie theo dõi (giữ đăng nhập), nghỉ một chút rồi thử lại"
                + (" · Chrome đang chạy ẩn hoàn toàn (không mở được cửa sổ thật) – Google hay chặn kiểu này;"
                   " chạy lại install.bat / cài Chrome hoặc Edge" if MODE["headless"] else ""))
        _reset_tracking_cookies(page.context)
        page.wait_for_timeout(int(gap_seconds() * 1000) + 6000)
        page.goto("https://www.google.co.jp/", wait_until="domcontentloaded", timeout=30000)   # vào trang chủ như người thật
        page.wait_for_timeout(1500)
        resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
        if _is_blocked(page, resp) or _is_captcha(page):
            # vẫn bị chặn → hiện cửa sổ cho bạn xác minh / đăng nhập (giống khi Google hỏi "robot")
            if log:
                log("    ⛔ Vẫn bị chặn → cửa sổ Chrome hiện lên: tích xác minh hoặc đăng nhập Google giúp "
                    f"(tool chờ tối đa {CAPTCHA_WAIT_SEC // 60} phút). Đang bật VPN thì nên tắt.")
            _show(page, True)
            waited = 0
            while waited < CAPTCHA_WAIT_SEC:
                page.wait_for_timeout(3000)
                waited += 3
                try:
                    if "/search" in page.url and not _is_captcha(page) and not _is_blocked(page, None):
                        break
                except Exception:  # noqa: BLE001
                    pass
            _show(page, False)
            resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
            if _is_blocked(page, resp):
                raise RuntimeError(f"Google chặn lượt tìm ({code}). Tool nghỉ Google một lúc, các nguồn khác vẫn tìm. "
                                   "Cách gỡ: tắt VPN, bấm 🔑 Đăng nhập Google hoặc 🤖 Xác minh trong Cài đặt")
    else:
        _blocks["n"] = max(0, _blocks["n"] - 1)
    if _is_login(page) and not _wait_login(page, log, url):   # Google bắt đăng nhập mới cho tìm
        raise RuntimeError("Google yêu cầu đăng nhập (chưa đăng nhập) – bấm 🔑 Đăng nhập Google trong Cài đặt")
    if _is_captcha(page) and not _wait_human(page, log, "Google hỏi “Tôi không phải robot”"):
        raise RuntimeError("Google đang hỏi “Tôi không phải robot” (chưa xác minh)")
    res = _collect(page, n)
    if not res and retry:
        page.wait_for_timeout(1000)
        if _is_login(page):    # trang chuyển sang đăng nhập SAU khi tải (bằng JavaScript) → chờ đăng nhập rồi tìm lại
            if not _wait_login(page, log):
                raise RuntimeError("Google yêu cầu đăng nhập (chưa đăng nhập) – bấm 🔑 Đăng nhập Google trong Cài đặt")
            return _search_on(page, url, n, log, retry=False)
    return res


def search(query: str, n: int = 80, recent: str | None = None, korean: bool = False, log=None,
           latin: bool = False) -> list[dict]:
    tbs = ",".join(x for x in ({"day": "qdr:d", "week": "qdr:w", "month": "qdr:m"}.get(recent or "", ""),) if x)
    tld, hl, gl = ("co.kr", "ko", "kr") if korean else ("com", "en", "us") if latin else ("co.jp", "ja", "jp")
    url = SEARCH_URL.format(tld=tld, q=urllib.parse.quote(query), hl=hl, gl=gl, tbs=urllib.parse.quote(tbs))
    return BROWSER.call(_search_on, url, n, log)


def _verify_on(page):
    page.goto(SEARCH_URL.format(tld="co.jp", q=urllib.parse.quote("大谷翔平"), hl="ja", gl="jp", tbs=""),
              wait_until="domcontentloaded", timeout=30000)
    if not _is_captcha(page):
        _show(page, True)              # không bị hỏi → vẫn hiện để bạn thấy Google đang chạy tốt, rồi ẩn lại
        page.wait_for_timeout(2500)
        _show(page, False)
        return "ok"
    return "ok" if _wait_human(page, None, "") else "chưa xác minh"


def open_for_verify() -> str:
    """Nút trong Cài đặt: dùng CHÍNH cửa sổ Chrome mà tool tìm ảnh → xác minh xong là các lần tìm sau dùng được."""
    try:
        return BROWSER.call(_verify_on)
    except Exception:  # noqa: BLE001
        return "lỗi"

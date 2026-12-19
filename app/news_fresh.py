"""🔄 Tin thời sự: kiểm tra lại tin ngay trước khi đọc giọng / xuất video.

Video thể loại 📰 Tin tức: content viết xong có thể nằm chờ vài giờ (chờ duyệt, chờ hàng đợi) – trong lúc đó tin đã có
diễn biến mới / bị đính chính. Bước "fresh" (tự chạy trước 🎙️ Đọc giọng, hoặc bấm 🔄 Kiểm tra tin mới) cho Claude tra lại:
  same    – chưa có gì mới → làm tiếp
  update  – có diễn biến mới (số liệu, phát biểu, kết quả mới…)
  changed – tin bị đính chính / sai / đã khác hẳn
Có diễn biến mới:
  🚀 chạy thẳng / 🎙️ content + giọng → tự viết lại content theo tin mới nhất (1 lần) rồi làm tiếp
  🤖 dừng ở duyệt → quay lại bước duyệt, hiện ⚠️ diễn biến mới để bạn chọn viết lại hay vẫn giữ
Cài đặt: news_fresh_min (phút, mặc định 20) – content mới viết chưa tới chừng này phút thì không cần tra lại;
         news_stale_hours (giờ, mặc định 12) – content tin tức cũ hơn chừng này hiện cảnh báo "tin đã cũ".
"""
import datetime as _dt
import time

from . import project as P
from .config import load_settings

PROMPT = """今日は{date}、現在時刻は{now}です。あなたはニュース番組のデスク（最終確認係）です。
下のショート動画の台本は {written} に書かれました（{ago}前）。放送する前に、内容が今も最新で正しいかを確認してください。

## 動画のタイトル
{title}

## 台本（{lang_name}）
{script}

## 台本作成時の出典
{sources}

## 手順
1. WebSearch / WebFetch で、この出来事の**一番新しい報道**を調べる（複数の信頼できる報道機関）。報道の時刻まで確認する。
2. 台本を書いた後に、続報・新しい数字（被害の数・金額・人数など）・新しい発表や発言・結果・訂正があったかを判断する。
3. status:
   - "same": 台本の内容は今も最新で正しい（言い回しの違いだけ・関係ない小さなニュースは same）。
   - "update": 続報・新しい数字・新しい発表があり、台本に反映したほうがよい。
   - "changed": 台本の重要な事実が訂正された・誤りだった・状況が大きく変わった。
4. update / changed の時は、台本作成AIへの修正指示を latest に書く（{lang_name}ではなく日本語でよい。
   何が・いつ（時刻）・どう変わったか、新しい数字、出典の媒体名）。

## 出力（JSONのみ）
```json
{{"status": "same", "note_vi": "Tóm tắt 1–2 câu tiếng Việt: tin đã có gì mới (hoặc 'Chưa có diễn biến mới')",
  "latest": "台本作成AIへの修正指示（same なら空）", "checked_sources": [{{"name": "媒体名", "url": "https://...", "time": "YYYY-MM-DD HH:MM"}}]}}
```
"""


def is_news(p: dict) -> bool:
    return (p.get("genre") or "") == "news" and bool(p.get("scenes"))


def needs_check(p: dict) -> bool:
    """Tự chạy: video tin tức có content viết cách đây ≥ news_fresh_min phút → tra lại trước khi đọc giọng."""
    if not is_news(p):
        return False
    at = float(p.get("script_at") or 0)
    mins = max(0, int(load_settings().get("news_fresh_min") or 20))
    return not at or time.time() - at >= mins * 60


def age_hours(p: dict) -> float | None:
    at = float(p.get("script_at") or 0)
    return (time.time() - at) / 3600 if at else None


def _ago(sec: float) -> str:
    m = int(sec // 60)
    return f"{m // 60}時間{m % 60}分" if m >= 60 else f"{max(1, m)}分"


def check(pid: str, log) -> dict:
    from . import languages as LG
    from .claude_cli import ask, extract_json
    from .script_gen import generate, today_ja
    p = P.load(pid)
    if not p.get("scenes"):
        raise RuntimeError("Chưa có content để kiểm tra")
    L = LG.get(p.get("lang"))
    at = float(p.get("script_at") or 0) or time.time()
    script = "\n".join(f"{i + 1}. {P.scene_plain_text(s)}" for i, s in enumerate(p["scenes"]))
    srcs = "\n".join(f"- {s.get('name') or s.get('title') or ''} {s.get('url') or ''}" for s in p.get("sources") or []) or "（なし）"
    art = p.get("article") or {}
    if art.get("url"):
        srcs += f"\n- 元記事: {art.get('source', '')} {art.get('title', '')} {art['url']}"
    log("🔄 Đang tra lại xem tin đã có diễn biến mới chưa...", 0.1)
    prompt = PROMPT.format(date=today_ja(), now=_dt.datetime.now().strftime("%H:%M"),
                           written=_dt.datetime.fromtimestamp(at).strftime("%m/%d %H:%M"), ago=_ago(time.time() - at),
                           title=p.get("title") or "", lang_name=L["name"], script=script, sources=srcs)
    data = extract_json(ask(prompt, tools=["WebSearch", "WebFetch"], timeout=600))
    if not isinstance(data, dict) or data.get("status") not in ("same", "update", "changed"):
        raise RuntimeError("Claude không trả lời đúng dạng khi kiểm tra tin mới")
    res = {"status": data["status"], "note_vi": str(data.get("note_vi") or "")[:600],
           "latest": str(data.get("latest") or "")[:2000], "sources": [x for x in data.get("checked_sources") or [] if isinstance(x, dict)][:6],
           "at": time.time(), "script_at": at}
    a = p.get("auto") or {}
    on = a.get("state") in ("queued", "running", "waiting") and "fresh" not in (a.get("did") or [])   # đang tự chạy tới bước này
    rewrite = res["status"] != "same" and res["latest"] and on and a.get("mode") in ("full", "voice")

    def save(pp):
        pp["fresh"] = res
        if res["status"] != "same" and on and not rewrite:
            pp["script_approved"] = False          # 🤖 dừng ở duyệt: quay lại bước duyệt cho bạn xem diễn biến mới
    P.update(pid, save)
    if res["status"] == "same":
        log("✅ Chưa có diễn biến mới – content vẫn là tin mới nhất.", 1)
        return res
    log(f"⚠️ Tin đã có diễn biến mới: {res['note_vi']}", 0.4)
    if rewrite:
        log("✍️ Tự viết lại content theo tin mới nhất...", 0.45)
        generate(pid, log, feedback="【最新の続報を反映（最優先）】台本を書いた後にニュースが更新されました。"
                                   "次の最新情報に合わせて台本を書き直してください（古い数字・古い発言は使わない）。\n" + res["latest"])
        P.update(pid, lambda pp: pp["fresh"].__setitem__("rewritten", time.time()))
    return res

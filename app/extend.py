"""⏱️ Tự viết thêm khi video quá ngắn: đọc giọng xong mà quy về 1x vẫn dưới mức `tts_min_sec` (55 giây) → nhờ AI CHÈN thêm
vài cảnh mới vào giữa (cảnh cũ, câu mở đầu, câu kết giữ nguyên nên chỉ phải đọc giọng cảnh mới) → kiểm tra sự thật → đọc giọng.
Mỗi lần chạy chỉ viết thêm 1 lần; vẫn thiếu thì bỏ video (xem pipeline._next)."""
import json

from . import languages as LG
from . import project as P
from .claude_cli import ask_writer, extract_json, writer_name
from .config import IMAGE_SEC, load_settings
from .markup import strip

SPARE_SEC = 5          # viết dư ra một chút (AI hay viết thiếu, giọng mỗi lần đọc hơi khác nhau)

PROMPT = """今日は{date}です。あなたは{country}の人気ショート動画の構成作家です。
次の台本（{lang_name}）を実際に読み上げたら{now:.0f}秒しかなく、短すぎました。
途中に新しいシーンを{n}個ほど足して、あと約{sec:.0f}秒（{lang_name}で合計およそ{chars}文字）長くしてください。

## 絶対に守ること
- 既存のシーンは1文字も変えない・消さない・並べ替えない。足すシーンだけを出力する。
- 足す場所は途中だけ（最初のシーンの前・最後のシーンの後は禁止）。前後のシーンと自然につながり、つなげて読んでも違和感がないこと。
- 水増し禁止: 同じ内容の言い換え・感想・前置き・一般論は書かない。主役についての新しい具体的な事実
  （数字・場面・本人の言葉・意外な背景）を WebSearch / WebFetch で確認してから書く。確認できない事実・作った発言は書かない。
- 語り口・文体・字幕の切り方・強調記号〔〕【】《》の使い方は既存シーンと同じ。字幕1行は最大{line_max}文字。
- 1シーンは約{scene_chars}文字（約{scene_sec:g}秒）。足すシーンの合計が{chars}文字より少なくならないこと。
- tts: 読み上げ用テキスト。{tts_rule}。
- image_query / video_query は{query_lang}の検索語。who はそのシーンに写る人物の正式名（いなければ空）。

## 言語ルール
{lang_rules}

## 今の台本
{script}

## 台本の資料
{sources}

## 出力（JSONのみ。after = 何番のシーンの直後に入れるか。1〜{last}）
```json
{{"scenes": [{{"after": 3, "chunks": ["..."], "tts": "...", "image_query": "...", "video_query": "...", "who": "...", "action": 0}}],
  "sources": [{{"title": "資料の見出し", "url": "https://..."}}]}}
```
"""

_CARRY = ("story", "rank", "rank_label", "chapter")       # nhãn của đoạn đang kể: cảnh chèn thêm theo cảnh đứng trước


def total_1x(p: dict) -> float:
    """Tổng thời lượng giọng đọc quy về tốc độ 1x (0 nếu chưa đọc đủ các cảnh)."""
    durs = [float(s.get("duration") or 0) for s in p.get("scenes") or []]
    return sum(durs) * float((p.get("voice") or {}).get("speed") or 1.0) if durs and all(durs) else 0.0


def insert(scenes: list[dict], new: list[dict]) -> tuple[list[dict], list[str]]:
    """Chèn cảnh mới vào giữa. Trả về (danh sách cảnh, id các cảnh mới). Vị trí sai → đưa về trong khoảng cho phép."""
    ids, out, added = {s["id"] for s in scenes}, list(scenes), []
    by_after: dict[int, list[dict]] = {}
    for x in new:
        chunks = [str(c).strip() for c in (x.get("chunks") or []) if str(c).strip()] if isinstance(x, dict) else []
        if not chunks:
            continue
        try:
            after = int(x.get("after"))
        except (TypeError, ValueError):
            after = len(scenes) - 1
        after = max(1, min(len(scenes) - 1, after))
        k = 1
        while f"s{k:02d}" in ids:
            k += 1
        sid = f"s{k:02d}"
        ids.add(sid)
        added.append(sid)
        prev = scenes[after - 1]
        by_after.setdefault(after, []).append({
            "id": sid, "chunks": chunks, "tts": str(x.get("tts") or "").strip(),
            "action": int(x["action"]) if str(x.get("action") or "").isdigit() else 0,
            **{q: str(x.get(q) or "").strip() for q in ("image_query", "video_query", "who", "query_alt", "uniform", "call")},
            "sticker": "", "sticker_pos": "", "kind": "image", "added": True,
            **{q: prev[q] for q in _CARRY if prev.get(q) not in (None, "")}})
    for after in sorted(by_after, reverse=True):
        out[after:after] = by_after[after]
    return out, added


def run(pid: str, log) -> None:
    from .script_gen import fact_check, today_ja
    p = P.load(pid)
    lim = float(load_settings().get("tts_min_sec", 55) or 0)
    now = total_1x(p)
    if not now or now >= lim:
        log("⏱️ Video đã đủ dài, không cần viết thêm.", 1.0)
        return
    old = p["scenes"]
    if len(old) < 2:
        raise RuntimeError("Content chỉ có 1 cảnh, không chèn thêm được – hãy viết lại content.")
    L = LG.get(p.get("lang"))
    n_chars = sum(len(P.scene_plain_text(s)) for s in old)
    cps = n_chars / now                                  # tốc độ đọc đo được của chính giọng này
    need = lim - now + SPARE_SEC
    chars = round(need * cps)
    n = max(1, round(need / IMAGE_SEC))
    line_max = max([len(strip(ln)) for s in old for c in s.get("chunks", []) for ln in c.split("\n")] + [6])
    script = json.dumps([{"no": i + 1, "chunks": s.get("chunks", []), "tts": s.get("tts", "")} for i, s in enumerate(old)],
                        ensure_ascii=False, indent=1)
    srcs = "\n".join(f"- {x.get('title') or x.get('name') or ''} {x.get('url') or ''}" for x in p.get("sources") or []
                     if isinstance(x, dict))[:3000] or "（なし）"
    log(f"⏱️ Giọng đọc ở 1x mới được {now:.1f}s (cần {lim:g}s) → nhờ {writer_name(p)} viết thêm khoảng {n} cảnh (~{need:.0f}s)...", 0.1)
    data = extract_json(ask_writer(p, PROMPT.format(
        date=today_ja(), country=L["country"], lang_name=L["name"], now=now, n=n, sec=need, chars=chars, line_max=line_max,
        scene_chars=round(IMAGE_SEC * cps), scene_sec=IMAGE_SEC, tts_rule=L["tts_rule"], query_lang=L["query_lang"],
        lang_rules=L["rules"], script=script, sources=srcs, last=len(old) - 1), log, tools=["WebSearch", "WebFetch"], timeout=900))
    if isinstance(data, list):
        data = {"scenes": data}
    scenes, added = insert(old, data.get("scenes") or [])
    if not added:
        raise RuntimeError("AI không viết thêm được cảnh nào – bấm ↻ Chạy lại cái lỗi để thử lại.")
    before_ids = [s["id"] for s in old]

    def apply(pp):
        if [s["id"] for s in pp["scenes"]] != before_ids:
            raise RuntimeError("Content vừa bị sửa trong lúc viết thêm – bấm ↻ Chạy lại cái lỗi để thử lại.")
        new = {s["id"]: s for s in scenes if s["id"] in added}
        cur = {s["id"]: s for s in pp["scenes"]}
        pp["scenes"] = [new.get(s["id"]) or cur[s["id"]] for s in scenes]
        pp["sources"] = (pp.get("sources") or []) + [x for x in data.get("sources") or [] if isinstance(x, dict) and x.get("url")]
    P.update(pid, apply)
    log(f"  ✍️ Đã chèn {len(added)} cảnh mới (+{sum(len(P.scene_plain_text(s)) for s in scenes if s['id'] in added) / cps:.0f}s ước tính).", 0.5)
    if load_settings().get("fact_check", True):
        try:
            fact_check(pid, log)
        except BaseException:          # chưa kiểm tra được sự thật (lỗi / bị dừng) → bỏ cảnh mới, không để lọt vào video
            P.update(pid, lambda pp: pp.__setitem__("scenes", [s for s in pp["scenes"] if s["id"] not in added]))
            raise

    def finish(pp):
        a = pp.setdefault("auto", {})
        a["did"] = [x for x in a.get("did") or [] if x != "tts"]        # đọc giọng lại (chỉ các cảnh mới / vừa sửa)
        if a.get("mode") == "review":
            pp["script_approved"] = False                              # 🤖 dừng ở duyệt: cho bạn đọc phần viết thêm trước
        pp["extended"] = {"from": round(now, 1), "added": added}
        pp["output"] = ""
    P.update(pid, finish)
    log("⏱️ Viết thêm xong → " + ("chờ bạn duyệt lại content." if (p.get("auto") or {}).get("mode") == "review"
                                  else "đọc giọng các cảnh mới."), 1.0)

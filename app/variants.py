"""🔀 Biến thể: 1 câu chuyện → nhiều video khác nhau (cách kể, ảnh, title) để đăng ở nhiều kênh.

- Mỗi biến thể là 1 video mới, dùng chung chủ đề / dữ kiện / nguồn của video gốc, được giao 1 CÁCH KỂ riêng.
- Lúc viết content: AI thấy content của các bản cùng nhóm → phải khác câu mở đầu, thứ tự kể, câu kết.
- Lúc tìm ảnh: ảnh / video các bản cùng nhóm đã dùng bị loại (cùng link hoặc cùng tấm ảnh).
- Lúc viết title: không trùng title của các bản cùng nhóm.
Các bản chung 1 "variant_group" (= id video gốc).
"""
from __future__ import annotations

import json

from . import project as P

# (khóa, tên tiếng Việt, luật cho AI)
ANGLES = [
    ("number", "🔢 Mở bằng con số gây sốc",
     "冒頭の一文を、この話でいちばん驚く数字（金額・年数・回数・記録）から始める。数字の意味を少しずつ明かしていく。"),
    ("quote", "💬 Mở bằng câu nói thật",
     "冒頭の一文を、本人（または家族・恩師）が実際に語った言葉の引用から始める。その言葉の裏にある話をたどる。出典で確認できた発言だけ。"),
    ("reverse", "⏪ Kể ngược: kết cục trước",
     "結末（今どうなったか）を最初に言い切り、そこから「なぜそうなったのか」を時間をさかのぼって明かす構成にする。"),
    ("family", "👨‍👩‍👧 Qua góc nhìn người thân",
     "本人ではなく、家族・恩師・チームメイトなど身近な人の目線から語る構成にする（その人が明かした事実・発言を軸に）。"),
    ("quiz", "❓ Đố người xem rồi trả lời",
     "冒頭で視聴者に問いかける（「〇〇はその後、何をしたと思いますか？」など）。答えを引っ張り、中盤で意外な答えを明かす。"),
    ("timeline", "📅 Theo từng mốc thời gian",
     "年・年齢などの時間の節目ごとに区切り、その時々の出来事で話を進める構成にする（例: 18歳 → 25歳 → 現在）。"),
]
ANGLE = {k: (vi, rule) for k, vi, rule in ANGLES}

COPY_KEYS = ("genre", "sport", "lang", "audience", "platform", "duration", "video_pct", "ranking_n", "news", "story_type",
             "writer", "article", "layout", "bg", "screen", "bgm")


def group_of(p: dict) -> str:
    return p.get("variant_group") or ""


def siblings(p: dict) -> list[dict]:
    """Các video khác cùng nhóm biến thể (cả video gốc)."""
    g = group_of(p)
    if not g:
        return []
    out = []
    for f in P.all_files():
        try:
            q = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if q.get("id") != p.get("id") and (q.get("variant_group") == g or q.get("id") == g):
            out.append(q)
    return out


def used_angles(p: dict) -> list[str]:
    return [q.get("variant_angle") for q in [p] + siblings(p) if q.get("variant_angle")]


def make(pid: str, n: int = 3, angles: list[str] | None = None, auto: str | None = None) -> list[dict]:
    """Tạo n biến thể từ video pid. angles: cách kể muốn dùng (bỏ trống = tool chọn những cách chưa dùng trong nhóm)."""
    src = P.load(pid)
    n = max(1, min(5, int(n)))
    if not src.get("variant_group"):
        src = P.update(pid, lambda pp: pp.__setitem__("variant_group", pid))
    taken = used_angles(src)
    want = [a for a in (angles or []) if a in ANGLE]
    free = [k for k, _, _ in ANGLES if k not in taken and k not in want]
    order = (want + free + [k for k, _, _ in ANGLES if k not in want and k not in free])[:n]
    no = 1 + len(siblings(src))
    out = []
    for i, ang in enumerate(order):
        p = P.create(src.get("title", ""), src.get("topic", ""), int(src.get("duration") or 60), src.get("genre") or "sports",
                     int(src.get("video_pct") if src.get("video_pct") is not None else 30), src.get("news") or None,
                     src.get("lang") or "ja", src.get("ranking_n"), src.get("sport") or "other", src.get("audience") or "all",
                     src.get("platform") or "tiktok")

        def apply(pp, ang=ang, k=no + i):
            for key in COPY_KEYS:
                if src.get(key) not in (None, "", {}):
                    pp[key] = json.loads(json.dumps(src[key]))
            v = dict(src.get("voice") or {})
            pp["voice"] = dict(pp.get("voice") or {}, **{x: v[x] for x in ("mode", "voice", "instruct", "speed") if x in v})
            for key in ("subjects", "sources", "idea_sources"):
                if src.get(key):
                    pp[key] = json.loads(json.dumps(src[key]))
            pp.update(variant_group=src["variant_group"], variant_angle=ang, variant_no=k)
        p = P.update(p["id"], apply)
        if auto:
            from . import pipeline
            if auto in pipeline.MODES:
                p = pipeline.set_auto(p["id"], auto)
        out.append(p)
    return out


def script_block(p: dict) -> str:
    """Đoạn dặn AI khi viết content 1 biến thể: cách kể được giao + content các bản cùng nhóm (để khác hẳn)."""
    ang = p.get("variant_angle")
    if not ang or ang not in ANGLE:
        return ""
    txt = []
    for q in siblings(p):
        if q.get("scenes"):
            body = " ".join(P.scene_plain_text(s) for s in q["scenes"])[:700]
            txt.append(f"- 「{q.get('title', '')}」: {body}")
    others = ("\n- 同じ話の別バージョン（下）がすでにある。事実は同じでよいが、冒頭の一文・話の順番・切り口・締めの一文・"
              "言い回しはすべて変える（同じ文の使い回し・言い換えだけは不可）:\n" + "\n".join(txt[:4])) if txt else ""
    return f"""
## 🔀 このバージョンの語り方（最優先）
- 同じ話を別アカウント用に作り直したバージョン。語り方: {ANGLE[ang][1]}{others}
"""


def caption_block(p: dict) -> str:
    """Đoạn dặn AI khi viết title: không trùng title / chữ ảnh bìa của các bản cùng nhóm."""
    if not group_of(p):
        return ""
    used = []
    for q in siblings(p):
        t = q.get("tiktok") or {}
        used += [c.get("ja") for c in t.get("captions") or [] if isinstance(c, dict) and c.get("ja")]
        used += [c.get("text") for c in t.get("covers") or [] if isinstance(c, dict) and c.get("text")]
    if not used:
        return ""
    return ("\n## 🔀 別バージョンで使ったタイトル（同じ・似たタイトルは使わない。切り口を変える）\n- "
            + " / ".join(dict.fromkeys(used))[:1500] + "\n")


def used_media(p: dict) -> tuple[set, list]:
    """Ảnh / video các bản cùng nhóm đã dùng: (link ảnh + link video, đường dẫn file ảnh để so dấu vân tay)."""
    urls, files = set(), []
    for q in siblings(p):
        for s in q.get("scenes") or []:
            for it in s.get("items") or []:
                if it.get("url"):
                    urls.add(it["url"])
                if it.get("kind") == "image" and it.get("file"):
                    files.append(P.pdir(q["id"]) / it["file"])
    return urls, files

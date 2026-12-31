"""📘 Nền tảng đăng của mỗi video: "tiktok" (mặc định, chế độ cũ) hoặc "facebook" (Reels ngắn, chỉ cần trên 20 giây).

Chủ đề, môn, kiểu chuyện, bố cục dùng chung. Khác nhau: thời lượng, cách viết (1 video = 1 cú sốc, không kể dài),
nhịp cảnh, mức tối thiểu khi đọc giọng, caption, số liệu và sổ chống trùng (làm ở TikTok rồi vẫn làm lại được cho Facebook).
"""
import json
import threading
from pathlib import Path

TIKTOK, FACEBOOK, YOUTUBE = "tiktok", "facebook", "youtube"
PLATFORMS = (TIKTOK, FACEBOOK, YOUTUBE)      # 📺 youtube: video dài 16:9 tiếng Việt (youtube.py, quy trình riêng)
DEFAULT_SEC = {TIKTOK: 60, FACEBOOK: 30, YOUTUBE: 600}
FB_SCENE_SEC = 3.2       # mỗi cảnh ~3 giây (TikTok ~4,5)
# đổi hình mỗi 2 giây: xem config.switch_sec


def norm(v) -> str:
    return v if v in PLATFORMS else TIKTOK


def of(p: dict | None) -> str:
    """Nền tảng của video / bản ghi. Dữ liệu cũ chưa có trường này = TikTok."""
    return norm((p or {}).get("platform"))


def is_fb(p: dict | None) -> bool:
    return of(p) == FACEBOOK


def is_yt(p: dict | None) -> bool:
    return of(p) == YOUTUBE


def scene_sec(p: dict) -> float:
    from .config import IMAGE_SEC
    return FB_SCENE_SEC if is_fb(p) else IMAGE_SEC


def min_sec(p: dict) -> float:
    """Giọng đọc dưới mức này (giây) → viết thêm / bỏ video. 0 = tắt."""
    from .config import load_settings
    s = load_settings()
    return float((s.get("fb_min_sec", 21) if is_fb(p) else s.get("tts_min_sec", 55)) or 0)


def voice_sec(p: dict) -> float:
    """Tổng giây giọng đọc để so với min_sec (0 nếu chưa đọc đủ các cảnh).
    TikTok: quy về tốc độ 1x (luật bạn đặt). Facebook: độ dài thật của video, vì điều kiện là video phải trên 20 giây."""
    durs = [float(s.get("duration") or 0) for s in p.get("scenes") or []]
    if not durs or not all(durs):
        return 0.0
    return sum(durs) * (1.0 if is_fb(p) else float((p.get("voice") or {}).get("speed") or 1.0))


# ------------------------------------------------------------------ file lịch sử riêng từng nền tảng
_file_lock = threading.RLock()


def side_file(f: Path, platform: str) -> Path:
    """TikTok giữ tên file cũ; Facebook: thêm đuôi _facebook (made_history.json → made_history_facebook.json)."""
    pf = norm(platform)
    return f if pf == TIKTOK else f.with_name(f"{f.stem}_{pf}{f.suffix}")


def _write(f: Path, items: list) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)


def _read(f: Path) -> list:
    if not f.exists():
        return []
    d = json.loads(f.read_text(encoding="utf-8"))
    return d if isinstance(d, list) else []


def load_side(f: Path, platform: str) -> list:
    """Đọc file của 1 nền tảng. File chung cũ còn lẫn dòng Facebook → chuyển sang file Facebook trước (ghi xong mới bỏ ở file cũ)."""
    with _file_lock:
        main = _read(f)
        mixed = [x for x in main if isinstance(x, dict) and is_fb(x)]
        if mixed:
            fb = side_file(f, FACEBOOK)
            cur = _read(fb)
            key = lambda x: x.get("id") or (x.get("title"), x.get("subject"))  # noqa: E731
            have = {key(x) for x in cur}
            _write(fb, [x for x in mixed if key(x) not in have] + cur)
            main = [x for x in main if not (isinstance(x, dict) and is_fb(x))]
            _write(f, main)
        return main if norm(platform) == TIKTOK else _read(side_file(f, platform))


def save_side(f: Path, platform: str, items: list) -> None:
    with _file_lock:
        _write(side_file(f, platform), items)


# ------------------------------------------------------------------ viết content
FB_SCRIPT = """
## 📘 この動画は Facebook リール用の「超短尺」（この節は、上の構成・秒数・段階数のルールすべてに優先する）
- 全体で約{sec}秒・約{chars}文字。{max_chars}文字を絶対に超えない。ただし {min_chars}文字より短くもしない（20秒を切ると使えない）。
- 上の「構成」は60〜90秒の動画用。題材・語り口・事実のルールだけ使い、段階は削る。1本で言うことは**1つの衝撃だけ**。
  経歴の説明・背景・2つ目のエピソード・まとめは入れない。
- 流れは4拍だけ:
  1. 【0〜2秒】いちばん衝撃的な事実を最初の一言で言い切る（主役の名前 + 数字 / 結末 / ありえない行動）。前置き・挨拶・「〜を知っていますか」は禁止。
  2. 【〜8秒】「なぜ？」「どうなった？」を生む具体的な状況を1〜2文だけ。
  3. 【〜{turn}秒】たたみかける。1文ごとに前より強い事実・数字・本人の言葉。1文は短く、同じことを言い直さない。
  4. 【最後の3〜5秒】いちばん強いオチを最後に置いてスパッと切る。オチのあとに感想・教訓・お礼・まとめを足さない。
     できれば最後の一文が冒頭の一文につながり、もう一度見たくなる形にする。
- 刺激的に。ただし刺激は「事実の強さ」と「言い切り」で作る。数字・発言・出来事は確認できた本物だけ。盛る・決めつける・噂・侮辱は禁止。
- 「いいねして」「シェアして」「コメントして」などの反応のお願いは書かない（Facebook で配信を減らされる）。上の型にいいねのお願いがあっても入れない。
- ランキングは1つの順位につき1文、ニュースは1本の出来事の核心だけ。{n}〜{n2}シーンに収める。
"""


def script_rule(p: dict, chars: int) -> str:
    if not is_fb(p):
        return ""
    sec = int(p["duration"])
    n = max(4, round(sec / FB_SCENE_SEC))
    return FB_SCRIPT.format(sec=sec, chars=chars, max_chars=round(chars * 1.12), turn=max(10, sec - 5), n=max(3, n - 2), n2=n + 1,
                            min_chars=round(chars * max(0.8, min(1.0, 23 / max(1, sec)))))


FB_EDIT = """
## 📘 Facebook リール用の超短尺（このルールが上のすべてに優先）
- 目標は約{sec}秒。直した後の合計文字数は元と同じか短く（長くしない）。ただし全体で元の9割より短くもしない。
- hook は「最初の1秒」で採点する。pacing は「3〜4秒ごとに前より強い事実が出るか」で採点する。
- 答えを先送りする一言・2つ目のフック・再フックのつなぎ言葉（「しかも」以外）は足さない。説明文は削って事実だけを並べる。
- 最後のシーンはオチの一文だけ。いいね・シェア・コメントのお願いがあれば消す（ジャンル欄に「消さない」とあっても消す）。
"""


def edit_prompt(prompt: str, p: dict) -> str:
    """✨ Biên tập giữ chân: chỉnh cho video siêu ngắn (chèn trước phần kịch bản)."""
    if not is_fb(p):
        return prompt
    head, sep, tail = prompt.partition("## 台本\n")
    head = head.replace("TikTok / YouTube Shorts", "Facebook リール").replace("10〜15秒ごと", "3〜4秒ごと")
    return head + FB_EDIT.format(sec=int(p["duration"])) + "\n" + sep + tail


# ------------------------------------------------------------------ gợi ý ý tưởng
FB_IDEA = """
## 📘 Facebook リール用（この節は上の長さ・型のルールに優先する）
- 1本は25〜40秒。**1つの衝撃的な事実だけ**で成立する企画にする。経緯の説明が長く要る話・登場人物が多い話は選ばない。
- 一番強いのは「1文で言えて、聞いた瞬間に『え？』となる」話（ありえない金額・結末・行動・記録・本人の一言）。
- タイトルは短く言い切る。刺激は本当の数字と事実で作り、嘘・誇張・噂は禁止。「いいねして」などのお願いは入れない。
- topic には、最初の一言にする事実と、最後に置くオチを必ず書く。
"""


def idea_prompt(prompt: str, platform: str) -> str:
    if norm(platform) != FACEBOOK:
        return prompt
    for a, b in (("（TikTokの収益化は1分以上の動画が対象）", ""), ("60〜90秒", "25〜40秒"),
                 ("TikTok / YouTube Shorts", "Facebook リール")):
        prompt = prompt.replace(a, b)
    return prompt + FB_IDEA


# ------------------------------------------------------------------ caption
FB_CAPTION = """
## 📘 Facebook リール用の注意（上のルールに優先）
- 1文目だけで衝撃が伝わる短いキャプションにする（折りたたまれる前に読める長さ）。
- 「いいね・シェア・コメントして」「〇〇だと思う人はいいね」のような反応のお願いは、キャプションにも固定コメントにも書かない。
- 今どんな話題が伸びているかは、{country}のニュース・Facebook の話題で確認する。
"""


def caption_prompt(template: str, p: dict) -> str:
    """Đổi khuôn prompt title & hashtag (trước khi điền nội dung) sang Facebook."""
    if not is_fb(p):
        return template
    t = template.replace("（TikTok Creative Center の\n  トレンド、スポーツニュースの話題など）", "")
    t = t.replace("TikTok内検索", "Facebook内検索").replace("TikTok", "Facebook")
    return t.replace("## 出力（JSONのみ）", FB_CAPTION.lstrip("\n") + "\n## 出力（JSONのみ）", 1)

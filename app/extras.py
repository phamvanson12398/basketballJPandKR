"""Tính năng thêm:
  • make_twin  – từ 1 video, tạo bản ngôn ngữ khác (VD: Nhật → Hàn) dùng lại y nguyên ảnh/video,
                 Claude viết lại content cho người nước đó (không dịch máy móc).
  • suggest_ideas – Claude gợi ý 10 ý tưởng video theo ngách bạn chọn.
"""
import json
import os
import re
import shutil

from . import languages as LG
from . import platforms as PF
from . import fields as FIELDS
from . import project as P
from .claude_cli import ClaudeTimeout, as_dict, ask, ask_writer, extract_json, writer_name
from .script_gen import GENRES, today_ja


# ---------------------------------------------------------------- BẢN NGÔN NGỮ THỨ HAI
def _link_or_copy(src, dst, *, follow_symlinks=True):
    """Dùng hard link để không tốn thêm dung lượng ổ đĩa (video nguồn có thể nặng)."""
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)
    return dst


def create_twin(pid: str, lang: str) -> dict:
    """Tạo dự án mới cùng ảnh/video, ngôn ngữ khác. Content sẽ được viết lại bởi job localize()."""
    src = P.load(pid)
    if lang not in LG.LANGS:
        raise ValueError("Ngôn ngữ không hợp lệ")
    if lang == src.get("lang", "ja"):
        raise ValueError("Video này đã là ngôn ngữ đó rồi")
    if not src.get("scenes"):
        raise ValueError("Video gốc chưa có content")
    new = P.create(src.get("title", ""), src.get("topic", ""), src["duration"], src.get("genre", "sports"),
                   src.get("video_pct", 30), src.get("news"), lang, src.get("ranking_n"), src.get("sport") or "other",
                   src.get("audience") or "all", PF.of(src))
    nd, sd = P.pdir(new["id"]), P.pdir(pid)
    for sub in ("media", "sources"):
        if (sd / sub).exists():
            shutil.rmtree(nd / sub, ignore_errors=True)
            shutil.copytree(sd / sub, nd / sub, copy_function=_link_or_copy)
    keep = ("id", "kind", "locked_kind", "action", "image_query", "video_query", "items", "candidates",
            "video_results", "story", "rank", "rank_label", "year", "chapter",
            "banzuke", "name", "record", "kimarite", "score", "minute", "player", "team",
            "stat", "split", "image_query2", "who", "query_alt", "picked", "uniform", "call", "sticker", "sticker_pos")

    def apply(p):
        p["scenes"] = [{k: s[k] for k in keep if k in s} | {"chunks": s.get("chunks", []), "tts": ""}
                       for s in src["scenes"]]
        p["ranking_n"] = src.get("ranking_n")
        p["sources"] = src.get("sources", [])
        p["screen"] = src.get("screen", {})
        p["layout"] = src.get("layout", "auto")
        p["bgm"] = src.get("bgm", {"file": "", "volume": 0.15})
        p["voice"] = {"mode": "auto", "voice": "", "instruct": "", "speed": src.get("voice", {}).get("speed", 1.0),
                      "auto_instruct": src.get("voice", {}).get("auto_instruct", "")}
        p["twin_of"] = pid
        if src.get("writer"):
            p["writer"] = src["writer"]      # bản ngôn ngữ kia viết bằng cùng AI
        p["twin_from_lang"] = src.get("lang", "ja")
    return P.update(new["id"], apply)


TWIN_PROMPT = """あなたは{role}です。
次の{src_name}のショート動画台本を、{country}の視聴者向けに{dst_name}で作り直してください。

## 絶対条件
- シーン数は必ず {n} 個、順番も内容も同じにする（映像を使い回すため。シーン i の映像はシーン i の内容と一致している）。
- 各シーンの長さ（読み上げ秒数）は元とほぼ同じに。1シーンあたり元の文字数の±20%以内を目安。
- 直訳ではなく、{country}の人が自然に感じる表現・語順・補足にする（{country}の視聴者が知らない固有名詞は短く補足）。
- 事実（数字・日付・人名）は変えない。
- "screen"（画面に出す見出し類）と、各シーンの rank_label / chapter / banzuke / name / record / kimarite /
  player / team も同じキーのまま{dst_name}にする
  （文字数は元と同じくらいに短く）。story / rank / year の値はそのまま。

## 言語ルール
{lang_rules}
- 字幕チャンク: 1チャンク=1〜3行、1行は最大{line_max}文字、改行は "\\n"。チャンクを全部つなげるとそのシーンのナレーション。
- 元のチャンクに強調記号〔〕【】《》があれば、同じ意味の語に同じ記号を付けて残す（tts には付けない）。
- tts: 読み上げ用テキスト。{tts_rule}。
{anchor}
## 元の台本（JSON）
{src_json}

## 出力（JSONのみ）
```json
{{"title": "{dst_name}のタイトル", "screen": {{...元と同じキー...}},
  "scenes": [{{"chunks": ["..."], "tts": "...", "rank_label": "...", "chapter": "..."}}]}}
```
"""


def localize(pid: str, log) -> None:
    p = P.load(pid)
    L = LG.get(p.get("lang"))
    S = LG.get(p.get("twin_from_lang"))
    gen = GENRES.get(p.get("genre") or "sports", GENRES["sports"])
    n = len(p["scenes"])
    labels = ("story", "rank", "rank_label", "year", "chapter",
              "banzuke", "name", "record", "kimarite", "score", "minute", "player", "team", "stat")
    src_json = json.dumps({"title": p.get("title", ""), "screen": p.get("screen") or {},
                           "scenes": [{"no": i + 1, "chunks": s.get("chunks", []),
                                       **{k: s[k] for k in labels if s.get(k) not in (None, "")}}
                                      for i, s in enumerate(p["scenes"])]},
                          ensure_ascii=False, indent=1)
    anchor = ("\n## 語り手（ニュース）\n" + L["anchor"] + "\n") if p.get("genre") == "news" else ""
    prompt = TWIN_PROMPT.format(role=gen["role"].format(country=L["country"]) + "の人気ナレーション作家",
                                src_name=S["name"], dst_name=L["name"], country=L["country"], n=n,
                                lang_rules=L["rules"], line_max=L["line_max"], tts_rule=L["tts_rule"],
                                anchor=anchor, src_json=src_json)
    data = None
    for attempt in range(2):
        log(f"Đang nhờ {writer_name(p)} viết lại content sang {L['vi']} ({n} cảnh, giữ nguyên ảnh/video)...", 0.2)
        data = as_dict(extract_json(ask_writer(p, prompt, log, timeout=600)), "scenes")
        if len(data.get("scenes", [])) == n:
            break
        log(f"  {writer_name(p)} trả về {len(data.get('scenes', []))} cảnh, cần đúng {n} → thử lại")
    scenes_new = data.get("scenes", [])
    if len(scenes_new) != n:
        raise RuntimeError(f"Không giữ được đúng {n} cảnh, thử lại nhé.")

    def apply(pp):
        pp["title"] = data.get("title") or pp.get("title", "")
        if isinstance(data.get("screen"), dict) and data["screen"]:
            pp["screen"] = data["screen"]
        for s, ns in zip(pp["scenes"], scenes_new):
            s["chunks"] = [c.strip() for c in ns.get("chunks", []) if str(c).strip()] or s["chunks"]
            s["tts"] = (ns.get("tts") or "").strip()
            for k in ("rank_label", "chapter", "banzuke", "name", "record", "kimarite", "player", "team", "stat"):
                if ns.get(k):
                    s[k] = ns[k]
            for k in ("audio", "duration", "audio_text", "audio_stale"):
                s.pop(k, None)
        pp["script_approved"] = False
        pp["tiktok"] = None
        pp["output"] = ""
    P.update(pid, apply)
    log(f"Xong bản {L['vi']}. Ảnh/video đã giữ nguyên. Tiếp theo: duyệt content → đọc giọng → xuất video.", 1.0)


# ---------------------------------------------------------------- GỢI Ý Ý TƯỞNG
IDEA_PROMPT = """今日は{date}です。あなたは{country}のTikTok / YouTube Shorts で伸びる企画を考えるプロデューサーです。
{country}の視聴者（{people}）向けに、次のニッチで「今つくるべき」縦型ショート動画の企画を{count}本考えてください。

- ニッチ: {niche}
- ジャンル: {genre_rule}

## 条件
- WebSearch で最近（ここ1〜2週間）の話題を調べ、旬のネタを半分以上入れる。残りは時期を問わず伸びる定番ネタ。
- 写真・映像が多く手に入るテーマを優先（静止画とYouTube映像で作る動画のため）。
- 事実ベースで作れるものだけ。未確認の噂・ゴシップ、炎上しやすい政治・歴史・領土問題は避ける。
- タイトルは{lang_name}で、最初の15文字で気になるように。
- 下の「例」は型（切り口の作り方）の説明だけ。例に出てくる人物・会社・題材そのものは企画に使わない。
- {count}本はすべて別の主役（人物・チーム・会社・出来事）にする。同じ人物の別エピソードを2本入れない。
  時代（昔〜最近）・分野・切り口の型（意外な過去 / 誕生秘話 / 逆転劇 / 名言の裏側 / 引き際 / ライバル / 素顔）もばらけさせる。
{variety}
{avoid}
- sports / biography の企画は、再生数の多い「雑学・裏話」型を中心にする:
  誰もが知っている有名人物の「知られていない一面」1つに絞った切り口
  （例:「落合博満が試合中ずっと無表情だった本当の理由」「リベラの魔球カットボールは偶然生まれた」
  「4年で2勝の男が野村再生工場の最高傑作になるまで」）。経歴紹介だけの企画は避ける。
  topic には、その切り口・使えるフックの型（比較 / 「〜した人がいる」 / 実際のセリフ / 衝撃の数字）・
  裏付けになる出典（本人インタビュー・報道）を書く。
- brand（企業・ブランド）の企画は「今の姿と意外な過去のギャップ」1つに絞る
  （例:「任天堂は元々花札の会社だった」「チキンラーメンは裏庭の小屋で生まれた」「삼성의 시작은 대구의 작은 상회」）。
- history（歴史）の企画は「歴史のヤバい雑学」チャンネルの型: 制度・刑罰・風習・暮らしの「エグい実態」を
  時代を追って語れるテーマを優先（例:「島流しの刑の実態」「切腹の本当のルール」「江戸時代の離婚事情」「参勤交代のヤバい出費」
  「戦国時代の首実検」「조선시대 곤장의 실체」「조선 왕의 하루」）。人物なら「教科書のイメージと意外な素顔のギャップ」
  （例:「織田信長は甘党だった」）。タイトルは友達に話すような口調（「実は〇〇ってかなりエグかった」「〇〇のヤバすぎる実態」）。
  topic には、時代ごとのエピソード（人物名・理由・結果）と、冒頭で予告して最後に回収する「一番バカバカしい・おもしろい話」を書く。
  日韓の歴史認識問題・戦争責任・領土問題は避ける。
- eスポーツ（LoL / Faker / T1 / 格闘ゲーム）の企画は sports として、伝説のプレーの裏側・引退しない理由・復活劇など1つの切り口に絞る。
- genre は sports / biography / brand / history / news / general / ranking のどれか。ranking の場合は ranking_n（3〜10）も入れる。

## 出力（JSONのみ、話題性の高い順）
```json
[{{"title": "{lang_name}のタイトル", "title_vi": "Tiêu đề tiếng Việt", "genre": "sports", "subject": "主役の正式名（人物名・会社名など）",
   "sport": "主役の競技・分野の英字ID（{sport_ids} のどれか。当てはまらなければ other）",
   "ranking_n": null, "topic": "台本作成AIへのメモ（何を・どの切り口で・重要な事実）",
   "why_vi": "Vì sao nên làm (1 câu tiếng Việt)", "timely": true, "score": 8}}]
```
"""

GENRE_RULE = {"any": "自由（企画に合うものを選ぶ）", "sports": "sports のみ", "biography": "biography のみ",
              "brand": "brand のみ（企業・ブランド・商品の誕生秘話・裏話）",
              "history": "history のみ（制度・刑罰・風習・暮らしのヤバい実態、歴史上の人物の意外な素顔）",
              "news": "news のみ（最新ニュース）", "general": "general のみ（雑学・解説）",
              "ranking": "ranking のみ（TOP N 形式）"}


def _search_rule(n: int, extra: str = "") -> str:
    return (f"\n## 調べ方の上限（時間切れを防ぐため必ず守る）\n- WebSearch は合計{n}回まで、WebFetch は合計{max(2, n // 2)}回まで。1回の検索で複数の企画の材料を集める。\n"
            "- 開けないページは追わず、別の検索結果の要約で判断する。同じ事実を何度も確認し直さない（細かい事実確認は台本を作る時にもう一度行う）。\n"
            "- 確認が足りない企画は無理に調べ続けず、別の企画に差し替える。上限に達したら、すぐに最終回答の JSON を出力する。\n" + extra)


def _ask_round(prompt: str, platform: str, n: int | None = None, avoid: list[str] | None = None,
               timeout: int = 600, searches: int = 8) -> str:
    """1 lượt hỏi ý tưởng. n: chỉ xin n ý tưởng (lượt bù); avoid: ý tưởng đã có ở lượt trước (không đưa lại)."""
    extra = f"- 今回は急ぎ: 企画の数は上の指定にかかわらず{n}本だけにする。\n" if n else ""
    if avoid:
        extra += ("- 次の企画・人物はこの回ですでに出したので、同じ人物・同じ話・似たタイトルは1本も出さない: "
                  + " / ".join(dict.fromkeys(a for a in avoid if a))[:2000] + "\n")
    return ask(PF.idea_prompt(prompt, platform) + _search_rule(searches, extra), tools=["WebSearch", "WebFetch"], timeout=timeout)


def ask_ideas(prompt: str, platform: str, timeout: int = 600, searches: int = 8, few: int = 5) -> str:
    """Hỏi ý tưởng có tra web. Giới hạn số lần tra để không kéo dài cả chục phút; vẫn quá giờ → tự thử lại 1 lần bản gọn."""
    rule = _search_rule
    base = PF.idea_prompt(prompt, platform)
    try:
        return ask(base + rule(searches), tools=["WebSearch", "WebFetch"], timeout=timeout)
    except ClaudeTimeout:
        print(f"    ⏱️ Gợi ý ý tưởng quá {timeout // 60} phút → thử lại bản gọn ({few} ý tưởng, tra ít hơn)...", flush=True)
        return ask(base + rule(3, f"- 今回は急ぎ: 企画の数は上の指定にかかわらず{few}本だけにする。\n"), tools=["WebSearch", "WebFetch"], timeout=360)


# ---- chống trùng: nhớ các ý tưởng đã gợi ý + các video đã làm
def _hist_file():
    from .config import ROOT
    return ROOT / "library" / "idea_history.json"


def _load_history(platform: str = "tiktok") -> list[dict]:
    try:
        return PF.load_side(_hist_file(), platform)
    except Exception:  # noqa: BLE001
        return []


def _save_history(items: list[dict], platform: str = "tiktok") -> None:
    PF.save_side(_hist_file(), platform, items[-400:])


def _norm(s: str) -> str:
    import re as _re
    return _re.sub(r"[\s　・、。,.!！?？「」『』（）()〔〕【】《》\-—:：]+", "", (s or "").lower())


def _grams(s: str) -> set:
    s = _norm(s)
    return {s[i:i + 3] for i in range(max(1, len(s) - 2))}


def _similar(a: str, b: str, limit: float = 0.45) -> bool:
    ga, gb = _grams(a), _grams(b)
    return bool(ga and gb) and len(ga & gb) / len(ga | gb) >= limit


def made_history() -> list[dict]:
    """📚 Sổ các video ĐÃ LÀM (lưu vĩnh viễn ở library/made_history.json, Facebook: made_history_facebook.json): đồng bộ từ projects/ và thùng rác mỗi lần gọi,
    nên video đã xóa (kể cả xóa hẳn) vẫn được nhớ → không gợi ý lại; mang sang máy khác bằng 💾 Sao lưu."""
    from .config import LIBRARY, PROJECTS, ROOT
    f = LIBRARY / "made_history.json"
    hist = []
    for pf in PF.PLATFORMS:
        try:
            hist += PF.load_side(f, pf)
        except Exception:  # noqa: BLE001
            pass
    by_id = {h.get("id"): h for h in hist}
    changed = set()              # nền tảng có thay đổi → chỉ ghi lại file đó
    from . import project as _P

    def made_rec(p):
        subs = []
        for s in (p.get("scenes") or [])[:3]:
            w = (s.get("who") or "").split("、")[0].split(",")[0].strip()
            if w and w not in subs:
                subs.append(w)
        return {"id": p.get("id") or "", "title": p.get("title") or "", "topic": (p.get("topic") or "")[:200],
                "subjects": subs, "lang": p.get("lang") or "ja", "sport": p.get("sport") or "", "platform": PF.of(p),
                "url": (p.get("article") or {}).get("url", ""), "date": (p.get("id") or "")[:8]}
    for pj in list(PROJECTS.glob("*/project.json")) + list((ROOT / "trash").glob("*/project.json")):
        try:      # chỉ đọc lại file đã đổi (bộ nhớ đệm theo thời gian sửa file)
            rec = _P.summary(pj, "made", made_rec)
        except Exception:  # noqa: BLE001
            continue
        rec["id"] = rec["id"] or pj.parent.name
        rec["subjects"] = list(rec["subjects"])
        old = by_id.get(rec["id"])
        if old is None:
            hist.append(rec)
            by_id[rec["id"]] = rec
            changed.add(PF.of(rec))
        elif any(old.get(k) != rec[k] for k in ("title", "topic", "subjects", "url")):
            old.update(rec)
            changed.add(PF.of(rec))
    for pf in changed:
        PF.save_side(f, pf, [h for h in hist if PF.of(h) == pf])
    return hist


def used_material(platform: str = "tiktok") -> tuple[list[str], list[str]]:
    """Tính riêng từng nền tảng: chuyện đã làm ở TikTok vẫn gợi ý được cho 📘 Facebook.
    (tiêu đề / chủ đề đã dùng, nhân vật bị cấm). Không cấm nhân vật nào: người cũ làm lại lúc nào cũng được, chỉ cần khác chuyện
    (chuyện cũ chặn ở dedupe + told_stories)."""
    titles = []
    for h in sorted(made_history(), key=lambda h: str(h.get("id") or "")):    # cũ → mới (mới nhất ở cuối)
        if PF.of(h) != platform:
            continue
        titles += [h.get("title") or "", h.get("topic") or ""]
    titles += [h.get("title", "") for h in _load_history(platform)[-200:]]
    titles = [t for t in dict.fromkeys(t.strip() for t in titles) if t]
    return titles, []


def told_stories(platform: str = "tiktok") -> list[dict]:
    """Từng chuyện đã kể / đã gợi ý kèm nhân vật: {subject, title, topic, made} – để người cũ quay lại mà không kể lại chuyện cũ."""
    out = []
    for h in sorted(made_history(), key=lambda h: str(h.get("id") or "")):
        if PF.of(h) == platform:
            out += [{"subject": w, "title": h.get("title") or "", "topic": h.get("topic") or "", "made": True,
                     "lang": h.get("lang") or "ja"} for w in h.get("subjects") or []]
    return out + [{"subject": h["subject"], "title": h.get("title") or "", "topic": "", "made": False}
                  for h in _load_history(platform) if h.get("subject")]


def _same_person(a: str, b: str) -> bool:
    """大谷翔平 = 大谷翔平（ドジャース） = 앤서니 조슈아 (Anthony Joshua). Tên quá ngắn thì phải giống hệt."""
    a, b = sorted((_norm(a), _norm(b)), key=len)
    return bool(a) and (a == b or (len(a) >= 3 and a in b))


_AMOUNT = re.compile(r"\d[\d,.]*\s*(?:千|천)?\s*(?:万|億|兆|만|억|조|円|원|ドル|달러|ユーロ|유로|€|\$|£|Mio|million|euro)", re.I)


def _same_story(x: dict, old: dict) -> bool:
    """Cùng nhân vật: tiêu đề na ná (không tính tên) hoặc cùng một số tiền → coi là chuyện cũ."""
    def bare(t):
        t = _norm(t)
        for n in (x.get("subject"), old.get("subject")):
            t = t.replace(_norm(n or "") or "\0", "")
        return t
    a = bare(x.get("title", ""))
    for t in (old.get("title"), old.get("topic")):
        ga, gb = _grams(a), _grams(bare(t or ""))
        if a and t and len(ga & gb) / len(ga | gb) >= 0.3:
            return True
    money = lambda t: {re.sub(r"[\s,]", "", m) for m in _AMOUNT.findall(t or "")}  # noqa: E731
    return bool(money(x.get("title")) & money(f"{old.get('title')} {old.get('topic')}"))


def _avoid_block(titles: list[str], subjects: list[str], platform: str = "tiktok", lang: str = "") -> str:
    told = told_stories(platform)
    if not titles and not subjects and not told:
        return ""
    out = ["\n## 使わないもの（既に動画にした・最近提案した。重複・言い換えもNG）"]
    if subjects:
        out.append("- 今回は主役にしない人物・会社: " + "、".join(subjects[-80:]))
    by: dict[str, list[str]] = {}
    made = [h for h in told if h["made"]]
    few = len(made) < 200                    # làm nhiều rồi thì ghi gọn lại để AI thấy được nhiều người hơn
    for h in sorted(made, key=lambda h: not lang or h["lang"] == lang):      # người đã làm ở nước đang chọn nằm cuối = được giữ lại
        t = h["title"][:40] + (f"（{h['topic'][:50]}）" if few and h["topic"] and h["topic"] != h["title"] else "")
        ts = by.pop(h["subject"], [])          # người làm gần đây nhất nằm cuối danh sách
        by[h["subject"]] = ts + ([t] if t not in ts else [])
    if by:
        out.append("- 人物ごとの、もう動画にした話（下の人物は「まったく別の話」なら、また主役にしてよい。有名な人ほど話は多い: お金・家族・"
                   "生い立ち・けが・恩師・ライバル・引き際など。同じ出来事・同じ金額・同じセリフの話を言い換えただけのものはNG）:\n"
                   + "\n".join(f"  - {w}: " + " / ".join(ts[-6:]) for w, ts in list(by.items())[-300:]))
    recent = list(dict.fromkeys(h["subject"] for h in told if not h["made"]))[-30:]
    if recent:
        out.append("- 最近提案したばかりの人物（なるべく別の人物を先に。使うなら別の話で）: " + "、".join(recent))
    if titles:
        out.append("- 既出の企画: " + " / ".join(t[:40] for t in titles[-60:]))
    return "\n".join(out) + "\n"


VARIETY = [
    "1980年代〜90年代の題材を2本以上", "2000年代の題材を2本以上", "ここ5年の題材を2本以上",
    "引退後・晩年の話を1本", "デビュー前・無名時代の話を1本", "ライバル・師弟関係の話を1本",
    "家族・恩人がカギの話を1本", "失敗・挫折から逆転した話を1本", "記録の裏にある意外な数字の話を1本",
    "名言・セリフの裏側の話を1本", "あまり知られていない名脇役・裏方の話を1本", "海外で活躍した人物の話を1本",
]


def dedupe(items: list[dict], titles: list[str], subjects: list[str], key_title="title", key_subject="subject", platform: str = "tiktok", multi: bool = False):
    """multi: cho nhiều chuyện của cùng 1 người trong 1 lượt (bạn gõ yêu cầu riêng, VD "10 chuyện về X").
    Bỏ ý tưởng trùng. subjects: nhân vật bị cấm (nếu có). Nhân vật cũ được quay lại nếu là chuyện khác."""
    out, seen_sub = [], {_norm(s) for s in subjects}
    told = told_stories(platform)
    owner: dict[str, list[str]] = {}
    for h in told:
        for u in (h["title"].strip(), h["topic"].strip()):
            owner.setdefault(u, []).append(h["subject"])
    for x in items:
        t, s = x.get(key_title, ""), _norm(x.get(key_subject, ""))
        if s and not multi and (s in seen_sub or any(_same_person(s, u) for u in subjects)):
            continue
        who = s or x.get("subject", "")
        if who and any(_same_person(who, h["subject"]) and _same_story(x, h) for h in told):
            continue
        # tiêu đề na ná nhưng là chuyện của NGƯỜI KHÁC ("A と恩師との約束" / "B と恩師との約束") → không phải trùng
        def dup(u, whose):
            whose = [w for w in whose or [] if w]
            if not whose and len(s) >= 2 and s in _norm(t):    # chủ đề không có nhân vật (đồ vật, nước, hãng…): so theo chính thứ đó
                nu = _norm(u)                                   # "昭和40年の銭湯はいくら" / "昭和40年のラーメンはいくら" → khác nhau
                return s in nu and (_similar(t, u) or _similar(_norm(t).replace(s, ""), nu.replace(s, ""), 0.3))
            return _similar(t, u) and (not who or not whose or any(_same_person(who, w) for w in whose) or _norm(t) == _norm(u))
        if any(dup(u, owner.get(u)) for u in titles) or any(dup(o.get(key_title, ""), [o.get("subject") or ""]) for o in out):
            continue
        out.append(x)
        if s:
            seen_sub.add(s)
    return out


# Kiểu video bóng chày đã NỔ VIEW trên kênh của bạn → gợi ý ý tưởng / tìm chuyện đời ưu tiên kiểu này
BASEBALL_HIT = """
## このチャンネルで実際に一番伸びた野球動画の型（野球の企画は4割以上をこの型にする）
- 実例:「毎年1000万円×4年。辰己涼介が明かした両親とのお金の問題」
- 型:【具体的な金額・数字】。【選手名】が明かした【親・妻・家族・恩人】との【お金・生活・人生】の問題 / 約束 / 決断
- 伸びた理由: ①冒頭の「金額×年数」で一瞬で規模が分かる ②「本人が明かした」告白なので信頼でき、続きが気になる
  ③親・家族・お金は35歳以上が自分の人生と重ねやすく、プレーや成績を知らない人でも最後まで見られる。
- 題材はこの5つだけ: 年俸・契約金・お金の使い道 / どんな家庭で育ったか（生い立ち・家計・故郷）/ 親の育て方・教え /
  周りの人との関係（親・兄弟・妻・子ども・恩師・監督・チームメイト）/ 人生の出来事（挫折・決断・恩返し・別れ）。
  試合のプレーや成績の話にはしない。
  例: 親への仕送り・家を建てた・借金を肩代わり、ドラフト前の家計・親の苦労、父の教え・母の一言、恩師との約束、
  妻・子どものための決断、引退後のお金・第二の人生、親との確執と和解。
- 出典は本人のテレビ出演・YouTube・インタビュー・著書で「本人が語った」話だけ。週刊誌のうわさ・推測・家族を責める書き方は避ける。
- 特に伸びるのは「やりとり（セリフの応酬）」が残っている話: 本人が番組・YouTube・SNSで、誰に何を言われ、何と返したかを
  具体的に語っているもの。相手側のコメント・反論が報道されていればなお良い。
- タイトルの型（実例の別バージョン）:「【金額】が返ってこなかった男」「【金額】を断った男」「親に【金額】を渡し続けた男」など。
- topic には、本人がどこで語ったか（番組名・日付・媒体）、具体的な金額・年数、やりとりのセリフ、相手側の言い分を書く。

## 他に伸びている野球動画の型（WebSearch で最新シーズンを確認）
- comeback（復活）: 一度成績が落ちた名選手が、移籍・手術・フォーム改造などで今季よみがえった話。
  タイトル例:「ノーラン・アレナドがフェニックスでよみがえった」「〇〇は終わっていなかった」。成績の落ち込みと復活を数字で比べられるもの。
- farewell（引退・お別れ）: 今季・最近引退した名選手の、キャリアと最後の試合（家族・ファンとの場面）。
  タイトル例:「バーランダーは最後までバーランダーだった」「〇〇、最後の打席」。シーズン終盤〜オフは特に旬。
- 各企画に "story_type" を付ける: zatsugaku（雑学・裏話）/ money（お金と家族）/ comeback（復活）/ farewell（引退）。"""
SUMO_IDEAS = """
## 大相撲の企画（視聴者は35歳以上の伝統的な相撲ファン。NHKの中継に親しみ、昭和の思い出・歴史・伝統文化・健康・
## 食・人生の物語が好き）。次の型にばらけさせ、各企画に "story_type" を付ける。
## このチャンネルで実際に伸びたのは sumo_money（例:「懸賞1本7万円。だが勝ち力士が土俵で受け取る現金は1万円だけ」）→ 3割以上をこの型に:
- sumo_money（中継で誰もが見てきた光景の裏のお金: 懸賞金の内訳・力士の給料・優勝賞金・三賞・褒賞金・引退金・年寄株・
  化粧まわしや綱の値段・部屋の運営費。タイトルは「【表向きの数字】。だが【意外な本当の数字】」の形。最新の変更・記録があれば優先）
- sumo_showa（昭和の名勝負・黄金時代: 栃若・柏鵬・千代の富士・若貴ブーム。例:「昭和の大相撲、日本中が熱狂した名勝負5選」）
- sumo_life（力士の人生ドラマ、朝ドラのように: 貧しい生い立ち・出世・けが・引退後の親方やちゃんこ店。
  例:「貧しい少年が横綱になるまで」「引退した力士はその後どうなったのか」。外国出身力士の物語も: 言葉も分からず来日した日・
  母国の家族への仕送り・日本国籍を取って親方へ。例:「日本語ゼロで来日したウクライナの少年が、2年で大関になるまで」）
- sumo_then（昭和と今を数字で比べる。sumo_money と同じく伸びやすいので1〜2割: 懸賞金1本・横綱の月給・優勝賞金・
  国技館の席の値段・力士の平均体重。例:「昭和50年の懸賞1本は1万5千円。今は7万円」「千代の富士の月給、今の横綱と比べたら」）
- sumo_judge（物言い・行司・取り直しの舞台裏を落ち着いて。例:「行司が差し違えると、なぜ進退伺を出すのか」
  「物言いの5分間、土俵下で何が話されているのか」「史上最も長い取り直し」。力士・行司を責めない）
- sumo_ritual（しきたりの意味を1つの問いで: 塩・土俵入り・行司・吊り屋根・四股・懸賞金。例:「なぜ力士は塩をまくのでしょうか？」）
- sumo_chanko（相撲部屋のちゃんこ鍋を家庭で: 野菜たっぷり・たんぱく質・食べやすい。健康効果を言い過ぎない。
  例:「相撲部屋のちゃんこ鍋、家で作れる簡単レシピ」）
- タイトルは落ち着いた「です・ます」調や体言止め。煽り・スキャンダル・八百長のうわさは扱わない。"""
SUMO_WORDS = ("相撲", "sumo", "力士", "横綱", "씨름", "스모")

MONEY_ONLY = """
## 今回の指定（最優先。上の条件と食い違う時はこちらに従う）
- 企画はすべて「お金」が中心の話にする（story_type: money）。試合のプレー・名場面・逆転劇・記録・戦術・
  「〇〇の瞬間」のような試合の状況の企画は1本も入れない。
- 少なくとも5割は、タイトルに具体的な金額を入れる（円・万円・億円・ドル・ユーロ・ウォン）。
  例:「年俸〇億円を蹴って〇〇に残った男」「移籍金〇億円。その半分を親に渡した」
  「月給〇万円の下積み時代」「親に建てた〇千万円の家」「〇百万円の借金を返し終えた日」。
- 豪快なお金の使い方・散財（高級車・豪邸・時計・ジェット・豪遊・大盤振る舞い・浪費して破産）は**別の型なので1本も入れない**。
  お金の話は「家族・恩人・人生の決断」と結びつける。**6割以上は、父・母・妻・子ども・兄弟・祖父母が
  はっきり登場する家族の話**にする（契約更改・FA・移籍の金額だけの話は2割まで）。
- 残りは、お金と結びついた家族・生い立ち・親の教え（例:「貧しかった家で父が言った一言」「仕送りを続けた母」）。
- 金額・話の出どころは、本人が番組・YouTube・インタビュー・著書で語ったもの、または大手報道で確認できたものだけ。
  topic には金額の出典（媒体・日付）と本人の言葉を書く。推測の金額は書かない。
- 競技ごとの題材のヒント: サッカー（移籍金・年俸・欧州移籍・代表の手当）/ バスケ（NBA契約・Bリーグの年俸・
  2ウェイ契約）/ ボクシング（ファイトマネー・世界戦の報酬・ジム経営・引退後の生活）/ eスポーツ（大会賞金・年俸・
  チーム契約）/ 野球（年俸・契約金・FA・ポスティング）/ """ + FIELDS.MONEY_HINTS + """。
- genre は sports か biography。"""
FAMILY_ONLY = """
## 今回の指定（最優先。上の条件と食い違う時はこちらに従う）
- 企画はすべて「家族の話」（story_type: money）: 父・母・妻・子ども・兄弟・祖父母のうち誰か1人が、もう1人の主役としてはっきり登場する。
- 相手をばらけさせる: 父の教え・厳しさ / 母の苦労・弁当・仕送り / 妻との出会い・支え・ひと言 / 子どもが生まれて変わったこと・子どもの言葉 /
  兄弟・祖父母 / 親子で同じ道 / 親との確執と和解 / 親への恩返し。同じ相手（例: 父）の話は全体の4割まで。
- 1本につき、忘れられない場面かセリフを1つ中心に置く。タイトルには家族の誰かと、その場面・言葉・数字のどれかを入れる
  （例:「父は一度も褒めなかった。引退の日までは」「母が隠していた督促状」「妻のひと言で、〇〇は手術を決めた」「娘に見せたくて続けた、41歳の1年」）。
- 契約・年俸のニュース、試合のプレー・記録・戦術、豪快な散財の企画は1本も入れない。お金は家族の事情を伝えるためだけに使う。
- 本人または家族が番組・YouTube・インタビュー・著書で公に語った話だけ。topic に出典（媒体・時期）と実際の言葉を書く。
  離婚・不倫・病気・確執のうわさ、本人が公表していない家族の情報、未成年の子どもの名前や学校は扱わない。家族を悪者にしない。
- genre は sports か biography。"""
SALARY_ONLY = """
## 今回の指定（最優先。上の条件と食い違う時はこちらに従う）
- 企画はすべて「年俸・契約金・賞金・ボーナス」の話（story_type: money）。タイトルには必ず具体的な金額を入れる。
- 題材をばらけさせる: 年俸の上がり下がり（〇倍・〇割減）/ 新人の契約金と最低年俸 / 二軍・育成の給料 / 優勝やタイトルのボーナス（配当金・報奨金・
  出来高・インセンティブ・MVPの賞金や副賞）/ FA・複数年契約の中身 / 大金を断った理由 / 契約更改の席でのやりとり / 税金を引いた手取り /
  昔と今の年俸 / 引退後の年金や仕事の収入。契約したばかりのニュースの繰り返しは3割まで。
- 野球の韓国（KBO）なら: 최저연봉・신인 계약금・FA 계약금と옵션・비FA 다년계약・샐러리캡・한국시리즈 우승 배당금・메리트（승리 수당）の歴史・
  골든글러브や MVP の상금・부상 など。日本（NPB）なら: 契約更改・出来高・最低年俸・日本シリーズの分配金・タイトル料・年俸の減額制限 など。
- 金額は球団・リーグの公式発表か大手報道で確認できたものだけ。推定年俸は「推定」と書く。topic に年・金額・出典と、その金額になった事情を書く。
- 数字の羅列にせず、「誰が・なぜ・その金額を前にどうしたか」という人の話にする。散財・豪遊の企画、試合の名場面だけの企画は入れない。
- genre は sports か biography。"""
SPEND_ONLY = """
## 今回の指定（最優先。上の条件と食い違う時はこちらに従う）
- 企画はすべて「豪快すぎるお金の使い方」（story_type: spend）: 稼いだお金を何に・いくら・どう使ったか。
  豪邸・高級車・時計・宝石・プライベートジェット・趣味・パーティー・チームメイトへのおごり・家族や故郷への大盤振る舞い・
  ファンへのプレゼント・寄付・失敗した投資・使いすぎた代償（破産・売却）。「この人、ここまでやるか」という痛快さと気前のよさ。
- 試合のプレー・名場面・記録・戦術の企画は1本も入れない。
- 少なくとも8割は、タイトルに具体的な金額か数（台・本・人・日）を入れる。
  例:「高級車12台を一括購入。〇〇の金銭感覚」「チーム全員に300万円の時計を配った男」「1晩で〇千万円。伝説のおごり」
  「年俸〇億円の使い道は、まさかの〇〇」「〇億円の豪邸を建てた3年後に手放した理由」「故郷の町に〇億円を配った男」。
- 金額・エピソードの出どころは、本人がテレビ・YouTube・SNS・インタビュー・著書で語ったもの、または大手報道だけ。
  topic に出典（媒体・時期）と具体的な金額・品物を書く。推測の金額は書かない。ギャンブルでの散財は扱わない。
- 見下す・からかう・嫉妬をあおる切り口にしない（「豪快」「気前がいい」「金銭感覚が桁違い」の方向で）。
- genre は sports か biography。"""
# ⚾ bóng chày tiếng Nhật / Hàn (mọi kiểu ý tưởng): nhân vật chính chỉ là cầu thủ của chính nước đó
BASEBALL_NAT = {
    "ja": """
## 野球の人物（最重要。上の条件・例と食い違う時はこちらに従う）
- 野球の企画の主役は日本人だけ（NPBの日本人選手・OB・監督、高校野球の日本人選手、MLBで活躍する／した日本人選手）。
- 外国人選手（助っ人外国人・MLBのアメリカ人など）や韓国人選手が主役の話は1本も入れない。ランキングも日本人選手だけで作る。
- 上の例に外国人選手が出ていても、型だけを借りて日本人選手の話を探す。事件・因縁の話も、主役（被害側でも仕返しする側でも）は日本人。
  外国人は対戦相手・審判・チームメイト・比較の数字として出てくるだけならよい。
- 野球の企画には必ず "subject_nat"（主役の国籍: JP / KR / US など2文字。複数なら "JP,US" のように全員）を付ける。
""",
    "ko": """
## 野球の人物（最重要。上の条件・例と食い違う時はこちらに従う）
- 野球の企画の主役は韓国人だけ（KBOの韓国人選手・OB・監督、高校野球の韓国人選手、MLB・NPBで活躍する／した韓国人選手）。
- 外国人選手（KBOの外国人選手・MLBのアメリカ人など）や日本人選手が主役の話は1本も入れない。ランキングも韓国人選手だけで作る。
- 上の例に日本人・外国人選手が出ていても、型だけを借りて韓国人選手の話を探す。事件・因縁の話も、主役（被害側でも仕返しする側でも）は韓国人。
  外国人は対戦相手・審判・チームメイト・比較の数字として出てくるだけならよい。
- 野球の企画には必ず "subject_nat"（主役の国籍: KR / JP / US など2文字。複数なら "KR,US" のように全員）を付ける。
""",
}
# 🥊 boxing tiếng Nhật / Hàn: không bó hẹp võ sĩ trong nước, lấy chuyện khắp thế giới (Mỹ, Anh, Đức, Pháp giữ gu riêng từng nước)
_BOX = """
## ボクシングの人物（重要。ニッチの書き方と食い違う時はこちらに従う）
- 世界中のボクシングの話を対象にする。{home}だけに絞らない。企画の半分以上は海外の選手・試合・出来事を主役にし、残りを{home}にする。
- 海外の題材: アメリカ・メキシコ・イギリス・フィリピン・ウクライナ・キューバ・プエルトリコ・アフリカなど、国も時代もばらけさせる。
  ヘビー級の伝説、メキシコの英雄、貧困や刑務所からの逆転、番狂わせ、因縁のライバル、巨額のファイトマネーとその後、
  名トレーナー、復帰戦、無名の挑戦者など。いつも同じ超有名選手（タイソン・メイウェザー・パッキャオ）ばかりにしない。
- {country}で知られていない選手でもよい。その場合はタイトルを名前に頼らず、数字・出来事・落差で引きつける。
- 海外の話は、BoxRec と現地の大手報道（ESPN・BBC・The Ring など）で確認し、topic に選手名の英語表記と、試合名・年を必ず書く
  （映像・写真を探すため）。
"""
BOXING_WORLD = {"ja": _BOX.format(home="日本人選手", country="日本"), "ko": _BOX.format(home="韓国人選手", country="韓国"),
                # 🇩🇪 nút 🌍 Boxing thế giới ở tab Đức: được kể võ sĩ nước ngoài (thắng luật "chỉ chuyện trong nước Đức" của tab Đức)
                "de": _BOX.format(home="ドイツ人選手（またはクリチコ兄弟・ハンブルクの Universum のようにドイツで戦った選手）", country="ドイツ")
                + "- この指定は下の「ドイツ国内の話題だけ」の条件より優先する（ボクシングの企画だけ）。タイトル・語り口はドイツの視聴者向けのまま。\n",
                "fr": _BOX.format(home="フランス人選手", country="フランス") + "- タイトル・語り口はフランスの視聴者向けのまま。\n",
                "en_gb": _BOX.format(home="イギリス人選手", country="イギリス") + "- タイトル・語り口はイギリスの視聴者向けのまま。\n"}
BOXING_WORDS = ("boxing", "ボクシング", "ボクサー", "복싱", "권투", "quyền anh", "boxen", "boxer")
NAT_CODE = {"ja": ("JP", "JPN"), "ko": ("KR", "KOR"), "de": ("DE", "GER"), "fr": ("FR", "FRA"),
            "en_gb": ("GB", "UK", "GBR", "ENG", "SCO", "WAL", "NIR")}

# 🌍 / 🇯🇵🇰🇷 chế độ THÊM (không thay chế độ cũ): bật bằng chữ trong ô Ngách (nút ở tab Nhật / Hàn)
#   ⚾ "cầu thủ khắp thế giới"  → bóng chày lấy cầu thủ mọi nước (bình thường: Nhật → cầu thủ Nhật, Hàn → cầu thủ Hàn)
#   🥊 "chỉ võ sĩ Nhật / Hàn"   → boxing chỉ võ sĩ nước đó (bình thường: boxing khắp thế giới)
# Ý tưởng tìm ở chế độ này mang dấu SCOPE_MARK ở đầu topic → bước viết content biết mà giữ đúng phạm vi.
BASEBALL_WORLD_WORDS = ("cầu thủ khắp thế giới", "世界中の野球選手", "전 세계 야구 선수")
BOXING_NAT_WORDS = ("chỉ võ sĩ nhật", "chỉ võ sĩ hàn", "chỉ võ sĩ đức", "chỉ võ sĩ pháp", "chỉ võ sĩ anh",
                    "日本人ボクサーだけ", "한국 복서만", "nur deutsche boxer")
SCOPE_MARK = {"world": "【主役の範囲: 世界中の野球選手（日本人・韓国人に限らない）】",
              "nat": "【主役の範囲: この国のボクサーだけ】",
              "rizin": "【主役の範囲: RIZIN（日本の総合格闘技MMA）のファイター】",
              "de_nat": "【主役の範囲: ドイツ人のサッカー選手だけ】",
              "fr_nat": "【主役の範囲: フランス人のサッカー選手だけ】",
              "gb_nat": "【主役の範囲: イギリス人のサッカー選手だけ】"}
# 🇩🇪🇫🇷🇬🇧 ⚽ tab Đức / Pháp / Anh: các nút bóng đá "chỉ cầu thủ nước đó" (giống bóng chày Nhật / Hàn) → luật + lọc quốc tịch
HOME_SOCCER = {
    "de": {"scope": "de_nat", "words": ("chỉ cầu thủ đức", "nur deutsche spieler"), "codes": ("DE", "GER"),
           "who": "ドイツ人", "where": "ドイツ代表・ブンデスリーガ・2. Bundesliga・3. Liga・海外でプレーするドイツ人・引退したレジェンド・女子代表・DDR（東ドイツ）時代の選手",
           "dual": "ドイツ代表を選んだ二重国籍の選手はドイツ人として扱う。",
           "press": "kicker・Bild・SPIEGEL・SZ・FAZ・Sport1・11Freunde", "nat_eg": "DE / AT / TR"},
    "fr": {"scope": "fr_nat", "words": ("chỉ cầu thủ pháp", "joueurs français uniquement"), "codes": ("FR", "FRA"),
           "who": "フランス人", "where": "フランス代表（レ・ブルー）・リーグ・アン・リーグ・ドゥ・海外でプレーするフランス人・引退したレジェンド・女子代表",
           "dual": "フランス代表を選んだ二重国籍の選手（海外県・旧植民地にルーツのある選手を含む）はフランス人として扱う。",
           "press": "L'Équipe・RMC Sport・Le Parisien・France Football・Canal+・Téléfoot", "nat_eg": "FR / BE / SN"},
    "en_gb": {"scope": "gb_nat", "words": ("chỉ cầu thủ anh", "british players only"), "codes": ("GB", "UK", "GBR", "ENG", "SCO", "WAL", "NIR"),
              "who": "イギリス人（イングランド・スコットランド・ウェールズ・北アイルランド）",
              "where": "イングランド代表（Three Lions）・スコットランド／ウェールズ／北アイルランド代表・プレミアリーグ・EFL（Championship 以下）・"
                       "ノンリーグ出身・海外でプレーするイギリス人・引退したレジェンド・女子代表（Lionesses）",
              "dual": "イギリスの代表を選んだ二重国籍の選手はイギリス人として扱う。アイルランド共和国の選手は主役にしない。",
              "press": "BBC Sport・Sky Sports・The Athletic・The Guardian・The Times・The Telegraph・talkSPORT", "nat_eg": "GB / ENG / SCO / IE"},
}
SOCCER_DE_NAT_WORDS = HOME_SOCCER["de"]["words"]
DE_NAT = HOME_SOCCER["de"]["codes"]
# 🥋 RIZIN / MMA Nhật: chế độ THÊM, dùng chung khung boxing (sport = "boxing": nhạc, màu, bố cục) nhưng luật & thuật ngữ MMA riêng
RIZIN_WORDS = ("rizin", "ライジン", "라이진")


def baseball_world(niche: str) -> bool:
    return any(w in (niche or "").lower() for w in BASEBALL_WORLD_WORDS)


def boxing_nat(niche: str) -> bool:
    n = (niche or "").lower()
    return any(w in n for w in BOXING_NAT_WORDS) and any(w in n for w in BOXING_WORDS)


def soccer_nat(niche: str, lang: str) -> bool:
    """⚽ nút "chỉ cầu thủ Đức / Pháp / Anh" ở đúng tab đó."""
    n = re.sub(r"không chỉ cầu thủ \w+", "", (niche or "").lower())
    return lang in HOME_SOCCER and any(w in n for w in HOME_SOCCER[lang]["words"])


def soccer_de_nat(niche: str, lang: str) -> bool:
    return lang == "de" and soccer_nat(niche, lang)


def home_nat_ok(x: dict, lang: str) -> bool:
    """Ý tưởng bóng đá "chỉ cầu thủ trong nước" có nhân vật chính là người nước khác → bỏ (AI không ghi quốc tịch → giữ)."""
    nats = re.findall(r"[A-Z]{2,3}", str(x.get("subject_nat") or "").upper())
    return all(n in HOME_SOCCER[lang]["codes"] for n in nats)


def de_nat_ok(x: dict) -> bool:
    return home_nat_ok(x, "de")


def rizin(niche: str) -> bool:
    return any(w in (niche or "").lower() for w in RIZIN_WORDS)


def scope_of(p: dict) -> str:
    """Phạm vi nhân vật của video: "world" (⚾ cầu thủ thế giới) / "nat" (🥊 chỉ võ sĩ trong nước) / "rizin" (🥋 RIZIN) / ""."""
    t = p.get("topic") or ""
    return next((k for k, m in SCOPE_MARK.items() if m in t), "")


_BB_WORLD = """
## 野球の人物（最重要。上の条件・例と食い違う時はこちらに従う）
- 世界中の野球選手を主役にする。{home}だけに絞らない。企画の半分以上は海外の選手（MLBのアメリカ人・中南米・キューバ・
  台湾・カナダ・オーストラリアなど。{other}も可）を主役にし、残りを{home}にする。国も時代もポジションもばらけさせる。
- {country}で知られていない選手でもよい。その場合はタイトルを名前に頼らず、金額・数字・出来事・落差で引きつける。
- 海外の選手は Baseball-Reference・MLB.com・現地の大手報道（ESPN・The Athletic など）で確認し、topic に選手名の英語表記と、
  球団名・年を必ず書く（映像・写真を探すため）。
- 企画には "subject_nat"（主役の国籍: US / DO / JP / KR など2文字）を付ける。
"""
BASEBALL_WORLD = {"ja": _BB_WORLD.format(home="日本人選手", other="韓国人選手", country="日本"),
                  "ko": _BB_WORLD.format(home="韓国人選手", other="日本人選手", country="韓国")}
_BOX_NAT = """
## ボクシングの人物（最重要。上の条件・例と食い違う時はこちらに従う）
- ボクシングの企画の主役は{who}だけ（現役の世界王者・日本／東洋太平洋王者・五輪選手・引退したレジェンド・トレーナー）。
- 海外の選手が主役の話は1本も入れない。海外の選手は対戦相手・比較の数字として出てくるだけならよい。
- 企画には必ず "subject_nat"（主役の国籍: {code} / US / MX など2文字）を付ける。
"""
BOXING_NAT = {"ja": _BOX_NAT.format(who="日本人ボクサー", code="JP"), "ko": _BOX_NAT.format(who="韓国人ボクサー", code="KR"),
              "de": _BOX_NAT.format(who="ドイツ人ボクサー", code="DE").replace("日本／東洋太平洋王者", "ドイツ王者・ヨーロッパ王者（EBU）")
              + "- ドイツ国籍の選手はドイツ人として扱う（例: 旧東ドイツ出身・移民の家庭の出身）。クリチコ兄弟（ウクライナ国籍）は主役にしない。\n"
              "- 確認先: BoxRec・BDB（Bund Deutscher Berufsboxer）・kicker・SPIEGEL・Bild・boxen.de・ARD / ZDF / RTL / Sat.1 / DAZN の報道。\n",
              "fr": _BOX_NAT.format(who="フランス人ボクサー", code="FR").replace("日本／東洋太平洋王者", "フランス王者・ヨーロッパ王者（EBU）")
              + "- フランス国籍の選手はフランス人として扱う（海外県・旧植民地にルーツのある選手を含む）。\n"
              "- 確認先: BoxRec・FFBoxe（Fédération française de boxe）・L'Équipe・RMC Sport・Le Parisien・Canal+ の報道。\n",
              "en_gb": _BOX_NAT.format(who="イギリス人ボクサー（イングランド・スコットランド・ウェールズ・北アイルランド）", code="GB")
              .replace("日本／東洋太平洋王者", "British・Commonwealth・European 王者")
              + "- イギリス国籍の選手はイギリス人として扱う。アイルランド共和国の選手は主役にしない。\n"
              "- 確認先: BoxRec・BBBofC（British Boxing Board of Control）・BBC Sport・Sky Sports・The Guardian・The Ring の報道。\n"}
_RIZIN = """
## RIZIN（日本の総合格闘技 MMA）の企画（最重要。上の条件・例と食い違う時はこちらに従う。ボクシングの企画は出さない）
- 主役は RIZIN に出たファイター（現役・引退・元王者・海外から来た選手・女子・YouTuber出身・他競技からの転向組）と、
  RIZIN を作った人たち（運営・トレーナー・ジム）。{home}を中心に、RIZIN で戦った海外の選手も2〜3割入れてよい。
- 前身の PRIDE・DREAM 時代とのつながり、大晦日（年末の大会）の歴史、他競技（キック・ボクシング・柔道・レスリング）からの挑戦、
  ボクシングの大物とのエキシビション、UFC など海外へ挑戦した選手とその後、なども題材にしてよい。
- 題材をばらけさせる: ファイトマネー・ボーナスとお金の話 / 生い立ち・家族・親の教え / 無名時代・アルバイト・ジム / 減量 /
  YouTube と格闘技の両立 / ライバル関係（因縁は試合外の言葉・関係として。試合中の反則・事件の話にはしない）/ 引退と復帰 / 引退後の人生。
- 日付・大会名（例: RIZIN.〇〇・大晦日の大会）・戦績・勝ち方は RIZIN 公式・Sherdog・Tapology・大手報道で確認し、topic に
  大会名・年・相手の名前を書く（映像を探すため）。ファイトマネーは本人の発言・大手報道で確認できたものだけ。推定は「推定」と書く。
- 各企画の "sport" は "boxing"（このツールでは格闘技全体をこのIDで扱う）。"subject_nat"（主役の国籍: JP / KR / BR / US など2文字）を付ける。
"""
RIZIN = {"ja": _RIZIN.format(home="日本人ファイター"), "ko": _RIZIN.format(home="韓国人ファイター（RIZIN・ROAD FC など）と日本人ファイター"),
         "en": _RIZIN.format(home="日本人ファイター"), "en_gb": _RIZIN.format(home="日本人ファイター")}
_SOCCER_NAT = """
## サッカーの人物（最重要。上の条件・例と食い違う時はこちらに従う）
- 企画の主役は{who}のサッカー選手・監督だけ（{where}も可）。{dual}
- 外国人選手が主役の話は1本も入れない。外国人選手は対戦相手・チームメイト・比較の数字として出てくるだけならよい。
- 本人の言葉は {press} のインタビュー、ポッドキャスト、テレビ番組、自伝で確認する。
- 企画には必ず "subject_nat"（主役の国籍: {nat_eg} など2〜3文字）を付ける。
"""
SOCCER_NAT = {k: _SOCCER_NAT.format(**v) for k, v in HOME_SOCCER.items()}
SOCCER_DE_NAT = SOCCER_NAT["de"]
SOCCER_SALARY = {
    "fr": """- フランスのサッカーなら: salaire mensuel brut（月給）・prime de signature（契約金）・primes de match / prime de victoire en Coupe du monde（勝利給・W杯ボーナス）・
  indemnité de transfert（移籍金）・clause libératoire・Ligue 2 / National の給料・アマチュアの défraiement・代理人の手数料 など。
""",
    "en_gb": """- イギリスのサッカーなら: weekly wage（週給 £○○ a week）・signing-on fee・appearance / win bonus・relegation / promotion clause・
  transfer fee・release clause・Championship / League Two の週給・non-league の part-time の報酬・代理人の手数料 など。
""",
}
SOCCER_DE_SALARY = SOCCER_SALARY["de"] = """- ドイツのサッカーなら: Jahresgehalt（年俸）・Handgeld（契約金）・Siegprämie / Meisterprämie / WM-Prämie（勝利給・優勝・W杯ボーナス）・
  Ablöse（移籍金）・Ausstiegsklausel（契約解除金）・2. Liga / 3. Liga の給料・Kreisliga の Aufwandsentschädigung・代理人の手数料 など。
"""
BOXING_MONEY = """
## ボクシングのお金（今回の題材）
- ファイトマネーの中身を具体的に: 4回戦・6回戦の報酬、日本／東洋王座戦、世界戦、ビッグマッチ（PPV・放映権・配信契約）の金額、
  ジム・マネジメントの取り分と手取り、スポンサー料、減量・合宿の費用、アルバイトをしながら戦った時代、引退後の収入。
- 金額は本人の発言・大手報道・公式発表で確認できたものだけ。推定は「推定」と書く。topic に年・金額・出典を書く。
"""
BOXING_MONEY_DE = BOXING_MONEY.replace("日本／東洋王座戦", "ドイツ王座・ヨーロッパ王座（EBU）戦").replace(
    "ビッグマッチ（PPV・放映権・配信契約）", "ビッグマッチ（RTL・ARD・ZDF・Sat.1 の放映権、Universum / Sauerland との契約、PPV・DAZN）")
BOXING_MONEY_WEST = {
    "de": BOXING_MONEY_DE,
    "fr": BOXING_MONEY.replace("日本／東洋王座戦", "フランス王座・ヨーロッパ王座（EBU）戦").replace(
        "ビッグマッチ（PPV・放映権・配信契約）", "ビッグマッチ（Canal+・RMC・DAZN の放映権、プロモーターとの契約、PPV）"),
    "en_gb": BOXING_MONEY.replace("日本／東洋王座戦", "British・Commonwealth・European 王座戦").replace(
        "ビッグマッチ（PPV・放映権・配信契約）", "ビッグマッチ（Sky Sports Box Office・BT Sport・DAZN の PPV、Matchroom / Queensberry との契約、Wembley の観客数）"),
}


def nat_ok(x: dict, lang: str) -> bool:
    """Ý tưởng bóng chày tiếng Nhật / Hàn có nhân vật chính là người nước khác → bỏ (AI không ghi quốc tịch → giữ)."""
    nats = re.findall(r"[A-Z]{2,3}", str(x.get("subject_nat") or "").upper())
    return lang not in NAT_CODE or all(n in NAT_CODE[lang] for n in nats)


# ⚡ Đã bỏ toàn bộ ý tưởng "sự cố / kịch tính trên sân" (theo yêu cầu): không gợi ý, AI vẫn đưa thì lọc bỏ.
# Video sự cố đã làm từ trước vẫn viết lại được (luật viết ở script_gen.TYPE_RULES["incident"] giữ nguyên).
NO_INCIDENT = """
## 今回は扱わない型（最優先）
- 試合中の事件・因縁のドラマ（誤審・疑惑の判定・退場・乱闘・報復・挑発と仕返し・審判との衝突・失格・反則騒動）の企画は1本も出さない。
  "story_type" に incident は使わない。
"""


def no_incident(x: dict) -> bool:
    """Ý tưởng KHÔNG phải kiểu ⚡ sự cố trên sân."""
    return str(x.get("story_type") or "").strip().lower() != "incident"


MONEY_ONLY_SUMO = """
## 今回の指定（最優先）
- 企画はすべて「お金と舞台裏」型（story_type: sumo_money）: 懸賞金の内訳・力士の給料・優勝賞金・三賞・褒賞金・
  引退金・年寄株・化粧まわしや綱の値段・部屋の運営費。タイトルは「【表向きの数字】。だが【意外な本当の数字】」の形で、
  必ず具体的な金額を入れる。試合の名場面の企画は入れない。"""


def _strip_between(text: str, start: str, end: str) -> str:
    i = text.find(start)
    j = text.find(end, i + 1) if i >= 0 else -1
    return text[:i] + text[j:] if i >= 0 and j > i else text
# các môn khác (trừ sumo): cũng làm kiểu "lương, gia đình & chuyện đời" như bóng chày
LIFE_WORDS = ("bóng rổ", "バスケ", "nba", "b.league", "kbl", "농구", "bóng đá", "サッカー", "j리그", "jリーグ", "k league",
              "축구", "boxing", "ボクシング", "복싱", "권투", "esports", "eスポーツ", "e스포츠", "faker", "lck", "valorant",
              "golf", "ゴルフ", "골프", "bóng chuyền", "バレー", "배구", "trượt băng", "フィギュア", "피겨", "bóng bàn", "卓球", "탁구",
              "tennis", "テニス", "테니스", "rugby", "ラグビー", "럭비", "marathon", "ekiden", "駅伝", "マラソン", "마라톤",
              "f1", "đua xe", "モータースポーツ", "레이싱",
              "premier league", "bundesliga", "ligue 1", "nfl", "super bowl", "bóng bầu dục", "cricket", "tour de france",
              "đua xe đạp", "cycling", "grand slam",
              "cầu lông", "badminton", "バドミントン", "배드민턴", "bắn cung", "archery", "アーチェリー", "양궁",
              "short track", "ショートトラック", "쇼트트랙", "rizin", "ライジン", "라이진", "総合格闘技",
              "プロレス", "프로레슬링", "wrestling", "競輪", "競艇", "ボートレース", "keirin", "경륜")
LIFE_IDEAS = """
## この競技でも伸びる型: 選手本人が明かした「お金・家族・生い立ち・人間関係・人生」の話（企画の3〜4割をこの型に）
- 実例（野球）:「毎年1000万円×4年。辰己涼介が明かした両親とのお金の問題」。同じ型をこの競技の選手で作る。
- 題材はこの5つだけ: 年俸・契約金・賞金・ファイトマネー・お金の使い道 / どんな家庭で育ったか / 親の育て方・教え /
  周りの人との関係（親・兄弟・妻・子ども・恩師・監督・チームメイト）/ 人生の出来事（挫折・決断・恩返し・別れ）。試合の成績の話にはしない。
- タイトルの型:「【金額・数字】。【名前】が明かした【誰】との【何】」「【金額】を断った男」「父の〇〇という教え」など。
- 出典は本人のテレビ出演・YouTube・インタビュー・著書で「本人が語った」話だけ。うわさ・推測・家族を責める書き方は避ける。
- この型の企画には "story_type": "money" を付ける（豪快なお金の使い方・散財の話は "spend"、それ以外は "zatsugaku"）。"""
BASEBALL_WORDS = ("野球", "プロ野球", "npb", "mlb", "kbo", "bóng chày", "야구", "baseball", "甲子園")


BASHO = [(1, "初場所", "両国国技館（東京）"), (3, "春場所（大阪場所）", "エディオンアリーナ大阪"), (5, "夏場所", "両国国技館（東京）"),
         (7, "名古屋場所", "IGアリーナ（名古屋）"), (9, "秋場所", "両国国技館（東京）"), (11, "九州場所", "福岡国際センター")]


def basho_hint(today=None) -> str:
    """Lịch 6 giải sumo: giải đang diễn ra / sắp tới → Claude gợi ý ý tưởng hợp thời điểm (đăng trước & trong giải)."""
    import datetime as _dt
    d = today or _dt.date.today()
    # giải bắt đầu khoảng chủ nhật thứ 2 của tháng lẻ, kéo dài 15 ngày
    cur = next((b for b in BASHO if b[0] == d.month), None)
    if cur and d.day <= 28:
        when = f"今は{cur[1]}の開催月（{cur[2]}、だいたい第2日曜から15日間）"
        nxt = cur
    else:
        nxt = next((b for b in BASHO if b[0] > d.month), BASHO[0])
        y = d.year + (1 if nxt[0] < d.month else 0)
        when = f"次は{y}年{nxt[0]}月の{nxt[1]}（{nxt[2]}、だいたい第2日曜から15日間）"
    return f"""
## 場所（本場所）のカレンダー（今日は{d.isoformat()}）
- {when}。企画の3割ほどは、この場所に合わせて「今」見たくなるものにする: その場所の懸賞本数・優勝賞金・
  昇進がかかる力士・新入幕や外国出身力士の物語・その会場や土地の昔の名勝負・名物（大阪＝春の荒れる場所、九州＝一年納め など）。
- 場所の前の週〜開催中に投稿すると伸びやすい。最新の番付・話題は WebSearch で確認する。各企画の "deadline_vi" に
  「đăng trước / trong {nxt[1]}」のように投稿の目安を書く。"""


def incident_ok(niche: str) -> bool:
    """⚡ sự cố chỉ có cho các môn thể thao (không có cho sumo, tỷ phú, ngôi sao Showa, lịch sử…)."""
    n = (niche or "").lower()
    return any(w in n for w in BASEBALL_WORDS + LIFE_WORDS) and not any(w in n for w in SUMO_WORDS)


REQUEST_BLOCK = """
## ユーザーの要望（最優先。ベトナム語などで書かれていることがある。意味を正確にくみ取る）
{request}
- 企画はすべてこの要望に合うものにする。要望に本数以外の指定（人物・時代・題材・切り口・対象・長さ・雰囲気）があれば必ず守る。
- 要望が下の条件や例と食い違う時は、事実確認・安全のルール以外は要望を優先する。
- 要望が人物を名指ししている時は、その人物を主役にし、1人から何本作ってもよい（話はすべて別にする）。
- 要望が曖昧な時は、要望の意図に一番近い解釈で、切り口をばらけさせる。
"""


# 🎨 Gợi ý ý tưởng hợp với 1 bố cục riêng (Dừng hình phân tích / Sa bàn chiến thuật / Bản đồ hành trình)
LAYOUT_IDEAS = {
    "analysis": """
## 今回の動画の形式: 🔍 止めて解説（ここが最優先。上の「雑学・裏話」「お金」などの型より優先）
実際の試合映像を決定的な瞬間で止め、丸・矢印・距離の線を描いて解説し、スロー再生、最後に要点まとめで終わる動画。
- 企画は必ず「1つの具体的なプレー（1つの場面）」にする。人物の経歴・お金・家族・私生活の企画は出さない。
- YouTube などに映像が多く残っている有名な場面だけ（例: 「北京五輪決勝 最後のダブルプレー」「손흥민 번리전 70m 단독 드리블 골」
  「ワールドカップの三笘の1ミリ」「끝내기 도루」）。旬の試合の話題の場面を半分以上。
- 止めて見ると「なぜ成功したか / なぜ際どかったか」の答えが映像に写っているものを優先（リード幅・立ち位置・コース・タイミング・空いたスペース）。
- title は「〇〇はなぜ決まったのか」「〇〇の0.1秒を止めて見る」など分析の切り口。視聴者への問いかけ・二択・「あなたならどうする」にはしない。
- topic には: 試合（大会・年・対戦相手・回/分）、その場面で何が起きたか、止める候補の瞬間2〜4つと、そこで見せる数字
  （距離・秒・球速など、記録や報道で確かめられるもの）、映像を探す検索語を書く。
- genre は sports、sport はその競技の ID。
""",
    "tactics": """
## 今回の動画の形式: 🏟️ 作戦ボード（ここが最優先。上の「雑学・裏話」「お金」などの型より優先）
野球場・サッカーのピッチの図の上で選手の位置・パス・走路を動かして解説する動画。
- 企画は必ず「戦術・ポジションの役割・ルール・名采配」の解説にする（例: 「シフト禁止で何が変わったか」「ゲーゲンプレスの仕組み」
  「オフサイドトラップ」「送りバントをしない理由」「偽9番の役割」）。人物の経歴・お金・家族の企画は出さない。
- 野球場かサッカーのピッチの図で説明できるものだけ。sport は baseball か soccer。
- 旬の試合・チーム・監督と結びつける（「〇〇監督の3バックはなぜ強い」）。
- title は「〇〇の本当の理由」「〇〇の仕組み」など。
- topic には: 説明する戦術、どのチーム・試合の例か、図で見せる場面（誰がどこからどこへ動くか）を書く。
- genre は sports。
""",
    "dohyo": """
## 今回の動画の形式: ⚪ 土俵図解（ここが最優先。上の「雑学・裏話」「お金」などの型より優先）
真上から見た土俵の図で、実際の1番を 立ち合い → 動き → まわし → 決まり手 と一歩ずつ解説する動画。
- 企画は必ず「大相撲の実際の1番（1つの取組）」にする。力士の経歴・お金・家族・私生活の企画は出さない。
- 例: 小兵が大きな力士を投げた1番、横綱を倒した金星、優勝を決めた1番、珍しい決まり手、立ち合いの変化で決まった1番。旬の場所の話題の取組を半分以上。
- 場所・年・何日目・東西の力士・決まり手・体重が記録で確認できるものだけ。
- title は「体重差〇kg、それでも勝てた理由」「〇〇はなぜ投げられたのか」など分析の切り口。視聴者への問いかけ・二択にはしない。
- topic には: 場所・日目・東西の力士と体重・決まり手、取組の流れ（立ち合い → 動き → 決着）、取組の写真・映像を探す検索語を書く。
- genre は sports、sport は sumo。
""",
    "journey": """
## 今回の動画の形式: 🗺️ 道のりマップ（ここが最優先。上の「雑学・裏話」「お金」などの型より優先）
実際の地図の上をカメラが移動しながら、出身地 → 学校 → プロ → 海外と人生をたどる動画。
- 企画は必ず「1人の人物（またはチーム）の、場所の移動が多い道のり」にする。移動先が4か所以上あり、地図で見て面白いもの
  （田舎から世界へ、国をまたぐ移籍、各地を転々）。
- title は「〇〇から〇〇まで」「〇〇の道のり」など。
- topic には: 立ち寄る場所を順に（地名・年・そこで起きたこと）書く。
- genre は sports か biography。
""",
}


# 🧭 Kiểu ý tưởng theo góc kể (không phải chuyện tiền): luật lạ / vô danh → ngôi sao / kình địch & tình bạn / sốc văn hóa
TOPIC_IDEAS = {
    "rules": """
## 今回の企画の型: ⚖️ ルールの裏側（ここが最優先。上の「お金・家族」「雑学・裏話」などの型より優先）
- 企画はすべて「ルール」が主役の話: 最近変わったルール、なぜ変わったのか、変わった後に何が起きたか（数字で）、
  または、ほとんどの人が知らない珍しいルール・その競技だけの不思議な決まりと、それが実際に試合を動かした場面。
- 例（野球）: ピッチクロックで試合時間はどう変わったか / 守備シフト禁止の本当の理由 / タイブレークの走者2塁 / ベースが大きくなった理由 /
  めったに起きない珍しいルールが実際に適用された試合。ほかの競技も同じ型で。
- お金・年俸・家族の話にはしない。ルールの名前・導入年・前後の数字は、リーグ公式・大手報道で確認できたものだけ。
- title は「〇〇が禁止された本当の理由」「このルールで〇〇が変わった」「〇〇のルール、知ってた人は少ない」など。視聴者への二択にはしない。
- topic には: ルールの内容、導入・変更の年と理由、前後の数字、そのルールが関わった実際の試合・場面を書く。
""",
    "rise": """
## 今回の企画の型: 📈 無名からスターへ（ここが最優先。上の「お金・家族」「雑学・裏話」などの型より優先）
- 企画はすべて「最初は誰にも期待されていなかった人がスターになるまで」: ドラフトで指名されなかった・最下位指名・育成契約、
  別の仕事（工場・建設・配達・会社員など）をしていた、大けがで一度あきらめた、テストで入団した、など。
- 転機（誰に見いだされたか・何を変えたか・どの試合で人生が変わったか）を1つはっきりさせる。
- お金・年俸の話を主役にしない（数字は出してもよいが、話の中心は「どうやって這い上がったか」）。
- 経歴・前職・指名順位・成績は公式記録・本人インタビュー・大手報道で確認できたものだけ。
- title は「〇〇だった男が〇〇になるまで」「誰も指名しなかった男」など。
- topic には: 無名時代の状況（具体的に）、転機の出来事と人物、その後の実績（数字）、本人が語った言葉と出典を書く。
""",
    "rival": """
## 今回の企画の型: 🤝 ライバル・友情（ここが最優先。上の「お金・家族」「雑学・裏話」などの型より優先）
- 企画はすべて「2人の関係」が主役: 学生時代からのライバルがプロでも戦い続けた、元チームメイトが敵になった、
  ライバルなのに実は親友、師匠と弟子、引退の時に相手が贈った言葉、など。2人とも名前のある実在の人物。
- 2人の関係が分かる具体的な場面（直接対決の結果・交わしたセリフ・贈り物・SNSのやりとり）を必ず1つ入れる。
- お金・年俸の話を主役にしない。相手をけなす話・不仲のうわさ・ゴシップは使わない。
- 対戦成績・年・発言は公式記録・本人インタビュー・大手報道で確認できたものだけ。
- title は「〇〇と〇〇、〇年続いた〇〇」「ライバルが最後に言った一言」など。
- topic には: 2人の出会い、関係が分かる場面とセリフ（出典付き）、直接対決の数字、今の関係を書く。
""",
    "abroad": """
## 今回の企画の型: 🌏 海外でのカルチャーショック（ここが最優先。上の「お金・家族」「雑学・裏話」などの型より優先）
- 企画はすべて「選手が別の国でプレーして驚いたこと・苦労したこと・笑えた出来事」: 食事、言葉、移動の距離、練習・上下関係の違い、
  応援のしかた、ボールや道具の違い、チームメイトとの交流、家族の暮らし。
  （日本・韓国の選手がアメリカやヨーロッパへ、アメリカや中南米の選手が日本・韓国へ、どちら向きでもよい）
- 本人がインタビュー・番組・YouTube・SNSで語った具体的なエピソードを1つに絞る。国や文化を見下す書き方はしない。
- お金・年俸の話を主役にしない。発言・出来事は出典で確認できたものだけ。
- title は「〇〇が〇〇で一番驚いたこと」「〇〇に来て最初の〇日間」など。
- topic には: どの国で・いつ、何に驚いたか（本人の言葉と出典）、どう慣れたか、その後の活躍を書く。
""",
}


def suggest_ideas(lang: str, niche: str, genre: str = "any", count: int = 10, audience: str = "all",
                  story: str = "any", request: str = "", platform: str = "tiktok", info: dict | None = None,
                  layout: str = "") -> list[dict]:
    """info (nếu đưa vào): tool ghi lại đã hỏi mấy lượt, quá giờ mấy lần, bỏ bao nhiêu ý tưởng vì sao → giao diện báo cho bạn.
    layout: 🎨 bố cục riêng (analysis / tactics / journey) → chỉ gợi ý đề tài hợp bố cục đó, video tạo ra dùng luôn bố cục đó."""
    layout = layout if layout in LAYOUT_IDEAS else ""
    # 👤 bóng chày: lần lượt từng cầu thủ chưa làm video (chuyện tiền, gia đình & chuyện đời)
    # (tự bật cho 💴 / 👨‍👩‍👧 / 💰 ở ngách bóng chày: đào người chưa làm → ít trùng, bấm 10 ra đủ 10)
    roster_mode = story in ("roster", "money", "family", "salary") and not layout and not request \
        and any(w in (niche or "").lower() for w in BASEBALL_WORDS) and not any(w in (niche or "").lower() for w in SUMO_WORDS)
    if story == "roster":
        story = "money"
    if layout:                                     # bố cục quyết định kiểu ý tưởng → bỏ kiểu 💴 / 💸
        story = "any"
    import random as _random
    from . import western as W
    L = LG.get(lang)
    titles, subjects = used_material(platform)
    # 👨‍👩‍👧 chỉ gia đình / 💰 chỉ lương & thưởng = 2 nhánh hẹp của kiểu 💴 (video vẫn viết theo kiểu "money"); sumo có kiểu riêng
    if story == "incident":                        # ⚡ đã bỏ: mẫu / ngách cũ còn lưu kiểu này → trộn nhiều kiểu
        story = "any"
    focus, sumo_niche = (story if story in ("family", "salary") else ""), any(w in (niche or "").lower() for w in SUMO_WORDS)
    if focus:
        story = "money" if focus == "salary" or not sumo_niche else "any"
    topic_kind = story if story in TOPIC_IDEAS else ""   # 🧭 ⚖️ luật lạ / 📈 vô danh → ngôi sao / 🤝 kình địch / 🌏 sốc văn hóa
    variety = "- 今回は特に: " + " / ".join(_random.sample(VARIETY, 3)) if story not in ("money", "spend") and not topic_kind else ""
    if audience == "35plus":
        niche = (niche or "") + (W.nostalgia(lang) or
                                 "（視聴者は35歳以上の大人。1980〜2000年代の名選手・名場面・商品・出来事など、"
                                 "この世代が懐かしく感じ、自分の人生と重ねられる企画を中心に。旬の話題も、昔の名選手・出来事と比べる切り口で）")
    prompt = IDEA_PROMPT.format(date=today_ja(), country=L["country"], people=L["people"],
                                lang_name=L["name"], niche=niche or "スポーツ・エンタメ全般",
                                sport_ids=" / ".join(k for k in __import__("app.script_gen", fromlist=["SPORTS"]).SPORTS),
                                genre_rule=GENRE_RULE.get(genre, GENRE_RULE["any"]), count=count + 4,
                                variety=variety, avoid=_avoid_block(titles, subjects, platform, lang))
    if request:                                    # ✍️ ô tự nhập yêu cầu
        prompt = prompt.replace("## 条件", REQUEST_BLOCK.format(request=request.strip()[:1500]) + "\n## 条件", 1)
    if W.is_west(lang):                            # 🌍 gu riêng của Mỹ / Anh / Pháp / Đức
        prompt += W.HITS[lang]
    if W.is_cross(niche) or (request and W.is_west(lang) and W.is_cross(request)):
        prompt += W.CROSS.format(country=L["country"])
    if any(w in (niche or "").lower() for w in BASEBALL_WORDS) and genre in ("any", "sports", "biography"):
        prompt += BASEBALL_HIT
    if any(w in (niche or "").lower() for w in SUMO_WORDS) and genre in ("any", "sports", "biography"):
        prompt += SUMO_IDEAS + basho_hint()
    elif any(w in (niche or "").lower() for w in LIFE_WORDS) and genre in ("any", "sports", "biography"):
        prompt += LIFE_IDEAS
    field = ""
    for _f, (_words, _hint) in FIELDS.IDEA_HINTS.items():   # lĩnh vực mở rộng: vì sao nước X, công nghệ Nhật, tàu & xe, Showa…
        if any(w in (niche or "").lower() for w in _words):
            prompt += _hint.replace("{country}", L["country"]) + f"\n- この企画の \"sport\" は \"{_f}\"（別の競技・分野の話の時だけ、その ID）。"
            field = _f
            break
    if story == "money":   # bạn chọn "💴 Chỉ lương, gia đình & chuyện đời"
        sumo = any(w in (niche or "").lower() for w in SUMO_WORDS)
        # bỏ các quy tắc chung (雑学・裏話 / ばらけさせる切り口) – chúng kéo ý tưởng về "tình huống trận đấu"
        prompt = _strip_between(prompt, "- sports / biography の企画は、", "- brand（企業・ブランド）の企画は")
        prompt = prompt.replace("時代（昔〜最近）・分野・切り口の型（意外な過去 / 誕生秘話 / 逆転劇 / 名言の裏側 / 引き際 / ライバル / 素顔）もばらけさせる。",
                                "題材（年俸・契約金・移籍金・ファイトマネー・賞金・仕送り・家・借金・親の教え・生い立ち）をばらけさせる。")
        if not sumo and LIFE_IDEAS not in prompt and BASEBALL_HIT not in prompt:
            prompt += LIFE_IDEAS
        prompt += MONEY_ONLY_SUMO if sumo else {"family": FAMILY_ONLY, "salary": SALARY_ONLY}.get(focus, MONEY_ONLY)
        if W.is_west(lang) and not sumo:
            prompt += W.MONEY[lang] + "- 上の日本の例より、この国の型・題材を優先する。\n"
    elif story == "spend" and not any(w in (niche or "").lower() for w in SUMO_WORDS):   # 💸 Chỉ tiêu phung phí chịu chơi
        prompt = _strip_between(prompt, "- sports / biography の企画は、", "- brand（企業・ブランド）の企画は")
        prompt = prompt.replace("時代（昔〜最近）・分野・切り口の型（意外な過去 / 誕生秘話 / 逆転劇 / 名言の裏側 / 引き際 / ライバル / 素顔）もばらけさせる。",
                                "使い道（家・車・時計・ジェット・趣味・おごり・家族や故郷・寄付・失敗した投資）と人物をばらけさせる。")
        prompt += SPEND_ONLY
        if W.is_west(lang):
            prompt += W.SPEND[lang] + "- 上の日本の例より、この国の型・題材を優先する。\n"
    rz = rizin(niche)                              # 🥋 RIZIN / MMA Nhật
    de_nat = soccer_nat(niche, lang)               # 🇩🇪🇫🇷🇬🇧 ⚽ chỉ cầu thủ Đức / Pháp / Anh
    if incident_ok(niche) or request or rz:        # ⚡ đã bỏ ý tưởng sự cố trên sân
        prompt += NO_INCIDENT
    bb_world = baseball_world(niche) and lang in BASEBALL_WORLD     # 🌍 ⚾ chế độ cầu thủ thế giới
    box_nat = boxing_nat(niche) and lang in BOXING_NAT               # 🥊 chế độ chỉ võ sĩ Nhật / Hàn
    nat = any(w in (niche or "").lower() for w in BASEBALL_WORDS) and not bb_world
    if nat and lang in BASEBALL_NAT:               # ⚾ Nhật → cầu thủ Nhật, Hàn → cầu thủ Hàn
        prompt += BASEBALL_NAT[lang] + ("- ただしユーザーの要望が特定の外国人選手を名指ししている時だけは、その選手を扱ってよい。\n" if request else "")
    if bb_world:
        prompt += BASEBALL_WORLD[lang]
    if de_nat:                                     # 🇩🇪🇫🇷🇬🇧 ⚽ chỉ cầu thủ trong nước
        prompt += SOCCER_NAT[lang] + (SOCCER_SALARY.get(lang, "") if focus == "salary" else "") \
            + ("- ただしユーザーの要望が特定の外国人選手を名指ししている時だけは、その選手を扱ってよい。\n" if request else "")
    if box_nat:
        prompt += BOXING_NAT[lang] + (BOXING_MONEY_WEST.get(lang, BOXING_MONEY) if story == "money" else "") \
            + ("- ただしユーザーの要望が特定の海外選手を名指ししている時だけは、その選手を扱ってよい。\n" if request else "")
    elif rz:
        rb = RIZIN.get(lang, RIZIN["ja"])
        if story in ("money", "family", "salary", "spend"):     # bạn chọn 💴 / 👨‍👩‍👧 / 💰 / 💸 → RIZIN chỉ quy định NGƯỜI, kiểu chuyện theo bạn chọn
            rb = re.sub(r"- 題材をばらけさせる:.*?\n(?=- 日付)", "- 題材（お金・家族などの型）は上の「今回の指定」に従う。RIZIN はその型に当てはまる人物を選ぶための条件。\n",
                        rb, flags=re.S).replace("上の条件・例と食い違う時はこちらに従う", "人物の条件。題材の型は上の「今回の指定」が優先")
        prompt += rb + ("- ただしユーザーの要望が選手を名指ししている時は、要望を優先する。\n" if request else "")
    elif any(w in (niche or "").lower() for w in BOXING_WORDS) and (lang not in ("de", "fr", "en_gb") or "khắp thế giới" in (niche or "").lower()):
        prompt += BOXING_WORLD.get(lang, "")      # 🇩🇪🇫🇷🇬🇧: chỉ nút 🌍 Boxing thế giới mới mở ra võ sĩ nước ngoài + ("- ただしユーザーの要望が国や選手を指定している時は、要望を優先する。\n" if request and lang in BOXING_WORLD else "")
    if layout:
        prompt = _strip_between(prompt, "- sports / biography の企画は、", "- brand（企業・ブランド）の企画は")
        prompt += LAYOUT_IDEAS[layout]
    elif topic_kind:                               # 🧭 góc kể riêng: bỏ khuôn "tiền & gia đình" của bóng chày và khuôn 雑学 chung
        prompt = _strip_between(prompt.replace(BASEBALL_HIT, ""), "- sports / biography の企画は、", "- brand（企業・ブランド）の企画は")
        prompt = prompt.replace("時代（昔〜最近）・分野・切り口の型（意外な過去 / 誕生秘話 / 逆転劇 / 名言の裏側 / 引き際 / ライバル / 素顔）もばらけさせる。",
                                "時代（昔〜最近）・人物・国をばらけさせる。")
        prompt += TOPIC_IDEAS[topic_kind]
    roster_pick, roster_sc = [], ""
    if roster_mode:
        from . import roster as RO
        roster_sc = RO.scope(lang, niche)
        try:
            roster_pick = RO.pick(lang, roster_sc, platform, count + 4)
        except Exception as e:  # noqa: BLE001 – chưa lập được danh sách → gợi ý như cũ
            print(f"    ⚠️ Danh sách cầu thủ: {str(e)[:150]} → gợi ý như cũ", flush=True)
    prompt += W.addon(lang)                        # luật an toàn riêng từng nước
    from .stats import idea_block
    prompt += idea_block(lang, platform)                     # 📊 số liệu TikTok thật của kênh
    if not request and not roster_pick and "もう動画にした話" in prompt:             # ♻️ không né hết người cũ
        prompt += ("\n## 前に扱った人物の新しい話\n- 「もう動画にした話」の一覧に、このニッチに合う人物がいれば、企画の2〜3割はその人物の「まだ動画にしていない別の話」にする"
                   "（視聴者がよく知る人ほど見られやすい）。残りは新しい人物にする。\n")
    from .script_gen import SPORTS as _SP
    import time as _time
    info = info if info is not None else {}
    info.update(asked=count, rounds=0, timeouts=0, raw=0, drop_dup=0, drop_nat=0, drop_type=0, error="")

    def keep(data) -> list[dict]:
        got = []
        for x in data:
            if isinstance(x, dict) and x.get("title"):
                if x.get("genre") not in GENRES:
                    x["genre"] = "general"
                sp = str(x.get("sport") or "").strip().lower()
                if field and sp in ("", "other"):         # ngách có luật riêng (cờ, 競輪, trúng số…) mà AI ghi "khác" → gắn đúng ngách
                    sp = field
                if rz and sp in ("", "other", "mma", "boxing", "rizin"):   # 🥋 RIZIN: võ thuật dùng khung boxing
                    sp = "boxing"
                x["sport"] = sp if sp in _SP else ""      # môn AI ghi sai / không có → giao diện tự đoán
                x["niche"] = niche                        # nhớ ngách lúc tìm (đổi ô Ngách sau đó không làm sai môn)
                x["lang"] = lang
                if layout:                                # 🎨 video tạo từ ý tưởng này dùng luôn bố cục đó
                    x["layout"] = layout
                    if layout != "journey" or x["genre"] not in ("sports", "biography"):
                        x["genre"] = "sports"
                    if layout == "dohyo":
                        x["sport"] = "sumo"
                    if layout == "tactics" and x["sport"] not in ("baseball", "soccer"):
                        x["sport"] = "soccer" if x["sport"] else ""
                if (story == "money" and x.get("story_type") == "spend") or not no_incident(x):   # sai kiểu / ⚡ sự cố → bỏ
                    info["drop_type"] += 1
                    continue
                if story == "any" and x["sport"] in ("soccer", "boxing") and x.get("story_type") in (None, "", "zatsugaku"):
                    nl = (niche or "").lower()                              # ⚽🥊 nút 🔥 hồi sinh / 👋 giải nghệ → viết đúng kiểu đó
                    x["story_type"] = "comeback" if "hồi sinh" in nl else "farewell" if "giải nghệ" in nl else x.get("story_type")
                if topic_kind and x["sport"] != "sumo":                     # 🧭 góc kể riêng → video viết kiểu chuyện ít ai biết
                    x["story_type"] = "zatsugaku"
                if story in ("money", "spend"):                             # bạn đã chọn kiểu → video làm đúng kiểu đó
                    x["story_type"] = ("sumo_money" if story == "money" else x.get("story_type")) if x["sport"] == "sumo" else story
                if nat and not request and x["sport"] in ("", "baseball") and not nat_ok(x, lang):
                    info["drop_nat"] += 1
                    continue
                if box_nat and not request and x["sport"] in ("", "boxing") and not nat_ok(x, lang):
                    info["drop_nat"] += 1
                    continue
                if de_nat and not request and x["sport"] in ("", "soccer") and not home_nat_ok(x, lang):
                    info["drop_nat"] += 1
                    continue
                mark = SCOPE_MARK["world"] if bb_world and x["sport"] in ("", "baseball") else \
                    SCOPE_MARK["nat"] if box_nat and x["sport"] in ("", "boxing") else \
                    SCOPE_MARK["rizin"] if rz and x["sport"] == "boxing" else \
                    SCOPE_MARK[HOME_SOCCER[lang]["scope"]] if de_nat and x["sport"] in ("", "soccer") else ""
                if mark and mark not in str(x.get("topic") or ""):    # viết content giữ đúng phạm vi nhân vật
                    x["topic"] = mark + "\n" + str(x.get("topic") or "")
                got.append(x)
        return got

    # Hỏi nhiều lượt cho đủ số ý tưởng bạn chọn:
    #   lượt 1 xin dư (count + 4), chờ tối đa 10 phút; quá giờ → KHÔNG bỏ cuộc, hỏi tiếp lượt nhỏ;
    #   lọc xong còn thiếu → hỏi bù (chỉ xin phần còn thiếu + vài cái dự phòng, dặn không lặp lại ý tưởng đã có).
    out, seen, t0, last_err = [], [], _time.time(), None
    for rnd in range(3):
        if len(out) >= count:
            break
        if rnd and _time.time() - t0 > 20 * 60:               # đã quá 20 phút → dừng, trả phần đã có
            info["error"] = "time"
            break
        n = None if rnd == 0 else min(8, count - len(out) + 3)
        rp = prompt
        if roster_pick:                                        # 👤 mỗi lượt giao 1 nhóm cầu thủ chưa làm; lượt bù = nhóm người MỚI
            from . import roster as RO
            try:
                grp = roster_pick if rnd == 0 else RO.pick(lang, roster_sc, platform, (n or count) + 4,
                                                           exclude={p["name"] for p in roster_pick})
            except Exception:  # noqa: BLE001
                grp = []
            if rnd:
                roster_pick += grp
            rp = prompt + RO.block(grp or roster_pick, focus, platform)
        try:
            text = _ask_round(rp, platform, n, seen + [x.get("subject") or "" for x in out],
                              timeout=600 if rnd == 0 else 330, searches=8 if rnd == 0 else 4)
            data = extract_json(text)
        except ClaudeTimeout as e:
            info["timeouts"] += 1
            last_err = e
            print(f"    ⏱️ Gợi ý ý tưởng: lượt {rnd + 1} quá giờ → hỏi tiếp lượt nhỏ...", flush=True)
            continue
        except Exception as e:  # noqa: BLE001
            if not out and rnd == 0:
                raise
            last_err = e                                        # lượt bù lỗi → giữ các ý tưởng đã có
            info["error"] = str(e)[:200]
            break
        info["rounds"] += 1
        if isinstance(data, dict):
            data = data.get("ideas") or data.get("items") or []
        data = data if isinstance(data, list) else []
        info["raw"] += len(data)
        seen += [str(x.get("title") or "") for x in data if isinstance(x, dict)]
        got = keep(data)
        kept = dedupe(got, titles + [x["title"] for x in out], subjects + [x.get("subject") or "" for x in out],
                      platform=platform, multi=bool(request))    # bỏ trùng với video đã làm / ý tưởng cũ / lượt trước
        info["drop_dup"] += len(got) - len(kept)
        out += kept
        if rnd:
            print(f"    ➕ Gợi ý ý tưởng: lượt bù {rnd} thêm được {len(kept)} ý tưởng (đang có {len(out)}/{count}).", flush=True)
    if not out and last_err is not None:
        raise last_err
    out = out[:count]
    info["got"] = len(out)
    if roster_pick:
        from . import roster as RO
        r = RO.record(lang, roster_sc, platform, roster_pick, out)
        info["roster"] = dict(RO.stats(lang, roster_sc, platform), picked=len(roster_pick), got=len(r["got"]), miss=r["miss"][:20])
    _save_history(_load_history(platform) + [{"title": x["title"], "subject": x.get("subject", ""),
                                      "at": today_ja(), "platform": platform} for x in out], platform)
    return out


# ---------------------------------------------------------------- TÌM CHUYỆN ĐỜI NHÂN VẬT
STORY_PROMPT = """今日は{date}です。あなたは{country}の人気ショート動画チャンネルのリサーチャーです。
「{person}」の人生から、ショート動画（60〜90秒、「雑学・裏話」型）1本になる**面白いエピソード**を{count}個探してください。
視聴者は{people}。{audience}

## 調べ方（必ず WebSearch / WebFetch を何回も使う）
- 本人や関係者のインタビュー記事、自伝・評伝の紹介、大手メディアの特集、公式プロフィール、百科事典（{country}語版と英語版）、
  当時の新聞記事、番組で語ったエピソード、などを複数調べる。記憶だけで書かない。
- 有名すぎて誰でも知っている話より、「えっ、そうだったの？」と言われる話を優先する
  （無名時代・意外な前職・家族や恩人・偶然・失敗・名言の裏側・引退後・意外な趣味や癖・知られざる記録）。
- スポーツ選手なら特に「本人が明かした、お金と家族の話」を必ず2個以上探す（実際に一番伸びた型。例:
  「毎年1000万円×4年。辰己涼介が明かした両親とのお金の問題」）: 年俸・契約金の使い道、親への仕送り・家・借金、
  家族の支えや反対、妻・子どものための決断、引退後のお金。タイトルは「【金額・数字】。【名前】が明かした【誰】との【何】」の形。

## 条件
- 事実として確認できたものだけ。出典（URL）を必ず付ける。噂・ゴシップ・不祥事・私生活の暴露・誹謗中傷は入れない。
- {count}個はすべて別の出来事・時期にする。同じ話の言い換えはNG。
{avoid}
## 出力（JSONのみ、面白い順）
```json
[{{"title": "{lang_name}の動画タイトル", "title_vi": "Tiêu đề tiếng Việt",
   "hook": "{lang_name}で、動画の最初の一文（意外な事実・数字・セリフで始める）",
   "summary_vi": "Câu chuyện tóm tắt 2–3 câu tiếng Việt (có năm, con số, chi tiết cụ thể)",
   "era": "年代（例: 1995年 / 高校時代）",
   "genre": "sports / biography / history / brand のどれか",
   "sport": "分野（baseball / basketball / soccer / sumo / boxing / horse / esports / golf / volleyball / figure（フィギュア） / tabletennis（卓球） / badminton（バドミントン） / archery（アーチェリー） / shorttrack（ショートトラック） / tennis / rugby / ekiden（マラソン・駅伝） / motorsport（F1など） / prowres（プロレス） / keirin（競輪・ボートレース） / shogi（将棋・囲碁） / tycoon（経営者） / chaebol（韓国財閥の一族） / showa_star（昭和・平成のスター） / celeb（今の芸能人） / trot（トロット歌手） / idol / kpop / owarai / history（歴史上の人物） / other）",
   "topic": "台本作成AIへのメモ（{lang_name}。切り口・重要な事実・年・数字・確認できた発言とその出典）",
   "sources": [{{"title": "資料名", "url": "https://..."}}],
   "known": "あまり知られていない / ファンなら知っている / 有名",
   "score": 8}}]
```
"""


def find_stories(lang: str, person: str, count: int = 8, audience: str = "all", platform: str = "tiktok") -> list[dict]:
    """Claude tra cứu kỹ 1 nhân vật → các chuyện đời thú vị, ít người biết, có nguồn – mỗi chuyện = 1 video."""
    person = (person or "").strip()
    if not person:
        raise ValueError("Nhập tên nhân vật nhé")
    L = LG.get(lang)
    titles, _ = used_material(platform)
    rel = [t for t in titles if _norm(person) in _norm(t)] + \
          [h["title"] for h in told_stories(platform) if _same_person(person, h["subject"])]
    avoid = ("\n- 既に動画にした・提案済みの話（使わない）: " + " / ".join(dict.fromkeys(rel))[:2000] + "\n") if rel else ""
    aud = ("視聴者は35歳以上の大人。その世代が懐かしく感じる時代の話や、人生の重みが伝わる話を優先。"
           if audience == "35plus" else "")
    prompt = STORY_PROMPT.format(date=today_ja(), country=L["country"], people=L["people"], lang_name=L["name"],
                                 person=person, count=count + 2, audience=aud, avoid=avoid)
    data = extract_json(ask_ideas(prompt, platform, 720, searches=10))
    if isinstance(data, dict):
        data = data.get("stories") or data.get("items") or []
    out = []
    for x in data:
        if not (isinstance(x, dict) and x.get("title")):
            continue
        if x.get("genre") not in GENRES:
            x["genre"] = "biography"
        x["subject"] = person
        x["sources"] = [s for s in (x.get("sources") or []) if isinstance(s, dict) and s.get("url")][:3]
        out.append(x)
    out = dedupe(out, rel, [], key_subject="_none", platform=platform)[:count]   # cùng 1 nhân vật → chỉ lọc trùng theo nội dung chuyện
    _save_history(_load_history(platform) + [{"title": x["title"], "subject": person, "at": today_ja(), "platform": platform} for x in out], platform)
    return out


# ---------------------------------------------------------------- 📰 Ý TƯỞNG TỪ BÀI BÁO MỚI NHẤT
ARTICLE_PROMPT = """今日は{date}です。あなたは{country}のTikTok / YouTube Shorts チャンネルのリサーチャー兼プロデューサーです。
分野「{field}」の**ここ{days}の最新ニュース記事**を探し、記事ごとに、その記事を元にした縦型ショート動画（60〜90秒）の企画を出してください。{audience}

## 手順1: 最新記事を集める（必ず WebSearch / WebFetch を何回も使う。記憶だけで書かない）
- 探す場所: {news_sites}、この分野の専門メディア・公式サイト・海外の大手メディア（{country}の視聴者に関係のある記事）。
- 公開日が今日から{days}以内の記事だけ（日付を記事ページで確認する）。古い記事・日付不明の記事は入れない。
- 同じ出来事を報じた記事は1本にまとめる（いちばん詳しい記事を選ぶ）。{n_articles}本の記事はすべて別の出来事にする。
- 試合結果だけ・短信だけの記事より、人物の発言・裏話・数字・経緯が書かれていて動画のネタになる記事を優先する。
- 記事ページを WebFetch で開き、中身（何が起きたか・発言・数字）を読んでから要約する。URL は記事本体の URL（検索結果のURLではない）。
- 未確認の噂・ゴシップ・誹謗中傷・炎上記事は入れない。政治・領土・歴史認識の対立は避ける。

## 手順2: 記事ごとに企画を2〜3本
- 企画は必ずその記事の内容を軸にする（記事の要約だけでなく、記事の事実を使った切り口）。型の例:
  1. 記事の出来事の「知られていない裏側・経緯」（記事の発言・数字を中心に）
  2. 記事の人物の「お金・家族・生い立ち」とつなげる（本人が語った話。金額は出典つき）
  3. 過去の似た出来事・記録との比較（「〇年前にも同じことがあった」）
  4. 記事をきっかけにした「なぜ？」の解説（初めて興味を持った人向け）
- タイトルは{lang_name}で、最初の15文字で気になるように。
{avoid}
## 出力（JSONのみ）
```json
{{"articles": [{{"title": "記事の見出し（原文）", "title_vi": "Tiêu đề bài báo (tiếng Việt)", "source": "媒体名", "date": "YYYY-MM-DD",
   "url": "https://...", "summary_vi": "Bài báo nói gì: chuyện gì xảy ra, ai, con số / phát ngôn chính (2–3 câu tiếng Việt)",
   "summary": "記事の要点（{lang_name}。事実・発言・数字。台本作成AIへのメモ）",
   "ideas": [{{"title": "{lang_name}のタイトル", "title_vi": "Tiêu đề tiếng Việt",
              "genre": "sports / biography / general / ranking / news / brand / history のどれか",
              "subject": "主役の正式名", "story_type": "zatsugaku か money", "ranking_n": null,
              "angle_vi": "Kể theo góc nào (1 câu tiếng Việt)",
              "topic": "台本作成AIへのメモ（{lang_name}。切り口・記事のどの事実を使うか・補足で調べること）",
              "score": 8}}]}}]}}
```
"""

ARTICLE_DAYS = {1: "24時間", 3: "3日間", 7: "7日間", 14: "2週間", 30: "1か月"}


def article_ideas(lang: str, sport: str, days: int = 3, n_articles: int = 6, audience: str = "all", platform: str = "tiktok") -> dict:
    """📰 Quét bài báo mới nhất của lĩnh vực → mỗi bài 2–3 ý tưởng; chọn ý tưởng thì content viết theo đúng bài báo đó."""
    from .script_gen import SPORTS
    L = LG.get(lang)
    f = SPORTS.get(sport) or SPORTS["other"]
    field = f"{f.get('ja') or sport}（{f.get('vi', '')}）"
    days = days if days in ARTICLE_DAYS else 3
    n_articles = max(3, min(12, int(n_articles or 6)))
    titles, subjects = used_material(platform)
    aud = ("視聴者は35歳以上の大人が中心。記事の出来事と昔の名場面・名選手・出来事をつなぐ企画を多めに。" if audience == "35plus" else "")
    prompt = ARTICLE_PROMPT.format(date=today_ja(), country=L["country"], lang_name=L["name"], field=field,
                                   days=ARTICLE_DAYS[days], n_articles=n_articles, audience=aud,
                                   news_sites=NEWS_SITES.get(lang, NEWS_SITES["ja"]), avoid=_avoid_block(titles, [], platform, lang))
    from . import western as W
    prompt += W.addon(lang, audience) + NO_INCIDENT         # ⚡ không gợi ý sự cố trên sân
    if sport == "baseball":
        prompt += BASEBALL_NAT.get(lang, "")
    if sport == "boxing":
        prompt += BOXING_WORLD.get(lang, "")
    if sport == "sumo":
        prompt += ("\n- 大相撲では story_type に sumo_money / sumo_then / sumo_showa / sumo_life / sumo_judge / sumo_ritual / "
                   "sumo_chanko のどれかを使う（money・zatsugaku は使わない）。\n" + basho_hint())
    data = extract_json(ask_ideas(prompt, platform, 1200, searches=max(12, n_articles * 2), few=2))
    if isinstance(data, list):
        data = {"articles": data}
    out = []
    for a in data.get("articles") or []:
        if not (isinstance(a, dict) and a.get("title") and str(a.get("url", "")).startswith("http")):
            continue
        art = {k: str(a.get(k) or "") for k in ("title", "title_vi", "source", "date", "url", "summary_vi", "summary")}
        ideas = []
        for x in a.get("ideas") or []:
            if isinstance(x, dict) and x.get("title") and (sport != "baseball" or nat_ok(x, lang)) and no_incident(x):
                if x.get("genre") not in GENRES:
                    x["genre"] = "general"
                x["sport"] = sport
                ideas.append(x)
        art["ideas"] = dedupe(ideas, titles, [], platform=platform)[:3]
        if art["ideas"]:
            out.append(art)
    out = out[:n_articles]
    _save_history(_load_history(platform) + [{"title": x["title"], "subject": x.get("subject", ""), "at": today_ja(), "platform": platform}
                                     for a in out for x in a["ideas"]], platform)
    return {"articles": out, "sport": sport, "days": days}


ARTICLE_RULE = """
## 元記事（最重要。この台本はこの記事を元に作る）
- 見出し: {title}
- 媒体・日付: {source} {date}
- URL: {url}
- 記事の要点（メモ）: {summary}
- 台本を書く前に、必ず WebFetch でこの URL を開いて記事の本文を読むこと（開けない時は見出しで検索して同じ記事・同じ出来事の別の報道を読む）。
- 台本の中心はこの記事の出来事・発言・数字。発言の引用と数字は記事どおり正確に（言い換える時も意味を変えない）。
- 背景・過去の記録・人物の経歴などの補足は、他の信頼できる出典で確認したものだけ足す。記事と食い違う情報は使わない。
- 記事にない「その後」を想像で書かない。記事の時点で決まっていないことは「〜と報じられている」「今後に注目」にとどめる。
- sources の1件目にはこの記事（見出し・URL・日付）を入れる。
"""


def article_block(p: dict) -> str:
    a = p.get("article") or {}
    if not a.get("url"):
        return ""
    return ARTICLE_RULE.format(title=a.get("title", ""), source=a.get("source", ""), date=a.get("date", ""),
                               url=a["url"], summary=a.get("summary") or a.get("summary_vi") or "（なし）")


# ---------------------------------------------------------------- 🔥 [LĨNH VỰC] ĐANG HOT
TREND_PROMPT = """今日は{date}です。あなたは{country}のTikTok / YouTube Shorts チャンネルのリサーチャー兼プロデューサーです。
分野「{field}」で、{country}の視聴者（{people}）の間で**今まさに話題になっていること**を調べ、
それに乗っかる縦型ショート動画（60〜90秒）の企画を{count}本出してください。{audience}

## 手順1: 今なにが話題かを調べる（必ず WebSearch / WebFetch を何回も使う。記憶だけで書かない）
- ここ7日間のニュース: {news_sites}、この分野の専門メディア・公式サイトの最新記事。
- 検索・SNSで伸びている言葉: Googleトレンド、X（旧Twitter）のトレンド、YouTube の急上昇、この分野のファンの話題。
- 暦: 今週〜2週間以内にある大会・試合・発表・記念日・季節の行事（例: 契約更改、ドラフト、本場所、年末年始の特番、〇周年）。
- ニュースが少ない分野（昭和の暮らし・鉄道・世界の国の雑学など）では「話題」= 季節・記念日・最近ニュースやSNSで取り上げられた懐かしネタや関連する出来事。
- 話題を4〜6個にまとめる。それぞれ「何が起きたか」「なぜ今みんなが気にしているか」「いつの話か」「出典URL」。

## 手順2: 話題に乗っかる企画を作る
- 企画は必ず手順1の話題のどれかにつながること（hot に話題名を書く）。1つの話題から最大3本。
- 企画の型（ばらけさせる）:
  1. 話題の人物・出来事の「知られていない裏側」（いま名前が検索されているので伸びやすい）
  2. 話題の人物の「お金・家族・生い立ち」（本人が語った話。金額は出典つき）
  3. 過去の似た出来事・記録との比較（「〇年前にも同じことがあった」）
  4. 話題をきっかけにした基礎知識の「なぜ？」（初めて興味を持った人向け）
- ニュースの要約だけ・試合結果の速報だけの企画は避ける（すぐ古くなる）。話題に乗りつつ、数週間は見られる切り口にする。
- 事実として確認できたものだけ。未確認の噂・ゴシップ・誹謗中傷・炎上狙いは入れない。政治・領土・歴史認識の対立は避ける。
- タイトルは{lang_name}で、最初の15文字で気になるように。{count}本はすべて別の主役にする。
{avoid}
## 出力（JSONのみ）
```json
{{"hot": [{{"topic": "話題（{lang_name}）", "topic_vi": "Chủ đề đang hot (tiếng Việt)", "why_vi": "Vì sao đang hot, chuyện gì xảy ra (1–2 câu tiếng Việt)",
            "date": "YYYY-MM-DD", "sources": [{{"title": "記事の見出し", "url": "https://..."}}]}}],
 "ideas": [{{"title": "{lang_name}のタイトル", "title_vi": "Tiêu đề tiếng Việt", "genre": "sports / biography / general / ranking / brand / history のどれか",
             "subject": "主役の正式名", "hot": "つながる話題（hot の topic と同じ文字列）", "story_type": "zatsugaku か money",
             "ranking_n": null, "topic": "台本作成AIへのメモ（{lang_name}。話題とのつながり・切り口・重要な事実・数字・出典）",
             "why_vi": "Vì sao nên làm ngay (1 câu tiếng Việt)", "deadline_vi": "Nên đăng trong bao lâu (VD: trong 3 ngày / trong tuần này / còn dùng được 1 tháng)",
             "timely": true, "score": 8}}]}}
```
"""

NEWS_SITES = {"ja": "Yahoo!ニュース（スポーツ・エンタメ・国内・海外）、NHK、スポーツ報知・日刊スポーツ・スポニチ・サンスポ、ORICON NEWS",
              "ko": "네이버 뉴스（스포츠・연예・사회）、다음 뉴스、연합뉴스、스포츠조선・스포츠서울・OSEN・엑스포츠뉴스",
              "en": "ESPN、The Athletic、Yahoo Sports、CBS Sports、AP News、CNN、USA Today、People",
              "en_gb": "BBC Sport、BBC News、Sky Sports、The Guardian、The Times、Daily Mail、The Independent",
              "fr": "L'Équipe、Le Parisien、Le Monde、BFMTV、RMC Sport、20 Minutes、France Info",
              "de": "Kicker、Sport1、Bild、Der Spiegel、tagesschau.de、Süddeutsche Zeitung、Sportschau"}


def trending_ideas(lang: str, sport: str, count: int = 10, audience: str = "all", platform: str = "tiktok") -> dict:
    """🔥 [lĩnh vực] đang hot: Claude tra tin 7 ngày qua + xu hướng tìm kiếm + lịch sự kiện của lĩnh vực,
    rồi đưa ra ý tưởng bám vào đúng những chủ đề đang hot đó."""
    from .script_gen import SPORTS
    L = LG.get(lang)
    f = SPORTS.get(sport) or SPORTS["other"]
    field = f"{f.get('ja') or sport}（{f.get('vi', '')}）"
    titles, subjects = used_material(platform)
    aud = ("視聴者は35歳以上の大人が中心。話題と昔の名場面・名選手・出来事をつなぐ企画を多めに。" if audience == "35plus" else "")
    prompt = TREND_PROMPT.format(date=today_ja(), country=L["country"], people=L["people"], lang_name=L["name"],
                                 field=field, count=count + 3, audience=aud, news_sites=NEWS_SITES.get(lang, NEWS_SITES["ja"]),
                                 avoid=_avoid_block(titles, subjects, platform, lang))
    from . import western as W
    prompt += W.addon(lang, audience) + NO_INCIDENT         # ⚡ không gợi ý sự cố trên sân
    if sport == "baseball":
        prompt += BASEBALL_NAT.get(lang, "")
    if sport == "boxing":
        prompt += BOXING_WORLD.get(lang, "")
    if sport == "sumo":
        prompt += ("\n- 大相撲では story_type に sumo_money / sumo_then / sumo_showa / sumo_life / sumo_judge / sumo_ritual / "
                   "sumo_chanko のどれかを使う（money・zatsugaku は使わない）。\n" + basho_hint())
    from .stats import idea_block
    prompt += idea_block(lang, platform)                     # 📊 số liệu TikTok thật của kênh
    data = extract_json(ask_ideas(prompt, platform, 720, searches=10))
    if isinstance(data, list):
        data = {"hot": [], "ideas": data}
    hot = [h for h in (data.get("hot") or []) if isinstance(h, dict) and h.get("topic")]
    ideas = []
    for x in data.get("ideas") or []:
        if isinstance(x, dict) and x.get("title") and (sport != "baseball" or nat_ok(x, lang)) and no_incident(x):
            if x.get("genre") not in GENRES:
                x["genre"] = "general"
            x["sport"] = sport          # nút "Làm video này" chọn sẵn đúng lĩnh vực
            x["timely"] = True
            ideas.append(x)
    ideas = dedupe(ideas, titles, subjects, platform=platform)[:count]
    _save_history(_load_history(platform) + [{"title": x["title"], "subject": x.get("subject", ""), "at": today_ja(), "platform": platform} for x in ideas], platform)
    return {"hot": hot, "ideas": ideas, "sport": sport}


# ---------------------------------------------------------------- 📅 LỊCH SỰ KIỆN & 🎂 NGÀY NÀY NĂM XƯA
CAL_PROMPT = """今日は{date}です。あなたは{country}のTikTok / YouTube Shorts チャンネルのリサーチャー兼プロデューサーです。
分野「{field}」で、**これから数日〜数週間のうちに{country}の視聴者（{people}）が検索したくなる「時期もの」**の
縦型ショート動画（60〜90秒）の企画を{count}本出してください。投稿する日に合わせて先に作っておくための企画です。{audience}

{focus}

## 共通ルール（必ず WebSearch / WebFetch で確認する。記憶だけで日付・数字を書かない）
- 日付は今年の正確な日付を公式発表・報道で確認する（上のカレンダーはおおよその時期）。確認できない出来事は使わない。
- 企画は必ず上のどれかの「時期」につながること（hot に時期・記念日の名前を書く）。1つの時期から最大3本。
- 各企画に "post_date"（いちばん伸びる投稿日 YYYY-MM-DD。大会なら開幕の1〜3日前や当日、記念日ならその日か前日）と
  "deadline_vi"（VD: «đăng 2–3 ngày trước khai mạc», «đăng đúng ngày 20/12»）を書く。
- 切り口（ばらけさせる）: その時期の「お金」（賞金・年俸・契約金・チケット代）/ 知られていない裏話 / 過去の名場面・記録との比較 /
  「〇年前の今日」/ 初めて見る人向けの「なぜ？」。結果の予想だけ・速報だけの企画は避ける。
- 命日・事故・災害を扱う時は敬意を持って。笑いのネタにしない。未確認の噂・誹謗中傷・政治対立は入れない。
- タイトルは{lang_name}で、最初の15文字で気になるように。{count}本はすべて別の主役にする。
{avoid}
## 出力（JSONのみ）
```json
{{"hot": [{{"topic": "時期・記念日（{lang_name}）", "topic_vi": "Dịp / ngày kỷ niệm (tiếng Việt)", "why_vi": "Chuyện gì, vì sao mọi người sẽ tìm (1–2 câu tiếng Việt)",
            "date": "YYYY-MM-DD（今年の正確な日付）", "sources": [{{"title": "出典の見出し", "url": "https://..."}}]}}],
 "ideas": [{{"title": "{lang_name}のタイトル", "title_vi": "Tiêu đề tiếng Việt", "genre": "sports / biography / general / ranking / brand / history のどれか",
             "subject": "主役の正式名", "hot": "つながる時期（hot の topic と同じ文字列）", "story_type": "zatsugaku か money",
             "ranking_n": null, "topic": "台本作成AIへのメモ（{lang_name}。時期とのつながり・正確な日付・重要な事実・数字・出典）",
             "why_vi": "Vì sao nên làm (1 câu tiếng Việt)", "post_date": "YYYY-MM-DD", "deadline_vi": "Nên đăng khi nào",
             "timely": true, "score": 8}}]}}
```
"""

CAL_FOCUS_EVENT = """## 今回の時期（これだけに絞る）
- 「{event}」（おおよその時期: {start}〜{end}）。今年の正確な日程・出場者・話題を調べ、この時期に見たくなる企画にする。"""

CAL_FOCUS_ALL = """## 今回の時期（両方から選ぶ）
1. これからの大会・行事（おおよその時期。今年の正確な日付は確認する）:
{events}
2. 🎂「〇年前の今日」: 今日から{anniv_days}日以内に記念日を迎えるこの分野の人物・出来事
   （誕生日・引退・デビュー・記録達成・優勝・移籍・事件の日。区切りのよい年 = 10・20・25・30・40・50・60年 を優先）。
   日付は必ず出典で確認し、hot の date にその日を書く。企画の4割ほどはこちらにする。"""


def calendar_ideas(lang: str, sport: str, event: dict | None = None, count: int = 8, audience: str = "all",
                   anniv_days: int = 10, platform: str = "tiktok") -> dict:
    """📅 Ý tưởng theo dịp sắp tới (1 dịp cụ thể, hoặc tất cả dịp sắp tới + 🎂 ngày này năm xưa)."""
    from .calendar_events import upcoming
    from .script_gen import SPORTS
    L = LG.get(lang)
    f = SPORTS.get(sport) or SPORTS["other"]
    field = f"{f.get('ja') or sport}（{f.get('vi', '')}）"
    titles, subjects = used_material(platform)
    if event and event.get("name"):
        focus = CAL_FOCUS_EVENT.format(event=event["name"], start=event.get("start", ""), end=event.get("end", ""))
    else:
        evs = upcoming(lang, sport, days=30)
        lines = "\n".join(f"   - {e['name']}（{e['start']}〜{e['end']}）" for e in evs) or "   - （特になし。記念日を中心に）"
        focus = CAL_FOCUS_ALL.format(events=lines, anniv_days=anniv_days)
    aud = ("視聴者は35歳以上の大人が中心。昔の名場面・名選手・出来事とつなぐ企画を多めに。" if audience == "35plus" else "")
    prompt = CAL_PROMPT.format(date=today_ja(), country=L["country"], people=L["people"], lang_name=L["name"], field=field,
                               count=count + 2, audience=aud, focus=focus, avoid=_avoid_block(titles, subjects, platform, lang))
    from . import western as W
    prompt += W.addon(lang, audience) + NO_INCIDENT         # ⚡ không gợi ý sự cố trên sân
    if sport == "baseball":
        prompt += BASEBALL_NAT.get(lang, "")
    if sport == "boxing":
        prompt += BOXING_WORLD.get(lang, "")
    if sport == "sumo":
        prompt += ("\n- 大相撲では story_type に sumo_money / sumo_then / sumo_showa / sumo_life / sumo_judge / sumo_ritual / "
                   "sumo_chanko のどれかを使う（money・zatsugaku は使わない）。\n" + basho_hint())
    from .stats import idea_block
    prompt += idea_block(lang, platform)                     # 📊 số liệu TikTok thật của kênh
    data = extract_json(ask_ideas(prompt, platform, 720, searches=10))
    if isinstance(data, list):
        data = {"hot": [], "ideas": data}
    hot = [h for h in (data.get("hot") or []) if isinstance(h, dict) and h.get("topic")]
    ideas = []
    for x in data.get("ideas") or []:
        if isinstance(x, dict) and x.get("title") and (sport != "baseball" or nat_ok(x, lang)) and no_incident(x):
            if x.get("genre") not in GENRES:
                x["genre"] = "general"
            x["sport"] = sport
            x["timely"] = True
            ideas.append(x)
    ideas = dedupe(ideas, titles, subjects, platform=platform)[:count]
    ideas.sort(key=lambda x: str(x.get("post_date") or "9999"))       # dịp gần nhất lên trước
    _save_history(_load_history(platform) + [{"title": x["title"], "subject": x.get("subject", ""), "at": today_ja(), "platform": platform} for x in ideas], platform)
    return {"hot": hot, "ideas": ideas, "sport": sport}

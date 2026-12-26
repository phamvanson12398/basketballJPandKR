"""Gọi Claude CLI (claude -p) — dùng gói Claude bạn đã đăng nhập, không cần API key."""
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from .config import load_settings


def claude_path() -> str:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError(
            "Không tìm thấy Claude CLI. Cài Claude Code rồi chạy `claude` một lần để đăng nhập.")
    return exe


class ClaudeTimeout(RuntimeError):
    """Claude chưa trả lời xong trong thời gian chờ."""


def ask(prompt: str, tools: list[str] | None = None, add_dirs: list[str] | None = None,
        timeout: int = 600) -> str:
    """Gửi prompt qua stdin, trả về câu trả lời dạng text."""
    cmd = [claude_path(), "-p", "--output-format", "json"]
    model = load_settings().get("claude_model")
    if model:
        cmd += ["--model", model]
    if tools:
        cmd += ["--allowedTools", ",".join(tools)]
    else:
        cmd += ["--tools", ""]
    for d in add_dirs or []:
        cmd += ["--add-dir", d]
    try:
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ClaudeTimeout(f"Claude chưa trả lời xong sau {max(1, round(timeout / 60))} phút (mạng chậm, Claude đang quá tải, "
                            "hoặc nhiều việc chạy cùng lúc). Đợi vài phút rồi bấm lại nhé.") from None
    out = (r.stdout or "").strip()
    if r.returncode != 0 and not out:
        raise RuntimeError(f"Claude CLI lỗi: {(r.stderr or '').strip()[:500]}")
    return cli_result(out)


def cli_result(out: str) -> str:
    """Lấy câu trả lời từ kết quả `claude -p --output-format json`.
    Tùy bản Claude CLI: 1 khối {"result": …} · danh sách sự kiện [{type: system}, …, {type: result}] · mỗi dòng 1 sự kiện."""
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        data = []
        for line in out.splitlines():                     # mỗi dòng 1 sự kiện (stream-json)
            line = line.strip()
            if line.startswith("{"):
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        if not any(isinstance(x, dict) and x.get("type") in ("result", "assistant") for x in data):
            return out                                     # không phải kết quả bọc JSON → chính là câu trả lời
    if isinstance(data, list):                             # danh sách sự kiện → lấy sự kiện "result" cuối
        ev = [x for x in data if isinstance(x, dict)]
        res = next((x for x in reversed(ev) if x.get("type") == "result"), None)
        if res is None:                                    # không có "result" → ghép chữ các tin nhắn của AI
            texts = []
            for x in ev:
                if x.get("type") == "assistant":
                    for c in ((x.get("message") or {}).get("content") or []):
                        if isinstance(c, dict) and c.get("type") == "text":
                            texts.append(str(c.get("text") or ""))
            if texts:
                return texts[-1]
            return out
        data = res
    if not isinstance(data, dict):
        return out
    if data.get("is_error"):
        raise RuntimeError(f"Claude CLI lỗi: {str(data.get('result'))[:500]}")
    return str(data.get("result", ""))


def test_model(model: str = "") -> dict:
    """🔍 Hỏi 1 câu ngắn bằng model đang chọn (kể cả chưa lưu) → tên model THẬT Claude CLI đã chạy."""
    model = (model or "").strip()
    if model and not re.fullmatch(r"[A-Za-z0-9][\w.:\[\]@/-]{0,99}", model):
        raise ValueError(f"Tên model “{model}” không hợp lệ")
    cmd = [claude_path(), "-p", "--output-format", "json", "--tools", ""] + (["--model", model] if model else [])
    try:
        r = subprocess.run(cmd, input="Reply with only: OK", capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Claude không trả lời trong 2 phút – thử lại sau") from None
    try:
        data = json.loads((r.stdout or "").strip())
    except json.JSONDecodeError:
        data = {}
    if r.returncode != 0 or not isinstance(data, dict) or data.get("is_error"):
        why = str(data.get("result") if isinstance(data, dict) else "") or r.stderr or r.stdout or ""
        raise RuntimeError(f"Claude không chạy được với model “{model or 'mặc định'}”: {why.strip()[:300]}")
    use = data.get("modelUsage") if isinstance(data.get("modelUsage"), dict) else {}
    # Claude CLI có thể dùng thêm 1 model nhỏ cho việc phụ → lấy model tốn nhiều nhất
    top = max(use, key=lambda k: float((use[k] or {}).get("costUSD") or 0), default="")
    return {"ok": True, "model": top}


# ---------------------------------------------------------------- Antigravity CLI (agy)
DEFAULT_AGY_CMD = "agy -p {prompt}"
AGY_ARG_MAX = 6000    # prompt dài hơn → ghi ra file rồi nhờ agy đọc (dòng lệnh Windows giới hạn ~32k ký tự)


def run_agy(prompt: str, workdir: Path, timeout: int = 600) -> str:
    """Gọi Antigravity CLI ở chế độ không giao diện. Lệnh lấy từ Cài đặt (mặc định: agy -p {prompt})."""
    tmpl = (load_settings().get("agy_command") or DEFAULT_AGY_CMD).strip()
    workdir.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":   # Windows: giữ nguyên dấu \ trong đường dẫn, chỉ bỏ ngoặc kép bao ngoài
        parts = [x[1:-1] if len(x) > 1 and x[0] == x[-1] == '"' else x for x in shlex.split(tmpl, posix=False)]
    else:
        parts = shlex.split(tmpl, posix=True)
    pfile = None
    if "{prompt}" in tmpl and len(prompt) > AGY_ARG_MAX:
        pfile = workdir / "_prompt.md"
        pfile.write_text(prompt, encoding="utf-8")
        arg = ("このフォルダの指示ファイル @_prompt.md を開いて全文を読み、その指示どおりに作業してください。"
               "最終回答だけを出力すること（ファイルの作成・変更は不要）。")
    else:
        arg = prompt
    if "{prompt}" in tmpl:
        cmd, stdin = [arg if x == "{prompt}" else x.replace("{prompt}", arg) for x in parts], None
    else:
        cmd, stdin = parts, prompt            # lệnh không có {prompt} → gửi prompt qua stdin
    exe = shutil.which(cmd[0])
    if not exe:
        raise RuntimeError(f"không tìm thấy lệnh “{cmd[0]}” – cài Antigravity CLI rồi đăng nhập Google một lần")
    try:
        r = subprocess.run([exe] + cmd[1:], input=stdin, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, cwd=str(workdir))
    finally:
        if pfile:
            pfile.unlink(missing_ok=True)
    out = (r.stdout or "").strip()
    if r.returncode != 0 and not out:
        raise RuntimeError(f"Antigravity lỗi: {(r.stderr or '').strip()[:300]}")
    try:                                      # nếu bản agy trả JSON bọc ngoài (VD --output-format json)
        wrap = json.loads(out)
        if isinstance(wrap, dict):
            for k in ("response", "result", "text", "output"):
                if isinstance(wrap.get(k), str):
                    return wrap[k]
    except ValueError:
        pass
    return out


def bad_note(text: str) -> str:
    """Lưu nguyên câu trả lời hỏng ra library/_ai_loi/ và trả về đoạn đầu để ghi vào thông báo lỗi (biết AI đã trả lời gì)."""
    from .config import LIBRARY
    import time as _t
    head = re.sub(r"\s+", " ", str(text or "")).strip()[:160] or "(trống)"
    try:
        d = LIBRARY / "_ai_loi"
        d.mkdir(parents=True, exist_ok=True)
        old = sorted(d.glob("*.txt"))
        for x in old[:-20]:                   # giữ 20 file gần nhất
            x.unlink(missing_ok=True)
        f = d / f"{_t.strftime('%Y%m%d-%H%M%S')}.txt"
        f.write_text(str(text or ""), encoding="utf-8")
        return f"AI trả lời: “{head}” (đủ ở library/_ai_loi/{f.name})"
    except Exception:  # noqa: BLE001
        return f"AI trả lời: “{head}”"


JSON_AGAIN = ("\n\n## 重要（前回の回答にJSONがなかった・壊れていた）\n- 説明文・前置き・出典リストは書かず、上の出力形式のJSONだけを"
              "```json で囲んで出力する。JSONは最後まで閉じる（途中で終わらない）。")


def ask_writer_json(p: dict | None, prompt: str, log=None, tools: list[str] | None = None, timeout: int = 600,
                    key: str = "scenes", asker=None) -> dict:
    """Nhờ AI viết rồi đọc JSON. Câu trả lời không có JSON / JSON hỏng → hỏi lại AI 1 lần (dặn chỉ trả JSON) rồi mới báo lỗi."""
    ask_writer_ = asker or ask_writer
    text = ask_writer_(p, prompt, log, tools, timeout)
    try:
        return as_dict(extract_json(text, retry=False), key)
    except ValueError as e:
        (log or (lambda m: print(m, flush=True)))(f"    ⚠️ {writer_name(p)} trả lời không đúng định dạng ({str(e)[:160]}) → hỏi lại 1 lần")
    return as_dict(extract_json(ask_writer_(p, prompt + JSON_AGAIN, log, tools, timeout)), key)


# ---------------------------------------------------------------- AI viết content (Claude / Antigravity)
WRITERS = {"claude": "Claude", "antigravity": "Antigravity"}


def writer(p: dict | None = None) -> str:
    """AI viết content của dự án này: chọn riêng ở video, không chọn thì theo Cài đặt."""
    w = (p or {}).get("writer") or load_settings().get("writer_provider") or "claude"
    return w if w in WRITERS else "claude"


def writer_name(p: dict | None = None) -> str:
    return WRITERS[writer(p)]


AGY_HEAD = ("## 作業ルール\n- Web で調べる必要がある時は、あなたの検索・Web 閲覧ツールを使うこと"
            "（文中の WebSearch / WebFetch はそれらのツールのこと）。\n"
            "- ファイルの作成・変更・削除やコマンドの実行はしないこと。\n"
            "- 途中経過や説明は書かず、指示された最終回答（JSON 等）だけを出力すること。\n\n")


def ask_writer(p: dict | None, prompt: str, log=None, tools: list[str] | None = None,
               timeout: int = 600) -> str:
    """Viết content bằng AI đã chọn. Antigravity lỗi → báo trong log rồi dùng Claude cho lần này."""
    if writer(p) == "antigravity":
        work = Path(tempfile.mkdtemp(prefix="agy_write_"))
        try:
            return run_agy(AGY_HEAD + prompt, work, timeout)
        except Exception as e:  # noqa: BLE001
            msg = f"    ⚠️ Antigravity không viết được ({str(e)[:200]}) → lần này dùng Claude."
            (log or (lambda m: print(m, flush=True)))(msg)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return ask(prompt, tools=tools, timeout=timeout)


def _repair(raw: str) -> str:
    """Vá lỗi JSON hay gặp khi AI viết tiếng Nhật/Hàn:
    - dấu " nằm TRONG chuỗi chưa được escape (VD: "cover": "あの"背中"") → \"
    - dấu phẩy thừa trước } hoặc ]
    - xuống dòng thật nằm trong chuỗi → \n"""
    out, i, n, in_str = [], 0, len(raw), False
    while i < n:
        c = raw[i]
        if not in_str:
            if c == '"':
                in_str = True
            out.append(c)
        else:
            if c == "\\" and i + 1 < n:
                out.append(raw[i:i + 2])
                i += 2
                continue
            if c == '"':
                j = i + 1
                while j < n and raw[j] in " \t\r\n":
                    j += 1
                if j >= n or raw[j] in ",:}]":
                    in_str = False          # dấu " đóng chuỗi thật
                    out.append(c)
                else:
                    out.append('\\"')     # dấu " nằm giữa chữ → escape
            elif c == "\n":
                out.append("\\n")
            elif c == "\r":
                pass
            else:
                out.append(c)
        i += 1
    fixed = "".join(out)
    return re.sub(r",\s*([}\]])", r"\1", fixed)


def _raw_json(text: str) -> str:
    m = re.search(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", text, re.S)
    if m:
        return m.group(1)
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
    if start < 0:
        raise ValueError("Claude không trả về JSON")
    end = max(text.rfind("}"), text.rfind("]"))
    return text[start:end + 1]


def _candidates(text: str) -> list[str]:
    """Các đoạn có thể là JSON: khối ```json trước, rồi từ từng dấu { / [ tới dấu đóng cuối cùng cùng loại.
    AI tra web hay viết chữ có [1] / [nguồn](link) TRƯỚC khối JSON → không được lấy nhầm từ dấu [ đó."""
    out = []
    for m in re.finditer(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", text, re.S):
        out.append(m.group(1))
    for op, cl in (("{", "}"), ("[", "]")):
        end, i, k = text.rfind(cl), text.find(op), 0
        while 0 <= i < end and k < 12:
            out.append(text[i:end + 1])
            i, k = text.find(op, i + 1), k + 1
    return sorted(dict.fromkeys(out), key=len, reverse=True)


def as_dict(data, key: str = "scenes") -> dict:
    """AI đôi khi trả về danh sách thay vì khối {…} → đổi thành khối để không lỗi "'list' object has no attribute 'get'".
    [{...,"scenes":[…]}] → khối đó; [cảnh, cảnh…] → {key: [...]}; thứ khác → {}."""
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        whole = next((x for x in data if isinstance(x, dict) and key in x), None)
        if whole is not None:
            return whole
        return {key: [x for x in data if isinstance(x, dict)]}
    return {}


def extract_json(text: str, retry: bool = True):
    """Lấy khối JSON trong câu trả lời (có hoặc không có ```json).
    JSON hỏng → tự vá; vẫn hỏng → nhờ Claude sửa lại đúng định dạng 1 lần (không báo lỗi ngay)."""
    raw = _raw_json(text)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        err = e
    try:
        return json.loads(_repair(raw))
    except json.JSONDecodeError:
        pass
    best = None                                   # lấy nhầm đoạn (chữ có [1] trước JSON…) → thử các đoạn khác, lấy đoạn dài nhất đọc được
    for c in _candidates(text):
        if best and len(c) <= best[0]:
            continue
        for fix in (lambda x: x, _repair):
            try:
                v = json.loads(fix(c))
            except json.JSONDecodeError:
                continue
            if isinstance(v, (dict, list)) and v:
                best = (len(c), v)
                break
    if best:
        return best[1]
    if not retry:
        raise ValueError(f"AI trả về JSON hỏng ({err}). {bad_note(text)}")
    fixed = ask("次のJSONは文法エラーで読み込めません。内容は一切変えずに、正しいJSONだけを出力してください"
                "（文字列の中の \" は \\\" にエスケープする、余計なカンマを消す、説明文は不要）。\n\n"
                f"エラー: {err}\n\n{raw}", timeout=300)
    try:
        return extract_json(fixed, retry=False)
    except ValueError:
        raise ValueError(f"AI trả về JSON hỏng ({err}). {bad_note(text)}") from None   # ghi câu trả lời GỐC của AI

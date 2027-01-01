"""Đường dẫn và cài đặt chung."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ROOT / "projects"
LIBRARY = ROOT / "library"
VOICES = LIBRARY / "voices"
BGM = LIBRARY / "bgm"
FONTS = ROOT / "fonts"
STATIC = Path(__file__).resolve().parent / "static"
SETTINGS_FILE = ROOT / "settings.json"

for d in (PROJECTS, VOICES, BGM, FONTS):
    d.mkdir(parents=True, exist_ok=True)

# Khung hình giống video mẫu
W, H = 1080, 1920
FPS = 30
MEDIA_W = 1080   # khung ảnh/video rộng hết màn hình; CHIỀU CAO chỉnh trong Cài đặt (media_height)
IMAGE_RATIO = 16 / 9
IMAGE_RATIO_TOL = 0.04   # chấp nhận lệch ±4% so với 16:9 (co giãn không nhận ra)
SUB_LINE_SPACING = 0.76  # khoảng cách dòng (x cỡ chữ), sát nhau giống mẫu

# Tốc độ đọc tiếng Nhật ước tính (ký tự / giây) để ước lượng thời lượng
JA_CHARS_PER_SEC = 6.5
IMAGE_SEC = 4.5          # độ dài mỗi cảnh thuyết minh (~4.5 giây) – dùng khi AI chia cảnh
SWITCH_SEC = 3.0         # cứ ~3 giây đổi ảnh / đổi đoạn video một lần (giữ chân người xem)
SWITCH_SEC_HISTORY = 2.5 # lịch sử: đổi ảnh nhanh như video mẫu 島流し (đo được ~2,6 giây/ảnh, đổi đúng lúc đổi sub)


def switch_sec(p: dict | None) -> float:
    """Bao nhiêu giây đổi ảnh một lần cho dự án này."""
    if p and p.get("platform") == "facebook":
        return 2.0   # 📘 Facebook Reels siêu ngắn: đổi hình nhanh
    if p and (p.get("genre") == "history" or (p.get("sport") == "history" and p.get("genre") not in ("news", "brand"))):
        return SWITCH_SEC_HISTORY
    if p and p.get("sport") == "baseball" and p.get("genre") in ("sports", "biography", None):
        return 2.5   # bóng chày: đổi hình nhanh hơn chút (người xem bỏ ở đoạn giữa)
    return SWITCH_SEC
VIDEO_RATIO = 0.30       # 70% ảnh / 30% video

DEFAULT_SETTINGS = {
    # 📺 YouTube video dài (youtube.py): tên kênh ở góc, phụ đề, hỏi A/B cuối video, câu chào riêng, số phút mặc định
    "yt_channel": "", "yt_subs": False, "yt_ab": True, "yt_greeting": "", "yt_minutes": 10,
    "yt_voice": {},
    "vi_reading": None,      # 🗣️ cách đọc tên riêng tiếng Việt {"Barca": "Bát xa"}; None = bảng có sẵn (languages.DEFAULT_VI_READING)          # giọng mặc định video YouTube mới: {"mode": "clone"|"design", "voice", "instruct", "speed"}
    "claude_model": "",          # để trống = model mặc định của Claude CLI
    "writer_provider": "claude",  # AI viết content mặc định: claude / antigravity (mỗi video chọn riêng được)
    "image_sources": ["google", "duckduckgo", "bing", "yahoo", "naver", "news"],   # nguồn ảnh miễn phí, không cần key
    "sources_v2": False,         # đã lưu cài đặt có Naver / ảnh từ báo chưa
    "video_encoder": "auto",     # auto | libx264 | h264_nvenc
    "tts_num_step": 32,
    "tts_min_sec": 55,           # ⏱️ giọng đọc ở 1x dưới mức này (giây) → tự viết thêm 1 lần, vẫn thiếu thì bỏ video (0 = tắt)
    "fb_min_sec": 21,            # 📘 Facebook: video thật phải trên 20 giây → dưới mức này thì viết thêm / bỏ (0 = tắt)
    "tts_extend": True,          # ⏱️ tự viết thêm trước khi bỏ
    "learn_stats": True,         # 📊 đưa số liệu TikTok thật của kênh vào prompt gợi ý ý tưởng & chọn câu mở đầu
    "subtitle_font": "Noto Sans CJK JP Black",
    "subtitle_size": 124,
    "media_height": 680,         # chiều cao khung ảnh/video (px). 608 = đúng 16:9; lớn hơn = cao hơn
    "media_height_korea": 1140,  # chiều cao khung ảnh/video của bố cục Hàn Quốc (px), khung luôn nằm giữa màn hình
    "sub_gap": 40,               # khoảng cách giữa chữ và khung ảnh/video (px)
    "use_claude_for_highlight": True,
    "facebook_video": True,
    "verify_person_video": True,
    "smart_image_pick": True,
    "fact_check": True,
    "vision_provider": "claude",   # AI xem ảnh/video: antigravity / gemini / claude / off (viết content: writer_provider)
    "agy_command": "agy -p {prompt}",
    "cover_ai": "antigravity",     # 🎯 ảnh mở đầu chuyện tiền: ghép tiền bằng antigravity / gemini / local (ghép tại chỗ) / off
    "ai_media": "image",           # 🤖 cảnh không tìm được ảnh / video thật → AI tạo: image / both (thử cả video, cần plugin) / off
    "cover_labels": False,         # chữ vàng to (VD 年俸40億円) + nhãn năm đỏ (VD 1985年) đè lên ảnh mở đầu; mặc định KHÔNG hiện
    "ai_edit_label": False,        # nhãn nhỏ “※AI加工イメージ” trên ảnh mở đầu do AI sửa; mặc định KHÔNG hiện (bạn tự bật nhãn AI khi đăng TikTok)
    "gemini_api_key": "",
    "gemini_model": "gemini-2.5-flash",
    "retention_edit": True,        # biên tập giữ chân người xem sau khi viết (thi 5 hook, sửa cảnh yếu)            # tự kiểm tra sự thật sau khi viết content (thêm ~2–5 phút)      # Claude xem ảnh ứng viên, chọn ảnh hợp nội dung (chậm hơn ~15–30s/cảnh ảnh)   # Claude xem hình xác nhận video có ĐÚNG nhân vật (chậm hơn ~20–40s/cảnh video)     # tìm thêm video công khai trên Facebook (qua công cụ tìm kiếm, không cần đăng nhập)
    "image_zoom": True,          # zoom / lia nhẹ ảnh cho sinh động
    "latin_sub_font": True,        # video tiếng Anh / Pháp / Đức: sub dùng font Montserrat Black (kiểu Shorts Âu – Mỹ)
    "default_audience": "all",     # khán giả mặc định: mọi lứa tuổi
    "audience_all_v1": False,      # đã chuyển 1 lần cài đặt cũ (35+) sang mọi lứa tuổi
    "youtube_cookies": "auto",   # cookie YouTube cho yt-dlp: auto (cửa sổ Chrome của tool) / firefox / chrome / edge / off
    "youtube_cookies_file": "",
    # 🤖 tự chạy & hàng đợi: số video chạy cùng lúc ở bước dùng Claude / bước tìm ảnh-video / bước đọc giọng (xuất video luôn 1)
    "auto_claude_slots": 2,
    "auto_media_slots": 2,
    "auto_tts_slots": 1,         # 🎙️ 1–4; dùng chung 1 model trên card đồ họa, hết bộ nhớ card thì tự lùi về 1
    "clean_hours": 24,           # 🧹 xuất xong bao nhiêu giờ thì xóa video nguồn & ảnh thừa (0 = không tự xóa)
    "clean_old": False,          # dọn cả video đã xuất từ trước khi có tính năng này
    "clean_from": 0,             # mốc bật tính năng (tool tự ghi)
    "ready_dir": "",             # thư mục "chờ đăng" (để trống = library/ready)
    # 🌅 gợi ý ý tưởng mỗi ngày: bật/tắt, giờ chạy, các ngách đã lưu [{label, niche, lang, genre, story, audience, count}]
    "default_bgm_volume": 0.15,  # 🔊 âm lượng nhạc nền cho video tạo mới (0–0.6)
    "default_bgm": "auto",       # 🎵 video để "Tự chọn": "auto" = nhạc tool theo thể loại · "mine" = ngẫu nhiên trong nhạc bạn upload · hoặc tên 1 bài
    "default_voices": {},        # 🎙️ giọng mẫu mặc định theo ngôn ngữ {"ja": "tên giọng", "ko": "..."} (video chưa chọn giọng dùng giọng này)
    "news_auto": False,            # 📰 mỗi sáng tự tìm bài báo mới nhất rồi tự làm video
    "news_auto_time": "06:30",
    "news_auto_jobs": [],
    "news_hot": False,             # ⚡ tin nóng giữa ngày: quét tiêu đề báo vài tiếng / lần, tin nhiều báo cùng đưa → tự làm video
    "news_hot_every": 120,         # phút
    "news_hot_from": "07:00",
    "news_hot_to": "23:00",
    "news_hot_max": 3,             # tối đa video tin nóng / ngày
    "news_hot_min": 3,             # tối thiểu số báo cùng đưa tin          # [{sport, lang, count, mode: review|full, preset, voice, days}]
    "daily_ideas": False,
    "daily_time": "07:00",
    "daily_calendar": True,         # 🌅 ý tưởng mỗi ngày kèm 📅 dịp sắp tới & 🎂 ngày này năm xưa
    "daily_niches": [],  # hoặc đường dẫn file cookies.txt (xuất bằng tiện ích "Get cookies.txt LOCALLY")  # khán giả chọn sẵn khi tạo video / gợi ý ý tưởng: all | 35plus
}


def load_settings() -> dict:
    s = dict(DEFAULT_SETTINGS)
    if SETTINGS_FILE.exists():
        try:
            s.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    if not s.get("audience_all_v1"):     # người dùng muốn luôn là mọi lứa tuổi → đổi 1 lần cài đặt 35+ cũ
        s["default_audience"] = "all"
        s["audience_all_v1"] = True
        try:
            if SETTINGS_FILE.exists():
                SETTINGS_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    return s


def save_settings(data: dict) -> dict:
    s = load_settings()
    s.update({k: v for k, v in data.items() if k in DEFAULT_SETTINGS})
    SETTINGS_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    return s


def layout() -> dict:
    """Vị trí khung ảnh/video và sub — dùng CHUNG cho cả ảnh và video."""
    s = load_settings()
    mh = max(400, min(1400, int(s.get("media_height") or 680))) // 2 * 2
    gap = max(0, min(300, int(s.get("sub_gap") if s.get("sub_gap") is not None else 40)))
    my = (H - mh) // 2 - 80          # mép trên khung (giữa màn hình, hơi lệch lên)
    return {"media_h": mh, "media_y": my,
            "sub_top": my + 4 - gap,          # chân dòng sub phía trên khung
            "sub_bottom": my + mh - 18 + gap}  # đỉnh dòng sub phía dưới khung


def ffmpeg_bin() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def ffprobe_bin() -> str:
    return shutil.which("ffprobe") or "ffprobe"

# 🎬 Shorts Maker – Tool làm video Shorts tự động (tiếng Nhật / tiếng Hàn)

**Ngôn ngữ video: 🇯🇵 tiếng Nhật hoặc 🇰🇷 tiếng Hàn.** Chọn tiếng nào thì tool đóng vai người viết / biên tập viên
nước đó, nói với khán giả nước đó: content, giọng đọc, sub, title và hashtag TikTok đều theo ngôn ngữ ấy.
Với tin tức: tiếng Nhật → phát thanh viên Nhật (quy đổi yên, giờ Nhật, liên hệ Nhật Bản);
tiếng Hàn → phát thanh viên Hàn kiểu KBS/MBC (합니다체, quy đổi won, giờ Hàn, liên hệ Hàn Quốc).

Làm được 5 thể loại: **⚾ Thể thao**, **👤 Tiểu sử người nổi tiếng**, **🏆 Top / Xếp hạng**, **📰 Tin tức mới nhất** (theo quốc gia hoặc thế giới), **💡 Chủ đề chung** (kiến thức, chuyện lạ...).

Tool tự làm video dọc kiểu “kể chuyện thể thao” giống video mẫu:
**nền trắng, ảnh/video 16:9 ở giữa, sub chữ đen đậm ở trên và dưới khung**, có giọng đọc AI.
Content viết bằng **tiếng Nhật chuẩn (標準語)** để người Nhật ở vùng nào cũng hiểu.

```
Nhập title + thời lượng
  → Claude CLI viết content (tiếng Nhật chuẩn 標準語)  → BẠN DUYỆT / sửa
  → OmniVoice đọc content (giọng mẫu / mô tả giọng / ủy quyền cho tool)
  → Tự tìm ảnh 16:9 (70%, ~3 giây đổi ảnh) + video (30%, tự cắt nhiều đoạn hay)  → BẠN XEM LẠI / đổi
  → Chọn nhạc nền → Xuất video 1080x1920
  → Tạo title + hashtag TikTok → copy đi đăng
```

---

## 1. Cài đặt (chỉ làm 1 lần)

Cần: **Windows 10/11 + card NVIDIA** (nên có VRAM 8GB trở lên).

1. **Cập nhật driver NVIDIA** mới nhất: https://www.nvidia.com/Download/index.aspx
2. **Cài Python 3.11**: https://www.python.org/downloads/release/python-3119/
   → khi cài nhớ tick ô **“Add python.exe to PATH”**.
3. **Cài Claude CLI** (dùng gói Claude của bạn, không cần API key). Mở **PowerShell** và chạy:
   ```
   irm https://claude.ai/install.ps1 | iex
   ```
   Sau đó gõ `claude`, rồi đăng nhập tài khoản Claude một lần.
4. **Tải tool này về**. Bấm nút *Code → Download ZIP* trên GitHub, rồi giải nén
   (đặt ở thư mục **không có dấu**, ví dụ `D:\ShortsMaker`).
5. Bấm đúp **`install.bat`** và đợi khoảng 10–20 phút (tải PyTorch, OmniVoice, font).
   Nếu máy chưa có FFmpeg thì tool tự cài. Cài xong thì đóng cửa sổ và chạy lại `install.bat` một lần nữa cho chắc.

> Lần đầu đọc giọng, tool sẽ tự tải model OmniVoice (vài GB) nên sẽ chờ lâu hơn một chút.

## 2. Sử dụng

> 🔔 **Bật thông báo**: bấm nút **🔔 Bật thông báo** ở thanh trên cùng (trình duyệt hỏi thì chọn *Cho phép*).
> Mỗi khi tool làm xong một việc (viết content, đọc giọng, tìm ảnh/video, xuất video, tạo hashtag, gợi ý ý tưởng, quét tin),
> bạn nhận **thông báo của Windows + tiếng "ting ting" + tên tab nhấp nháy "✅ Xong!"**, kể cả khi đang xem tab khác
> hoặc đang mở video khác. Bấm vào thông báo là mở đúng video, đúng bước.

### 📘 Tab Facebook: video ngắn 25–45 giây (nút **🎵 TikTok | 📘 Facebook** trên thanh trên cùng)
- **🎵 TikTok** = chế độ cũ, giữ nguyên. **📘 Facebook** = video ngắn, giật gân; chủ đề, môn, kiểu video, giọng, bố cục vẫn dùng như TikTok.
- Thời lượng: 25 / 30 (mặc định) / 35 / 40 / 45 / 60 giây hoặc tự nhập (phải trên 20 giây). Làm hàng loạt và tin tức cũng theo các mức này.
- Content: mở bằng cú sốc ngay câu đầu, 1 video chỉ kể 1 chuyện, câu sau mạnh hơn câu trước, chốt xong là dừng. Giật gân bằng sự thật
  (vẫn kiểm tra sự thật). Không xin like / share / bình luận vì Facebook giảm phân phối kiểu bài đó.
- Cảnh ngắn hơn (~3 giây), đổi hình mỗi 2 giây. Đọc giọng xong mà video dưới 21 giây → tự viết thêm 1 lần, vẫn thiếu thì bỏ
  (`fb_min_sec` trong settings.json; luật 55 giây chỉ còn áp cho TikTok).
- Danh sách video, ý tưởng, 📋 Tổng quan, 📊 Số liệu tách riêng 2 bên. Chuyện đã làm cho TikTok vẫn được gợi ý lại cho Facebook.
- File lịch sử cũng riêng (trong `library/`, đều có trong 📦 Sao lưu): video đã làm `made_history.json` / `made_history_facebook.json`,
  ý tưởng đã gợi ý `idea_history.json` / `idea_history_facebook.json`, số liệu `video_stats.json` / `video_stats_facebook.json`.
- File xong nằm ở thư mục con `facebook` trong thư mục chờ đăng, tên có chữ `FB`.
- 📰 Tự làm video mỗi sáng / ⚡ tin nóng: lĩnh vực thêm lúc đang ở tab nào thì làm cho bên đó (có biểu tượng 🎵 / 📘).

### 🏯 Video Lịch sử: kiểu "kể chuyện với bạn" (theo video mẫu 島流し)
Thể loại **🏯 Lịch sử** giờ làm theo video mẫu nhiều view:
- **Bố cục**: nền trắng, ảnh lớn 1080×824 ở giữa, **không có sub phía trên**; mỗi lần chỉ hiện **1 cụm sub ngắn** (1–2 dòng,
  chữ đen đậm, tên nhân vật màu đỏ) ngay dưới ảnh, đổi theo từng câu đọc (~1,3 giây). Vị trí và cỡ chữ đo từ video mẫu.
- **Giọng văn タメ口** như kể cho bạn nghe ("〜って知ってる？", "ヤバい", "マジで"): 1 chủ đề (島流し, 切腹, 参勤交代…)
  đi qua các thời đại và ngày càng "ghê" hơn; câu đầu hỏi thẳng; **hé lộ chuyện buồn cười nhất ngay đầu rồi để dành tới cuối**;
  thỉnh thoảng chen câu bình luận ngắn; kết bằng 1 câu cảm thán. Vẫn phải đúng sử liệu.
- **Ảnh**: tranh cổ / ukiyo-e / chân dung / ảnh cũ, **xen hình minh họa đồ vật** được nhắc tới (con quạ, bát cơm, bản đồ…).
- **Ảnh làm giống video mẫu**: ~6 phần tranh cổ (chân dung cho nhân vật, ukiyo-e / cuộn tranh cho sự kiện), ~2 phần
  hình minh họa kiểu いらすとや cho đồ vật / con vật / cảm xúc (khoảng 1/4 số cảnh), ~2 phần ảnh chụp (chùa, tượng Phật,
  ảnh cũ, đồ vật). **Ảnh đứng yên** (không zoom/lia); tranh phóng kín khung, **hình minh họa nền trắng hiện trọn ở giữa**
  (PNG trong suốt tự đặt lên nền trắng).
- **Không ra ảnh người thời nay**: video lịch sử tìm ảnh ở **Wikipedia / Wikimedia Commons trước** (tranh chân dung, cuộn tranh,
  sử liệu, lâu đài – phần lớn là tài liệu công cộng), bỏ nguồn ảnh báo; ảnh có tiêu đề kiểu diễn viên / idol / tuyển thủ /
  tin tức / game… bị loại; ảnh có tiêu đề không nhắc tới chủ đề (VD 甲陽軍鑑) bị loại; không chụp khung hình YouTube;
  AI xem ảnh được dặn loại mọi ảnh thời nay. Thiếu ảnh thì tool thử thêm "tên nhân vật + 肖像画".
- **Đổi ảnh nhanh như video mẫu**: ~2,5 giây/ảnh (thể loại khác ~3 giây), và ảnh đổi **đúng lúc đổi cụm sub** nên hình
  và chữ luôn khớp nhau. Tool tự tìm thêm ảnh cho đủ.
- **100% ảnh** (video lịch sử rất khó tìm): chọn thể loại Lịch sử hoặc lĩnh vực Lịch sử là thanh tỉ lệ tự về 0% video
  (đổi sang thể loại khác thì trả lại tỉ lệ cũ). Video cũ đổi sang Lịch sử thì các cảnh video tự chuyển thành ảnh.
  Vẫn có thể tự kéo thanh hoặc bấm 🎞 ở từng cảnh nếu bạn có video hay.
- Kịch bản mẫu **島流しの刑の実態** đã có trong 📚 Thư viện kịch bản mẫu; video Lịch sử chỉ học từ mẫu lịch sử.
- Bố cục này cũng dùng cho Lĩnh vực 🏯 Lịch sử ở Chủ đề chung. Top và Tiểu sử giữ bố cục riêng.

### 🏯 Lĩnh vực Lịch sử / Samurai (cho Top, Tiểu sử, Chủ đề chung)
Muốn làm **"Top 5 võ tướng mạnh nhất thời Chiến Quốc"** hay **tiểu sử một samurai**: chọn thể loại Top / Tiểu sử như bình thường,
rồi chọn **Lĩnh vực = 🏯 Lịch sử / Samurai**. Video giữ bố cục của thể loại (Top vẫn đếm ngược, huy hiệu vàng),
nhưng content theo quy tắc lịch sử: dẫn sử liệu, chuyện chưa chắc ghi 「諸説ある」, không lấy phim/giai thoại làm sự thật,
Top phải nêu tiêu chí xếp hạng, tránh chủ đề nhạy cảm Nhật–Hàn; tên nhân vật chữ đỏ, tên khó đọc tự chuyển hiragana;
ảnh tìm tranh chân dung / bình phong / lâu đài / giáp trụ, video tìm cảnh lâu đài, di tích, phim Taiga.
Nhạc nền tự chọn nhạc cổ truyền (Chiến quốc / Edo; bản tiếng Hàn: Cung đình / Chiến trận). Chủ đề chung dùng bố cục lịch sử (nền trắng, sub dưới ảnh);
Top giữ nền đen, Tiểu sử giữ nền kem. Gợi ý ý tưởng / tìm chuyện đời có chữ "samurai, 戦国, lịch sử…" sẽ tự chọn lĩnh vực này.

### 🏅 Lĩnh vực: Bóng chày / Bóng rổ / 🤼 Sumo / Bóng đá / 🎤 Idol Nhật / 🎶 K-pop / 😂 Hài – M-1
Khi tạo video (trừ Tin tức), chọn **Lĩnh vực**. **🎤 Idol Nhật**: tên thành viên luôn có cách đọc, thứ hạng dựa trên
số lần center / tuyển chọn / tổng tuyển cử / phát ngôn chính thức, không viết tin đồn tình cảm hay scandal; nhạc nền riêng
**J-pop sôi động / Ballad**. Top có thêm Top 4, 6, 8.
**🎶 K-pop**: tên nhóm/thành viên đúng (hangul cho video tiếng Hàn, katakana cho video tiếng Nhật), số liệu từ
chương trình âm nhạc / Circle / Hanteo / MelOn / Billboard, không tin đồn hẹn hò hay suy đoán tranh chấp công ty;
nhạc nền riêng **Dance / Hip-hop**.
**😂 Hài / M-1**: tên nhóm hài/nghệ sĩ có cách đọc, số liệu từ M-1 / King of Conte (năm vô địch, điểm giám khảo,
năm cuối ラストイヤー, vòng phục hồi), không chép nguyên kịch bản tiết mục, không tin đồn scandal; nhạc nền riêng
**Vui nhộn / Hồi hộp M-1**.
**Idol Nhật và K-pop luôn dùng nền trắng** ở mọi thể loại (Top, Tiểu sử, Tin tức… đều đổi sang bản nền trắng, chữ tối). Mỗi môn có hướng dẫn riêng cho AI (thuật ngữ, cách tra số liệu,
từ khóa tìm ảnh/video). Riêng **Sumo**: dùng đúng thuật ngữ (横綱・大関・場所・決まり手…), tên võ sĩ (四股名) luôn được
viết cách đọc bằng hiragana / hangul để giọng đọc chuẩn, và có nhạc nền riêng **trống Taiko / Truyền thống** (shamisen, sáo).
Riêng **Bóng đá**: thuật ngữ chuẩn (ハットトリック・VAR・移籍金…), tin chuyển nhượng chưa chốt luôn ghi là "theo báo chí",
tên cầu thủ/CLB nước ngoài có cách đọc, ưu tiên góc cầu thủ Nhật/Hàn ở châu Âu, và nhạc nền riêng **Sân vận động / Hào hùng**
(vỗ tay cổ động, tiếng khán đài, kèn đồng).

### 🆕 14 lĩnh vực mở rộng (khi một chủ đề bị cạn)
Chọn ở ô **Lĩnh vực** khi tạo video, hoặc bấm nút cùng tên ở màn **💡 Gợi ý ý tưởng** (bấm 🎬 Làm video này là tool chọn sẵn lĩnh vực).
- **Thể thao** (bố cục bóng chày, video thi đấu, kiểu 💴 Lương, gia đình & chuyện đời):
  ⛳ Golf · 🏐 Bóng chuyền · ⛸️ Trượt băng nghệ thuật · 🏓 Bóng bàn · 🎾 Tennis · 🏉 Rugby · 🏃 Marathon / Ekiden · 🏎️ F1 / Đua xe.
- **Tiền & cuộc đời** (thể loại Tiểu sử): 💼 Tỷ phú / CEO (tuổi thơ, vốn đầu tiên, lời bố mẹ dạy – số tiền phải có năm + nguồn) ·
  🎤 Ngôi sao Showa/Heisei (thời vô danh, cát-xê, hậu trường bài hát; không tin đồn, không trích lời bài hát).
- **Kiến thức** (thể loại Chủ đề chung): 🌏 Vì sao nước X… (câu đầu là câu hỏi có tên nước, số liệu World Bank / OECD / thống kê,
  ảnh/video quay đúng nước đó) · 🚄 Công nghệ Nhật ra nước ngoài (Nhật làm phần nào, thử thách thật, kết quả bằng số;
  không "世界が驚愕", không chê nước khác; bản tiếng Hàn dùng dự án của Hàn) · 🚂 Tàu hỏa & xe cổ (đúng tên đời tàu / mẫu xe).
- **Hoài niệm**: 📺 Đời sống thời Showa (giá cả có năm, đồ dùng đã biến mất; bản tiếng Hàn = Hàn Quốc thập niên 70–90).
Mỗi lĩnh vực có luật viết riêng cho AI, từ khóa tìm ảnh/video, 2 hashtag đầu cố định (VD `#ゴルフ #プロゴルファー`, `#経営者 #社長`,
`#昭和 #昭和レトロ`) và nhạc nền hợp không khí (dùng lại bài có sẵn). Luật nằm trong `app/fields.py`.

### 📱 Bố cục toàn màn hình – kiểu Shorts Nhật (theo video mẫu 「井上尚弥 オリンピックを一晩で諦めた」)
Chọn tay ở ô 🎨 Bố cục → "Toàn màn hình – Shorts Nhật" (Boxing giờ mặc định dùng bố cục bóng chày, xem mục 🥊 Boxing).
- **Cảnh 1 = thẻ tiêu đề**: 1 ảnh đứng yên kín màn hình + 3 dòng chữ rất to giữa màn hình — tên (vàng cam) /
  chuyện gì (trắng) / kết cục sốc (đỏ), viền đen dày; giọng đọc đọc đúng tiêu đề. Sửa ở 🖥️ Chữ trên màn hình.
  Chữ tiêu đề dùng font Minh triều đậm (Noto Serif CJK JP Black, install.bat tự tải; không có thì dùng chữ thường).
- **Ảnh / video phủ kín màn hình dọc**, cắt cảnh thẳng không chớp.
  **✂️ Cắt khung** (ảnh và video) ở bố cục này dùng **đúng tỉ lệ video xuất ra 9:16**: kéo khung dọc tới chỗ có nhân vật
  để không bị che/cắt mất người. Khung có **vùng gạch chéo vàng** = chỗ hiện phụ đề (cảnh 1: chỗ hiện tiêu đề 3 dòng),
  tránh để mặt nhân vật nằm dưới chữ.
- **Phụ đề giữa màn hình**: 1–2 dòng chữ trắng viền đen dày, đổi theo từng cụm ~1 giây; `〈chữ〉` = **vàng**
  (tên, giải, con số), `〔chữ〕` = **đỏ** (thua, vô địch, kết quả sốc) – vị trí, cỡ chữ đo từ video mẫu.
- **Kịch bản theo đúng mạch video mẫu**: câu nói thật của nhân vật → "これは〜の言葉だ" → bối cảnh (năm, giải, đối thủ) →
  đảo chiều "しかし本人が明かした〜は〜ではなかった" → quyết định → dồn dập thành tích bằng con số → phản ứng SNS →
  câu đối lập trước/sau → **kết bằng câu hỏi giả định + 「〜と思う人はいいねで教えて」**. Kịch bản mẫu đã có trong thư viện
  (mẫu này chỉ dùng khi video đang ở bố cục toàn màn hình).

**Toàn màn hình – không tiêu đề 3 dòng** (ô 🎨 Bố cục): ảnh / video vẫn phủ kín màn hình 9:16, sub trắng viền đen giữa màn hình
(〈vàng〉 〔đỏ〕) nhưng **không có thẻ tiêu đề 3 dòng** – cảnh 1 hiện sub như các cảnh khác. AI viết mở đầu theo kiểu thường của thể loại,
hợp với mọi nước (Anh, Pháp, Đức, Mỹ…). Đặt sẵn cho cả kênh: lưu vào 📦 Mẫu cài đặt theo kênh.

### 🗑️ Thùng rác (xóa nhầm vẫn lấy lại được)
Xóa video (nút 🗑 ở trang video hoặc 🗑 Xóa hàng loạt ở 📋 Tổng quan) giờ chỉ **chuyển vào thùng rác**, giữ **30 ngày** rồi mới
tự xóa hẳn. 📋 Tổng quan → **🗑️ Thùng rác**: tích video → **↩️ Khôi phục** (về lại danh sách, đủ content / ảnh / giọng / video đã xuất),
hoặc **Xóa hẳn** / **Dọn sạch thùng rác** khi cần giải phóng ổ đĩa. Thư mục thùng rác: `trash/` cạnh `projects/`.

### 🧹 Tự dọn dung lượng
Xuất xong là xóa ngay file tạm. Sau **24 giờ** (đổi ở ⚙️ Cài đặt → 🤖 Tự chạy, 0 = tắt) kể từ lần xuất / sửa cuối, tool xóa video nguồn đã tải và
ảnh ứng viên không dùng. Đoạn clip đang dùng được cắt riêng ra trước nên vẫn đổi bố cục / xuất lại được. Video chưa xuất, file bạn upload,
ảnh AI tạo và video thành phẩm không bị xóa. Video đã xuất từ trước khi có tính năng này chỉ được dọn khi tích **Dọn cả các video đã xuất từ trước**.
**Chỉ dọn video bạn đã 👀 đánh dấu đã xem** (hoặc 📤 đã đăng): video chưa xem, hay ⚠️ bị xuất lại sau khi xem, được giữ nguyên nguồn để bạn còn sửa ảnh / clip.
Video xuất đã lâu mà giờ mới bấm 👀 thì được dọn ngay ở lượt sau, không phải chờ thêm.

### 🌫️ Nền mờ cho bố cục Bóng chày
Ở trang video, ô **Nền** (cạnh 🎨 Bố cục, chỉ hiện khi video dùng bố cục Bóng chày): ⬜ **Trắng** (như cũ, mặc định) hoặc
🌫️ **Mờ** – phía sau khung ảnh / video là chính ảnh / video đó phóng kín màn hình, làm mờ và tối nhẹ; sub vẫn chữ đen nhưng có
viền trắng dày để dễ đọc. Dùng được cho Sumo / Bóng đá / Đua ngựa trên bố cục này (Lịch sử luôn nền trắng). Đổi xong bấm xuất lại
video. Lưu vào 📦 Mẫu cài đặt theo kênh để mọi video của kênh dùng nền mờ.

### 🎨 Chọn bố cục / nền khi tạo video và đổi hàng loạt
- Form **Tạo video mới** (mục 4) có ô **🎨 Bố cục** và **Nền** – chọn trước khi tạo (dùng cả cho 🚀 làm hàng loạt). Tool nhớ lựa chọn
  cho lần sau; chọn 📋 mẫu kênh thì 2 ô này theo mẫu.
- **📋 Tổng quan**: tích video → chọn bố cục → **🎨 Đổi bố cục**, hoặc chọn nền → **Đổi nền**. Video **đã xuất mà chưa đăng** được
  tự xuất lại qua hàng đợi và chép đè vào thư mục chờ đăng; video đã đăng chỉ đổi cài đặt, không xuất lại.

### 🥊 Boxing
Chọn **Lĩnh vực = 🥊 Boxing** (hoặc bấm preset 🥊 Boxing ở Gợi ý ý tưởng). **Bố cục giống video bóng chày** (nền trắng, ảnh/video 16:9 giữa, sub đen trên/dưới khung; video tiếng Hàn dùng bố cục Hàn Quốc như bóng chày tiếng Hàn), tỉ lệ ảnh/video mặc định như các môn khác. Muốn kiểu toàn màn hình thì chọn ở ô 🎨 Bố cục. AI dùng đúng thuật ngữ (hạng cân, WBA/WBC/IBF/WBO,
bảo vệ đai, KO/TKO/thắng điểm, thành tích 〇戦〇勝〇KO), tra số liệu ở BoxRec / JBC / báo lớn, tên võ sĩ có cách đọc,
không thổi phồng chuyện chảy máu / chấn thương, không đồn thổi bán độ. Video chỉ lấy **cảnh thi đấu** (bỏ họp báo, cân ký,
face-off, talkshow); AI xem hình nhận võ sĩ theo **màu quần** (uniform) và tên bình luận viên gọi. Khán giả 35+: nối với các
trận kinh điển xưa (Tatsuyoshi, Gushiken, Hasegawa, Hong Soo-hwan "4전5기"…), hashtag `#昭和ボクシング #平成ボクシング #伝説の一戦`.
Nhạc nền riêng **Boxing – Tập luyện** (trống rock, kèn đồng, chuông võ đài) và **Boxing – Ra võ đài** (trống trầm, dây, piano),
tự soạn khi mở tool lần sau.
**Video tiếng Nhật / tiếng Hàn: lấy chuyện boxing khắp thế giới** (Mỹ, Mexico, Anh, Philippines, Ukraine…), hơn nửa số ý tưởng là võ sĩ / trận đấu nước
ngoài, phần còn lại là trong nước. Áp dụng cho 💡 Gợi ý, 📰 bài báo, 🔥 đang hot, 📅 lịch, ⚡ tin nóng. Gõ rõ nước / võ sĩ ở ô yêu cầu thì theo ô đó.
**💰 Thêm chế độ Boxing: tiền bạc, chỉ võ sĩ Nhật / Hàn** (nút ở tab Nhật và tab Hàn; các nút 🥊 cũ vẫn lấy khắp thế giới): tab Nhật chỉ võ sĩ Nhật,
tab Hàn chỉ võ sĩ Hàn; chỉ chuyện tiền – tiền đấu từng hạng trận, tiền thưởng, hợp đồng truyền hình / PPV, phần chia cho phòng tập, tài trợ,
thời vừa đấu vừa làm thêm, thu nhập sau giải nghệ. Ý tưởng võ sĩ nước ngoài bị tự bỏ; ý tưởng có dòng `【主役の範囲: この国のボクサーだけ】`
ở đầu ô Chủ đề để lúc viết content giữ đúng võ sĩ trong nước.

### 🇰🇷 Bố cục kiểu Shorts Hàn Quốc (video tiếng Hàn, thể loại Thể thao)
Nền đen · tiêu đề 2 dòng cố định (vàng / đỏ) · ảnh lớn gần vuông (tự cắt vào chỗ có người) · phụ đề trắng viền đen
1 cụm ngắn đè giữa ảnh · hộp số liệu (타율… / 평균자책점…) khi nhắc tới thành tích · cảnh so sánh 2 người tự chia đôi khung.
Tự dùng cho video tiếng Hàn + Thể thao (trừ Idol/K-pop giữ nền trắng); chọn tay ở ô 🎨 Bố cục cho video khác.
Chiều cao khung (ảnh + video) chỉnh ở ⚙️ Cài đặt → **Chiều cao khung – bố cục Hàn Quốc** (mẫu 1140, tối đa 1500).

### 🤼⚽ Bố cục Sumo / Bóng đá (thể loại Thể thao)
Vẫn là bố cục bóng chày (kể chuyện, sub đen trên/dưới khung), thêm nhãn riêng **chỉ ở cảnh nói về trận đấu**:
- **Sumo**: nền giấy washi + vạch vàng, nhãn giải đấu (九州場所 13日目), thẻ cấp bậc (横綱…), biển tên + thành tích,
  con dấu đỏ ghi kỹ thuật thắng (寄り切り…) đóng xuống ở cảnh quyết định thắng thua.
- **Bóng đá**: nền trắng tinh (như bóng chày), nhãn giải đấu, bảng tỉ số kiểu truyền hình (tự đổi số), biển tên cầu thủ + CLB + số áo.
Cảnh kể tuổi thơ / hậu trường để trống → chỉ có ảnh + sub như bóng chày. Sửa nhãn ở khung 🖥️ và ô nhãn của từng cảnh.

### 🤖 Làm nhiều video: tự chạy, hàng đợi, tổng quan, mẫu kênh, thư mục chờ đăng, ý tưởng mỗi ngày
- **Tự chạy hết các bước**: ở form Tạo video mới (ô 🤖 Sau khi tạo) hoặc thanh 🚀 làm hàng loạt, chọn
  **Tự chạy, dừng ở bước duyệt content** (viết xong chờ bạn đọc, bấm ✅ Duyệt là tool tự đọc giọng → tìm ảnh/video → xuất video →
  title/hashtag → chép vào thư mục chờ đăng) hoặc **Chạy thẳng ra video** (tự duyệt luôn). Trong 1 video có thanh 🤖 ngay dưới title:
  bật / dừng tự chạy, xem đang ở bước nào, lỗi gì.
- **🎙️ Chạy content + giọng đọc** (thanh 🚀 làm hàng loạt): chỉ viết content (tự duyệt) rồi đọc giọng xong là dừng – không tìm ảnh,
  không xuất video. Muốn làm tiếp thì mở video bấm 🤖 Tự chạy / 🚀 Chạy thẳng ra video.
- **📝 Chạy bước 1, 2, 5** (thanh 🚀 làm hàng loạt): viết content (tự duyệt) → đọc giọng → viết title, hashtag, nội dung đăng rồi dừng –
  bỏ qua bước 3 Ảnh & video và bước 4 Xuất video (tự làm tay sau, hoặc bấm 🚀 Chạy thẳng ra video ở 📋 Tổng quan).
- **Hàng đợi thông minh**: viết content / title-hashtag tối đa 2 video cùng lúc, tìm ảnh/video 2, đọc giọng 1 (chỉnh được 1–4),
  xuất video 1. Đọc giọng từ 2 trở lên thì chạy cùng lúc với xuất video; card đồ họa hết bộ nhớ thì tool tự lùi về 1. Video xếp hàng trước chạy trước. Đổi số này ở ⚙️ Cài đặt → 🤖 Tự chạy. Bước nào lỗi thì video đó dừng, báo lỗi; video khác vẫn chạy.
- **📋 Tổng quan** (nút trên cùng): mọi video kèm trạng thái (⏳ đang chạy / 🕒 xếp hàng / 👀 cần duyệt / ❌ lỗi / ✅ chờ đăng / 📤 đã đăng),
  bước đang làm + thanh tiến độ, tự cập nhật mỗi 4 giây. Lọc theo **trạng thái, quốc gia (🇯🇵 / 🇰🇷), môn / thể loại**, tìm theo title.
  Tích nhiều video → tự chạy / chạy thẳng / dừng / chạy lại cái lỗi / chép vào chờ đăng / đánh dấu đã đăng / xóa.
  Danh sách bên trái cũng lọc được theo quốc gia khi có video nhiều nước.
- **🖼️ Tìm ảnh chắc hơn** (khi tool báo không tìm được mà tìm tay lại ra nhiều):
  - Nguồn bị chặn (Google / Bing… hỏi “robot”) → nghỉ tăng dần 2 → 5 → 15 phút (trước là 15 phút luôn); mọi nguồn đang nghỉ thì
    chờ (tối đa 3 phút) rồi tìm tiếp, không báo lỗi ngay.
  - Vẫn thiếu ảnh → tự rút gọn từ khóa như người tìm tay: bỏ năm / số trận, bỏ dần chữ ở cuối, “tên + môn”, họ.
  - Tải ảnh kèm đúng trang chứa ảnh (báo Nhật/Hàn hay chặn), lỗi thì thử lại kiểu khác; bí quá mới dùng tạm ảnh thu nhỏ (hơi mờ, có cảnh báo).
  - Không tìm được thì báo rõ lý do: nguồn nào bị chặn tới mấy giờ, tìm ra bao nhiêu ảnh, bao nhiêu ảnh tải về bị chặn, bao nhiêu
    ảnh bị lọc, đã thử những từ khóa nào (hiện trong nhật ký và ngay ở cảnh đó, bước Ảnh & video).
  - Làm xong các cảnh khác thì 🔁 tự tìm lại các cảnh còn thiếu. Video tự chạy vẫn thiếu ảnh thì **dừng, báo lỗi** (không xuất video
    có cảnh trống); 📋 Tổng quan ghi “⚠️ thiếu ảnh N cảnh”; bấm ↻ Chạy lại cái lỗi → chỉ tìm lại các cảnh thiếu.
- **🙂 Giữ mặt & bỏ ảnh trùng**:
  - Cắt ảnh vào khung theo **khuôn mặt** (model YuNet của OpenCV, file `app/models/…onnx`, giấy phép MIT): mặt nằm giữa, khoảng 1/3
    từ trên xuống – không còn cắt nhầm vào thân người (ảnh sumo, ảnh dọc). Ảnh không có mặt thì cắt kiểu cũ. Ô xem trước ở bước
    Ảnh & video cũng cắt theo mặt cho giống video.
  - Cảnh có người: ảnh **thấy rõ mặt** lên trước; ảnh không thấy mặt / mặt bị cắt mép xếp sau; AI chọn ảnh cũng được dặn hạ ảnh che mặt.
  - **Bỏ ảnh trùng**: cùng 1 tấm ảnh dù khác link / khác cỡ / nén khác → chỉ giữ 1, trong cùng cảnh và giữa các cảnh với nhau.
- **🤖 AI chọn chỗ cắt ảnh** (dùng AI xem ảnh trong ⚙️ Cài đặt – Antigravity / Gemini / Claude): không phải ảnh nào cũng có mặt người,
  nên AI xem từng ảnh và khoanh phần phải giữ khi cắt vào khung (mặt + đầu người, cúp, con ngựa, bóng, bảng tỉ số…).
  Khi tìm ảnh: gộp luôn vào lần AI chọn ảnh hợp nội dung (không tốn thêm lượt). Khi xuất video: cắt theo vùng AI khoanh, có mặt người
  thì không để mặt ra ngoài khung; AI không trả lời → cắt theo khuôn mặt → cách cũ. Ô xem trước cũng cắt theo đó.
- **🩺 Sửa ảnh cho video đã làm**: 📋 Tổng quan → tích các video (hoặc tích chọn tất cả) → **🩺 Sửa ảnh**; hoặc trong 1 video, bước Ảnh & video
  → **🩺 Kiểm tra & sửa ảnh**. Tool: bỏ ảnh trùng, đưa ảnh thấy rõ mặt lên đầu (cảnh có người), thay bằng ảnh ứng viên khác, không có
  thì tìm lại cảnh đó; AI chọn chỗ cắt cho mọi ảnh đang dùng. Cảnh bạn đã tự chọn ảnh giữ nguyên. Từ Tổng quan: video đã xuất mà
  chưa đánh dấu đã đăng → tự xuất lại và chép đè đúng file cũ trong thư mục chờ đăng (video đã đăng chỉ sửa ảnh, không xuất lại).
- **⏸ Tạm dừng tất cả** (nút trên cùng, dùng khi khẩn cấp): mọi việc đang chạy đứng yên ngay — ffmpeg xuất video, Claude, tải ảnh/video
  bị đóng băng; đọc giọng dừng sau cảnh đang đọc; hàng đợi tự chạy và 🌅 ý tưởng mỗi ngày không bắt đầu việc mới. Có thanh đỏ báo đang dừng.
  Bấm **▶ Tiếp tục** → chạy tiếp đúng chỗ đó. Dừng lâu mà bước nào bị lỗi quá giờ chờ thì video tự chạy tự làm lại bước đó.
  (Cần thư viện psutil – `run.bat` tự cài; thiếu thì chương trình đang chạy làm nốt phần dở rồi mới đứng.)
- **⏹ Dừng hẳn tất cả** (nút cạnh ⏸): tắt ngay mọi việc đang chạy (kể cả việc đang đứng yên vì ⏸), bỏ mọi video khỏi
  hàng đợi tự chạy, autopilot tin tức không tạo thêm video trong lượt đang chạy. Không chạy tiếp được như ⏸ — sau đó xóa video tùy ý.
  **🗑 Xóa** video đang chạy giờ cũng được: tool dừng hẳn việc của video đó rồi mới chuyển vào thùng rác.
  Ở 📋 Tổng quan, **⏹ Dừng hẳn** các video đã chọn cũng tắt luôn bước đang chạy. Muốn bỏ hẳn 1 lĩnh vực của autopilot tin tức: bấm ✕ ở lĩnh vực đó.
- **🎵 Nhạc nền của bạn**: ⚙️ Cài đặt → 🎵 Nhạc nền mặc định → chọn file (được nhiều bài một lúc) → bấm 💾 Lưu cài đặt.
  Chọn **📁 Nhạc của tôi** (mỗi video 1 bài ngẫu nhiên trong nhạc bạn upload, xuất lại vẫn cùng bài) hoặc **Luôn dùng** 1 bài cố định.
  Mọi video để “🎵 Tự chọn” (tạo mới, hàng loạt, tự chạy) dùng theo cài đặt này; muốn nhạc tool soạn thì chọn 🎼. Ở bước Xuất video
  của từng video vẫn đổi được bài, có thêm lựa chọn “📁 Nhạc của tôi – bài ngẫu nhiên”. Xóa bài bằng nút ✕ trong Cài đặt.
  **🔊 Âm lượng nhạc nền mặc định** (Cài đặt, mặc định 15%): video tạo mới dùng mức này; từng video chỉnh riêng ở bước Xuất video;
  nhiều video: 📋 Tổng quan → tích → nhập % → **🔊 Đổi âm lượng nhạc** (video đã xuất thì xuất lại mới có hiệu lực).
- **⚡ Tự chỉnh tốc độ đọc** (bật sẵn, ô tích ở bước Giọng đọc): đọc 1.1x → tổng dưới 60s thì đọc lại 1.05x → vẫn dưới thì 1.0x,
  1.0x được bao nhiêu lấy bấy nhiêu (nếu chắc chắn 1.05x vẫn dưới 60s thì xuống thẳng 1.0x cho đỡ đọc thừa). Tốc độ chốt được lưu lại,
  đọc lại vài cảnh sau đó dùng đúng tốc độ đó. Bỏ tích để tự kéo tốc độ như cũ. Video khán giả 35+ mặc định tắt (giữ 0.94).
- **🌏 Ngôn ngữ khi làm hàng loạt**: thanh 🚀 làm hàng loạt có ô chọn nước – *Theo ý tưởng* (ngôn ngữ lúc tìm ý tưởng), 🇯🇵, 🇰🇷,
  hoặc **Mỗi ý tưởng làm đủ các nước** (2 ý tưởng × 2 nước = 4 video). Làm bằng tiếng khác ý tưởng thì title gốc thành ý tưởng,
  AI viết content và title mới bằng tiếng của video. Tool nhớ lựa chọn cho lần sau.
- **🏅 Môn / lĩnh vực của video lấy theo nút bạn bấm**: bấm nút ngách (⚾ Bóng chày, 🤼 Sumo 35+, ⛳ Golf…) rồi ✨ Gợi ý ngay →
  mọi ý tưởng (làm lẻ hay 🚀 hàng loạt) mang đúng môn của nút đó; 🔥 *[môn] đang hot* và 📰 *bài báo mới* lấy môn của nút /
  ô môn đã chọn; ngách lưu cho 🌅 gợi ý mỗi ngày cũng nhớ môn. Gõ tay ngách riêng (không bấm nút) thì AI tự ghi môn cho từng
  ý tưởng, không đoán được thì để 🏅 Khác – không còn tự thành 🏀 bóng rổ.
- **🌏 6 ngôn ngữ / nước**: 🇯🇵 Nhật, 🇰🇷 Hàn, 🇺🇸 Anh (Mỹ), 🇬🇧 Anh (Anh), 🇫🇷 Pháp, 🇩🇪 Đức – ở form tạo video, gợi ý ý tưởng,
  🚀 làm hàng loạt (*Mỗi ý tưởng làm đủ 6 nước*), 🌐 Tạo bản nước khác, giọng mặc định trong Cài đặt. Mỗi nước có cách viết riêng
  (chính tả Mỹ / Anh, *vous* tiếng Pháp, *du* tiếng Đức, cách ghi số tiền), hashtag, báo nguồn (ESPN, BBC Sport, L'Équipe, Kicker…),
  chữ trên màn hình (BREAKING / URGENT / EILMELDUNG, #1 / N°1 / Platz 1). Sub chữ Latin tối đa 13 ký tự / dòng, ngắt giữa các từ.
  Giọng 🤖 tự chọn / ✍️ mô tả: 🇺🇸 đọc giọng Mỹ, 🇬🇧 giọng Anh. Giọng 🎙️ mẫu: nên upload giọng mẫu đúng tiếng của nước đó.
  **Font sub chữ Latin: Montserrat Black** (kiểu Shorts Âu – Mỹ, có đủ é, ü, ß), cỡ nhỏ hơn 10% cho vừa khung; tool tự tải font lần
  đầu xuất video (hoặc chạy lại install.bat). Muốn dùng font cũ: đặt `"latin_sub_font": false` trong settings.json.
  Tìm ảnh cho 4 nước này: bỏ Naver, Yahoo Japan, ảnh báo Yahoo!ニュース (gần như không có ảnh hợp, chỉ tốn thời gian), thêm
  Wikipedia tiếng Anh / Wikimedia Commons; Google / Bing tìm bản tiếng Anh.
- **🌍 Gợi ý cho kênh Âu – Mỹ**: nhóm nút ngách mới *Kênh Âu – Mỹ* (⚽ Premier League 🇬🇧, 🏀 NBA 🇺🇸, 🏈 NFL 🇺🇸, ⚾ MLB 🇺🇸,
  ⚽ Bundesliga 🇩🇪, ⚽ Ligue 1 🇫🇷, 🚴 Tour de France 🇫🇷, 🏏 Cricket 🇬🇧, 🏎️ F1 🇬🇧, 🎾 Grand Slam 🇺🇸, 💼 Tỷ phú Mỹ 🇺🇸) – bấm là tự chọn
  đúng nước, thể loại và môn. 3 môn mới: **🏈 Bóng bầu dục Mỹ (NFL)**, **🏏 Cricket**, **🚴 Đua xe đạp** (có luật viết, nhạc nền,
  🔥 đang hot). Hashtag cố định tiếng Anh / Pháp / Đức cho mọi môn và lĩnh vực (golf, tennis, F1, tỷ phú…).
- **👥 Khán giả mặc định = Mọi lứa tuổi**: form tạo video, gợi ý ý tưởng, làm hàng loạt đều chọn sẵn *Mọi lứa tuổi*
  (cài đặt 35+ cũ được đổi 1 lần khi mở tool). Muốn 35+ cho video nào thì chọn tay ở video đó.
- **🎙️ Chọn giọng khi làm nhiều video**: ⚙️ Cài đặt → 🎙️ Giọng mặc định — đặt 1 giọng cho 🇯🇵 và 1 cho 🇰🇷; video nào chưa chọn giọng
  tự dùng giọng đó (thư viện chỉ có 1 giọng thì tự dùng giọng đó; chọn giọng cho 1 video lần đầu cũng thành mặc định của nước đó).
  Muốn giọng khác thì chọn ở form Tạo video mới hoặc ô 🎙️ trên thanh 🚀 làm hàng loạt. Video đã lỗi vì thiếu giọng:
  📋 Tổng quan → tích các video → chọn giọng → **🎙️ Đổi giọng** → **↻ Chạy lại cái lỗi**.
  Mọi ô chọn giọng (tạo video, 🚀 hàng loạt, Tổng quan, giọng mặc định trong Cài đặt) có đủ 3 kiểu: 🎙️ giọng mẫu,
  🤖 **để tool chọn giọng** hợp nội dung, và ✍️ **mô tả giọng** (Nam/Nữ × trẻ/trung niên/lớn tuổi × trầm/vừa/cao).
- **📋 Mẫu cài đặt theo kênh**: mở 1 video ưng ý → **💾 Lưu cài đặt video này thành mẫu** (thời lượng, tỉ lệ ảnh/video, khán giả, giọng,
  nhạc nền, bố cục, AI viết). Chọn mẫu ở form Tạo video mới hoặc ở thanh 🚀 làm hàng loạt.
- **📦 Thư mục chờ đăng** (mặc định `library/ready`, đổi ở Cài đặt): video xong được chép vào đây, tên `ngày_JA_title.mp4`, kèm file `.txt`
  cùng tên có title, 5 hashtag, các title khác, bình luận ghim, chữ ảnh bìa. Nút **📂 Mở thư mục chờ đăng** ở màn Tổng quan.
- *(Đã bỏ khỏi giao diện, không tự chạy nữa)* **🌅 Ý tưởng mỗi ngày** (màn Gợi ý ý tưởng): chọn ngách ở trên → **📌 Thêm ngách đang chọn**, bật, đặt giờ (mặc định 07:00).
  Mỗi ngày tool tự gợi ý cho từng ngách (mở tool muộn hơn giờ đó thì chạy ngay khi mở); kết quả hiện ngay dưới, có ô tích để làm hàng loạt.
  Bấm **▶ Chạy ngay** để chạy lúc nào cũng được. Tool phải đang mở thì mới tự chạy.

### 📰 Tự làm video từ báo mỗi sáng
Nút **📰 Tin tức** trên thanh trên cùng → khung **📰 Tự làm video từ báo mỗi sáng**: chọn lĩnh vực + nước + số video / ngày (1–5) + sau khi tạo
(🤖 dừng ở duyệt content / 🚀 chạy thẳng ra video) + 📋 mẫu kênh (giọng, nhạc, bố cục, nền, thời lượng) → **＋ Thêm** (thêm được nhiều
dòng, VD 🇯🇵 bóng chày 2 video + 🇬🇧 Premier League 1 video). Tích **Bật**, đặt giờ (mặc định 06:30).
Mỗi sáng tool đọc báo mới nhất (trong 24 giờ) của từng lĩnh vực → mỗi bài lấy ý tưởng điểm cao nhất → tạo video **viết theo đúng
bài báo** → xếp hàng tự chạy (xem ở 📋 Tổng quan, xong thì vào thư mục chờ đăng). Bài báo đã làm rồi (theo link) không làm lại.
Máy phải bật và mở tool; mở muộn hơn giờ đặt thì chạy ngay khi mở. **▶ Chạy ngay** để thử không cần chờ sáng.

### 💡 Chưa biết làm gì? Bấm "Gợi ý ý tưởng video"
Nút vàng ở góc trên bên trái. Chọn ngôn ngữ, thể loại, gõ ngách kênh (mặc định: bóng rổ Nhật – Hàn) → Claude tra cứu
chủ đề đang hot và đưa ra 5–15 ý tưởng (title, lý do nên làm, 🔥 đang hot hay ♻️ không lỗi thời).
Bấm **🎬 Làm video này** → form tạo video tự điền sẵn, chỉ cần bấm Tạo.
**Làm nhiều video một lúc** (có ở mọi danh sách có nút 🎬 Làm video này: gợi ý ý tưởng, 🔥 lĩnh vực đang hot, 📰 ý tưởng từ bài báo,
📖 chuyện đời nhân vật): tích ô vuông bên trái các ý tưởng muốn làm (hoặc **Chọn tất cả**) → bấm **🚀 Làm N video đã chọn**.
Ý tưởng từ bài báo vẫn được viết theo đúng bài báo gốc của nó.
Tool tạo cả N video, bắt đầu viết content cho cả N cùng lúc và mở mỗi video ở 1 tab mới (đường dẫn `/?p=<mã video>`).
**⏱️ Thời lượng** (có **Tự nhập số giây…**, 10–600 giây) và **🖼️ tỉ lệ ảnh/video** chọn ngay trên thanh hàng loạt (áp dụng cho mọi video đã tích; để “theo mẫu / lần trước” thì
lấy theo mẫu kênh / lần tạo gần nhất). Khán giả lấy theo lần tạo gần nhất; môn và kiểu video lấy theo từng ý tưởng.
Nếu trình duyệt chặn mở nhiều tab, tool hiện link để bấm mở; cho phép pop-up cho trang này (biểu tượng ở thanh địa chỉ) là lần sau tự mở đủ tab.

### 🌏 Tab theo nước ở màn Gợi ý ý tưởng
Các nút lĩnh vực chia thành tab **🇯🇵 Nhật · 🇰🇷 Hàn · 🇺🇸 Mỹ · 🇬🇧 Anh · 🇫🇷 Pháp · 🇩🇪 Đức** (số bên cạnh = số nút). Bấm tab là đổi luôn
ô Nước / ngôn ngữ; đổi ô Nước / ngôn ngữ thì tab cũng đổi theo. Nút dùng chung cho nhiều nước (VD 🌏 Vì sao nước X, các nút Nhật + Hàn)
giữ nguyên nước đang chọn.

**🇰🇷 3 môn người Hàn rất tự hào** (nút ở tab Hàn, cũng có trong ô Lĩnh vực): **🏸 Cầu lông** (An Se-young…), **🏹 Bắn cung**
(tuyển chọn quốc gia khó hơn Olympic), **⛸️ Trượt băng tốc độ ngắn** (short track). Có luật viết riêng, hashtag, nhạc nền, tin nóng,
đủ kiểu video (💴 / 💸 / ⚡) và 📅 dịp: BWF World Tour Finals (tháng 12), All England (tháng 3), tuyển chọn bắn cung (tháng 3–4),
short track World Tour (tháng 10–12) và giải vô địch thế giới (tháng 3).

**8 ngách mới (nút ở tab Nhật / Hàn, cũng có trong ô Lĩnh vực)** – 🇯🇵 🤼‍♂️ プロレス Showa, ♟️ shogi / cờ vây, 🚴‍♂️ 競輪・競艇 · 🇰🇷 🎙️ nhạc trot, ♟️ baduk,
🏰 gia đình tài phiệt · cả hai: 🎭 nghệ sĩ thời nghèo & thu nhập, 🎫 người trúng số. Mỗi ngách có luật viết, hashtag, nhạc nền, tin nóng riêng.
Giới hạn cố ý: 競輪・競艇 và trúng số không nói chuyện cá cược / cách mua vé (TikTok, Facebook dễ hạn chế); nghệ sĩ và tài phiệt chỉ lấy chuyện
chính họ kể hoặc báo lớn xác nhận, không đồn thổi (luật phỉ báng Hàn Quốc rất chặt).

**🇩🇪 Tab Đức (cho kênh TikTok Đức)** – 30 nút: 🔥 Đang nóng ở Đức, Bundesliga, đội tuyển Đức (HLV Klopp), ⚡ sự cố & trọng tài,
📼 Was wurde aus…?, 💴 tiền & gia đình, 💸 chịu chơi, 💶 Gehalt-Check, 🏟️ văn hóa sân cỏ, 🎉 khoảnh khắc lịch sử, ngách hẹp ít người làm (🤾 Handball cho người mới, 🏚️ đội truyền thống sa sút, 🇩🇩 thể thao Đông Đức,
🪖 lính thể thao, 📏 luật lạ & trọng tài, 📀 tuổi thơ 2000er), bóng rổ (vô địch thế giới 2023, châu Âu 2025),
bóng ném (World Cup 2027 trên sân nhà), darts, thể thao mùa đông, F1, tennis, boxing, NFL ở Đức, thương hiệu, tỷ phú, xe & tàu,
Đức thập niên 80–90, chuyện lạ thời Trung cổ. Ý tưởng tiếng Đức theo kiểu **"Nice to know"** của TikTok Đức (giải thích + con số,
không giật tít, 60–90 giây). **Chỉ chuyện trong nước Đức** – không chen chuyện Nhật / Hàn; xưng *du*, mở đầu bằng con số,
kết bằng câu hỏi để người xem tranh luận; 💸 kể theo kiểu tò mò / bài học, không khoe của.
Kịch bản tiếng Đức được viết **như một TikToker người Đức gốc** kể cho người Đức nghe: văn nói tự nhiên (gibt's, halt, „Und jetzt kommt's:“),
từ ngữ của fan bóng đá Đức (Ablöse, Elfer, Klassenerhalt…), so sánh tiền với lương người thường, không slang tuổi teen, không văn dịch.
Chuyện người Đức đã quá quen → đưa chi tiết ít ai biết lên 3 cảnh đầu; cảnh „Der Clou“ phải nối vào mạch chính; chuyện còn tranh cãi
không viết như sự thật; biệt danh / câu nói dùng đúng cách người Đức hay nói; ít đọc năm (chỉ giữ 1954, 2006, 2014…); ảnh không gợi ý sai sự thật.
**Bố cục video tiếng Đức** tự là **toàn màn hình, sub giữa, không thẻ tiêu đề** (kiểu TikTok Đức; ⚡ sự cố vẫn dùng bố cục kịch tính,
tin tức / xếp hạng giữ bố cục riêng; chọn tay ở ô 🎨 Bố cục vẫn được). Sub tiếng Đức tối đa 18 ký tự / dòng cho từ ghép dài;
bố cục kịch tính ngắt chữ Latin theo từ (không cắt giữa từ). Claude được nạp sẵn các chuyện đang nóng ở Đức (12/2026) và luôn tra lại tin mới nhất trước khi dùng.
📅 Dịp sắp tới có thêm: Darts-WM, Vierschanzentournee, World Cup bóng ném 2027 (13–31/1), Biathlon, tuyển Đức của Klopp.

### ✍️ Tự nhập yêu cầu tìm ý tưởng
Ở màn **💡 Gợi ý ý tưởng**, dưới nút ✨ Gợi ý ngay có ô **✍️ Hoặc tự nhập yêu cầu**: gõ tiếng Việt thoải mái điều bạn muốn
(VD «cầu thủ bóng chày từng làm thợ xây trước khi nổi tiếng, cho khán giả Mỹ», «5 cầu thủ Nhật ở Premier League bị đánh giá thấp»)
→ **🔎 Tìm ý tưởng theo yêu cầu**. Claude làm đúng theo yêu cầu (người, thời kỳ, góc kể, số lượng…), dùng chung ô Nước / ngôn ngữ,
Thể loại, Khán giả, Số ý tưởng, Kiểu ý tưởng ở trên. Vẫn không gợi lại ý tưởng / video đã làm.

### 🌍 Gợi ý ý tưởng đúng gu Mỹ / Anh / Pháp / Đức
Chọn 🇺🇸 / 🇬🇧 / 🇫🇷 / 🇩🇪 ở ô Nước / ngôn ngữ:
- Hiện thêm hàng **nút ngách gợi sẵn cho nước đó** (Mỹ: NFL, NBA, MLB, NHL, March Madness, UFC…; Anh: Premier League, đội tuyển,
  darts & snooker, hoàng gia…; Pháp: Les Bleus, PSG, Wembanyama, Roland-Garros, lịch sử Pháp…; Đức: Bundesliga, 2006 / 2014,
  Schumacher, Becker & Graf, Handball…). Mỗi nước có nút **💴 Tiền & gia đình**, **🇯🇵🇰🇷 Nhật & Hàn kể cho người nước đó**, **🏢 Thương hiệu**.
- Claude dùng **kiểu video ăn khách của chính nước đó** (Mỹ: untold story, hợp đồng điên rồ, draft bust, phá sản; Anh: where are
  they now, chuyển nhượng hụt, non-league lên Premier League; Pháp: «l'histoire vraie derrière…», banlieue lên ngôi sao;
  Đức: «Was wurde aus…?», 2 anh em Adidas – Puma) thay cho ví dụ Nhật / Hàn.
- **💴 Lương, gia đình & chuyện đời** có bản riêng từng nước (đơn vị $ / £ lương tuần / €).
- **👤 Lần lượt từng cầu thủ chưa làm** (tự bật khi bấm 💴 / 💰 / 👨‍👩‍👧 ở ngách bóng chày, trừ khi gõ yêu cầu riêng): tool lập 1 danh sách dài cầu thủ người xem biết mặt
  (ngôi sao + cầu thủ fan biết, thập niên 1980 tới nay; tiếng Nhật = cầu thủ Nhật, tiếng Hàn = cầu thủ Hàn, 🌍 = cầu thủ thế giới), lưu ở `library/roster.json`.
  Mỗi lần gợi ý, tool bốc những người **chưa có video**, lâu chưa được gợi ý nhất, rồi AI chỉ đào chuyện tiền, gia đình, chuyện đời của đúng những người đó.
  **1 cầu thủ nhiều chuyện:** người đã làm video vẫn được đào tiếp — khoảng 3/10 ý tưởng mỗi lần là người đã làm, tool đưa kèm các chuyện đã làm
  để AI tìm chuyện KHÁC (người xem đã quen mặt nên dễ xem); người vừa đào thì nghỉ 2 tuần. AI 2 lần liền không tìm được chuyện mới của ai
  thì coi như đã đào hết người đó. Gần hết người mới thì tool tự bổ sung danh sách.
  Lượt hỏi bù (khi còn thiếu ý tưởng) giao nhóm cầu thủ MỚI → bấm 10 ra đủ 10. 💰 chỉ đào chuyện lương, thưởng; 👨‍👩‍👧 chỉ chuyện gia đình.
  TikTok và Facebook tính riêng. Dưới danh sách ý tưởng ghi “👤 Danh sách cầu thủ: N người, còn M người chưa làm video”.
- **🇯🇵🇰🇷 Nhật & Hàn kể cho người phương Tây**: Ohtani, Inoue, Mitoma, Son Heung-min… với góc «Why Japan…?» – lợi thế của tool.
- **Khán giả 35+** theo từng nước (Mỹ: Bulls của Jordan, 1998; Anh: Euro 96, Premier League thập niên 90; Pháp: France 98;
  Đức: Becker – Graf, Sommermärchen 2006).
- **Luật an toàn riêng** (áp dụng cả khi gợi ý lẫn khi viết content): Đức – tuyệt đối không nội dung / biểu tượng Quốc xã;
  Anh – luật phỉ báng nặng, không nói ai phạm tội khi chưa có phán quyết; Pháp – quyền riêng tư; cả 4 nước – không cổ vũ cá cược.
Nội dung nằm ở `app/western.py` (sửa / thêm ví dụ ở đó).

### 📰 Ý tưởng từ bài báo mới nhất *(đã bỏ khỏi giao diện)*
Ở màn **💡 Gợi ý ý tưởng**, khung **📰 Ý tưởng từ bài báo mới nhất**: chọn **lĩnh vực**, **bài báo trong vòng** (24 giờ → 1 tháng)
và **số bài báo**, bấm **📰 Tìm bài báo mới nhất**. Claude tìm và đọc các bài báo mới nhất của lĩnh vực đó (Yahoo!ニュース, báo thể thao,
Naver…), mỗi bài hiện tiêu đề, báo, ngày, tóm tắt tiếng Việt, link, kèm **2–3 ý tưởng video**.
Bấm **🎬 Làm video này** → form tạo video điền sẵn và gắn **bài báo gốc**. Khi viết content, AI mở lại bài báo đó, viết theo đúng
sự việc / lời trích / con số trong bài (phần bổ sung phải có nguồn khác xác nhận), và bài báo là nguồn đầu tiên.
Ở bước Content có dòng **📰 Viết theo bài báo** (bấm ✕ để bỏ bài báo gốc).

### 🇩🇪 ⚽ Tab Đức: bóng đá có đủ các ngách như bóng chày Nhật / Hàn
Thêm nút (nút cũ của tab Đức giữ nguyên): **🇩🇪 Bóng đá: chỉ cầu thủ Đức** · **🔥 hồi sinh** · **👋 chia tay giải nghệ** ·
**💴 lương, gia đình & chuyện đời** · **👨‍👩‍👧 bố mẹ & vợ con** · **💰 lương & tiền thưởng** (Handgeld, thưởng vô địch / World Cup, phí chuyển nhượng…) ·
**💸 tiêu phung phí chịu chơi** · **🌍 cầu thủ thế giới** (cả cầu thủ nước ngoài).
- Các nút "chỉ cầu thủ Đức": AI chỉ gợi ý cầu thủ / HLV người Đức, ý tưởng về cầu thủ nước ngoài bị lọc bỏ
  (trừ khi bạn gõ tên cụ thể trong ô yêu cầu); lúc viết content cũng giữ nhân vật chính là người Đức.

### 🗺️ Bố cục Bản đồ hành trình
Chọn ở **🎨 Bố cục → 🗺️ Bản đồ hành trình**, khi tạo video mới hoặc trong video, **trước khi viết content**.
- **Bản đồ thật:** dữ liệu Natural Earth (miễn phí, dùng tự do), có sẵn trong tool, không cần mạng.
  Camera bay từ điểm trước tới điểm sau, đường bay vàng phát sáng, nước đã đi qua được tô sáng, bộ đếm km chạy theo.
- **Ảnh của từng cảnh** thành **thẻ ảnh** kiểu ảnh in trên bản đồ. Cảnh không có địa điểm thì là **ảnh / video toàn màn hình**: mở đầu, cú ngoặt, cao trào.
- **Cờ quốc gia** tải từ flagcdn.com lần đầu rồi lưu ở `library\flags`. Không có mạng thì bỏ qua cờ.
- **Content viết theo 6 nhịp:**
  1. mở bằng cái kết (con số lớn nhất);
  2. quê nhà;
  3. 5–7 điểm dừng, mỗi điểm có tuổi + 1 con số;
  4. cú ngoặt giữa video;
  5. chặng vượt biển là con số lớn nhất;
  6. cảnh cuối thu nhỏ thấy cả hành trình + tổng km + câu hỏi.
- AI ghi **địa điểm + tọa độ** cho từng cảnh. Bạn sửa được ở từng cảnh (ô Địa điểm, Vĩ độ, Kinh độ, Hộp chữ; cảnh cuối tích "cả hành trình").
  **Số km tool tự tính**, không lấy số của AI.
- Dựng bản đồ mất thêm vài phút mỗi video (vẽ từng khung hình).

### ⚪ Bố cục Võ đài sumo (土俵図解)
Chọn ở **🎨 Bố cục → ⚪ Võ đài sumo**, **trước khi viết content** (môn Sumo). Có cho mọi tab ngôn ngữ.
- Phân tích **1 trận sumo có thật**. Cảnh mở đầu là **ảnh / video thật** của trận đó; các cảnh sau là **võ đài nhìn từ trên xuống**.
  Hai rikishi đi từng bước: giới thiệu (tên, cân nặng) → "nếu lao thẳng vào nhau" → 立ち合い → né chéo → nắm まわし → đẩy / quăng → dấu triện **決まり手**.
  Cuối video là **bảng tóm tắt 2–3 điểm**. Giọng bạn bè giải thích, mỗi con số kèm so sánh đời thường, **không hỏi khán giả**.
- **Số liệu là thật** (cân nặng, thứ hạng, kỹ thuật thắng – AI tra hồ sơ chính thức); **chuyển động trên võ đài là hình mô phỏng** tool vẽ theo kỹ thuật thắng,
  không đo từ video. Góc / khoảng cách không có trong hồ sơ thì chỉ nói "ななめ", "半歩", không đưa số.
- **🖥️ Chữ trên màn hình:** tiêu đề, tên + cân nặng 2 bên Đông / Tây, người thắng, kỹ thuật thắng, kiểu thắng
  (đẩy ra / ép ra / quăng / kéo ngã / xoay ở mép – để trống thì tool đoán theo tên kỹ thuật). Người thắng luôn ở phía dưới võ đài.
- Mỗi cảnh có ô **Võ đài (JSON)**: `phase` = intro / ifstraight / tachiai / dodge / grip / drive / throw / slap / finish / summary,
  thêm `grip` (shitate 下手 / uwate 上手 / morozashi もろ差し), `note` (nhãn ngắn), `badge` (hộp số liệu). Để trống = ảnh / video thật.
- Cảnh võ đài tool tự vẽ nên **không tìm ảnh / video** cho các cảnh đó.
- Ở **💡 Gợi ý ý tưởng**, ô 🎨 Bố cục có **⚪ Võ đài sumo** → AI chỉ gợi ý các trận sumo nổi tiếng.

### 🎥 Lia máy cho ảnh ngang (bố cục tràn màn)
Ở các bố cục ảnh phủ kín màn hình (Tràn màn hình, Sa bàn chiến thuật, Dừng hình phân tích, Bản đồ hành trình), ảnh ngang 16:9 cắt thành khung dọc
chỉ còn khoảng 1/3 bề ngang. Tool giờ tự **lia máy**: ảnh vẫn tràn màn hình nhưng trượt ngang chậm, chậm dần ở 2 đầu, để người xem thấy hết ảnh.
- **Tự động:** ảnh cảnh rộng (sân, khán đài, pha bóng) hoặc nhiều người đứng xa nhau → lia (từ người bên trái sang người bên phải).
  Ảnh dọc / gần vuông, ảnh 1 người, hoặc chỗ AI khoanh vừa 1 khung → cắt tràn như cũ. Các ảnh lia xen kẽ chiều trái → phải / phải → trái.
- **Chọn tay** ở bước **3. Ảnh & video**, ô **🎥 Ảnh ngang** của từng cảnh: Tự động / Luôn lia máy / Cắt tràn, không lia.
- Ảnh đầu tiên của bố cục Tràn màn hình vẫn đứng yên (để đọc nhãn năm). Video không lia.

### 🔍 Bố cục Dừng hình phân tích
Chọn ở **🎨 Bố cục → 🔍 Dừng hình phân tích**, **trước khi viết content**. Dùng được cho mọi môn và mọi tab ngôn ngữ.
- Lấy **một pha bóng thật** (cướp gôn sát nút, bàn thắng, cú ném 160km/h…). Video chạy tới khoảnh khắc quan trọng thì **dừng lại**: xung quanh tối đi, hiện vòng tròn, đường đo, mũi tên, vùng sáng, kèm hộp số liệu đếm số chạy lên.
- Có cảnh **siêu chậm** (×0,3) và cuối video là **bảng tóm tắt 2–3 điểm mấu chốt**. Video **không hỏi khán giả**.
- **Content:** giọng như bạn bè ngồi cạnh giải thích (Hàn: 반말, Đức: du, Pháp: tu…). Mỗi con số kèm một so sánh đời thường, ví dụ "3.8m ≈ 승용차 1대", "0.04초 < 눈 깜빡임".
- Các cảnh cùng một pha bóng có cùng ô **Pha bóng** (VD `A`) và **dùng chung một đoạn video**; mỗi cảnh dừng ở một khoảnh khắc khác.
- **Lúc dừng và chỗ vẽ do AI xem ảnh tìm.** Nên chọn **Antigravity** ở **⚙️ Cài đặt → AI xem ảnh/video**. AI xem 6 khung hình của đoạn video, chọn khung đúng khoảnh khắc rồi chỉ chỗ khoanh, chỗ kẻ.
  - Tool tự làm sau bước tìm ảnh & video (và lúc xuất nếu còn thiếu). Bấm **🔍 AI đặt lại chỗ vẽ** để làm lại.
  - Ở bước **3. Ảnh & video**, bấm **✏️ Chỉnh chỗ vẽ trên khung dừng** để **kéo** chỗ vẽ cho đúng. Bỏ tích = không vẽ cái đó.
  - Tắt AI xem ảnh thì video vẫn dừng hình nhưng không có hình vẽ, cho tới khi bạn tự đặt.
- Hình vẽ do tool vẽ lên video thật (không nhờ AI tạo ảnh mới), nên video gốc giữ nguyên, không cần nhãn ảnh AI.

**💡 Gợi ý ý tưởng theo bố cục:** ở **💡 Gợi ý ý tưởng**, ô **🎨 Bố cục** chọn 🔍 Dừng hình phân tích / 🏟️ Sa bàn chiến thuật / 🗺️ Bản đồ hành trình
→ AI chỉ gợi ý đề tài hợp bố cục đó (1 pha bóng nổi tiếng có video / 1 chiến thuật / 1 hành trình nhiều nơi), thẻ ý tưởng có nhãn bố cục,
và video tạo từ ý tưởng (từng cái hay 🚀 hàng loạt) dùng luôn bố cục đó. Chọn bố cục riêng thì ô Kiểu ý tưởng không dùng.

### 🏟️ Bố cục Sa bàn chiến thuật
Chọn ở **🎨 Bố cục → 🏟️ Sa bàn chiến thuật**, **trước khi viết content**.
- Dùng để **giải thích chiến thuật, vai trò vị trí, luật** gắn với một trận đấu hoặc khoảnh khắc thật. VD: vì sao MLB cấm dàn lệch, Gegenpressing, bẫy việt vị.
- **Sân bóng chày** khi môn là Bóng chày, **sân bóng đá** với các môn khác. Dùng được ở mọi tab ngôn ngữ.
- Chấm cầu thủ (đội đỏ / xanh) có số áo hoặc vị trí, **đường chuyền, cú đánh, chạy chỗ, áp sát** vẽ dần, vùng tô màu, đường việt vị. Camera chuyển khung (toàn sân, nửa sân, vòng cấm, sân trong…).
- Các cảnh sa bàn **nối tiếp nhau**: cầu thủ giữ vị trí cuối của cảnh trước. Cảnh không có sa bàn là **ảnh / video thật toàn màn hình** (mở đầu, kết quả thật).
- **Content theo 5 nhịp:**
  1. khoảnh khắc thật mở đầu;
  2. đội hình bình thường;
  3. 3–5 bước chiến thuật;
  4. kết quả thật;
  5. **một câu gọi comment** (chọn một trong hai, hoặc "nếu bạn là HLV").
- Sửa sa bàn từng cảnh ở ô **Sa bàn (JSON)**. Gõ sai thì tool giữ bản cũ. Góc sa bàn có chữ nhỏ "図解 / Grafik / Diagram" (hình minh họa).

### 💥 Tool bị tắt đột ngột ("Press any key to continue")
Đôi khi một thư viện bên dưới (card đồ họa, FFmpeg, OpenCV…) làm Python sập mà không kịp báo lỗi. Giờ:
- `run.bat` **tự mở lại tool sau 5 giây** (không mở thêm tab mới; tab cũ tự kết nối lại). Video đang tự chạy sẽ chạy tiếp, bước bị ngắt làm lại.
  Sập 5 lần liên tiếp thì dừng để bạn xem.
- Mỗi lần sập, tool ghi lại lúc đó từng phần đang chạy dòng code nào vào `library\_crash\<giờ>.log` (giữ 10 lần gần nhất).
  Lần mở sau sẽ báo đường dẫn file. Bị lặp lại thì gửi file đó để sửa đúng chỗ.

### 🗂️ Mở nhiều video, mỗi video 1 tab
📋 Tổng quan → tích các video → bấm **🗂️ Mở mỗi video 1 tab**: mỗi video mở ở một tab mới (link `/?p=<mã video>`), xem lại cho nhanh.
Lần đầu trình duyệt có thể chặn (chỉ mở được 1 tab): bấm biểu tượng 🚫 ở cuối thanh địa chỉ → **Luôn cho phép cửa sổ bật lên** → bấm lại nút.
Tích hơn 15 video thì tool hỏi lại trước khi mở.

### 🇫🇷 🏴 Tab Pháp và tab Anh: bóng đá + boxing như tab Đức
Mỗi tab thêm 16 nút (nút cũ giữ nguyên):
- ⚽ **chỉ cầu thủ Pháp / Anh** · 🔥 hồi sinh · 👋 chia tay giải nghệ · 💴 lương, gia đình & chuyện đời · 👨‍👩‍👧 bố mẹ & vợ con ·
  💰 lương & tiền thưởng · 💸 tiêu phung phí chịu chơi · 🌍 cầu thủ thế giới.
- 🥊 **chỉ võ sĩ Pháp / Anh** và đủ các kiểu như trên · 🌍 Boxing thế giới.
- Nút "chỉ … Pháp / Anh" lọc bỏ cầu thủ / võ sĩ nước ngoài ("Anh" = Anh, Scotland, xứ Wales, Bắc Ireland; không gồm Cộng hòa Ireland).
- Viết content: luật bóng đá / boxing riêng cho tiếng Pháp và tiếng Anh (từ ngữ fan, nguồn tra L'Équipe / BBC Sport…, lương tuần kiểu Anh),
  nhịp giữ người xem, luật văn phong "người bản xứ viết" như tiếng Đức, và 10 kịch bản mẫu
  (🇫🇷 Fontaine, Mbappé, Zidane, Giroud, Cerdan · 🏴 chú chó Pickles 1966, Rashford, Southgate, Gerrard, Henry Cooper).

### 🇩🇪 🥊 Tab Đức: boxing có đủ các ngách như Nhật / Hàn
Thêm nút (nút 🥊 Boxen cũ giữ nguyên): **🥊 Boxing Đức: chỉ võ sĩ Đức** · **🔥 hồi sinh / tái xuất** · **👋 chia tay giải nghệ** ·
**💴 lương, gia đình & chuyện đời** · **👨‍👩‍👧 bố mẹ & vợ con** · **💰 tiền đấu & tiền thưởng** (Kampfbörse, hợp đồng RTL / ARD / ZDF, Universum / Sauerland) ·
**💸 tiêu phung phí chịu chơi** · **🌍 Boxing: thế giới** (Ali, Tyson, anh em Klitschko…).
- Nút "chỉ võ sĩ Đức": ý tưởng về võ sĩ nước ngoài bị lọc bỏ (anh em Klitschko quốc tịch Ukraine → dùng nút 🌍).
- Viết content: luật boxing riêng cho tiếng Đức (từ ngữ fan Đức, thời "Boxboom" thập niên 90, tra BoxRec / kicker),
  nhịp giữ người xem, kịch bản mẫu tiếng Đức (Henry Maske & "Time to Say Goodbye").
- Boxing (mọi nước) có thêm kiểu **🔥 Hồi sinh** và **👋 Chia tay giải nghệ**.

### ✍️ Viết content tiếng Đức (hay như tiếng Nhật / Hàn)
- **4 kịch bản mẫu tiếng Đức** (Klopp – chuyện ít ai biết · Klose – tuổi thơ & gia đình · Götze – hồi sinh · Müller – chia tay):
  AI học giọng văn tiếng Đức nói thật (câu ngắn, xưng du, con số, dí dỏm khô kiểu Đức) thay vì dịch từ mẫu tiếng Nhật.
  Mẫu này chỉ dùng cho video tiếng Đức; video Nhật / Hàn không đổi. Có thể sửa / xóa trong Cài đặt → Kịch bản mẫu.
- **Luật bóng đá riêng cho tiếng Đức**: từ ngữ fan Đức (Elfer, Ablöse, Meisterschale…), tra kicker / transfermarkt, tên CLB / sân,
  từ khóa tìm video kiểu Đức (thay luật cũ viết cho J-League / K-League).
- **Nhịp giữ người xem** cho video bóng đá tiếng Đức: 10 giây đầu, 7–8 giây có cái mới, móc thứ 2 ở giây 20–30.
- Bóng đá (mọi nước) có thêm kiểu **🔥 Hồi sinh** và **👋 Chia tay giải nghệ** như bóng chày; nút 🔥 / 👋 ở tab Đức tự viết đúng kiểu đó.
- Không gửi kịch bản mẫu kiểu ⚡ sự cố cho video kiểu khác nữa (kiểu này đã bỏ).

### 👀 Dấu "Đã xem lại" (video tự chạy xong, bạn xem lại trước khi đăng)
- Trang video (đã xuất) có nút **👀 Đánh dấu đã xem** → thành **👀 Đã xem ✓** (bấm lại để bỏ dấu).
  📋 Tổng quan: tích nhiều video → **👀 Đánh dấu đã xem** (các video chọn đều đã xem rồi → bấm lại để bỏ dấu).
- Danh sách bên trái: **🔵 chưa xem** (chữ đậm) · **👀 đã xem** · **⚠️ sửa sau khi xem**.
- 📋 Tổng quan: "Chờ đăng" tách thành **🔵 Chờ xem lại** và **👀 Đã xem, chờ đăng** (bấm để lọc).
- Đã xem rồi mà video bị **xuất lại / làm lại** (đổi ảnh, bố cục, sửa content, 🩺 sửa ảnh…) → dấu tự bỏ, hiện **⚠️ Đã sửa sau khi xem**
  để bạn không lỡ đăng bản chưa xem. Video đã tích 📤 Đã đăng tự tính là đã xem.

### 🖼️ Bài viết ảnh Facebook (1 ảnh có chữ to)
Ở chế độ **📘 Facebook**: 💡 Gợi ý ý tưởng → mỗi ý tưởng có nút **🖼️ Làm bài viết ảnh** (tích nhiều ý tưởng → **🖼️ Làm N bài viết ảnh**).
Tool tự làm (chạy nền, lần lượt từng bài):
1. **AI viết bài** (Claude / Antigravity như ô viết content, có tra web): **chữ in trên ảnh 2 dòng** (dòng 1 trắng, dòng 2 vàng to nhất – con số / câu chốt),
   **nội dung bài** 5–10 dòng ngắn, cuối bài có câu hỏi để người xem bình luận, **3–5 hashtag**, **bình luận đầu** (nguồn) để ghim.
2. **Tìm 8 ảnh** (Google / Yahoo / Naver / ảnh báo / Wikipedia như video), AI xem ảnh chọn ảnh rõ mặt, dừng tay lướt nhất.
3. **In chữ to lên ảnh** → ảnh dọc **4:5 (1080×1350)** – khung Facebook hiện to nhất trên điện thoại. Nền tối dần ở dưới cho chữ nổi.

Nút **🖼️ Bài viết ảnh** trên thanh trên cùng (chỉ hiện ở chế độ 📘 Facebook) mở màn duyệt: bấm ảnh nhỏ để **đổi ảnh**, **🔎 Tìm ảnh khác**
(gõ từ khóa), **⬆️ Ảnh của bạn**, sửa chữ trên ảnh → **🖼️ Cập nhật chữ trên ảnh**, sửa nội dung / hashtag / bình luận đầu (tự lưu),
**📋 Copy nội dung** (nội dung + hashtag), **📋 Copy bình luận**, **⬇️ Tải ảnh**, tích **Đã đăng** (lọc Chưa đăng / Đã đăng), **✍️ Viết lại**.
Ý tưởng đã làm bài viết rồi thì không làm lại. Lưu ở thư mục `fb_posts/` (không đụng video). Chữ đẹp cần font của install.bat
(Noto Sans CJK – Nhật/Hàn, Montserrat – Anh/Pháp/Đức). Lưu ý: ảnh báo / ảnh thi đấu có thể bị Facebook hạn chế vì bản quyền –
ưu tiên ảnh Wikipedia hoặc ⬆️ ảnh của bạn khi cần.

### 🥋 RIZIN: võ tổng hợp MMA Nhật (tab Nhật / Hàn – nút riêng, không gộp vào boxing)
Nút **🥋 RIZIN: võ tổng hợp MMA Nhật** trong Gợi ý ý tưởng: chuyện võ sĩ RIZIN (Nhật là chính, có cả võ sĩ nước ngoài đánh ở RIZIN; tab Hàn
thêm võ sĩ Hàn): tiền đấu & tiền thưởng, tuổi thơ, gia đình, thời vô danh, võ sĩ kiêm YouTuber, đổi môn sang MMA, sang UFC, giải nghệ… –
không có chuyện sự cố trên sàn. Video dùng chung khung 🥊 Boxing (nhạc, màu, bố cục) nhưng bước viết content dùng **thuật ngữ MMA**
(một / khóa siết, TKO, xử điểm, hạng cân RIZIN; gọi "ファイター", không dùng 4 tổ chức boxing / BoxRec), hashtag **#格闘技 #RIZIN**
(Hàn: #격투기 #RIZIN), tìm ảnh "tên + RIZIN". Các nút 🥊 Boxing cũ không đổi.
Muốn **chỉ chuyện lương / tiền thưởng / gia đình** của võ sĩ RIZIN: bấm nút 🥋 RIZIN rồi chọn ô **Kiểu ý tưởng** = 💴 lương, gia đình & chuyện đời /
👨‍👩‍👧 chỉ gia đình / 💰 chỉ lương & tiền thưởng / 💸 chịu chơi – luật RIZIN chỉ quyết định NGƯỜI (võ sĩ RIZIN), kiểu chuyện theo ô bạn chọn.

### ➕ Gợi ý ý tưởng: đủ số bạn chọn, báo rõ vì sao ra ít
Bấm ✨ Gợi ý ngay (hoặc 🔎 tìm theo yêu cầu) với 10 ý tưởng: tool xin AI dư (14), lọc trùng video đã làm / ý tưởng đã gợi ý, sai quốc tịch,
sai kiểu chuyện. **Còn thiếu thì tự hỏi bù** (tối đa 3 lượt, chỉ xin phần còn thiếu và dặn AI không lặp lại ý tưởng đã có).
**AI tra web quá 10 phút** thì lượt đó bị bỏ nhưng tool **không cắt còn 5 ý tưởng** như trước nữa, mà hỏi tiếp lượt nhỏ cho tới khi đủ
(dừng hỏi bù sau 20 phút, giữ các ý tưởng đã có). Ra ít hơn số đã chọn (hoặc có lượt quá giờ) thì trên danh sách có **dòng ℹ️** ghi:
có bao nhiêu / bao nhiêu, quá giờ mấy lần, đã hỏi mấy lượt, AI đưa bao nhiêu và bỏ bao nhiêu vì sao. Bị bỏ nhiều vì trùng = ngách đó đã gợi ý /
làm nhiều → đổi Kiểu ý tưởng, gõ tên nhân vật ở ô yêu cầu, hoặc chọn ngách gần đó. (Lượt hỏi bù tốn thêm lượt Claude.)

### 🔥 Lĩnh vực đang hot (VD "Bóng chày đang hot", "Sumo đang hot")
Ở màn **💡 Gợi ý ý tưởng**, khung **🔥 Lĩnh vực đang hot** có 1 nút cho mỗi lĩnh vực (bóng chày, sumo, golf, tỷ phú, đời sống Showa…).
Bấm 1 nút → Claude đọc tin 7 ngày qua (Yahoo!ニュース / báo thể thao Nhật, Naver / báo Hàn), xu hướng Google / X / YouTube và lịch
sự kiện 2 tuần tới (VD tháng 12: mùa gia hạn hợp đồng 契約更改), rồi cho biết:
- **Lĩnh vực đó đang hot chuyện gì** (4–6 chủ đề, có ngày và link nguồn để bạn bấm kiểm tra);
- **Nên làm video gì**: mỗi ý tưởng gắn với 1 chủ đề hot (📌), có hạn nên đăng (⏰ "trong 3 ngày" / "trong tuần này"),
  kiểu kể (chuyện ít ai biết / lương & gia đình / so sánh với chuyện xưa / "vì sao?") – tránh kiểu tóm tắt tin chóng cũ.
Bấm **🎬 Làm video này** → form tạo video chọn sẵn đúng lĩnh vực và kiểu video. Dùng chung ô Nước / ngôn ngữ, Khán giả, Số ý tưởng.

### 📅 Dịp sắp tới & 🎂 ngày này năm xưa (làm video trước, đăng đúng lúc)
Ở màn **💡 Gợi ý ý tưởng**, khung **📅 Dịp sắp tới & 🎂 ngày này năm xưa**: chọn lĩnh vực → tool hiện ngay các dịp **đang diễn ra /
sắp tới trong 30 ngày** của lĩnh vực và nước đang chọn (VD bóng chày Nhật tháng 12: đàm phán lương 契約更改, FA, posting sang MLB,
tổng kết năm; sumo: ngày công bố bảng xếp hạng và 6 giải; K-pop: MAMA, đại nhạc hội cuối năm; bóng đá Anh: Boxing Day…).
- **💡 Gợi ý ý tưởng cho dịp này**: Claude kiểm tra ngày chính xác năm nay rồi đưa ý tưởng bám vào đúng dịp đó.
- **🎂 Ý tưởng cho mọi dịp sắp tới + ngày này năm xưa**: thêm cả các **ngày kỷ niệm** trong 10 ngày tới (sinh nhật, giải nghệ, kỷ lục,
  chức vô địch… ưu tiên tròn 10 / 20 / 25 / 30 / 40 / 50 năm).
- Mỗi ý tưởng có nhãn **📅 đăng dd/mm (còn N ngày)** = ngày đăng dễ nổi nhất → làm video trước vài ngày.
- 🌅 Ý tưởng mỗi ngày: tích **Kèm 📅 dịp sắp tới & 🎂 ngày này năm xưa** → mỗi sáng có thêm 1 nhóm ý tưởng theo lịch cho từng
  lĩnh vực đã lưu (tối đa 3; ngách lưu từ nút môn mới có lĩnh vực).
Ngày trong lịch là ngày gần đúng hằng năm – lịch nằm ở `app/calendar_events.py`, thêm / sửa dịp ở đó.

### ⚡ Tin nóng giữa ngày (tự làm video khi nhiều báo cùng đưa 1 tin)
Trong khung **📰 Tự làm video từ báo mỗi sáng** → phần **⚡ Tin nóng giữa ngày**: bật, chọn quét mỗi 1 / 2 / 3 tiếng, khung giờ,
tối đa bao nhiêu video / ngày, và bao nhiêu báo cùng đưa thì tính là nóng (mặc định 3).
- Mỗi lượt quét đọc **tiêu đề báo** (Google News) của các lĩnh vực đã thêm ở trên – không tốn lượt Claude.
- Tin được nhiều báo khác nhau cùng đưa trong vài giờ qua (có từ như 速報 / 移籍 / 引退 / 年俸 / record… được cộng điểm) →
  Claude mở bài gốc, kiểm tra, bỏ qua tin không đáng làm (chỉ kết quả trận, tai nạn, chính trị, tin đồn) → tự tạo video theo đúng
  bài đó với cài đặt của lĩnh vực (mẫu kênh, ⏱️ thời lượng, tỉ lệ ảnh/video, chạy thẳng / dừng ở duyệt).
- Tin đã làm thì không làm lại; bài đã làm cũng được ghi vào autopilot buổi sáng để sáng hôm sau không làm lại.
- Bỏ tích **⚡** ở lĩnh vực nào thì lĩnh vực đó không quét tin nóng. **⚡ Quét ngay** để thử ngay không cần chờ.
- ⏹ Dừng hẳn tất cả cũng dừng luôn lượt quét đang chạy.

### 📰 Tab Tin tức (nút **📰 Tin tức** trên thanh trên cùng)
Mọi thứ về tin tức nằm chung 1 chỗ:
- **Tab nước** 🇯🇵 Nhật · 🇰🇷 Hàn · 🇩🇪 Đức (và Mỹ / Anh / Pháp) → chọn **Trong vòng** (⚡ 3 giờ / ⚡ 6 giờ / 24 giờ / 3 ngày) +
  **Lĩnh vực** → **🔎 Quét tin nóng** (1–2 phút). Mỗi tin có tiêu đề tiếng Việt, tóm tắt, giờ đăng, báo, 🔥 độ hot, link bài.
  Kết quả quét được nhớ riêng cho từng nước; quét đã hơn 1 giờ thì nhắc quét lại.
- **🎬 Làm video** ở từng tin, hoặc tích nhiều tin → chọn thời lượng, 🤖 dừng ở duyệt / 🚀 chạy thẳng, mẫu kênh → **🚀 Làm các tin
  đã chọn**. Mỗi tin 1 video thể loại Tin tức, viết theo đúng bài báo; tin đã làm hiện ✅ và ⚡ tin nóng tự động không làm lại.
- **🎬 Video tin tức của bạn**: danh sách video tin tức (lọc theo nước đang chọn), trạng thái, viết cách đây bao lâu,
  nhãn ⏰ Tin đã cũ / ⚠️ Tin có diễn biến mới / ✅ Tin vẫn đúng / ✍️ Đã viết lại. Bấm vào để mở video.
- Bên dưới là **📰 Tự làm video từ báo mỗi sáng** và **⚡ Tin nóng giữa ngày** (đã chuyển từ trang 💡 Gợi ý ý tưởng sang đây).

### 📰 Tin thời sự luôn mới (🇯🇵 🇰🇷 🇩🇪)
Tin nóng thời sự (động đất, bão, sự cố, chính sách, kinh tế, xã hội…) cũ đi rất nhanh, nên tool có 3 lớp:
- **⚡ Khung 3 giờ / 6 giờ**: ô thời gian ở 📰 Tin tức có thêm ⚡ 3 giờ và ⚡ 6 giờ. Claude chỉ lấy bài trong khung đó, ghi rõ
  giờ đăng, ưu tiên diễn biến mới nhất.
- **🔄 Kiểm tra tin mới trước khi đọc giọng**: video thể loại tin tức mà content viết đã hơn 20 phút (cài `news_fresh_min` trong
  settings.json) thì trước bước giọng đọc, Claude kiểm tra lại xem tin có diễn biến mới không:
  - Không đổi → chạy tiếp bình thường.
  - Có diễn biến mới: chế độ 🤖 dừng ở duyệt → video quay lại bước duyệt với cảnh báo ⚠️ và link nguồn; chế độ chạy thẳng /
    chỉ đọc giọng → tự viết lại content theo tin mới (1 lần) rồi chạy tiếp.
  - Ở trang video có khung 📰 cho biết content viết lúc nào, đã bao lâu (quá 12 giờ hiện ⏰ Tin đã cũ), nút **🔄 Kiểm tra tin mới**
    và **✍️ Viết lại theo tin mới**.
- **📰 Thời sự ở ⚡ Tin nóng / 📰 Tự làm video từ báo**: ô lĩnh vực có thêm **📰 Thời sự (tin nóng mọi chủ đề)**. Thêm 1 dòng cho
  mỗi nước (Nhật / Hàn / Đức), tích ⚡ → tool đọc **tin chính** của Google News nước đó, tin được ≥ số báo đã cài cùng đưa
  thì Claude kiểm tra, viết trung lập (chính trị không đứng về phe nào) và làm video thể loại tin tức với khung 6 giờ.
  Nên chọn chế độ **🤖 dừng ở duyệt** để xem lại trước khi đăng.

### 🌡️ Chấm độ hot cho ý tưởng
Ở mọi danh sách ý tưởng (gợi ý, lĩnh vực đang hot, dịp sắp tới, bài báo, chuyện đời) có nút **🌡️ Chấm độ hot** cạnh 🚀 Làm các video
đã chọn. Mỗi ý tưởng (theo nhân vật / chủ đề chính) được đo, không tốn lượt Claude, khoảng 10–30 giây:
- 📰 bao nhiêu bài / bao nhiêu báo nhắc tới trong **48 giờ** qua · 📈 có trong **Google Trends** của nước đó không ·
  ▶️ tuần này **YouTube** đã có bao nhiêu video về nó.
- Điểm 0–100 và nhãn: **🔥 đang lên**, 🌤️ có tin, ♻️ không có tin mới (nội dung lâu dài – vẫn làm được),
  **🧊 nhiều kênh đã làm tuần này** (khó nổi), **✨ ít kênh làm – nên làm ngay**.
- Danh sách tự xếp ý tưởng hot nhất lên đầu. Kết quả nhớ 2 tiếng (bấm lại không phải đo lại).

### 🏆 Top / Xếp hạng
Chọn thể loại Top, chọn Top 3 / 5 / 7 / 10. AI đếm ngược từ hạng cuối lên hạng 1, có số liệu cho từng hạng,
và giữ lại hạng 1 tới cuối video.

### 📋 Điểm tin
Ở thể loại Tin tức, chọn **Số tin trong 1 video: 3 hoặc 5**. Sau khi quét tin, bấm chọn nhiều tin (hoặc để trống → AI tự chọn).
Video có lời mở đầu, câu chuyển tin ("Tiếp theo là…", "Cuối cùng là…"), mỗi tin 2–3 cảnh.

### 🎨 Bố cục chuyển động theo thể loại
| Thể loại | Bố cục |
|---|---|
| ⚾ Thể thao | Bố cục gốc giống video mẫu (nền trắng, sub đen trên/dưới khung) |
| 📰 Tin tức | Nền navy, dải đỏ NEWS · quốc gia · ngày trượt vào, nhãn 速報 nhấp nháy, ô tiêu đề trắng, nguồn ở góc ảnh, phụ đề trong hộp trắng bật ra |
| 🏆 Top | Nền đen, tiêu đề TOP vàng, chữ "第N位" nảy ra giữa khung rồi thành huy hiệu vàng/bạc/đồng, dải tên vàng trượt vào, hạng 1 chớp vàng |
| 👤 Tiểu sử | Nền kem, ảnh viền trắng rơi nhẹ vào khung, năm chạy số, chương hiện từng chữ |
| 💡 Chủ đề chung | Câu hỏi có vệt bút dạ vàng quét, phụ đề trong hộp tối bật ra |

Chữ trên màn hình (tiêu đề tin, tên từng hạng, năm, chương…) do Claude viết, sửa được ở khung **🖥️ Chữ trên màn hình**
và ô nhãn của từng cảnh. Ô **🎨 Bố cục** ở bước Content cho phép đổi bố cục bằng tay. Mọi chữ đều nằm ngoài vùng bị
nút TikTok che.

### 🌐 Làm 1 lần ra 2 bản Nhật + Hàn
Mở một video đã có content, bấm **🌐 Tạo bản Tiếng Hàn** (hoặc Tiếng Nhật) ở góc trên.
Tool tạo video mới **dùng lại y nguyên ảnh/video** (không tốn thêm dung lượng), Claude viết lại content cho khán giả
nước kia (không dịch máy móc), giữ đúng số cảnh. Bạn chỉ cần duyệt → đọc giọng (giọng mẫu tiếng nước đó) → xuất video.

### 🔀 Biến thể: 1 câu chuyện → nhiều video cho nhiều kênh
Mở một video đã có content, bấm **🔀 Tạo biến thể** (dưới tiêu đề) → chọn số bản (2–5), cách kể (bỏ trống = tool tự chọn cách
chưa dùng) và việc làm sau khi tạo (chỉ viết content / content + giọng / 📝 bước 1, 2, 5 / tự chạy / chạy thẳng ra video).
- Mỗi bản là 1 video mới cùng câu chuyện, dữ kiện, giọng, bố cục với bản gốc, nhưng được giao **1 cách kể riêng**: 🔢 mở bằng con số,
  💬 mở bằng câu nói thật, ⏪ kể ngược (kết cục trước), 👨‍👩‍👧 qua góc nhìn người thân, ❓ đố người xem rồi trả lời, 📅 theo từng mốc thời gian.
  AI thấy content các bản khác → phải khác câu mở đầu, thứ tự kể, câu kết.
- **Ảnh / video:** mỗi bản tự tìm, bỏ ảnh / video các bản cùng nhóm đã dùng (cùng link hoặc cùng tấm ảnh).
- **Title, hashtag, chữ ảnh bìa:** viết riêng, không trùng các bản khác.
- Dưới tiêu đề mỗi bản ghi “🔀 Bản 2 · cùng câu chuyện: Bản gốc · Bản 1 …”, bấm để mở bản khác.
- Nên đăng mỗi bản ở 1 kênh khác nhau (cùng 1 kênh nhiều bản của 1 chuyện dễ bị coi là nội dung lặp lại).
- **Làm hàng loạt:**
  - 📋 Tổng quan: tích nhiều video → chọn số bản (1–5) + việc làm sau khi tạo → **🔀 Tạo biến thể**.
  - 💡 Gợi ý ý tưởng: ở thanh “🚀 Làm các video đã chọn”, chọn **🔀 +1 / +2 / +3 biến thể / video**. Bản thêm chạy cùng chế độ,
    không mở tab.
- **Đánh dấu:** ở danh sách bên trái và bảng 📋 Tổng quan, bản thêm có nhãn tím **🔀 Biến thể 1, 2…** (di chuột xem cách kể),
  video gốc có nhãn **🔀 Gốc**.


Bấm đúp **`run.bat`**, trình duyệt sẽ tự mở trang `http://127.0.0.1:7860`.

### Bước 1 – Content
- Ở cột trái, chọn **Ngôn ngữ video**, **Thể loại**, nhập **Title** (nếu có) và/hoặc **Chủ đề**, chọn **thời lượng** và **tỉ lệ ảnh/video**
  (kéo thanh trượt, mặc định 70% ảnh / 30% video; tool nhớ lựa chọn lần trước), rồi bấm **Tạo & viết content**.
- Claude sẽ tra cứu web và viết kịch bản tiếng Nhật, chia sẵn từng cảnh.
- **Tin tức**: chọn **quốc gia** (hoặc 🌍 Thế giới, hoặc tự nhập tên nước), **trong vòng** (24 giờ / 3 ngày / 1 tuần / 1 tháng)
  và **lĩnh vực**. Bấm **🔎 Quét tin mới nhất** để Claude đọc báo (cả báo tiếng địa phương lẫn Nhật/Anh) và đưa ra 8 tin nóng
  kèm tóm tắt tiếng Việt → bấm chọn 1 tin. Hoặc để trống chủ đề, AI tự chọn tin nóng nhất.
  Sau khi viết, mục **📎 Nguồn tin** hiện các bài báo AI đã dùng để bạn bấm vào kiểm tra.
  Ảnh/video cho tin tức được ưu tiên tìm loại **mới đăng gần đây**.
- Bạn sửa trực tiếp nội dung:
  - **Ô Sub**: mỗi dòng là một lần hiện chữ, dấu `/` là xuống dòng.
    Lần hiện thứ 1, 3, 5… nằm *trên* khung, lần 2, 4, 6… hiện thêm *dưới* khung (giống video mẫu).
  - **Câu để đọc**: câu OmniVoice sẽ đọc. Tên người và số nên viết bằng hiragana để đọc chuẩn.
  - Bấm nhãn **🖼 Ảnh / 🎞 Video** để đổi loại cảnh. Kéo thanh **Mục tiêu** để đổi tỉ lệ ảnh/video, tool tự chia lại ngay.
  - Nếu chưa ưng, nhập góp ý (tiếng Việt cũng được) rồi bấm **Viết lại theo góp ý**.
- Bấm **✅ Duyệt content**.

### Bước 2 – Giọng đọc
- **Giọng mẫu**: upload file giọng 3–10 giây, **cùng ngôn ngữ với video** (rõ, không có nhạc). Giọng được lưu lại để dùng cho các video sau.
- **Mô tả giọng**: chọn giới tính, độ tuổi, cao độ.
- **Ủy quyền cho tool**: AI tự chọn giọng hợp với chủ đề.
- Bấm **🎙️ Đọc toàn bộ**, nghe thử từng cảnh, cảnh nào chưa hay thì bấm **Đọc lại**.
- **⏱️ Luật phụ khi tự chạy**: đọc giọng xong, quy về tốc độ 1x mà tổng **dưới 55 giây** → tool **tự viết thêm 1 lần**: AI chèn
  vài cảnh mới vào giữa (tra cứu thêm chi tiết thật, kiểm tra sự thật như bình thường), câu mở đầu / câu kết / các cảnh cũ giữ
  nguyên nên chỉ phải đọc giọng cảnh mới. Ở chế độ 🤖 dừng ở duyệt thì chờ bạn duyệt lại phần viết thêm. Tắt: `"tts_extend": false`.
  Viết thêm rồi mà **vẫn dưới 55 giây** → tool **bỏ video đó** (không tìm ảnh,
  không xuất video), ở 📋 Tổng quan hiện ❌ "⏹ Bỏ video: …giọng đọc ở tốc độ 1x chỉ được …s". Đọc ở 1.1x thì tính quy đổi
  (VD 48s ở 1.1x = 52,8s ở 1x → bỏ). Chỉ áp cho video đặt thời lượng từ 55 giây trở lên (video 30–45 giây không tính).
  Muốn làm tiếp: sửa content rồi đọc lại giọng, hoặc bấm ↻ Chạy lại cái lỗi. Đổi mức trong `settings.json`: `"tts_min_sec": 55` (0 = tắt luật).

### Bước 3 – Ảnh & video
- Bấm **🔎 Tự tìm…**. Tool sẽ:
  - Tìm ảnh **miễn phí, không cần key**, tự chọn nguồn theo ngôn ngữ: video tiếng Nhật → **ảnh báo Nhật (Yahoo!ニュース)**
    + Yahoo! JAPAN + Bing + DuckDuckGo; video tiếng Hàn → **ảnh báo Hàn (Naver News)** + **Naver** + Bing + DuckDuckGo. **Chỉ lấy ảnh 16:9**, hiện nguyên vẹn,
    không cắt, không làm mờ. **Cứ ~3 giây đổi ảnh một lần** (mỗi cảnh dùng nhiều ảnh khác nhau, không lặp ảnh).
  - Nếu vẫn thiếu ảnh 16:9, tool tự chụp **khung hình nét nhất** từ video YouTube liên quan (luôn đúng 16:9).
  - Tìm video trên YouTube (**ưu tiên kênh chính thức**: パ・リーグTV, NPB, 日本相撲協会, Jリーグ, KBO, SPOTV…;
    video tiếng Hàn tìm thêm **Naver TV** – nơi có clip KBO), tải về, tự chấm điểm **chuyển động + tiếng khán giả + độ nét**,
    nhờ Claude xem các đoạn tốt nhất rồi chọn đoạn **hợp với câu đang đọc**.
- Click ảnh ứng viên để thêm hoặc bỏ. Với video, click khung hình để đổi sang đoạn khác.
- Có thể **dán link** YouTube / TikTok / X / Facebook / Instagram, hoặc **tải ảnh/video của bạn lên**.
- **✂️ Cắt ảnh**: rê chuột lên ảnh → bấm ✂️ → kéo khung chọn vùng giữ lại (bỏ chữ, logo, watermark).
  Khung mặc định khóa đúng tỉ lệ khung video nên không bị viền trắng; ảnh gốc được giữ, bấm "Về ảnh gốc" để hoàn tác.
- **✂️ Cắt khung video**: rê chuột lên đoạn video → bấm ✂️ → kéo khung chọn vùng giữ lại (bỏ logo kênh, chữ, viền đen,
  khán giả hai bên…). Lúc xuất video, tool cắt đúng vùng đó rồi phóng kín khung hình. Áp dụng cho mọi đoạn của cùng video
  trong cảnh; file video gốc không bị sửa, bấm "Bỏ cắt" để dùng lại cả khung.

### Bước 4 – Xuất video
- **Nhạc nền**: mặc định **🎵 Tự chọn theo thể loại**. Tool có sẵn 20 bài **do tool tự soạn bằng code, không bản quyền**
  (2 bài mỗi thể loại + 2 bài Sumo + 2 bài Bóng đá: Bóng đá – Sân vận động/Hào hùng, Thể thao – Sôi động/Kịch tính, Sumo – Trống Taiko/Truyền thống, Tin tức – Bản tin/Trầm tĩnh, Top – Đếm ngược/Vui nhộn,
  Tiểu sử – Cảm động/Truyền cảm hứng, Chủ đề chung – Lo-fi/Tò mò), dùng chung cho video tiếng Nhật và tiếng Hàn.
  Lần đầu mở tool, nhạc được soạn tự động trong ~2 phút. Muốn soạn lại: `python -m app.bgm_gen --force`.
- Bạn vẫn có thể chọn bài khác hoặc upload nhạc của bạn (được lưu lại để dùng cho video sau), chỉnh âm lượng,
  rồi bấm **🎬 Xuất video**.
- Video nằm ở `projects\<mã video>\render\<title>.mp4`, hoặc tải trực tiếp trên trang.
- Trình duyệt báo **"Tổ chức của bạn đã chặn tệp này vì tệp này không đáp ứng một chính sách về bảo mật"** = trình duyệt do
  công ty / trường quản lý đang chặn tải file (không phải lỗi tool). Bấm **📂 Mở thư mục chứa video** (mở File Explorer, chọn sẵn
  file video) rồi kéo thả lên TikTok; hoặc **📋 Copy đường dẫn**. Hoặc dùng trình duyệt cá nhân không bị quản lý.

### Bước 5 – Đăng TikTok
- Bấm **✨ Tạo title & hashtag**. Claude đọc content của video rồi đưa ra **5 title** (mỗi cái một kiểu: câu hỏi, con số,
  sự thật bất ngờ…, có dịch tiếng Việt) và **đúng 5 hashtag** (TikTok giới hạn 5), mỗi tag một vai trò để TikTok biết đưa video tới ai:
  ① môn / thể loại (#プロ野球) · ② giải / đội / chủ đề (#読売ジャイアンツ) · ③ nhân vật chính (#増田陸) ·
  ④ kiểu video (#野球雑学, #プロ野球の年俸) · ⑤ nhóm fan (#野球好きと繋がりたい; khán giả 35+ thì tag hoài niệm #昭和プロ野球).
  **Môn thể thao thì 2 tag đầu cố định**: ① tên môn, ② môn đó bản chuyên nghiệp (không phải tên giải), 3 tag còn lại AI tự chọn
  cho hợp video (tên giải như Jリーグ / NBA / MLB nếu cần thì nằm trong 3 tag này). VD: `#野球 #プロ野球`, `#サッカー #プロサッカー`,
  `#バスケ #プロバスケ`, `#相撲 #大相撲` (大相撲 = sumo chuyên nghiệp), `#ボクシング #プロボクシング`, `#競馬 #中央競馬`,
  `#eスポーツ #プロゲーマー`; tiếng Hàn `#야구 #프로야구`, `#축구 #프로축구`, `#농구 #프로농구`, `#복싱 #프로복싱`, `#스모 #프로스모`…
  Danh sách nằm ở `FIXED_TAGS` trong `app/script_gen.py`.
  Chỉ dùng tag có thật, người ta hay tìm, đúng nội dung video; không dùng tag đại trà #おすすめ #fyp (không cho TikTok biết
  video nói về gì nên phân phối lung tung). Title cũng tự chứa tên nhân vật + từ khóa để người tìm trên TikTok thấy video.
  **Hướng viral (mọi video)**: 3 tag tự do được chọn để lan tỏa tối đa mà vẫn đúng nội dung — tên nhân vật viết theo cách
  được tìm nhiều nhất (#大谷翔平), 1 tag cảm xúc/kiểu video đang có nhiều lượt xem hợp với video (#衝撃 #神回 #感動 #泣ける話
  #雑学 / #레전드 #소름 #감동실화), 1 tag chủ đề đang hot tuần này có liên quan (#WBC #日本シリーズ…; Claude tra web 1–2 lần
  để biết tag nào đang lên, không có thì dùng tag nhóm fan). Title đặt con số / điều bất ngờ trong 15 chữ đầu và bỏ lửng.
- Bấm chọn title, bấm hashtag để bật/tắt, thêm hashtag của bạn (quá 5 cái tool sẽ nhắc), rồi bấm **📋 Copy tất cả** để dán vào TikTok.

### 👥 Khán giả 35+ (chọn khi tạo video, hoặc đổi ở phần thông tin video)
- **Đề tài & góc nhìn**: ưu tiên nhân vật / sự kiện / sản phẩm thời 1980–2000 (Showa cuối – Heisei; Hàn 80–2000),
  chuyện mới thì so với huyền thoại ngày xưa; cảm xúc "hoài niệm, sức nặng cuộc đời"; 1–2 câu gợi ký ức
  ("あの頃、テレビで見た…"). Không tiếng lóng, giọng kể chín chắn như phim tài liệu.
- **Giọng đọc** tự chọn trung niên, trầm; **tốc độ 0.94** (không tự chỉnh 1.1→1.0, tích ⚡ nếu muốn) và mỗi cảnh ít chữ hơn → chữ hiện lâu hơn một chút.
- **Nhạc nền** piano / hoài niệm thay cho EDM, nhạc sôi động (lịch sử, sumo, đua ngựa vẫn giữ nhạc riêng).
- **Tiêu đề & hashtag** kiểu #昭和 #平成 #懐かしい #あの頃 / #그시절 #추억 #레전드. **Gợi ý ý tưởng** có chọn khán giả 35+.
- **Bước TikTok** có thêm: **bình luận ghim** (câu hỏi gợi ký ức: "1995年、あなたは何歳でしたか？"), **chữ ảnh bìa**
  (to, ngắn: "1995年 / あの背中") và **giờ đăng gợi ý** (35+: 21–23h, 12–13h, 7–8h30; cuối tuần 9–11h).

### 🎯 Giây đầu tiên & kéo đúng khán giả 35+ (từ số liệu TikTok: người xem rời đi nhiều nhất ở 0:01, 72% dưới 35 tuổi)
- **Cảnh đầu luôn là ẢNH** (mọi thể loại), không còn ưu tiên video. Clip trận đấu hiện đại ở giây đầu làm TikTok xếp video
  vào nhóm "highlight bóng chày" (người trẻ, cả fan Mỹ Latinh).
- Bố cục bóng chày/thể thao: cảnh đầu là **1 ảnh đứng yên của đúng thời đó** + **nhãn năm to màu đỏ** ở góc trên trái (mặc định tắt)
  (VD "1985年 阪神"), hiện suốt cảnh đầu. Claude tự ghi nhãn (35+: luôn có; chuyện bây giờ thì lấy năm của chuyện xưa liên
  quan, VD 1985 Hanshin vô địch); sửa ở ô **Nhãn năm (cảnh đầu)** của cảnh 1. Câu sub đầu phải tự đứng được, không cắt đôi câu hook.
- **Hashtag 35+**: bỏ `#おすすめ #fyp` (kéo video vào luồng đại trà toàn người trẻ), thay bằng tag thời đó
  (bóng chày: `#昭和プロ野球 #平成プロ野球 #懐かしの名選手 #プロ野球OB`).
- **Khán giả mặc định = 35+** (⚙️ Cài đặt → Khán giả mặc định): form tạo video và gợi ý ý tưởng chọn sẵn 35+.

### 🤼 Sumo cho khán giả 35+ (fan truyền thống, quen xem NHK) – 7 kiểu video
Chọn Lĩnh vực **Sumo** → ô **Kiểu video** (hoặc để 🤖 Tự động: tool đoán theo title). Giọng kể điềm đạm kiểu NHK, câu
「です・ます」, thuật ngữ sumo có giải thích ngắn, tôn trọng đô vật, không tin đồn bê bối.
| Kiểu | Ví dụ | Cách kể |
|---|---|---|
| 💴 **Tiền & hậu trường** (video đã chạy tốt) | 懸賞1本7万円。だが勝ち力士が土俵で受け取る現金は1万円だけ | cảnh quen thuộc trên TV → con số bề ngoài vs con số thật → kỷ lục → "その中身が実は変わっていた" → chia từng khoản → thay đổi gần đây + lý do theo báo → 1 ý nghĩa nghi lễ nhỏ → kỷ lục hiện tại → thay đổi sắp tới → nói lại cảnh quen thuộc với nghĩa mới. Câu ngắn thể thường (だ). Gợi ý ý tưởng: ≥ 3/10 kiểu này (懸賞金, lương đô vật, tiền thưởng vô địch, 三賞, 年寄株, giá 化粧まわし / dây 綱…) |
| ⏳ **Xưa & nay** (mới) | 昭和50年の懸賞1本は1万5千円。今は7万円 / 千代の富士の月給、今の横綱と比べたら | con số thời Shōwa vs bây giờ (懸賞, lương yokozuna, tiền thưởng vô địch, giá vé, cân nặng) → cảnh quen thuộc ngày xưa → so với vật giá thời đó → thay đổi khi nào, vì sao → con số mới nhất → điều không đổi → câu kết nối xưa–nay. Câu ngắn thể thường như kiểu 💴. Title có 昭和/当時 + 今 là tool tự nhận kiểu này |
| 📺 Hoài niệm trận hay thời Shōwa | 昭和の大相撲、日本中が熱狂した名勝負5選 | 1 thời kỳ (栃若・柏鵬・千代の富士・若貴) hoặc 3–5 trận: năm, giải, 2 đô vật, kỹ thuật thắng, tiếng vang lúc đó; 1–2 câu gợi ký ức; ảnh đen trắng thời đó |
| 🎞 Chuyện đời đô vật (kiểu 朝ドラ) | 貧しい少年が横綱になるまで / 日本語ゼロで来日したウクライナの少年が大関になるまで | xuất thân → khổ luyện → thăng hạng → chấn thương → khoảnh khắc đẹp nhất → sau giải nghệ (親方, quán ちゃんこ). Có cả **đô vật nước ngoài** (Mông Cổ, Georgia, Ukraine, Bulgaria, Hawaii): sang Nhật không biết tiếng, gửi tiền về nhà, nhập quốc tịch làm 親方 |
| ⚖ **Trọng tài & 物言い** (mới) | 行司が差し違えると、なぜ進退伺を出すのか / 物言いの5分間、土俵下で何が話されているのか | khoảnh khắc căng nhất (軍配 → tay giơ lên dưới võ đài) → diễn biến → giải thích cơ chế (審判 ngồi đâu, quyết thế nào) → kết quả → câu hỏi "bạn sẽ xử ai thắng?". Kịch tính nhưng điềm tĩnh, không trách ai; chủ yếu ảnh vì video sumo hay bị gỡ |
| ⛩ Ý nghĩa nghi lễ | なぜ力士は塩をまくのでしょうか？ | mỗi video 1 câu hỏi → trả lời ngắn ngay cảnh 2 → nguồn gốc → cách làm → 1 điều thú vị → nhắc lại câu trả lời |
| 🍲 Chanko nabe nấu tại nhà | 相撲部屋のちゃんこ鍋、家で作れる簡単レシピ | nguồn gốc ngắn → nguyên liệu (2–3 người) → 3–4 bước → mẹo + món kết (udon / cháo); **không nói quá** về sức khỏe (không "sống lâu", "chữa bệnh", "giảm cân") |
Gợi ý ý tưởng có preset **🤼 Sumo 35+**, **⏳ Sumo: xưa & nay**, **⚖ Sumo: trọng tài & 物言い**, **🎞 Sumo: đô vật nước ngoài**: ý tưởng chia theo các kiểu, bấm "Làm video này" là tự chọn đúng kiểu.
**Lịch 6 giải** (初場所 1, 春場所 3, 夏場所 5, 名古屋場所 7, 秋場所 9, 九州場所 11): khi gợi ý ý tưởng sumo, tool tự báo cho Claude giải đang diễn ra / sắp tới
để ~3/10 ý tưởng hợp thời điểm (懸賞 của giải đó, đô vật đang tranh thăng hạng, trận hay ở địa phương đó) và ghi "đăng trước / trong giải".
Các kiểu sumo chưa có kịch bản mẫu nên tool không gửi mẫu lạc đề (đỡ tốn lượt); bạn có video sumo nào nổ view thì gửi để thêm vào.

### 📊 Số liệu TikTok – tool học từ kênh của bạn (nút **📊 Số liệu** trên thanh trên cùng)
- Nhập cho từng video đã đăng: **lượt xem**, **giây xem trung bình**, **% xem hết** (gõ kiểu nào cũng được: 12345, 12,3K, 1.2M, 3.4万;
  có số nào nhập số đó, gõ xong tự lưu). Nên nhập sau khi đăng ít nhất 3 ngày. Video có số liệu tự được đánh dấu 📤 đã đăng.
- Đủ **6 video cùng ngôn ngữ** → bảng so sánh: lĩnh vực, kiểu chuyện, kiểu câu mở đầu, độ dài, ảnh thật / ảnh AI – nhóm nào
  🔥 đang ăn, nhóm nào yếu. Nhóm dưới 3 video thì ghi "Chưa đủ video", không kết luận. Nhật / Hàn / Đức… so riêng, không trộn.
- Tool tự đưa kết quả vào **💡 Gợi ý ý tưởng**, **🔥 lĩnh vực đang hot**, **📅 dịp sắp tới** (khoảng 7 phần theo kiểu đang ăn, 3 phần
  thử kiểu mới; ngách bạn chọn vẫn là ưu tiên số 1) và vào bước **✨ Biên tập giữ chân** khi chọn câu mở đầu. Tắt được ở cuối bảng.
- Lưu ở `library/video_stats.json` (có trong 📦 Sao lưu); xóa video vẫn giữ số liệu.

### 🎯 Ảnh mở đầu (cảnh 1) – hình đầu tiên quyết định người xem có dừng lại không
1. **Chọn ảnh cuốn nhất**: khi viết content, Claude ghi riêng cho cảnh 1 từ khóa ra ảnh gây chú ý nhất theo kiểu video
   (chuyện tiền → họp báo ký hợp đồng, bảng tiền thưởng, nhà, siêu xe; sự cố → đúng khoảnh khắc; chuyện đời → khóc, cúi đầu,
   ăn mừng; xưa & nay → ảnh lúc trẻ). Cảnh 1 tìm khoảng 12 ảnh, AI xem ảnh xếp tấm "làm người lướt phải dừng lại"
   (mặt cận, cảm xúc mạnh, 1 người, rõ nét) lên đầu. Không áp cho video lịch sử.
2. **Chuyện tiền → tiền phải là TIỀN THẬT** (kiểu 💴 lương / 💸 chịu chơi, hoặc khi Claude đánh dấu cảnh 1 là chuyện tiền),
   giống kiểu ảnh "ngồi sau núi tiền" hay nổ view:
   - Ưu tiên **ảnh thật của chính người đó với tiền**: cảnh 1 tìm thêm "tên + 札束 / 現金" (Hàn: 돈다발 / 현금, Đức: Bargeld…),
     AI xem ảnh xếp ảnh có núi tiền thật lên đầu. Ảnh đầu tiên đã có tiền thật → giữ nguyên, không ghép gì.
   - Chưa có → nhờ **Antigravity** làm ảnh **"khoe tiền"**: giữ nguyên mặt người thật, **đổi cả bối cảnh** sang nơi sang chảnh
     hợp với câu chuyện (Claude chọn: trong máy bay riêng ghế da trắng, phòng khách biệt thự, gara siêu xe, phòng suite khách sạn,
     du thuyền…), dáng ngồi thoải mái kiểu người giàu, bàn phía trước chất núi cọc tiền thật – như ảnh Instagram của người nổi
     tiếng (nét, màu đẹp, ánh sáng điện ảnh). Antigravity không làm được → Gemini (nếu có key). Cả hai đều không được → giữ ảnh gốc.
   - Ảnh do AI sửa có nhãn nhỏ **※AI加工イメージ** (Hàn ※AI 편집 이미지, Đức KI-bearbeitetes Bild…) ở góc dưới trái khung ảnh
     cảnh 1 (bố cục toàn màn hình / kiểu Hàn: góc trên trái, để TikTok không che) – để không bị coi là ảnh thật gây hiểu nhầm; khi đăng TikTok nhớ bật nhãn "nội dung do AI tạo".
   - Cài đặt có thêm lựa chọn **chỉ ghép dải ảnh núi tiền ở dưới** (không cần AI, kém đẹp) – ảnh núi tiền lưu ở
     `library/cash/ja.jpg` (Hàn `ko.jpg`, Đức `de.jpg`…), chép đè bằng ảnh tiền của bạn được.
   - Ảnh ghép AI mà mất mặt người thì tự bỏ. Ảnh gốc vẫn nằm trong danh sách ảnh của cảnh 1 để bạn đổi lại.
     Bạn tự chọn ảnh cho cảnh 1 rồi thì tool không ghép.
3. **Khung 0,0 giây có sẵn ảnh + chữ**: chữ to màu vàng viền đen (VD 「年俸40億円」, 「연봉 100억」) hiện ngay từ khung đầu tiên
   tới hết cảnh 1 (tối đa 2,6 giây); mọi chữ bắt đầu ở đầu video (sub, nhãn năm…) hiện đủ ngay, không hiện dần → ảnh TikTok
   hiện trên feed đã có ảnh + chữ. Bố cục toàn màn hình có tiêu đề 3 dòng thì không chồng thêm chữ to.
   Chữ to được **🔍 kiểm tra sự thật** cùng content: sai thì sửa, không xác nhận được thì bỏ. Bước ✨ biên tập đổi câu mở đầu thì
   chữ to đổi theo; bạn sửa con số ở cảnh 1 thì chữ to mang số cũ tự bỏ.
- **Chữ vàng to và nhãn năm đỏ trên ảnh mở đầu mặc định KHÔNG hiện** (chỉ còn ảnh + sub). Muốn hiện lại: tích ô 🎯 trong Cài đặt.
- Cài đặt → **🎯 Ảnh mở đầu chuyện tiền**: Antigravity / Gemini / ghép tại chỗ / tắt; và bật/tắt **chữ to trên ảnh mở đầu**.

### 🤖 Ảnh / video AI khi cần (Antigravity)
- **Tự động**: cảnh nào tìm hết các nguồn (tìm 2 lần) vẫn không có ảnh / video thật → Antigravity tạo **ảnh** minh họa theo lời của cảnh
  (có Gemini API key thì Gemini dự phòng). Tối đa 4 ảnh AI mỗi video. Tin tức không tự dùng.
- **Video AI**: theo tài liệu chính thức, Antigravity chỉ có sẵn công cụ tạo ảnh, không có công cụ tạo video. Muốn có video phải cài thêm plugin
  tạo video cho Antigravity (VD Kling AI trong Marketplace, cần tài khoản riêng) rồi chọn "Thử cả video AI". Không được thì tool tự dùng ảnh.
- **Bấm tay**: ở bước Ảnh & video, mỗi cảnh có nút **🤖 Ảnh AI** và **🎬 Video AI**; ghi mô tả bằng tiếng Việt hoặc để trống.
- AI không vẽ mặt người thật (chỉ cảnh vật, đồ vật, người quay lưng / bóng người); trên video có nhãn nhỏ "※AI生成イメージ"; file .txt chờ đăng nhắc bật nhãn AI.
- Chọn tạo ảnh / thử cả video / tắt ở ⚙️ Cài đặt.

### 💴 "Lương, gia đình & chuyện đời" cho mọi môn thể thao (trừ sumo)
**Bóng rổ, bóng đá, boxing, eSports, Khác** cũng có ô **Kiểu video**: 🔎 Như cũ (mặc định, cách viết trước giờ) hoặc
💴 **Lương, gia đình & chuyện đời** – y như bóng chày: chỉ nói lương / tiền thưởng / tiền đấu (ファイトマネー), lớn lên thế nào,
bố mẹ dạy ra sao, người xung quanh, chuyện đời; không kể thành tích thi đấu; học theo kịch bản mẫu 辰己 nổ view.
Tự chọn kiểu này khi title có 年俸・父・母・教え・生い立ち・ファイトマネー・使い道… (tiếng Hàn: 연봉・아버지・어머니・가르침…).
Nếu chọn tay bố cục toàn màn hình thì vẫn có thẻ tiêu đề 3 dòng + chữ vàng/đỏ. Gợi ý ý tưởng các môn này: 3–4/10 ý tưởng theo kiểu
này; muốn **toàn bộ** ý tưởng theo kiểu này thì bấm nút **💴 Bóng đá / 💴 Bóng rổ / 💴 Boxing: lương, gia đình & chuyện đời**
hoặc chọn ô **Kiểu ý tưởng = 💴 Chỉ lương, gia đình & chuyện đời** ở màn Gợi ý ý tưởng (chế độ này bỏ hẳn các quy tắc
"chuyện ít ai biết / tình huống trận đấu"; **≥ 7/10 tiêu đề có số tiền cụ thể** – lương, tiền chuyển nhượng, tiền đấu,
tiền thưởng, gửi bố mẹ, xây nhà, trả nợ; phần còn lại là gia đình / tuổi thơ gắn với tiền) (dùng được cho mọi môn; sumo → kiểu
Tiền & hậu trường). Bấm "Làm video này" là ô Kiểu video của video mới tự chọn đúng. **Sumo giữ nguyên 5 kiểu riêng**; đua ngựa, idol, K-pop, hài không đổi.

💸 **Tiêu phung phí chịu chơi** (kiểu riêng, mọi môn trừ sumo) – chỉ kể tiền kiếm được **tiêu vào đâu, bao nhiêu**: siêu xe, dinh thự,
đồng hồ, máy bay riêng, khao cả đội, báo hiếu bố mẹ / quê nhà, quà cho fan, đầu tư thất bại, tiêu quá tay rồi phá sản. Cách kể:
mở bằng pha tiêu tiền "khủng" nhất kèm số tiền → tên + đang kiếm bao nhiêu → 3–5 món tiêu **tăng dần** số tiền, quy đổi cho dễ hình dung
("bằng lương cả đời một nhân viên văn phòng") với phụ đề 2 dòng (dẫn / đáp) → "しかし" mặt bất ngờ (hào phóng với gia đình, triết lý tiêu tiền
của chính người đó, hoặc cái giá phải trả) → kết bằng lời người đó / chuyện sau này. Giọng nhanh, sảng khoái – **không chế giễu, không kích đố kỵ**;
số tiền chỉ lấy từ lời chính người đó hoặc báo lớn; không kể chuyện tiêu tiền vào cờ bạc.
**2 kiểu ý tưởng hẹp hơn của 💴** (tab Nhật và Hàn có nút riêng cho bóng chày; môn khác chọn ở ô Kiểu ý tưởng):
**👨‍👩‍👧 Chỉ gia đình** (bố mẹ, vợ con, anh em, ông bà) và **💰 Chỉ lương & tiền thưởng** (lương, tiền ký, thưởng vô địch,
danh hiệu, FA). Nút 💴 thì trộn, từ 6 phần 10 trở lên là chuyện gia đình.

Chọn ở ô Kiểu video, hoặc ô **Kiểu ý tưởng = 💸 Chỉ tiêu phung phí chịu chơi**, hoặc nút **💸 Bóng chày / Bóng đá / Boxing: tiêu phung phí chịu chơi**
(kênh Mỹ / Anh / Pháp / Đức có nút **💸 Chịu chơi** riêng). **Bóng chày** tiếng Nhật chỉ kể cầu thủ Nhật (NPB / MLB),
tiếng Hàn chỉ kể cầu thủ Hàn (KBO / MLB) – không lấy cầu thủ nước ngoài; các môn khác không giới hạn quốc tịch. Để 🤖 Tự động thì title có 散財・豪邸・高級車・爆買い・おごっ・phung phí・chịu chơi・siêu xe・
splurge・mansion… sẽ tự vào kiểu này. Kiểu 💴 Lương, gia đình cũng có thêm khoảng 2/10 ý tưởng về cách tiêu tiền.

### 🧭 Kiểu ý tưởng theo góc kể (không phải chuyện tiền)
Ở **💡 Gợi ý ý tưởng → Kiểu ý tưởng** có thêm 4 kiểu, dùng được cho mọi môn. Khi chọn, AI bỏ khuôn "lương, tiền & gia đình" của bóng chày,
nên ra đề tài mới hẳn so với ngách đã làm nhiều:
- **⚖️ Luật lạ & vì sao luật bị đổi**: luật mới đổi, lý do và chuyện xảy ra sau đó (có số liệu), hoặc luật hiếm gặp từng quyết định một trận.
- **📈 Từ vô danh thành ngôi sao**: không được chọn ở kỳ tuyển chọn, từng làm nghề khác, chấn thương tưởng bỏ nghề → bước ngoặt → thành công.
- **🤝 Kình địch & tình bạn**: 2 người thật, có cảnh cụ thể (đối đầu, câu nói, món quà); không chuyện bất hòa đồn đoán.
- **🌏 Sốc văn hóa khi sang nước khác**: chuyện chính cầu thủ kể khi sang nước khác thi đấu (đồ ăn, ngôn ngữ, cách cổ vũ…), không chê bai nước nào.
Video tạo từ các ý tưởng này viết theo kiểu 🔎 Chuyện ít ai biết.

### ⚾ Bóng chày: Nhật → cầu thủ Nhật, Hàn → cầu thủ Hàn
Áp dụng cho **mọi** nơi tìm ý tưởng bóng chày (✨ gợi ý, 🔥 đang hot, 📅 lịch sự kiện, 📰 bài báo tự động, ⚡ tin nóng, gợi ý hằng ngày) và lúc viết content:
nhân vật chính chỉ là cầu thủ của nước đang chọn (giải trong nước hoặc MLB). Người nước ngoài chỉ xuất hiện làm đối thủ, trọng tài, đồng đội hoặc
số liệu so sánh. Ý tưởng nào AI ghi nhân vật chính là người nước khác thì tool tự bỏ. Muốn làm riêng 1 cầu thủ nước ngoài: ghi tên vào ô ✍️ yêu cầu,
hoặc tự nhập tiêu đề / chủ đề. Các môn khác và các nước Âu – Mỹ giữ nguyên.

**🌍 Thêm chế độ cầu thủ thế giới** (nút **🌍 Bóng chày: cầu thủ thế giới** ở tab Nhật và tab Hàn; các nút ⚾ cũ vẫn chỉ cầu thủ trong nước):
lấy cầu thủ mọi nước (MLB, Mỹ Latin, Cuba, Đài Loan… và cả cầu thủ Nhật/Hàn), hơn nửa số ý tưởng là cầu thủ nước ngoài, đủ mọi kiểu chuyện.
Muốn chỉ một kiểu thì chọn thêm ở ô **Kiểu ý tưởng** (💴 lương & gia đình, 💸 chịu chơi, ⚡ sự cố…). Ý tưởng tìm ở chế độ này có dòng
`【主役の範囲: 世界中の野球選手…】` ở đầu ô Chủ đề → lúc viết content AI không ép về cầu thủ Nhật/Hàn, cầu thủ nước ngoài được giới thiệu
bằng 1 câu ngắn, từ khóa tìm ảnh/video viết bằng tiếng Anh. Xóa dòng đó thì video quay về chế độ cũ.

### ⚾ Kiểu video bóng chày (ô **Kiểu video** khi chọn Lĩnh vực = Bóng chày)
Mỗi kiểu có cách kể + kịch bản mẫu riêng (trong 📚 thư viện); chỉ gửi cho Claude quy tắc của đúng kiểu đó (đỡ tốn lượt).
Để **🤖 Tự động** thì tool đoán theo title / chủ đề (引退・最後 → chia tay; よみがえ・復活 → hồi sinh; 万円・親・年俸 → tiền & gia đình).
| Kiểu | Mẫu | Cách kể |
|---|---|---|
| 🔎 Chuyện ít ai biết | 田畑 / リベラ / 落合 | hook → "しかし実は" → なぜ → kết định nghĩa lại hook |
| 💴 Lương, gia đình & chuyện đời | 辰己涼介 (video nổ view) — **chỉ** lương / tuổi thơ / bố mẹ dạy ra sao / người xung quanh (bố mẹ, vợ con, ân sư, đồng đội) / chuyện đời; không kể thành tích thi đấu | con số + kết cục → kể theo thời gian → lời qua lại leo thang → phản bác → lời cầu thủ |
| 🔥 Hồi sinh | ノーラン・アレナド | "〇〇が〇〇でよみがえった" → đỉnh cao (số) → sa sút từng năm (số) → "まだ終わっていなかった" → chuyển đội / thay đổi → mùa trở lại (số, "〇年ぶり") → chuyện mới đáng chú ý → kết lại địa danh |
| 👋 Chia tay giải nghệ | ジャスティン・バーランダー | "〇〇は最後まで〇〇だった" → ngày giải nghệ → sự nghiệp theo năm (số) → "そして驚くべきことに" → mùa cuối → trận cuối (số + khoảnh khắc với gia đình / fan) → thành tích cả sự nghiệp → 1 con số biểu tượng → lặp lại câu đầu |
Áp dụng cho cả cầu thủ **MLB / thế giới**; số liệu mùa giải luôn tra web bản mới nhất. Gợi ý ý tưởng có preset
**🔥 Bóng chày: hồi sinh** và **👋 Bóng chày: chia tay giải nghệ**; bấm "Làm video này" là tự chọn đúng kiểu.

### 💴 Bóng chày: kiểu video "tiền & gia đình" (video nổ view nhất của kênh)
Video 「毎年1000万円×4年。辰己涼介が明かした両親とのお金の問題」 nổ view vì: con số tiền × số năm ở ngay đầu,
"chính cầu thủ kể" nên tin được và tò mò, chuyện bố mẹ / gia đình / tiền bạc thì người 35+ thấy giống đời mình
(không cần biết thành tích cũng xem được hết). Tool làm thêm nhiều video kiểu này:
- **💡 Gợi ý ý tưởng** bóng chày: ≥ 4/10 ý tưởng theo kiểu "【số tiền】。【tên】が明かした【ai】との【chuyện gì】"
  (lương, tiền ký hợp đồng, gửi tiền cho bố mẹ, xây nhà, gánh nợ, vợ con, sau giải nghệ…). Preset mới **💴 Bóng chày: tiền & gia đình**.
- **Tìm chuyện đời** một cầu thủ: luôn tìm ≥ 2 chuyện tiền & gia đình do chính người đó kể (TV, YouTube, phỏng vấn, sách).
- **Viết content** chuyện tiền & gia đình **kể y như video thật** (kịch bản đã có trong 📚 thư viện mẫu, luôn được dùng cho bóng chày):
  2 cụm đầu = con số + kết cục ("親に預けた4000万円が、" → "返ってこなかった男。") → tên cầu thủ → kể thẳng theo thời gian bằng
  câu rất ngắn, có năm → đỉnh điểm là **lời qua lại** giữa cầu thủ và người kia, mỗi lượt căng hơn; **sub trên là câu dẫn**
  kết bằng "、" ("すると返ってきたのは、"), **sub dưới là câu trả lời** → nói rõ cầu thủ kể ở đâu + lời phản bác của phía kia →
  kết bằng chính lời cầu thủ. Không dùng kiểu "なぜ？/しかし実は", không kể thành tích, không đoán thêm, không đổ lỗi một phía.

### ⚾ Bóng chày: giữ người xem tới cuối (từ số liệu video 沢村賞投手 48本: đúng nhóm 35+ nhưng xem TB 18,75 giây, xem hết 9,2%)
Chỉ áp dụng cho video **bóng chày**:
- Biểu đồ giữ chân video đó: **~70% người xem bỏ trong 9 giây đầu** (mạnh nhất giây 6–9), sau đó gần như đi ngang.
  Vì vậy: cảnh 1 chỉ là câu hook (≤ 2 cụm, ~3 giây); ảnh đứng yên + nhãn năm chỉ giữ **3 giây** rồi đổi ảnh;
  cảnh 2 (giây 3–9) **không giải thích**, tung ngay cú sốc thứ 2 (so sánh con số với năm trước / câu nói thật / "実は…").
- Phần "ai cũng biết" (thành tích, tiểu sử) chỉ **1 câu ~3 giây**.
- Câu hỏi "なぜ〜のか" có **manh mối đầu tiên trước giây 15**, đào sâu dần, cuối video mới nói hết.
- **Cứ 7–8 giây có cái mới** (con số, đảo chiều, câu nói thật, cảnh cụ thể); **móc câu thứ 2 ở giây 20–30**.
- Mỗi cảnh tối đa 1 con số, nói bằng so sánh ("前年は9本。それが48本"); đoạn kết ngắn, không dài hơn thời lượng chọn.
- Bước Biên tập giữ chân chấm nhịp theo "7–8 giây", ảnh/video đổi ~2,5 giây (trước 3 giây).

### ✨ Biên tập giữ chân người xem (tự chạy sau khi viết content)
- Một lượt Claude đóng vai **biên tập viên Shorts**: chấm 6 tiêu chí (hook 2 giây đầu, câu mồi, nhịp đảo chiều,
  gọn không thừa, cụ thể, cái kết) → **thi 5 câu mở đầu** chọn câu mạnh nhất → sửa cảnh yếu (cắt câu thừa, thêm câu mồi,
  đảo chiều mỗi 10–15 giây, kết trả lời đúng hook). **Không thêm sự thật mới**; sau đó mới kiểm tra sự thật.
- Bước Content hiện **điểm trước → sau** và 5 câu mở đầu đã thử – bấm "Dùng câu này" để đổi hook.
- Nút **✨ Biên tập giữ chân** để chạy lại (VD sau khi bạn tự sửa nhiều). Tắt được trong Cài đặt.

### 🔍 Kiểm tra sự thật (tự chạy sau khi viết content)
- Một lượt Claude riêng đóng vai **biên tập viên kiểm chứng**: tra lại trên mạng **từng chi tiết** – tên, năm, con số, kỷ lục,
  câu trích dẫn, diễn biến, cả tiêu đề.
  - ✅ đúng → giữ nguyên + link nguồn · 🛠 sai → **tự sửa** (ghi rõ sửa gì) · ⚠️ không xác minh được → đổi sang cách nói
    không khẳng định ("tương truyền", "được cho là"); trích dẫn không có nguồn → bỏ ngoặc, chuyển thành lời kể.
- Mỗi cảnh hiện huy hiệu kết quả + ghi chú + link nguồn; bạn sửa chữ thì cảnh đó chuyển ✏️ "nên kiểm tra lại".
- Nút **🔍 Kiểm tra sự thật** để chạy lại bất cứ lúc nào. Bấm Duyệt mà còn cảnh ⚠️/✏️/❔ → tool nhắc trước.
- Thêm ~2–5 phút mỗi video; tắt được trong Cài đặt (không khuyến khích).
- **Tiết kiệm lượt Claude**: chỉ kiểm tra những cảnh **chưa được xác minh** (mới viết, bạn sửa chữ, chưa chắc). Cảnh đã
  ✅/🛠 mà chữ không đổi thì không tra lại. Người kiểm tra được đưa sẵn danh sách nguồn mà bước viết đã dùng → mở thẳng các
  trang đó để đối chiếu, chỉ tìm mới khi nguồn đó không có. **Viết lại theo góp ý**: cảnh nào giữ nguyên chữ thì giữ kết quả
  kiểm tra cũ, và **không chạy lại Biên tập giữ chân** (bản nháp đầu đã qua bước này; muốn chạy thì bấm ✨).

### 📈 Giữ chân người xem (đã cài sẵn)
- **Thể thao & Tiểu sử** – AI viết theo kiểu "雑学・裏話" của các kênh nhiều view (học từ 3 video đối thủ):
  0. Chọn **1 góc khuất** của nhân vật nổi tiếng (không kể cả sự nghiệp).
  1. Hook: **so sánh với mốc ai cũng biết** (岩瀬407 → リベラ652) / **"có một người đã…"** rồi mới nói tên /
     **câu thoại thật** / **con số sốc**.
  2. Hình ảnh ai cũng biết → **「しかし実は」** lật ngược (giây 15–20).
  3. **Nói rõ nguồn** (phỏng vấn, báo chí) + chi tiết cụ thể + câu thoại thật (không bịa).
  4. Câu hỏi **「なぜ〜のか」** giữa video → giải thích, có thể so sánh với người khác.
  5. Kết bằng câu **định nghĩa lại hook** hoặc so sánh trước–sau (〜のだった), không hỏi khán giả.
- **📚 Thư viện kịch bản mẫu** (Cài đặt): dán kịch bản video nhiều view, AI đọc 3 kịch bản gần nhất để học
  bố cục & giọng văn (không chép câu chữ). Có sẵn 3 mẫu: 田畑一也 / マリアノ・リベラ / 落合博満.
- **Tin tức / Top / Chung** – câu đầu có con số / sự thật gây sốc, đưa kết luận lên trước, kết bằng câu hỏi.
- **Cảnh đầu ưu tiên video** (có chuyển động). Ảnh đổi ~3 giây/lần; cảnh video dài được cắt thành nhiều đoạn hay.
- Âm lượng video xuất ra được chuẩn hóa **-14 LUFS** như video trên TikTok/YouTube.
- **Giọng đọc đều nhau giữa các cảnh**: mỗi cảnh được cân âm lượng theo giọng nói (không theo tiếng lách tách),
  nên không còn cảnh bị "mất tiếng" khi ghép. Cảnh đọc lỗi (im lặng / đọc thiếu) được tự đọc lại tối đa 2 lần;
  nếu vẫn lỗi, nhật ký sẽ báo ⚠️ tên cảnh để bạn đọc lại.

### 🔎 Tìm ảnh / video đúng người
- AI ghi cho mỗi cảnh: **người trong cảnh** (tên đầy đủ), từ khóa chính (tên đầy đủ + đội lúc đó + năm/cảnh cụ thể,
  không dùng từ trừu tượng) và **từ khóa dự phòng**.
- Ảnh/video có tiêu đề **không nhắc tên người đó** bị xếp xuống cuối / bỏ (dễ sai người). Ít kết quả đúng → tự thử
  từ khóa dự phòng → tên người. Bạn sửa được "Người trong cảnh" và các từ khóa ở bước Content.
- **Thể thao: chỉ lấy video thi đấu** (bóng chày, bóng đá, bóng rổ, sumo): video có tiêu đề kiểu talkshow /
  phỏng vấn / đối đàm / kênh bình luận / 切り抜き bị bỏ; video highlight, trận đấu được ưu tiên.
  Riêng **bóng chày & bóng đá** còn kiểm tra hình: video có dưới 30% thời lượng là cảnh sân cỏ (phòng thu, trường quay)
  bị bỏ, và chỉ cắt những đoạn đang ở trên sân. Video bạn tự dán link / tự upload thì không bị lọc.
- **Nhận mọi tỉ lệ ảnh** (ngang, vuông, dọc) – tự phóng kín khung, cắt vào chỗ có người (ưu tiên ảnh ngang vì ít bị cắt). Muốn giữ vùng khác thì dùng ✂️ Cắt ảnh.
- **Lọc ảnh/video lạc đề** (thể thao): tiêu đề về chính trị, môn thể thao khác (VD đang làm bóng chày mà ra sumo),
  ảnh bài báo không nhắc tên người trong cảnh → bỏ. Nhật ký ghi số kết quả của từng nguồn (Google, Bing…) và số ảnh bị bỏ.
- **Video đúng nhân vật** (2 lớp thông minh):
  1. **Phụ đề**: tải phụ đề tự động của video YouTube, tìm lúc bình luận viên gọi tên nhân vật (田畑、タバタ…)
     → ưu tiên cắt đoạn quanh lúc đó.
  2. **Claude xem hình**: AI ghi đội + số áo của nhân vật lúc đó; tool đưa khung hình các đoạn ứng viên + 1 ảnh chân dung
     cho Claude xác nhận đoạn nào có đúng người (số áo, màu áo, khuôn mặt). Không có đoạn nào đúng → thử video khác.
     Thêm ~20–40 giây mỗi cảnh video, tắt được trong Cài đặt. Link bạn tự dán thì không bị loại.
- Nếu Antigravity / Gemini báo **"User location is not supported"** (Google không cho dùng API ở khu vực / IP của bạn),
  tool tự chuyển sang **Claude** để xem ảnh/video cho tới khi tắt tool; nút Kiểm tra trong Cài đặt cũng báo rõ lỗi này.
- **🤖 AI xem ảnh / video** (Cài đặt): chọn AI làm phần *chọn ảnh, chọn đoạn video, xác nhận đúng người* –
  **Antigravity CLI** (`agy`, tài khoản Google, không tốn lượt Claude) / **Gemini API key** (Google AI Studio, có gói miễn phí
  theo ngày) / **Claude** / **Tắt** (chỉ thuật toán). **Viết content vẫn luôn là Claude.** Nút **🧪 Kiểm tra AI xem ảnh**
  vẽ 1 ảnh thử rồi hỏi AI để biết đã chạy chưa. Lệnh gọi Antigravity sửa được (mặc định `agy -p {prompt}`).
- **🧠 AI chọn ảnh hợp nội dung** (mọi thể loại): xem lưới ảnh ứng viên, xếp ảnh khớp lời đọc lên trước, đánh dấu
  "AI loại" cho ảnh sai người / không liên quan (đồ chơi, tranh hoạt hình, ảnh toàn chữ…). Thêm ~15–30 giây mỗi cảnh ảnh,
  tắt được trong Cài đặt.
- **Google Images**: tool mở Chrome/Edge chạy ẩn (không hiện cửa sổ), tìm giống người dùng thật, lấy ảnh gốc
  (lọc sẵn ảnh ngang). Không cần khóa API. Từ khóa tiếng Nhật → google.co.jp, tiếng Hàn → google.co.kr.
  Nếu Google hỏi "Tôi không phải robot" thì tool nghỉ Google 15 phút, các nguồn khác vẫn chạy.
- **Google báo 403 / 429 (chặn lượt tìm)**: tool tự xóa cookie theo dõi của Google (NID…, hay bị đánh dấu "robot") nhưng
  **giữ đăng nhập**, nghỉ vài giây, vào trang chủ Google rồi tìm lại. Vẫn bị chặn → cửa sổ Chrome hiện lên cho bạn xác minh /
  đăng nhập (chờ tối đa 3 phút); không được thì nghỉ Google 15 phút, các nguồn khác vẫn tìm. Các lượt tìm Google giãn cách
  4–8 giây ngẫu nhiên (vừa bị chặn thì giãn thêm). Hay bị 403 thì: tắt VPN, đăng nhập Google, đừng mở nhiều video tìm ảnh cùng lúc.
- **🔑 Đăng nhập Google** (⚙️ Cài đặt, cạnh ô Google Images): mở trang đăng nhập Google ngay trên cửa sổ Chrome mà tool
  dùng để tìm ảnh → bạn đăng nhập như bình thường, xong cửa sổ tự ẩn, tool nhớ đăng nhập cho các lần sau
  (nút đổi thành ✅ Đã đăng nhập Google). Đang tìm ảnh mà Google bắt đăng nhập → cửa sổ tự hiện lên, chờ bạn
  đăng nhập tối đa 6 phút rồi tự tìm tiếp. Nếu Google báo "trình duyệt có thể không an toàn" thì nên dùng tài khoản phụ.
  Cần chạy lại `install.bat` một lần (cài Playwright + Chromium ~150MB; không cài được thì dùng Edge có sẵn).
- **Facebook**: tự tìm thêm *video công khai* (trang báo, đội bóng, đài TV) qua DuckDuckGo/Bing (Facebook không cho
  tìm khi chưa đăng nhập). Ảnh trên Facebook thì không lấy được (cần đăng nhập). Bạn cũng có thể dán link video
  Facebook vào ô "dán link" của cảnh. Tắt/bật trong Cài đặt.

### 🏇 Đua ngựa (競馬) – chọn Thể loại: Thể thao → Môn: 🏇 Đua ngựa
- **Bố cục giống video mẫu**: nền trắng, khung ảnh/video kín ngang (y=490, cao 724), chữ trên & dưới khung.
- **Chữ nhấn mạnh**: AI tự đánh dấu – `〔tên ngựa〕` chữ đỏ · `【điểm nhấn】` đỏ + to · `《từ nhấn》` đen + to.
  Bạn sửa được ngay trong ô chữ ở bước Content (giọng đọc tự bỏ qua ký hiệu).
- **Hình minh họa (sticker)**: mỗi cảnh 1 emoji (🍎 ❤️ 🐐…) hiện dần ở góc khung (tải hình Noto Emoji 512px lần đầu,
  lưu ở `library/stickers`). Sửa / xóa ở "Tùy chọn" của cảnh.
- **Content kiểu "tuyển tập chuyện vui"**: 1 chủ đề (đồ ăn, tật xấu, sau giải nghệ…), 6–9 con ngựa nổi tiếng, mỗi con 2–3 câu
  + câu bình luận vui, kết bằng con "lầy" nhất (Gold Ship…). Có sẵn kịch bản mẫu trong Thư viện kịch bản mẫu.
- **Ảnh khớp nội dung**: từ khóa = tên ngựa + 競走馬 + đúng cảnh của câu chuyện (bó hoa, ăn cỏ…), kèm **ảnh đồ vật**
  của chuyện (ふじりんご, ギネスビール…) xen kẽ với ảnh ngựa như video mẫu.
- **Nhạc nền riêng**: "Fanfare phi nước đại" và "Chuyện vui". Video ưu tiên kênh JRA / グリーンチャンネル; Claude nhận ngựa
  theo màu lông, đốm trắng trên mặt, màu áo nài.

### 🏢 Thương hiệu / Doanh nghiệp (🇯🇵 🇰🇷) – chọn Thể loại: 🏢 Thương hiệu / Doanh nghiệp
- Kiểu "雑学・裏話" về công ty: **1 góc khuất** – khởi nguồn bất ngờ, nguồn gốc tên/logo, suýt phá sản rồi lội ngược dòng,
  sản phẩm ra đời do tình cờ… (VD: 任天堂 từng làm hoa bài; 신라면 và họ của chủ tịch).
- Hook: "có một công ty từng…" rồi mới nói tên / tương phản hiện tại – quá khứ / con số sốc / câu nói của nhà sáng lập.
  → 「しかし実は」 quay về quá khứ → bước ngoặt → 「なぜ」 → kết bằng câu định nghĩa lại hook. Không quảng cáo, không tin đồn.
- **Tên thương hiệu chữ đỏ** (〔〕) trong phụ đề. Bố cục chữ trên/dưới khung, nền trắng.
- Ảnh: logo, sản phẩm đời đầu, nhà sáng lập, nhà máy, quảng cáo xưa; video: CM, kênh chính thức, dây chuyền sản xuất.
- Nhạc nền riêng: "Khởi nghiệp" (piano tươi sáng) và "Hoài niệm" (piano điện kiểu phim tài liệu ngày xưa).

### 🏯 Lịch sử (🇯🇵 Chiến quốc, Mạc mạt, Edo… / 🇰🇷 Joseon, Goryeo, Tam quốc) – Thể loại: 🏯 Lịch sử
- Kiểu "雑学・裏話": **1 góc khuất** của nhân vật / sự kiện ai cũng biết (VD: lá thư Nobunaga gọi Hideyoshi là "chuột hói";
  Sejong không có thịt thì không ăn được cơm).
- Hook: nói thẳng sự thật bất ngờ / "có một vị tướng / vua…" rồi mới nói tên / câu nói còn ghi trong sử liệu / con số sốc.
  → 「しかし実は」 → **dẫn sử liệu** (『信長公記』, 『조선왕조실록』…) → 「なぜ」 → kết bằng câu định nghĩa lại hook.
- Chuyện không chắc chắn → "tương truyền / có thuyết cho rằng", không lấy chuyện trong phim/truyện làm sự thật.
  **Tránh** vấn đề lịch sử Nhật–Hàn, trách nhiệm chiến tranh, lãnh thổ, thời thuộc địa.
- Ảnh: tranh chân dung, bình phong chiến trận, thư tịch cổ, thành quách, di tích, giáp trụ (thời chưa có ảnh chụp).
- **Nền trắng, ảnh lớn giữa, 1 cụm sub dưới ảnh** (xem mục "kể chuyện với bạn"), tên nhân vật chữ đỏ. Nhạc nền tự chọn theo nước: 🇯🇵 Chiến quốc (taiko, shakuhachi) / Edo (koto);
  🇰🇷 Cung đình (gayageum, janggu nhịp 3) / Chiến trận.

### 🎮 eSports (LoL / LCK / Worlds, đối kháng / EVO, VALORANT…) – Thể thao → Môn: 🎮 eSports
- Viết kiểu "góc khuất" như các môn khác (VD: lý do Faker từ chối hợp đồng 20 triệu USD), tên tuyển thủ/đội/giải đọc đúng
  (Faker→페이커/フェイカー, T1→티원, LCK→엘씨케이…), thuật ngữ game có giải thích ngắn. Không tin đồn, không bôi nhọ.
- Video tiếng Hàn tự dùng **bố cục Shorts Hàn**; tiếng Nhật dùng bố cục chữ trên/dưới khung.
- Tìm video: ưu tiên kênh giải chính thức (LoL Esports, LCK, Riot, EVO), bỏ video nói chuyện/reaction; vì video eSports
  phần lớn là cảnh trong game nên không dùng Claude soi số áo, mà dựa vào **phụ đề bình luận viên gọi tên** để cắt đúng pha.
- Nhạc nền riêng: "EDM sôi động" và "Hùng tráng kiểu Worlds".

### 💡 Gợi ý ý tưởng & 📖 Tìm chuyện đời nhân vật (trang 💡 Ý tưởng)
- **Gợi ý ý tưởng không trùng**: tool nhớ các ý tưởng đã gợi ý (`library/idea_history.json`) và các video đã làm → lần sau
  không gợi ý lại; mỗi ý tưởng là **một nhân vật khác nhau**; mỗi lần đổi ngẫu nhiên hướng (thời 80–90, 2000, gần đây,
  sau giải nghệ, thầy trò, vấp ngã…) cho đa dạng. Ví dụ trong prompt không còn bị lặp lại.
- **Nhân vật cũ được quay lại với chuyện khác** (để content trong nước không cạn): làm lại lúc nào cũng được, không phải chờ,
  chỉ cần khác chuyện. Chuyện đã làm thì vẫn chặn (tiêu đề na ná hoặc cùng số tiền). Mỗi lượt 💡 Gợi ý có khoảng 2–3 phần 10 là chuyện mới của người cũ. Ý tưởng mới gợi ý mà chưa làm chỉ chặn đúng ý tưởng đó, không khóa cả người.
  Hai người khác nhau có tiêu đề na ná thì không tính là trùng. Kênh làm nhiều: AI được xem tới 300 người đã làm (ưu tiên nước đang chọn).
- **📖 Tìm chuyện đời**: nhập tên 1 người → Claude đọc phỏng vấn, báo, tiểu sử… → 5–12 **chuyện ít ai biết**, mỗi chuyện có
  tiêu đề, câu mở đầu, tóm tắt tiếng Việt, thời điểm, mức độ "ít người biết", **link nguồn** và nút **🎬 Làm video này**
  (điền sẵn tiêu đề + ghi chú + nguồn cho AI viết). Tìm lại lần nữa → ra chuyện **khác**.

### 📺 Chế độ YouTube – video dài 16:9 tiếng Việt (bóng đá)

Bấm **📺 YouTube** ở thanh trên cùng (cạnh 🎵 TikTok / 📘 Facebook). Danh sách bên trái chỉ hiện video YouTube.

- **Kiểu video** (học từ 2 video mẫu của kênh phân tích bóng đá Việt):
  - mở đầu kể như phim 1 trận thật (phút, tỉ số), rồi tung số liệu sốc và **câu hỏi lớn**;
  - kể **liền 1 mạch** như kể chuyện, **không chia chương** (không thẻ chương, không đọc "chương 1…"), chuyển ý bằng câu nối tự nhiên;
  - giọng "mình – anh em", so sánh đời thường, có đoạn "nói cho công bằng";
  - kết: trả lời câu hỏi đầu video, 1 câu chốt, (tùy chọn) hỏi anh em chọn A / B.
- **Hình đổi liên tục (~5 giây):**
  - ảnh thật lia chậm (chuyện quá khứ thì đen trắng);
  - sa bàn nghiêng có **mặt thật cầu thủ**;
  - dựng lại bàn thắng có bảng tỉ số;
  - số chạy, cột so sánh, chuỗi trận thắng, bậc thang sự nghiệp, thẻ đối đầu 2 người, câu nói thật, câu hỏi, chọn A/B.
- **Thumbnail:** nền sa bàn xanh neon, ảnh người thật viền sáng xanh, chữ 2 dòng trắng / vàng nghiêng.
  - Chữ thumbnail được yêu cầu **cuốn hút + dễ hiểu**: đọc 1 giây là hiểu, 2 dòng ghép thành 1 ý trọn vẹn, có “móc câu” cụ thể
    (con số, tên, sự trái ngược – VD “5000 ĂN 1 / VẪN VÔ ĐỊCH”), không chép lại tiêu đề, tránh chữ mơ hồ kiểu “KHÔNG THỂ TIN”, “SỐC”.
  - AI đưa 3 phương án: bấm phương án khác ngay dưới thumbnail là tool làm lại thumbnail luôn. Hoặc tự gõ 2 dòng rồi 💾 Lưu → 🖼️ Thumbnail.
  - Dòng dài thì tự xuống hàng, chữ vẫn to.
  - Muốn tách người khỏi nền giống hệt video mẫu: bấm **🧩 Cài bộ tách nền** (1 lần).
  - Chưa cài thì tool cắt mềm quanh người.
- **Mô tả YouTube:** tự viết, có câu hỏi A/B và hashtag. Bấm **📋 Copy**.

**Cách làm:**
1. **💡 Gợi ý 6 ý tưởng.**
   - Hiện tại chỉ có bóng đá.
   - AI tra tin đang hot, đề xuất kiểu "1 ngôi sao / 1 HLV + nghịch lý" (kiểu video ăn nhất của kênh mẫu).
   - Không lặp lại ý tưởng đã gợi ý / đã làm.
   - Gõ yêu cầu riêng nếu muốn, VD "về Mbappé", "về đội tuyển Việt Nam".
2. Bấm **▶ Làm video này** (làm hết từ đầu tới cuối) hoặc **＋ Chỉ tạo** để bấm từng bước:
   ✍️ Viết content → 🎙️ Đọc giọng → 🖼️ Tìm ảnh + mặt thật → 🎬 Dựng video → 🖼️ Thumbnail → 📄 Mô tả.
3. Sửa từng lời thoại:
   - sửa 1 câu → bấm **🎙️ Đọc lại câu này** ngay dưới câu đó: tool tự lưu và chỉ đọc lại đúng câu đó, nghe thử được ngay;
   - sửa nhiều câu một lúc → **💾 Lưu chỉnh sửa** rồi 🎙️ Đọc giọng (chỉ đọc các câu đã sửa);
   - câu có số: sửa cả ô “lời máy đọc” (số viết thành chữ). Không sửa ô đó thì máy đọc đúng theo lời mới;
   - sửa xong hết thì bấm 🎬 Dựng video để cập nhật video.

**✍️ Nói đủ, tròn vành rõ chữ:**
- AI được dặn mỗi câu là 1 câu hoàn chỉnh (đủ chủ ngữ – vị ngữ, đủ ý), không câu cụt, không nói tắt, không teencode; tên cầu thủ lần đầu nói đủ họ tên.
- AI lỡ viết tắt thì tool tự mở ra trong cả lời thoại lẫn lời máy đọc: HLV → huấn luyện viên, CLB → câu lạc bộ, CĐV → cổ động viên,
  BXH → bảng xếp hạng, NHA → Ngoại hạng Anh, MU → Manchester United, ĐTQG → đội tuyển quốc gia, ko → không, đc → được…
- Câu bạn tự sửa có chữ viết tắt thì lúc đọc giọng tool vẫn đọc đủ.

**⏸ Ngắt nghỉ** (cho giọng bớt máy móc):
- Mỗi câu là 1 cảnh; tool tự nghỉ sau mỗi câu theo dấu câu như người kể lấy hơi:
  dấu phẩy ~0,2 giây, dấu chấm ~0,45, chấm than ~0,55, câu hỏi ~0,7, “…” (ngừng trước tiết lộ) ~0,85;
  chuyển sang ý lớn khác nghỉ thêm ~0,45, trước / sau câu hỏi lớn thêm ~0,3.
- AI được dặn viết để đọc thành tiếng: câu ngắn, dấu phẩy ở chỗ lấy hơi, “…” trước con số / tiết lộ quan trọng.
- Muốn chỉnh riêng 1 câu: ô **⏸ nghỉ sau** dưới câu đó (giây, để trống = tự động) → 💾 Lưu → 🎬 Dựng video (không cần đọc lại).
- Giọng mẫu có ngữ điệu kể chuyện (lên xuống, có cảm xúc) sẽ cho giọng đọc tự nhiên hơn hẳn giọng đọc đều đều.

**📤 Tải giọng đọc làm ở nơi khác** (ElevenLabs, CapCut, tự thu…):
- Dưới mỗi câu: **📤 Tải giọng câu này** → chọn file mp3 / wav / m4a… Tool đổi về cùng định dạng, cắt khoảng lặng đầu / cuối,
  cân âm lượng như giọng tool đọc, rồi dùng file đó cho câu này.
- Nhiều câu một lúc: **📤 Tải nhiều file giọng** (trên danh sách câu) → chọn câu bắt đầu → chọn nhiều file.
  Tool xếp file theo tên (1, 2, 3… hoặc s001, s002…) rồi gắn lần lượt vào các câu, hỏi lại trước khi gắn.
- Câu dùng giọng tải lên có nhãn tím **📤 Giọng tải lên**. Đổi giọng của video hay sửa bảng cách đọc không đọc đè câu đó.
  Bấm **↩ bỏ** để quay về giọng của tool. Sửa chữ câu đó thì câu được đánh dấu cần đọc lại (tải file mới, hoặc để tool đọc).
- Tải xong bấm 🎬 Dựng video để cập nhật video.

**↺ Đặt lại giọng về mặc định** (dưới ô chọn giọng):
- Ở trang chủ YouTube: giọng video mới về mặc định (giọng mặc định tiếng Việt trong ⚙️ Cài đặt, không có thì mô tả giọng
  “nam, trẻ, cao độ vừa”, tốc độ 1.0) + bảng 🗣️ Cách đọc tên riêng về bảng có sẵn. Video đã tạo giữ nguyên giọng của nó.
- Trong 1 video: giọng của video đó về mặc định; câu đã đọc được đánh dấu cần 🎙️ Đọc giọng lại.

**🗣️ Cách đọc tên riêng** (trang YouTube):
- Máy đọc hay đọc tên nước ngoài theo chữ viết (VD “Barca” thành “bác ca”).
- Bảng có sẵn một số tên hay gặp (Barca = Bát xa, Chelsea = Chen-xi, Mbappé = Em-báp-pê…). Mỗi dòng: `chữ viết = cách đọc`, sửa / thêm / xóa tùy ý rồi bấm 💾 Lưu cách đọc.
- **Tự thêm cách đọc:** trước khi đọc giọng (🎙️ Đọc giọng / 🎙️ Đọc lại câu này), tool tìm mọi từ nước ngoài chưa có trong bảng
  (Southampton, Leicester, Ranieri…), hỏi AI 1 lần cách bình luận viên Việt hay đọc (Southampton = Xao-thăm-tơn) rồi tự thêm vào bảng.
  Nhật ký ghi rõ từ nào được thêm; đọc chưa đúng ý thì sửa dòng đó trong bảng rồi đọc lại câu.
- Lúc đọc, dấu gạch trong cách đọc được đổi thành dấu cách ("Xao-thăm-tơn" → "Xao thăm tơn") để máy đọc liền, không ngắt từng tiếng;
  AI được dặn phiên âm ít âm tiết, đọc nhanh như bình luận viên, ưu tiên thanh ngang / sắc.
- **Video cũ** (đọc giọng trước khi có tính năng này, hoặc bạn vừa sửa bảng): trong video hiện nút **🗣️ Sửa tên đọc sai (N câu)** →
  tool thêm cách đọc còn thiếu, chỉ đọc lại các câu có tên nước ngoài rồi tự dựng lại video + mô tả.
- Tool chỉ đổi lúc đọc giọng; chữ trên video, phụ đề, mô tả vẫn giữ tên gốc.
- Sửa bảng xong thì bấm 🎙️ Đọc lại câu này ở các câu có tên đó.

**Cài đặt kênh** (đầu trang YouTube):
- tên kênh hiện ở góc video;
- độ dài mặc định (6–15 phút);
- bật / tắt phụ đề trên video;
- bật / tắt hỏi A/B cuối video;
- câu chào riêng của kênh.

**Giọng đọc** (giống TikTok):
- Khung **🎙️ Giọng đọc mặc định cho video YouTube mới** ở trang YouTube:
  - **🎤 Giọng mẫu:** chọn giọng có sẵn (nghe thử được) hoặc **＋ Upload giọng mẫu mới** (3–10 giây, giọng tiếng Việt, rõ, không nhạc nền);
  - hoặc **🎛️ Mô tả giọng:** chọn giới tính / tuổi / cao độ;
  - chỉnh tốc độ đọc 0.8–1.3x.
- Mỗi video có khung **🎙️ Giọng đọc của video này** để đổi riêng. Đổi giọng thì các cảnh đã đọc được đánh dấu cần đọc lại → bấm 🎙️ Đọc giọng → 🎬 Dựng video.
- Chưa chọn gì thì tool dùng giọng mặc định tiếng Việt trong ⚙️ Cài đặt; không có nữa thì tự tạo giọng nam trẻ.

**Lưu ý:**
- Video 10 phút dựng mất khá lâu.
- Tool dựng song song nhiều cảnh một lúc (theo số nhân CPU).
- File ra: `projects/<video>/render/youtube.mp4`, `thumbnail.jpg`, `description.txt`.

## 3. Cài đặt thêm (⚙️ ở góc dưới bên trái)
- **🧠 Model Claude**: chọn Mặc định / Opus / Sonnet / Haiku, hoặc gõ tên model khác (VD `claude-opus-5-6`). Dùng cho mọi việc tool
  giao cho Claude, có tác dụng từ việc kế tiếp sau khi Lưu. Bấm **🔍 Kiểm tra model** để xem model thật đang chạy.
- **Nguồn tìm ảnh**: bật/tắt DuckDuckGo, Bing, Yahoo! JAPAN, Naver, Ảnh từ báo (đều miễn phí).
- **Bộ mã hóa**: mặc định tự dùng card NVIDIA (NVENC) cho nhanh.
- **Chiều cao khung ảnh & video** (dùng chung cho cả ảnh và video; 608 = đúng 16:9) và **khoảng cách chữ ↔ khung**.
- **Cỡ chữ / font sub**, số bước tạo giọng (16 = nhanh, 32 = hay).
- **Zoom nhẹ ảnh**: mặc định tắt (bật thì ảnh sẽ bị che mất một chút mép).

## 3b. 📦 Sao lưu & chuyển sang máy khác

Để máy mới **không làm lại content cũ**, phải mang theo lịch sử của máy cũ:

1. **Máy cũ:** ⚙️ Cài đặt → 📦 Sao lưu & chuyển sang máy khác → chọn **Nhẹ** → **Tạo file sao lưu**.
   Trình duyệt tải về `shorts-backup-….zip` (bản sao cũng nằm trong `library/backups/`). Chép file qua USB / Google Drive.
2. **Máy mới:** cài tool như mục 1 → mở tool → ⚙️ Cài đặt → **📥 Khôi phục từ file sao lưu** → chọn file .zip.

File sao lưu gồm: sổ video đã làm (`library/made_history.json` – nhớ cả video **đã xóa**, chủ đề và nhân vật đã dùng),
lịch sử ý tưởng đã gợi ý, bài báo đã làm của autopilot tin tức, kịch bản các video, mẫu kênh, thư viện kịch bản mẫu,
giọng mẫu, nhạc nền và cài đặt. Bản **Đầy đủ** thêm ảnh / video / giọng đọc / video đã xuất (rất nặng).

Khôi phục chỉ **thêm vào**: video đã có trên máy mới không bị ghi đè, lịch sử được gộp. Không sao lưu đăng nhập
Google / YouTube, cookie, thùng rác và font – máy mới đăng nhập lại, font tự tải.

Cách khác: chép nguyên thư mục tool (`projects/`, `library/`, `settings.json`) sang máy mới.

### 📁 Chuyển tool sang ổ / folder khác (ổ nào cũng được)
1. Đợi video chạy xong, đóng cửa sổ `run.bat`.
2. Copy cả folder tool sang chỗ mới.
3. Ở folder mới, bấm đúp **`setup.bat`**: đổi các đường dẫn cũ đã lưu, thử thư viện; thiếu thì tự chạy `install.bat`
   (cùng máy thì thường không phải cài lại).
4. Bấm `run.bat`, làm thử 1 video. Ổn rồi mới xóa folder cũ.

## 4. Lỗi thường gặp
| Lỗi | Cách sửa |
|---|---|
| “Không thấy GPU” | Cập nhật driver NVIDIA. Nếu card đời cũ (GTX 10xx), sửa `cu128` thành `cu126` trong `install.bat` rồi cài lại |
| “Không tìm thấy Claude CLI” | Làm lại bước 3 phần cài đặt, rồi mở lại `run.bat` |
| Không tìm được ảnh 16:9 | Đổi từ khóa rộng hơn (VD: chỉ tên cầu thủ + đội), tool cũng sẽ tự chụp ảnh từ video YouTube |
| Không tìm được video | Sửa từ khóa ngắn gọn hơn, hoặc dán link trực tiếp. Có thể chạy `.venv\Scripts\python -m pip install -U yt-dlp` để cập nhật |
| Đọc sai tên người | Sửa ô “Câu để đọc” thành hiragana rồi bấm Đọc lại |

## ✅ Kiểm tra tool sau khi cập nhật
Bấm đúp **`kiem_tra.bat`** (khoảng 1 phút). Hiện `TAT CA DEU ON` là tool chạy đúng; có `CO LOI` thì chụp màn hình gửi Claude.
Bộ kiểm tra dùng thư mục tạm, không đụng video thật, không tốn lượt Claude, không cần GPU. Nó **không** thử được chất lượng bài viết,
giọng đọc thật hay việc tìm ảnh trên mạng.

## Cấu trúc code
```
app/
  main.py        server web + API
  script_gen.py  viết content bằng Claude CLI
  tts.py         đọc giọng OmniVoice (clone / design / auto)
  media.py       tìm & tải ảnh, video
  highlight.py   tự tìm đoạn video hay
  render.py      ghép video bằng FFmpeg (layout + sub ASS + nhạc nền)
  stats.py       số liệu TikTok: nhập, so sánh, đưa vào prompt
  extend.py      tự viết thêm khi video dưới 55 giây
  youtube.py     📺 video YouTube dài 16:9 tiếng Việt: ý tưởng, viết kể liền 1 mạch, ảnh + mặt thật, dựng, thumbnail, mô tả
  static/        giao diện web
tests/           bộ kiểm tra tự động (kiem_tra.bat)
library/voices   giọng mẫu đã upload
library/bgm      nhạc nền đã upload
projects/        mỗi video một thư mục
```

### 🏷️ Nhãn chủ đề ở danh sách video (cột bên trái)
Mỗi video có nhãn **môn / thể loại** (⚾ Bóng chày, 🤼 Sumo, ⚽ Bóng đá, 🥊 Boxing, 🏯 Lịch sử, 📰 Tin tức…, mỗi môn một màu),
nhãn **kiểu video** (💴 Lương & gia đình, 🔥 Hồi sinh, 👋 Giải nghệ, 💴 Tiền & hậu trường, ⛩ Nghi lễ… – kể cả khi để Tự động)
và cờ **🇯🇵 / 🇰🇷**. Trên danh sách có hàng nút lọc **Tất cả / ⚾ Bóng chày 12 / 🤼 Sumo 20…** (tool nhớ lựa chọn);
ô Tìm video cũng tìm theo nhãn (gõ "sumo", "lương"…).

### 🔐 YouTube báo "Sign in to confirm you're not a bot"
YouTube bắt đăng nhập mới cho tải video. Tool tự xử lý:
- **Cookie YouTube = 🤖 Tự động** (mặc định, ⚙️ Cài đặt): tool lấy cookie đăng nhập YouTube từ **chính cửa sổ Chrome của tool**
  → chỉ cần bấm **🔑 Đăng nhập Google** một lần (tài khoản Google cũng là tài khoản YouTube). Cookie tự làm mới sau 12 giờ;
  gặp lỗi "not a bot" thì tool lấy lại cookie và thử tải lại 1 lần.
- Hoặc chọn **Firefox** (đang đăng nhập YouTube trên Firefox), **Chrome / Edge** (hay lỗi khi trình duyệt đang mở),
  hoặc dán đường dẫn **file cookies.txt** (xuất bằng tiện ích "Get cookies.txt LOCALLY").
- `run.bat` tự cập nhật **yt-dlp** và cài **Deno** mỗi lần mở tool (yt-dlp bản mới cần Deno – chương trình chạy JavaScript –
  để giải mã link video YouTube; thiếu thì YouTube báo **"Requested format is not available"**). Gặp lỗi này tool còn tự thử
  kiểu trình phát khác (tv / web_safari / mweb), rồi thử không dùng cookie, trước khi chuyển sang ảnh.
- Nên dùng **tài khoản Google phụ**; file cookie nằm trong `library/` và không bao giờ bị đưa lên git.

### 🇰🇷 Naver TV: cách tải riêng
Naver TV có rất nhiều clip KBO / KBL / K리그. Khi yt-dlp không đọc được Naver (VD lỗi `KeyError('result')` – Naver đổi cách
trả dữ liệu), tool **tự chuyển sang cách riêng**: mở trang Naver TV trong cửa sổ Chrome của tool như người xem thật, cho video
phát (tắt tiếng), **bắt link file video** mà trình phát tải về (HLS / DASH / mp4, bỏ qua quảng cáo) rồi tải bằng FFmpeg.
Ngoài ra (chắc chắn hơn, không cần video tự phát): **chính trang Naver tự gọi API `play-info`** (có chữ ký HMAC – bước
yt-dlp đang hỏng), tool chỉ đọc `videoId` + `inKey` trong kết quả (không phụ thuộc cấu trúc), rồi tự gọi API phát
`play.rmcnmv.naver.com/vod/play/v2.0` lấy link **mp4 nét nhất ≤ 1080p** (hoặc HLS) và tải bằng FFmpeg.
Sau lần đầu yt-dlp lỗi, các video Naver tiếp theo đi thẳng cách riêng (đỡ thời gian).
Video tải lỗi không còn "ăn" lượt thử: tool thử tới 8 link để lấy đủ video, nên Naver lỗi thì vẫn tới lượt YouTube.

### 📦 Thư viện tải video theo từng nền tảng
| Nền tảng | Thứ tự thử |
|---|---|
| YouTube | **yt-dlp** (có cookie đăng nhập, đổi kiểu trình phát) → **pytubefix** (thư viện riêng cho YouTube) → ảnh thay thế |
| Naver TV | **yt-dlp bản nightly** → mở trang trong Chrome của tool, bắt link video của trình phát → ảnh thay thế |
| Facebook / TikTok / X / Instagram (link bạn dán) | yt-dlp |
`run.bat` tự cập nhật mỗi lần mở tool: `yt-dlp[default]`, `deno`, `pytubefix` (bản ổn định) rồi **riêng yt-dlp lên bản nightly**
(các lỗi kiểu Naver `KeyError('result')` thường được sửa ở nightly trước nhiều ngày; các thư viện khác vẫn giữ bản ổn định).
Naver TV hiện **không có thư viện Python riêng** để tải – yt-dlp là thư viện mọi người dùng cho Naver.

### ⚡ Kiểu "Sự cố / kịch tính trên sân" (theo video mẫu 「資格なき審判を懲らしめたMLB捕手の復讐劇」)
> **⚠️ Đã bỏ khỏi gợi ý ý tưởng (12/2026):** không còn nút ⚡ sự cố & báo thù (mọi môn, mọi tab), không còn lựa chọn
> "⚡ Chỉ sự cố" ở ô Kiểu ý tưởng, không còn trộn ý tưởng sự cố vào gợi ý thường; 🔥 đang hot, 📅 dịp sắp tới, 📰 báo, ⚡ tin nóng cũng
> dặn AI không đưa, AI vẫn đưa thì tool tự bỏ (dòng ℹ️ tính vào "sai kiểu chuyện"). Mẫu kênh / gợi ý hằng ngày cũ còn lưu kiểu này thì
> tự chuyển sang 🎲 Trộn nhiều kiểu. Video sự cố đã làm từ trước vẫn mở, viết lại và xuất được như cũ (ô Kiểu video vẫn chọn tay được).

Chọn ở ô **Kiểu video** (bóng chày, bóng đá, bóng rổ, boxing, eSports; sumo giữ nguyên) hoặc để Tự động (title có 退場・乱闘・
報復・復讐・誤審・審判・レッドカード・VAR・反則・失格・罰打・ゴング後・頭突き…). Ở Gợi ý ý tưởng: preset **⚡ Bóng chày / ⚡ Bóng đá / ⚡ Bóng rổ /
  ⚡ Tennis / ⚡ Boxing / ⚡ Golf: sự cố & báo thù** hoặc ô Kiểu ý tưởng = ⚡.
  Ô Kiểu ý tưởng = ⚡ có ví dụ riêng cho từng môn (bóng đá: PK/VAR gây tranh cãi, thẻ đỏ; bóng rổ: ẩu đả NBA, flagrant;
  boxing: đánh sau tiếng chuông, trận tái đấu; tennis, golf, F1…). Để 🎲 Trộn thì bóng đá, bóng rổ, boxing… cũng có ~2 phần 10
  ý tưởng ⚡ (trước chỉ bóng chày có). Với sumo, tỷ phú, ngôi sao Showa, lịch sử… lựa chọn ⚡ tự ẩn đi.
- **Cách kể**: khoảnh khắc gây sốc lên trước ("時速148キロのボールが、主審を正確に直撃した") → "nhìn như tai nạn nhưng thật ra…" →
  quay lại từ đầu, dựng phản diện bằng sự thật (trọng tài bắt ép) → căng dần ("わずか1分足らずの間に…") → kể lại cao trào thật
  chậm → kết bằng **câu hỏi 2 lựa chọn, không trả lời** (kéo bình luận). Không khẳng định "cố ý", chỉ đặt câu hỏi.
- **Gần như toàn video** (thanh tỉ lệ tự lên 90%), **cảnh đầu là video** khoảnh khắc đó; MLB thì tìm video bằng từ khóa tiếng Anh.
  Nhạc nền hồi hộp.
- **Bố cục kịch tính** (đo từ video mẫu): nền kem, khung video 1080×810, **phụ đề chỉ ở phía trên**, chữ xám **đậm dần theo
  giọng đọc** (karaoke).
- **🎯 AI khoanh vùng**: Claude ghi ở 3–5 cảnh cần khoanh gì ("Khoanh": circle = vòng tròn vàng / arrow = mũi tên đỏ /
  question = dấu ? đỏ, "Khoanh cái gì": ボール / 主審…). Sau bước tìm ảnh & video, tool lấy **đúng khung hình sẽ hiện trong video**,
  kẻ lưới tọa độ rồi hỏi **AI xem ảnh** (Antigravity / Gemini / Claude theo Cài đặt) vị trí đối tượng; xuất video thì vẽ dấu đúng chỗ
  (giây 0,3–2,2 của cảnh). Đổi ảnh / đoạn video / vùng cắt → tự tìm lại khi xuất. Nút **🎯 AI khoanh lại** ở bước Ảnh & video;
  ô "AI đã tìm" ở từng cảnh cho biết kết quả. AI không thấy đối tượng → cảnh đó không vẽ dấu (không đoán bừa).

## 📊 Số liệu MLB thật + 🎲 mô phỏng mùa giải (đang làm, giai đoạn 1)

- `app/mlbdata.py`: lấy WAR của mọi cầu thủ theo từng mùa từ Baseball-Reference (`war_daily_bat.txt`, `war_daily_pitch.txt`),
  quốc tịch / vị trí / thành tích đội từ MLB Stats API. Lưu ở `library/mlb/`, tự làm mới mỗi tuần.
  - `by_country("Japan")`: mọi mùa của cầu thủ sinh ở Nhật (hoặc `"South Korea"`…).
  - `peak_seasons`: mỗi người lấy 1 mùa đỉnh cao. `build_team`: xếp 9 vị trí đánh + 5 ném chính + 7 ném phụ theo vị trí họ đã chơi.
  - Mùa rút ngắn (2020: 60 trận) được quy về 162 trận.
- `app/mlbsim.py`: số trận thắng dự kiến = đội “toàn cầu thủ thay thế” (~47,6 trận) + tổng WAR, rồi chạy 10.000 mùa ngẫu nhiên
  (có dao động phong độ / chấn thương) → trung bình, khoảng thường gặp, biểu đồ phân bố, % vượt kỷ lục 116 trận.
- Máy cần mở được `www.baseball-reference.com` và `statsapi.mlb.com`.

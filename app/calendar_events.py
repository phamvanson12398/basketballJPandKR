"""📅 Lịch sự kiện theo mùa của từng lĩnh vực / từng nước + 🎂 ngày này năm xưa.

Ngày trong lịch là ngày GẦN ĐÚNG hằng năm (giải đấu đổi ngày chút ít mỗi năm) – Claude kiểm tra lại ngày chính xác
của năm nay khi gợi ý ý tưởng. Dùng để: biết trước sắp có dịp gì → làm video trước vài ngày, đăng đúng lúc mọi người đang tìm.
"""
import datetime as _dt

ALL = "*"
JA, KO, EN, UK, FR, DE = ("ja",), ("ko",), ("en",), ("en_gb",), ("fr",), ("de",)
WEST = ("en", "en_gb", "fr", "de")

# (lĩnh vực, ngôn ngữ, (tháng, ngày) bắt đầu, (tháng, ngày) kết thúc, tên cho Claude (tiếng Nhật), tên tiếng Việt[, năm])
EVENTS = [
    # ---- chung mọi lĩnh vực
    (ALL, ALL, (12, 15), (12, 31), "年末の振り返り（今年の10大ニュース・今年いちばん稼いだ人・今年の名場面）", "Tổng kết năm (10 chuyện lớn nhất, ai kiếm nhiều nhất năm, khoảnh khắc của năm)"),
    (ALL, ALL, (1, 1), (1, 10), "新年（今年の注目人物・今年起きること・〇年前の今年）", "Năm mới (nhân vật đáng chú ý năm nay, chuyện sẽ xảy ra trong năm)"),
    # ---- ⚾ bóng chày
    (("baseball",), JA, (1, 8), (1, 31), "自主トレ・新年の目標・年俸の使い道", "Tự tập đầu năm, mục tiêu năm mới, tiêu lương vào đâu"),
    (("baseball",), JA, (2, 1), (2, 28), "プロ野球 春季キャンプ（宮崎・沖縄）", "Trại huấn luyện mùa xuân NPB (Miyazaki, Okinawa)"),
    (("baseball",), JA, (3, 18), (3, 31), "春のセンバツ高校野球（甲子園）", "Giải bóng chày học sinh mùa xuân (Koshien)"),
    (("baseball",), ("ja", "ko"), (3, 22), (4, 5), "プロ野球・KBO開幕", "Khai mạc mùa giải NPB / KBO"),
    (("baseball",), ("ja", "ko", "en"), (3, 20), (4, 3), "MLB開幕（日本人・韓国人選手の初登板・初打席）", "Khai mạc MLB (cầu thủ Nhật / Hàn ra sân lần đầu)"),
    (("baseball",), JA, (7, 15), (7, 28), "プロ野球オールスター", "All-Star NPB"),
    (("baseball",), ("ja", "en", "ko"), (7, 10), (7, 18), "MLBオールスター・ホームランダービー", "All-Star MLB, Home Run Derby"),
    (("baseball",), JA, (8, 5), (8, 24), "夏の甲子園", "Giải Koshien mùa hè"),
    (("baseball",), JA, (10, 1), (10, 18), "クライマックスシリーズ・戦力外通告", "Climax Series, cầu thủ bị thanh lý hợp đồng"),
    (("baseball",), JA, (10, 18), (10, 30), "プロ野球ドラフト会議（指名・契約金）", "Draft NPB (được chọn, tiền ký hợp đồng)"),
    (("baseball",), JA, (10, 24), (11, 5), "日本シリーズ", "Japan Series"),
    (("baseball",), ("ja", "ko", "en"), (10, 1), (11, 3), "MLBポストシーズン・ワールドシリーズ", "Playoff MLB, World Series"),
    (("baseball",), ("ja", "ko", "en"), (11, 10), (11, 25), "MLBアワード（MVP・サイ・ヤング賞・新人王）", "Giải thưởng MLB (MVP, Cy Young, tân binh)"),
    (("baseball",), JA, (11, 15), (12, 31), "契約更改（年俸アップ・ダウン、保留、億超え）", "Đàm phán lại hợp đồng (tăng/giảm lương, vượt 100 triệu yên)"),
    (("baseball",), JA, (11, 1), (12, 20), "FA・移籍・人的補償・現役引退", "FA, chuyển đội, giải nghệ"),
    (("baseball",), ("ja", "ko", "en"), (11, 20), (1, 25), "MLBのFA・ポスティング移籍（日本・韓国選手の契約額）", "FA / posting sang MLB (hợp đồng cầu thủ Nhật / Hàn)"),
    (("baseball",), KO, (9, 10), (9, 22), "KBO新人ドラフト", "Draft tân binh KBO"),
    (("baseball",), KO, (10, 5), (11, 5), "KBOポストシーズン・韓国シリーズ", "Playoff KBO, Korean Series"),
    (("baseball",), KO, (11, 10), (1, 20), "KBOのFA・年俸交渉", "FA và đàm phán lương KBO"),
    (("baseball",), KO, (12, 5), (12, 14), "KBOゴールデングラブ賞", "Giải Găng tay vàng KBO"),
    # ---- 🏀 bóng rổ
    (("basketball",), ALL, (10, 18), (10, 31), "NBA開幕", "Khai mạc NBA"),
    (("basketball",), ALL, (1, 28), (2, 8), "NBAトレード期限", "Hạn chót trao đổi cầu thủ NBA"),
    (("basketball",), ALL, (2, 10), (2, 20), "NBAオールスター", "All-Star NBA"),
    (("basketball",), ALL, (4, 15), (6, 22), "NBAプレーオフ・ファイナル", "Playoff và chung kết NBA"),
    (("basketball",), ALL, (6, 20), (7, 10), "NBAドラフト・FA（契約額）", "Draft NBA, thị trường FA (giá hợp đồng)"),
    (("basketball",), JA, (10, 1), (10, 10), "Bリーグ開幕", "Khai mạc B.League"),
    (("basketball",), JA, (5, 15), (6, 1), "Bリーグ チャンピオンシップ・ファイナル", "Chung kết B.League"),
    (("basketball",), KO, (10, 15), (10, 25), "KBL開幕", "Khai mạc KBL"),
    (("basketball",), KO, (4, 15), (5, 15), "KBLプレーオフ・チャンピオン決定戦", "Playoff và chung kết KBL"),
    (("basketball",), JA, (12, 20), (12, 29), "ウインターカップ（高校バスケ）", "Winter Cup (bóng rổ học sinh)"),
    # ---- ⚽ bóng đá
    (("soccer",), ALL, (1, 1), (1, 31), "冬の移籍市場（移籍金）", "Kỳ chuyển nhượng mùa đông (phí chuyển nhượng)"),
    (("soccer",), ALL, (6, 15), (8, 31), "夏の移籍市場（移籍金・年俸）", "Kỳ chuyển nhượng mùa hè (phí, lương)"),
    (("soccer",), ALL, (5, 25), (6, 5), "UEFAチャンピオンズリーグ決勝", "Chung kết Champions League"),
    (("soccer",), ALL, (9, 20), (10, 31), "バロンドール（候補・発表）", "Quả bóng vàng (đề cử, công bố)"),
    (("soccer",), ("en", "en_gb", "ja", "ko"), (8, 8), (8, 20), "プレミアリーグ開幕", "Khai mạc Premier League"),
    (("soccer",), UK, (12, 24), (12, 28), "ボクシングデーの試合", "Vòng đấu Boxing Day"),
    (("soccer",), UK, (5, 10), (5, 25), "FAカップ決勝・プレミア最終節", "Chung kết FA Cup, vòng cuối Premier League"),
    (("soccer",), DE, (8, 15), (8, 31), "ブンデスリーガ開幕", "Khai mạc Bundesliga"),
    (("soccer",), DE, (12, 18), (1, 12), "ブンデスリーガの冬休み", "Kỳ nghỉ đông Bundesliga"),
    (("soccer",), DE, (5, 18), (5, 30), "DFBポカール決勝", "Chung kết DFB-Pokal"),
    (("soccer",), DE, (9, 20), (10, 15), "クロップ監督のドイツ代表・ネーションズリーグ", "Tuyển Đức của HLV Klopp, Nations League"),
    (("other",), DE + UK, (12, 8), (1, 4), "ダーツ世界選手権（ロンドン・アリーパリー）", "Giải vô địch thế giới phi tiêu (Ally Pally, London)"),
    (("other",), DE, (12, 26), (1, 7), "ジャンプ週間（Vierschanzentournee）", "Tuần lễ nhảy cầu trượt tuyết 4 ngọn đồi (Vierschanzentournee)"),
    (("other",), DE, (1, 2), (1, 31), "ハンドボール世界選手権2027（ドイツ開催・1/13〜31、開幕ミュンヘン・決勝ケルン）",
     "World Cup bóng ném 2027 tại Đức (13–31/1, khai mạc München, chung kết Köln)", 2027),
    (("other",), DE, (11, 25), (3, 20), "バイアスロン・ワールドカップ（ドイツで人気の冬の競技）", "Biathlon World Cup (môn mùa đông được người Đức mê nhất)"),
    (("basketball",), DE, (9, 1), (9, 15), "ドイツ代表のEuroBasket 2025優勝から1年", "1 năm ngày Đức vô địch EuroBasket 2025", 2026),
    (("soccer",), FR, (8, 8), (8, 20), "リーグ・アン開幕", "Khai mạc Ligue 1"),
    (("soccer",), FR, (5, 5), (5, 25), "フランス杯決勝", "Chung kết Coupe de France"),
    (("soccer",), JA, (2, 10), (2, 28), "Jリーグ開幕", "Khai mạc J.League"),
    (("soccer",), JA, (12, 25), (1, 13), "全国高校サッカー選手権", "Giải bóng đá học sinh toàn quốc"),
    (("soccer",), KO, (2, 25), (3, 8), "Kリーグ開幕", "Khai mạc K League"),
    (("soccer",), ALL, (6, 1), (7, 31), "女子ワールドカップ2027（ブラジル）", "World Cup nữ 2027 (Brazil)", 2027),
    # ---- 🏆 sumo (giải đấu: xem basho_hint) – thêm dịp ngoài giải
    (("sumo",), JA, (12, 20), (12, 31), "初場所の番付予想・今年の大相撲の振り返り", "Dự đoán bảng xếp hạng giải đầu năm, tổng kết sumo năm nay"),
    # ---- 🎤 idol / K-pop / tạp kỹ
    (("idol", "kpop"), JA, (11, 10), (11, 25), "紅白歌合戦の出場者発表", "Công bố nghệ sĩ dự Kohaku"),
    (("idol", "kpop", "showa_star"), JA, (12, 25), (12, 31), "紅白歌合戦・日本レコード大賞", "Kohaku, Japan Record Awards"),
    (("kpop",), ALL, (11, 18), (11, 30), "MAMAアワード", "Lễ trao giải MAMA"),
    (("kpop",), ALL, (11, 28), (12, 10), "MMA（メロン・ミュージック・アワード）", "Melon Music Awards"),
    (("kpop",), ALL, (12, 18), (12, 31), "年末の歌謡祭（KBS歌謡大祝祭・SBS歌謡大典・MBC歌謡大祭典）", "Đại nhạc hội cuối năm KBS / SBS / MBC"),
    (("kpop",), ALL, (1, 3), (1, 12), "ゴールデンディスクアワード", "Golden Disc Awards"),
    (("owarai",), JA, (12, 10), (12, 28), "M-1グランプリ決勝", "Chung kết M-1 Grand Prix"),
    (("owarai",), JA, (9, 25), (10, 15), "キングオブコント", "King of Conte"),
    (("owarai",), JA, (3, 1), (3, 15), "R-1グランプリ", "R-1 Grand Prix"),
    (("owarai",), JA, (12, 1), (12, 15), "THE W（女芸人No.1決定戦）", "THE W (nữ nghệ sĩ hài)"),
    # ---- 🏇 đua ngựa
    (("horse",), JA, (12, 15), (12, 28), "有馬記念（ファン投票・賞金）", "Arima Kinen (bình chọn của fan, tiền thưởng)"),
    (("horse",), JA, (11, 18), (11, 30), "ジャパンカップ", "Japan Cup"),
    (("horse",), JA, (5, 20), (6, 2), "日本ダービー", "Japanese Derby"),
    (("horse",), JA, (4, 1), (4, 14), "桜花賞・皐月賞", "Oka Sho, Satsuki Sho"),
    (("horse",), JA, (10, 15), (11, 3), "菊花賞・天皇賞（秋）", "Kikuka Sho, Tenno Sho (mùa thu)"),
    (("horse",), ("ja", "fr"), (9, 25), (10, 8), "凱旋門賞", "Prix de l'Arc de Triomphe"),
    (("horse",), EN, (4, 25), (5, 6), "ケンタッキーダービー", "Kentucky Derby"),
    (("horse",), UK, (4, 1), (4, 14), "グランドナショナル", "Grand National"),
    (("horse",), UK, (6, 10), (6, 22), "ロイヤルアスコット", "Royal Ascot"),
    # ---- 🎮 esports
    (("esports",), ALL, (10, 1), (11, 10), "LoL世界大会（Worlds）", "Chung kết thế giới LMHT (Worlds)"),
    (("esports",), ALL, (7, 5), (8, 25), "Esports World Cup・EVO", "Esports World Cup, EVO"),
    # ---- 🥊 boxing / võ
    (("boxing",), JA, (12, 20), (12, 31), "大晦日の格闘技（RIZINなど）", "Võ thuật đêm giao thừa (RIZIN...)"),
    # ---- ⛳ golf, 🎾 tennis…
    (("golf",), ALL, (4, 3), (4, 14), "マスターズ", "The Masters"),
    (("golf",), ALL, (6, 10), (6, 22), "全米オープン（ゴルフ）", "US Open (golf)"),
    (("golf",), ALL, (7, 12), (7, 22), "全英オープン", "The Open"),
    (("golf",), JA, (11, 25), (12, 8), "賞金王・賞金女王決定（日本ツアー最終戦）", "Vua tiền thưởng (giải cuối tour Nhật)"),
    (("tennis",), ALL, (1, 10), (1, 31), "全豪オープン", "Úc mở rộng"),
    (("tennis",), ALL, (5, 20), (6, 9), "全仏オープン", "Pháp mở rộng (Roland-Garros)"),
    (("tennis",), ALL, (6, 25), (7, 15), "ウィンブルドン", "Wimbledon"),
    (("tennis",), ALL, (8, 22), (9, 10), "全米オープン（テニス）", "Mỹ mở rộng"),
    (("tennis",), ALL, (11, 8), (11, 20), "ATPファイナルズ", "ATP Finals"),
    (("figure",), ALL, (12, 3), (12, 15), "グランプリファイナル", "Grand Prix Final"),
    (("figure",), JA, (12, 18), (12, 28), "全日本選手権（フィギュア）", "Giải vô địch toàn Nhật (trượt băng)"),
    (("figure",), ALL, (3, 18), (3, 31), "世界選手権（フィギュア）", "Giải vô địch thế giới (trượt băng)"),
    (("volleyball",), JA, (1, 3), (1, 14), "春高バレー", "Haru-Kou (bóng chuyền học sinh)"),
    (("volleyball",), JA, (10, 8), (10, 20), "SVリーグ開幕", "Khai mạc SV.League"),
    (("tabletennis",), JA, (1, 18), (1, 30), "全日本卓球選手権", "Giải bóng bàn toàn Nhật"),
    (("badminton",), KO + JA, (12, 5), (12, 22), "BWFワールドツアーファイナル（年間上位だけが出る最終戦）", "BWF World Tour Finals (giải cuối năm)"),
    (("badminton",), KO + JA, (3, 5), (3, 20), "全英オープン（バドミントン最古の大会）", "Giải cầu lông Toàn Anh (All England)"),
    (("archery",), KO, (3, 1), (4, 30), "アーチェリー韓国代表選抜戦（五輪より難しいと言われる）", "Tuyển chọn quốc gia bắn cung Hàn (khó hơn Olympic)"),
    (("shorttrack",), KO, (10, 15), (12, 20), "ショートトラック・ワールドツアー", "Short track World Tour"),
    (("shorttrack",), KO, (3, 5), (3, 25), "ショートトラック世界選手権", "Giải vô địch thế giới short track"),
    (("rugby",), ("en_gb", "fr", "ja"), (2, 1), (3, 20), "シックス・ネーションズ", "Six Nations"),
    (("rugby",), ALL, (9, 25), (11, 15), "ラグビーワールドカップ2027（オーストラリア）", "World Cup bóng bầu dục 2027 (Úc)", 2027),
    (("rugby",), JA, (12, 10), (12, 25), "リーグワン開幕", "Khai mạc League One"),
    (("ekiden",), JA, (12, 10), (1, 3), "箱根駅伝（区間エントリー・本番1月2〜3日）", "Hakone Ekiden (đăng ký chặng, thi 2–3/1)"),
    (("ekiden",), JA, (1, 1), (1, 1), "ニューイヤー駅伝", "New Year Ekiden"),
    (("ekiden",), JA, (10, 8), (11, 8), "出雲駅伝・全日本大学駅伝", "Izumo Ekiden, Ekiden đại học toàn Nhật"),
    (("motorsport",), ALL, (3, 1), (3, 20), "F1開幕", "Khai mạc F1"),
    (("motorsport",), JA, (3, 28), (4, 10), "F1日本グランプリ（鈴鹿）", "F1 GP Nhật Bản (Suzuka)"),
    (("motorsport",), ALL, (5, 20), (6, 1), "F1モナコGP", "F1 GP Monaco"),
    (("motorsport",), ("fr", "ja", "en_gb"), (6, 8), (6, 18), "ル・マン24時間", "24 giờ Le Mans"),
    (("motorsport",), ALL, (11, 28), (12, 10), "F1最終戦・王者決定", "Chặng cuối F1, xác định nhà vô địch"),
    # ---- 🏈 NFL, 🏏 cricket, 🚴 xe đạp
    (("nfl",), ALL, (9, 3), (9, 14), "NFL開幕", "Khai mạc NFL"),
    (("nfl",), ALL, (11, 20), (11, 30), "サンクスギビングの試合", "Trận đấu Lễ Tạ ơn"),
    (("nfl",), ALL, (1, 8), (1, 31), "NFLプレーオフ", "Playoff NFL"),
    (("nfl",), ALL, (2, 1), (2, 14), "スーパーボウル（ハーフタイムショー・CM料金）", "Super Bowl (show giữa giờ, giá quảng cáo)"),
    (("nfl",), ALL, (3, 8), (3, 20), "NFLのFA（契約額）", "Thị trường FA NFL (giá hợp đồng)"),
    (("nfl",), ALL, (4, 20), (5, 1), "NFLドラフト", "Draft NFL"),
    (("cricket",), ALL, (3, 18), (5, 31), "IPL", "Giải IPL"),
    (("cricket",), UK, (7, 28), (8, 31), "ザ・ハンドレッド", "The Hundred"),
    (("cricket",), UK, (12, 24), (12, 30), "ボクシングデー・テスト", "Boxing Day Test"),
    (("cricket",), ALL, (10, 1), (11, 30), "クリケット・ワールドカップ2027（南アフリカ）", "World Cup cricket 2027 (Nam Phi)", 2027),
    (("cycling",), ALL, (7, 1), (7, 28), "ツール・ド・フランス", "Tour de France"),
    (("cycling",), ALL, (5, 5), (6, 1), "ジロ・デ・イタリア", "Giro d'Italia"),
    (("cycling",), ALL, (8, 20), (9, 14), "ブエルタ・ア・エスパーニャ", "Vuelta a España"),
    (("cycling",), ALL, (4, 5), (4, 15), "パリ〜ルーベ", "Paris–Roubaix"),
    # ---- người giàu, Showa, kiến thức…
    # ---- ngách mới Nhật / Hàn
    (("prowres",), JA, (12, 28), (1, 6), "新日本プロレス 1.4東京ドーム大会", "Đại hội Tokyo Dome 4/1 của New Japan"),
    (("prowres",), JA, (7, 10), (8, 20), "G1 CLIMAX の季節", "Mùa giải G1 Climax"),
    (("keirin",), JA, (12, 10), (12, 31), "KEIRINグランプリ・ボートレースグランプリ（年末の大一番）", "KEIRIN Grand Prix, Boat Race Grand Prix cuối năm"),
    (("shogi",), JA, (4, 5), (6, 30), "将棋 名人戦", "Danh nhân chiến shogi"),
    (("shogi",), JA, (10, 1), (12, 20), "将棋 竜王戦", "Long vương chiến shogi"),
    (("celeb",), JA, (12, 1), (12, 31), "M-1グランプリ・紅白・年末特番（今年ブレイクした人の下積み）", "M-1, Kohaku, chương trình cuối năm (người nổi lên trong năm)"),
    (("celeb", "trot"), KO, (12, 15), (12, 31), "放送3社の年末授賞式（演技・芸能・歌謡）", "Lễ trao giải cuối năm của 3 đài Hàn"),
    (("lottery",), JA, (11, 20), (1, 5), "年末ジャンボ宝くじ（発売〜抽せん）", "Xổ số Jumbo cuối năm (bán vé – quay số)"),
    (("lottery",), JA, (7, 1), (8, 20), "サマージャンボ宝くじ", "Xổ số Jumbo mùa hè"),
    (("tycoon",), ALL, (3, 28), (4, 10), "フォーブス世界長者番付", "Danh sách tỷ phú Forbes"),
    (("train_car",), JA, (3, 1), (3, 20), "ダイヤ改正（引退する車両・ラストラン）", "Đổi lịch chạy tàu (tàu nghỉ hưu, chuyến cuối)"),
    (("jp_tech",), ALL, (1, 3), (1, 12), "CES（新製品）", "Triển lãm CES (sản phẩm mới)"),
    (("history", "showa_life", "showa_star"), JA, (8, 6), (8, 15), "終戦の日・原爆の日", "Ngày kết thúc chiến tranh, ngày bom nguyên tử"),
    (("history", "showa_life"), JA, (12, 5), (12, 8), "真珠湾攻撃（開戦）の日", "Ngày Trân Châu Cảng (khai chiến)"),
    (("showa_life", "showa_star", "history"), JA, (8, 10), (8, 16), "お盆", "Lễ Obon"),
    (("history",), KO, (8, 10), (8, 15), "光復節", "Ngày Quang phục (15/8)"),
    (("history",), FR, (7, 10), (7, 14), "革命記念日（7月14日）", "Quốc khánh Pháp (14/7)"),
    (("history",), UK, (11, 1), (11, 11), "リメンブランス・デー", "Remembrance Day"),
    (("history",), EN, (7, 1), (7, 4), "独立記念日（7月4日）", "Ngày Độc lập Mỹ (4/7)"),
]


def _date(y: int, md: tuple[int, int]) -> _dt.date:
    m, d = md
    try:
        return _dt.date(y, m, d)
    except ValueError:
        return _dt.date(y, m, 28)


def _windows(ev, today: _dt.date):
    """Khoảng ngày của sự kiện trong năm nay / năm sau (sự kiện vắt qua năm mới tính đúng)."""
    only = ev[6] if len(ev) > 6 else None
    for y in (today.year - 1, today.year, today.year + 1):
        a = _date(y, ev[2])
        b = _date(y if ev[3] >= ev[2] else y + 1, ev[3])
        if only and a.year != only and b.year != only:
            continue
        yield a, b


def upcoming(lang: str, sport: str, today: _dt.date | None = None, days: int = 30) -> list[dict]:
    """Các dịp đang diễn ra hoặc sắp tới trong `days` ngày của lĩnh vực + nước này (gồm cả 6 giải sumo)."""
    today = today or _dt.date.today()
    end = today + _dt.timedelta(days=days)
    evs = list(EVENTS)
    if sport == "sumo":
        from .extras import BASHO
        for m, name, place in BASHO:
            evs.append((("sumo",), ALL, (m, 8), (m, 28), f"大相撲{name}（{place}）", f"Giải sumo {name} ({place})"))
            pm = 12 if m == 1 else m - 1
            evs.append((("sumo",), JA, (pm, 22), (pm, 28), f"{name}の番付発表（昇進・新入幕）", f"Công bố bảng xếp hạng {name} (thăng hạng)"))
    out, seen = [], set()
    for ev in evs:
        sp, lg = ev[0], ev[1]
        if sp != ALL and sport not in sp:
            continue
        if lg != ALL and lang not in lg:
            continue
        for a, b in _windows(ev, today):
            if b < today or a > end:
                continue
            key = (ev[4], a)
            if key in seen:
                continue
            seen.add(key)
            now = a <= today <= b
            out.append({"name": ev[4], "name_vi": ev[5], "start": a.isoformat(), "end": b.isoformat(),
                        "now": now, "days": 0 if now else (a - today).days,
                        "label_vi": "đang diễn ra" if now else f"còn {(a - today).days} ngày"})
    out.sort(key=lambda x: (x["days"], x["start"]))
    return out

"""Thư viện kịch bản mẫu: kịch bản của các video nhiều view (đối thủ) để AI học BỐ CỤC & GIỌNG VĂN.
AI chỉ tham khảo cách viết, không chép nội dung/câu chữ. Bạn thêm/xóa trong Cài đặt.
Lưu ở library/reference_scripts.json."""
import json
import threading
import time
import uuid

from .config import ROOT

FILE = ROOT / "library" / "reference_scripts.json"
_lock = threading.Lock()

# 3 kịch bản đã phân tích (phụ đề đã sửa lỗi nhận dạng giọng nói)
DEFAULTS = [
    {"id": "umpire_revenge", "title": "資格なき審判を懲らしめたMLB捕手の復讐劇", "lang": "ja", "genre": "sports",
     "sport": "baseball", "kind": "incident", "views": "",
     "note": "Sự cố / kịch tính trên sân: cảnh cao trào lên đầu + 'nhìn thì như tai nạn nhưng thật ra là báo thù' → quay lại từ đầu, "
             "dựng phản diện (trọng tài bắt ép) → căng dần (đuổi khỏi sân trong 1 phút) → kể lại cao trào thật chi tiết → "
             "phản diện bị trừng phạt → kết bằng câu hỏi 2 lựa chọn, không trả lời.",
     "text": "時速148キロのボールが、主審を正確に直撃した。しかし、一見すると事故に見えるこの出来事の裏には、"
             "周到に準備された復讐が隠されていた。この日の試合では、この審判がタイガースの投手のストライクを、次々とボールと判定していた。"
             "さらに納得できないのは、ほぼ同じコースへの投球なのに、相手チームにはストライクが与えられていたことだ。"
             "あまりにも理不尽な判定に、タイガースの選手たちは次第に我慢の限界を迎えていた。そして再び微妙な判定が下されると、"
             "ついに捕手が我慢できなくなり、審判に激しく抗議した。しかし、判定が覆るどころか、そのまま退場を宣告されてしまった。"
             "さらに選手をかばおうと抗議に出た監督も、ほとんど言葉を発する間もなく退場処分となった。"
             "わずか1分足らずの間に、捕手と監督が相次いで退場となり、タイガースの選手たちは完全に怒りを爆発させた。そして、"
             "時速148キロの速球が投じられたその瞬間、捕手はボールを捕り損ねた。その結果、速球はそのまま主審を直撃した。"
             "先ほどまで強気な態度を見せていた審判は、痛みでその場にしゃがみ込み、なかなか立ち上がることができなかった。"
             "果たしてこれは本当に事故だったのか。それとも復讐だったのか？"},
    {"id": "sumo_kensho", "title": "懸賞1本7万円。だが勝ち力士が土俵で受け取る現金は1万円だけ（大相撲）", "lang": "ja",
     "genre": "sports", "sport": "sumo", "kind": "sumo_money", "views": "",
     "note": "Sumo – TIỀN & HẬU TRƯỜNG: cảnh quen thuộc trên TV (xấp phong bì 懸賞) → con số thật → kỷ lục (số) → "
             "'その中身が実は変わっていた' → chia ra từng khoản → thay đổi gần đây (năm) + lý do theo báo → 1 ý nghĩa nghi lễ nhỏ → "
             "kỷ lục hiện tại → thay đổi sắp tới → kết bằng cảnh quen thuộc với ý nghĩa mới. Câu ngắn, thể thường (だ).",
     "text": "懸賞1本7万円。だが勝ち力士が土俵で受け取る現金は1万円だけだ。九州場所は過去最多の2550本。前年超えは20場所連続だ。"
             "さらに今年の秋場所は1場所で史上最多の3688本だった。昭和の頃から勝った力士は手刀を切って袋を受け取ってきた。"
             "テレビで見てきたあの分厚い束。その中身が実は変わっていた。1本7万円の懸賞。その理由は袋に入る前の差し引きにある。"
             "協会の手数料1万円を引き、3万円は税金用に積み立てられる。それでも袋の中身は長く3万円とされてきた。"
             "ところが2025年夏場所から、現金は1万円に減り、残りは振り込みになった。報道によると、現金を持ち歩く危険を"
             "力士会が心配していたという。左、右、中央と切る手刀は、三柱の神への礼とされる。今場所の申し込み最多は大の里の224本だった。"
             "来年1月からは幕内優勝賞金も2000万円へ倍増する。テレビで見たあの分厚い束も、懸賞7万円のほんの一部にすぎなかった。"},
    {"id": "arenado_comeback", "title": "ノーラン・アレナドがフェニックスでよみがえった（復活）", "lang": "ja", "genre": "sports",
     "sport": "baseball", "kind": "comeback", "views": "",
     "note": "Kiểu HỒI SINH: kết luận ngay câu đầu → thời đỉnh cao (con số) → sa sút từng năm (con số) → 'chưa hết đâu' → "
             "chuyển đội → mùa trở lại (con số, 'lần đầu sau X năm') → chuyện mới đáng chú ý + lý do → kết lại địa danh câu đầu.",
     "text": "ノーラン・アレナドがフェニックスでよみがえった。かつて10年連続ゴールドグラブ賞をつかみ、打撃でも40本塁打を"
             "複数回記録するなど、メジャーの歴史に残る活躍を続けてきた男、ノーラン・アレナド。そんなアレナドも30代に入り、"
             "2024年にはOPS.719、2025年には12本塁打、OPS.666にまで成績が低下していた。しかしアレナドはまだ終わっていなかった。"
             "2025年シーズン終了後にダイヤモンドバックスへ移籍し、フェニックスの地でアレナドはその実力を再び証明する。"
             "2026年シーズン、アレナドは152試合に出場し、打率2割5分5厘、30本塁打、86打点、OPS.806を記録。"
             "30本塁打以上を記録したのは2022年以来、実に4年ぶり。かつての強打者が再びその長打力を取り戻した。"
             "そして興味深いのは、ダイヤモンドバックスが2027年シーズンに向けて、アレナドのファーストでの起用も検討しているということ。"
             "その理由としては、アレナドの守備の負担を減らすため、そしてチームの打線強化のために、獲得候補に幅を生み出すためといった"
             "理由が挙げられる。アレナド本人もこの構想には前向きで、あくまでサードを離れるわけではなく、ファーストとの兼任が想定されている。"
             "35歳になってもまだ終わらない。それどころか、初のファースト挑戦に意欲的なアレナド。"
             "フェニックスの地で復活を遂げたノーラン・アレナドは、今もなお存在感を示している。"},
    {"id": "verlander_farewell", "title": "バーランダーは最後までバーランダーだった（引退）", "lang": "ja", "genre": "sports",
     "sport": "baseball", "kind": "farewell", "views": "",
     "note": "Kiểu CHIA TAY GIẢI NGHỆ: câu đầu = câu cuối ('XはXだった') → ngày giải nghệ → tầm vóc → sự nghiệp theo năm (con số) → "
             "'そして驚くべきことに' kỷ lục tuổi già → mùa cuối: chấn thương, thông báo → trận cuối: ngày, thông số, khoảnh khắc xúc động, "
             "kết quả → thành tích cả sự nghiệp → 1 con số biểu tượng của trận cuối → lặp lại câu đầu.",
     "text": "バーランダーは最後までバーランダーだった。2026年9月、一時代を築いた男がユニフォームを脱いだ。"
             "メジャーの歴史にその名前を刻み、殿堂入りが確実視される男、ジャスティン・バーランダー。"
             "2005年、彼はタイガースでメジャーデビュー。翌2006年には新人王を獲得。そして2011年には24勝、防御率2.40、250奪三振で"
             "サイ・ヤング賞とMVPを同時受賞。さらに2019年には300奪三振を記録し、2度目のサイ・ヤング賞。そして驚くべきことに、"
             "39歳を迎えた2022年にも18勝、防御率1.75で3度目のサイ・ヤング賞。まさしく彼は現代のMLBにおいて生きる伝説だった。"
             "そして2026年、バーランダーはその伝説が始まった地、デトロイトへ戻り、タイガースのユニフォームに再び袖を通した。"
             "しかし43歳となっていた彼は股関節やハムストリングの故障に苦しみ、長期離脱を余儀なくされていた。"
             "そして2026年7月、バーランダーの今季限りでの引退が発表された。そうして迎えた9月26日、ジャスティン・バーランダーは"
             "メジャー最後のマウンドに上がった。実に半年ぶりとなるメジャーのマウンドで、バーランダーは5回3分の1を投げ、6奪三振、2失点。"
             "降板の際には7歳の娘がマウンドに駆け寄り、父親のジャスティン・バーランダーを抱きしめた。そして最後はチームもサヨナラで"
             "勝利を収め、バーランダーは21年間のメジャー生活に幕を下ろした。通算266勝、3560奪三振、防御率3.33。"
             "年齢を重ねても進化を続け、最後まで勝負にこだわり続けた男、ジャスティン・バーランダー。彼が最後のマウンドで記録した"
             "最速は95マイル。最後の最後まで、バーランダーはバーランダーだった。"},
    {"id": "tatsumi_money", "title": "毎年1000万円×4年。辰己涼介が明かした両親とのお金の問題", "lang": "ja", "genre": "sports",
     "sport": "baseball", "kind": "money", "views": "", "pin": True,
     "note": "Video nổ view nhất của kênh. Kể thẳng theo thời gian bằng câu rất ngắn; câu thoại qua lại leo thang; "
             "sub trên = câu dẫn kết bằng 「、」, sub dưới = câu trả lời; có năm cụ thể, nói rõ nguồn (YouTube của vợ), "
             "có lời phản bác của phía bố mẹ, kết bằng chính lời cầu thủ.",
     "text": "親に預けた4000万円が、返ってこなかった男。楽天の辰己涼介。プロ入り後、家族で個人事務所を作った。"
             "代表は母。収入の管理は両親に任せていた。辰己は4年間、毎年1000万円を払い込んだ。名目は結婚資金の貯金だった。"
             "ところが2023年、セリーナさんと結婚しても、一銭も戻ってこない。説明を求めると、両親の答えはこうだった。"
             "「会社のお金は、法的に父と母のお金にしてある」。辰己は思わず言った。「それって、俺の金を取ってるじゃないか」。"
             "すると返ってきたのは、「離婚したら返す」のひと言。さらに「結婚するなら4500万円くれ」とも言われたという。"
             "辰己が「欲しいなら最初から言えばよかった」と返すと、両親の答えは、まさかの「じゃあ、くれよ」。"
             "辰己はここで、両親との連絡を絶った。2024年12月、妻のYouTubeでこの経緯を告白。"
             "一方、両親側は「使い込みの事実はない」と反論している。最後に辰己はこう呼びかけた。"
             "「お金も返しましょう。老後の資金も、ためなおしましょう」"},
    {"id": "tabata", "title": "田畑一也と野村克也（野村再生工場）", "lang": "ja", "genre": "sports", "sport": "baseball",
     "views": "", "note": "Hook bằng câu thoại → khổ luyện → đảo chiều → quay lại câu thoại → kết trước–sau",
     "text": "「お前、横から投げてみろよ。」ノムさんの言葉にブチギレた田畑一也は、ダイエー時代、4年間でわずか2勝しかできず、"
             "ヤクルトへのトレードを告げられた。社会人で右肩を手術し、一度は野球を諦めて大工をしていたが、"
             "12球団最後の指名で入団した苦労人。監督のノムさんから、自身への期待は少しも感じなかった。"
             "ところがキャンプが始まると、ノムさんはやたらと田畑を褒め続けた。紅白戦でも2回を無安打に抑えると、"
             "「このキャンプの一番の収穫は田畑や」とまで語り、開幕から先発ローテに入ると、田畑は3年ぶりの先発で"
             "移籍後初勝利を挙げ、最高のスタートを切った。しかしその後は先発で3連敗。ついにはリリーフに回された田畑に、"
             "ノムさんはこう告げた。「お前、広島の山崎みたいに横から投げてみろよ。」この言葉に腹を立てた田畑は、"
             "ブルペンでわざと真上から投げ込んだ。その姿を見ていたノムさんは、何も言わずそのままマウンドへ送り出し、"
             "田畑はいつも通りのフォームで2者連続三振を奪った。試合後に呼び出され、怒られると覚悟した田畑に、"
             "ノムさんは静かにこう言った。「お前に足りなかったのは、今日みたいな闘争心だぞ。それを忘れるな。」"
             "ここから先発に定着すると、前半戦だけで2度の完封を含む7勝。監督推薦でオールスターにも出場し、"
             "移籍1年目はチームトップの12勝、翌年は15勝を挙げ、防御率2.96。チームの優勝に貢献し、古田敦也とともに"
             "最優秀バッテリー賞にも輝いた。4年で2勝の苦労人は、こうして野村再生工場の最高傑作と呼ばれるようになったのだった。"},
    {"id": "rivera", "title": "マリアノ・リベラのカットボール誕生秘話", "lang": "ja", "genre": "sports", "sport": "baseball",
     "views": "", "note": "Hook so sánh với mốc Nhật (岩瀬407) → hình ảnh quen thuộc → しかし実は偶然 → lời chính chủ → số liệu → のだった",
     "text": "岩瀬のセーブ数407ですら少なく見えるバグ。652セーブをメジャーで記録したマリアノ・リベラは、"
             "ほぼ一球種で伝説の守護神として活躍。その武器となったカットボールは、リベラの全投球の約8割を占めていたが、"
             "攻略は困難を極め、メジャーの強打者たちを次々とねじ伏せていった。しかし実はこの高速カットボールは偶然誕生。"
             "1995年のデビュー当時、先発だったリベラは結果を残せず救援へと転向。そして97年6月、ブルペンで何気なく投げた速球が"
             "スライダー回転で急激に変化。後にリベラ自身が「神から与えられたもの。自然に起こった」と振り返るように、"
             "偶然に誕生した。これを武器にその年からクローザーを任されると、不動の守護神へと君臨。"
             "引退した2013年にも44セーブを記録し、通算セーブ数652は歴代1位の大記録で、通算防御率も2.21と安定感抜群の成績。"
             "特にポストシーズンにめっぽう強く、96試合141イニングを投げ、8勝1敗42セーブ、防御率0.70と圧倒的な成績で、"
             "リベラはヤンキース一筋で、常に勝利が求められる名門チームを支え続けたのだった。"},
    {"id": "ochiai", "title": "落合博満が無表情だった本当の理由", "lang": "ja", "genre": "sports", "sport": "baseball",
     "views": "", "note": "Hook 'có một HLV…' giấu tên → hình ảnh quen → しかし実は → nguồn phỏng vấn + câu thoại → なぜ → so sánh Hoshino → định nghĩa lại hook",
     "text": "試合中どんなミスが起きても表情を変えなかった監督がいる。落合博満。中日監督時代、落合はベンチでほとんど感情を見せなかった。"
             "選手がチャンスで凡退しても、投手が打たれても、顔色ひとつ変えない。しかし実はあの無表情、感情がなかったわけではない。"
             "2011年、監督退任後のインタビューで、落合はその裏側を明かした。イニングの合間にベンチ裏へ戻ると、"
             "監督室でお茶や水を飲みながら、独り言で不満を吐き出していたという。「あんなところで、あの球打ちやがって。」"
             "そんな言葉が口をついて出るほど、内心では怒っていた。それでもベンチに戻ると、表情を切り替えた。"
             "なぜそこまで感情を隠したのか。落合は理由をこう説明している。選手は監督の顔を見ている。怒っている姿を見せれば、"
             "選手の体が動かなくなるからだ。ミスをして監督の顔色をうかがうようになれば、選手は思い切ったプレーができない。"
             "だから落合は選手にこう伝えていた。勝ち負けの責任は監督である自分が取る。選手はグラウンドで戦ってこいと。"
             "かつての中日には、星野仙一監督のように、怒りを前面に出して選手を鼓舞する指導者もいた。"
             "落合はあえてその逆を選んだ。選手を怒らないために、監督自身が怒りを飲み込む。あの無表情は、冷酷さではなかった。"
             "選手がベンチではなく目の前の勝負に集中できるようにするための、落合なりの覚悟だった。"},
    {"id": "horse_food", "title": "名馬たちの食べ物エピソード（競馬）", "lang": "ja", "genre": "sports", "sport": "horse",
     "views": "", "note": "Tuyển tập 9 con ngựa, mỗi con 2–3 câu + câu bình luận vui; kết bằng Gold Ship 'それに対して'. "
                          "〔〕 = chữ đỏ (tên ngựa) · 【】 = đỏ + to · 《》 = to",
     "text": "〔グラスワンダー〕は放牧先に生えていた《タンポポ》を食べ過ぎて《太った》。"
             "〔グラスワンダー〕の孫の〔モーリス〕は、引退式で【花束を食い漁った】。"
             "〔コントレイル〕は人参を《すりおろさないと》食べれなかった。《赤ちゃん》のようだ。"
             "アメリカ最強馬の〔ゼニヤッタ〕は【ギネスビール】が大好きでよく酔っぱらってた。なぜかギネスビール以外は飲まなかったらしい。"
             "〔トウカイテイオー〕は高級種のふじりんごが大好きで、それ以外の《品種》は食べなかった。"
             "〔ドウデュース〕は【なんでも食べる】。その辺の草も、【手紙】も食べようとしたらしい。《やぎさんか》。"
             "〔ディープ〕はインタビュー中《可愛く》していると、おやつをもらえることを知っていたから、"
             "厩務員さんと【イチャイチャ】し、愛想を振りまいていたようだ。《あざとい！》"
             "〔スーパークリーク〕は、ご飯を綺麗に《4等分》にして食べやすくしないと食べなかった。"
             "〔シンザン〕は、幕の内弁当のようにきれいに配置しないと食べなかった。"
             "それに対して、〔ゴルシ〕はご飯を水に浸して《ぐちゃぐちゃ》にして、《お茶漬け》のように食べるのが【大好きだった！！！】"},
    {"id": "inoue_olympic", "title": "井上尚弥 オリンピックを一晩で諦めた（ボクシング）", "lang": "ja", "genre": "sports",
     "sport": "boxing", "views": "", "layout": "fullscreen",
     "note": "Shorts Nhật toàn màn hình: cảnh 1 = tiêu đề 3 dòng (title1/2/3), câu nói thật → bối cảnh → đảo chiều → "
             "quyết định → dồn dập thành tích → phản ứng SNS → câu đối lập → câu hỏi giả định + 'いいねで教えて'. "
             "〈〉 = chữ vàng, 〔〕 = chữ đỏ.",
     "text": "〈井上尚弥〉\nオリンピックを\n〔一晩で諦めた〕。"
             "「〔一晩だけです〕」「翌朝には〈オリンピック〉を〔諦めていました〕」。これは〔世界最強ボクサー〕〈井上尚弥〉の言葉だ。"
             "2012年ロンドン五輪アジア予選決勝。〈井上〉はカザフスタンの〈ジャキポフ〉に〔敗れ〕、〈五輪〉への切符を〔逃した〕。"
             "しかし本人が明かした〔敗因〕は、〔実力差〕ではなかった。「練習してきたことが〔2割〕も出せませんでした」。"
             "気負って大振りになり、相手のパンチをもらった。〈実力〉で〔負けた〕のではなく、〈緊張〉で〔自滅〕した試合だった。"
             "それでも〈井上〉は一晩だけ悩み、翌朝に〔即決〕した。「〈プロに行く〉」。"
             "〈プロ転向〉から、わずか〈6戦目〉で〔世界王者〕。〈8戦目〉で〔2階級制覇〕。そして今や〔33戦全勝無敗〕の〈モンスター〉となった。"
             "SNSでは「〔2割〕しか出せなかった選手が〈ここまでなるのか〉」という声が溢れた。"
             "〈オリンピック予選〉で本気を出せなかった男が、今では〔世界最強〕の〈モンスター〉として〔君臨〕している。"
             "もし今の〈井上尚弥〉が〈オリンピック〉に出るとしたら、どうなるのか。完璧に〔圧勝するだろう〕と思う人は、いいねで教えて。"},
    {"id": "shimanagashi", "title": "島流しの刑の実態（歴史の雑学）", "lang": "ja", "genre": "history", "sport": "",
     "views": "", "note": "Kiểu kể chuyện với bạn (タメ口): 1 chủ đề đi qua các thời đại, mỗi cụm sub ~1,3 giây ở dưới ảnh, "
                          "đầu video hé lộ chuyện buồn cười nhất rồi để dành tới cuối; ảnh = tranh cổ xen hình minh họa đồ vật.",
     "text": "実は島流しの刑の実態って、かなりエグい刑だったの知ってる？これ処刑の次にヤバイ罰だったんだよね。"
             "まあ自分の頭に糞を落とされたからって、カラスを島流しにした、あの無能将軍の話は後で話すことにして。"
             "まず最初に島流しにあったのは、なんと天皇の娘。兄を好きになっちゃったせいで、当時の政治の中心奈良から、"
             "遠く離れた四国まで飛ばされる、という悲劇があったわけ。奈良や平安時代はまだ人道的だった。"
             "ちゃんとご飯食べさせてもらえたり、罪を償えば、普通の人として社会復帰もできたんだよね。"
             "ところが鎌倉時代に入ると状況が一変。政治犯をとりあえず遠くに追いやって、影響力を削ぐための手段に使われちゃう。"
             "あの〔親鸞〕や〔日蓮〕も島流しに遭ってるけど、宗教を布教しただけなのに、めっちゃ気の毒。"
             "さらに室町時代になると、ついに神様まで島流し。疫病が流行ったせいで、ちゃんと仕事しないから、"
             "という謎すぎる理由で神様が追放されちゃった。もはや人間だけの話じゃないよね、ヤバすぎ。"
             "で、江戸時代。将軍〔吉宗〕が「遠島」って言う、ガチの無期限島流しを始めちゃって、罪人たちは一生帰れない絶望的な生活に。"
             "それなのに同じ江戸時代の〔綱吉〕は、自分に糞を落としたカラスを島流しにする、という謎行動に出る。"
             "歴史を掘れば掘るほど島流しって、マジで奥が深い。"},
    # 🇩🇪 Mẫu viết tiếng Đức (tự soạn, không phải video đối thủ): dạy GIỌNG VĂN tiếng Đức nói (câu ngắn, du, số liệu, khô mà dí dỏm)
    # cho từng kiểu chuyện. only_lang: chỉ dùng cho video tiếng Đức (video Nhật / Hàn vẫn học mẫu tiếng Nhật như cũ).
    {"id": "de_klopp_zatsugaku", "title": "Heute Spieler, morgen Trainer: Wie Jürgen Klopp Trainer wurde", "lang": "de",
     "genre": "sports", "sport": "soccer", "kind": "zatsugaku", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Đức – chuyện ít ai biết: sự thật lạ ngay câu đầu → 1 câu ai cũng biết → quay về quá khứ với chi tiết lạ "
             "→ 'Der Clou:' ở giữa → kết quả bằng con số → câu kết nối lại câu đầu + câu hỏi ngắn cho người xem.",
     "text": "Jürgen Klopp war an einem Tag noch Spieler. Am nächsten war er Trainer. Den Klopp aus Dortmund und Liverpool kennst du. "
             "Aber so fing alles an. Februar 2001, Mainz 05, zweite Liga. Der Verein steht auf einem Abstiegsplatz. Der Trainer muss gehen. "
             "Und der Manager hat eine verrückte Idee: Er fragt einen Spieler aus der eigenen Kabine. Einen Abwehrspieler, 33 Jahre alt, "
             "technisch eher limitiert. Das sagt Klopp übrigens selbst. Der Clou: Klopp hatte nebenbei Sportwissenschaft studiert. "
             "Seine Diplomarbeit? Über Walking. Kein Witz. Mainz hält die Klasse. Drei Jahre später steigt der Verein zum ersten Mal "
             "in seiner Geschichte in die Bundesliga auf. Mit dem Mann, der eigentlich nur aushelfen sollte. Danach Dortmund: "
             "zwei Meisterschaften. Dann Liverpool: Champions League und die erste Meisterschaft seit 30 Jahren. "
             "Angefangen hat das alles mit einem Anruf in der eigenen Kabine. Hättest du's gewusst?"},
    {"id": "de_maske_zatsugaku", "title": "Wie Henry Maske ein Lied zum Hit gemacht hat", "lang": "de",
     "genre": "sports", "sport": "boxing", "kind": "zatsugaku", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Đức – boxing, chuyện ít ai biết: sự thật lạ ngay câu đầu → bối cảnh thời đó (con số khán giả TV) → "
             "đêm chia tay → 'Der Clou:' → kết quả bất ngờ → 11 năm sau → câu kết nối lại câu đầu + câu hỏi.",
     "text": "Ein Boxer hat in Deutschland einen Song zum Hit gemacht. Ohne einen einzigen Ton zu singen. Henry Maske. "
             "Olympiasieger 1988 für die DDR, später Weltmeister im Halbschwergewicht. In den Neunzigern sitzt halb Deutschland "
             "am Samstagabend vor dem Fernseher, wenn er boxt. Sie nennen ihn den Gentleman. Im November 1996 soll sein Abschiedskampf "
             "steigen, gegen den Amerikaner Virgil Hill. Und für seinen Einmarsch wünscht er sich ein Lied, das kaum jemand kennt: "
             "Time to Say Goodbye. Der Clou: Maske verliert. Nach Punkten. Es ist die einzige Niederlage seiner Karriere. "
             "Aber das Lied geht nicht mehr weg. Ein paar Wochen später steht es ganz oben in den deutschen Charts. "
             "Und es kommt noch besser. Elf Jahre später, mit 43, steigt Maske noch einmal in den Ring. Gegen wen? Virgil Hill. "
             "Diesmal gewinnt er. Ein Lied zum Abschied, und dann doch kein Abschied. Hättest du's gewusst?"},
    # 🇫🇷 / 🇬🇧 Mẫu viết tiếng Pháp / tiếng Anh (Anh) – tự soạn, chỉ dùng cho video cùng ngôn ngữ (như mẫu tiếng Đức)
    {"id": "fr_fontaine_zatsugaku", "title": "Treize buts avec des chaussures prêtées : Just Fontaine", "lang": "fr",
     "genre": "sports", "sport": "soccer", "kind": "zatsugaku", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Pháp – chuyện ít ai biết: sự thật lạ + con số ngay câu đầu → bối cảnh → 'Le détail fou :' → chuỗi con số → kỷ lục tới nay → kết nối lại câu đầu + câu hỏi.",
     "text": "Il a marqué treize buts en une seule Coupe du monde. Avec des chaussures prêtées. Just Fontaine. Suède, 1958. Au départ, il n'est même pas sûr de jouer : il est remplaçant. Mais un attaquant se blesse, et Fontaine entre dans l'équipe. Le détail fou : ses propres chaussures sont abîmées. Il emprunte celles d'un coéquipier. Et avec ces crampons-là, il marque contre le Paraguay, contre l'Écosse, contre l'Irlande du Nord, contre le Brésil de Pelé, contre l'Allemagne. Six matchs, treize buts. Plus de soixante ans plus tard, personne n'a fait mieux en une seule édition. Et pourtant, sa carrière s'arrête à 28 ans, après deux fractures de la jambe. Treize buts, des chaussures prêtées, et un record qui tient toujours. Vous le saviez ?"},
    {"id": "fr_mbappe_money", "title": "Le gamin de Bondy qui a donné ses primes de Coupe du monde", "lang": "fr",
     "genre": "sports", "sport": "soccer", "kind": "money", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Pháp – tuổi thơ, gia đình & tiền: kết cục + chi tiết bất ngờ ngay câu đầu → tên → nơi lớn lên, bố, mẹ (câu rất ngắn) → năm, con số → 'Et là,' chi tiết tiền → kết nối lại nguồn gốc.",
     "text": "Champion du monde à 19 ans. Et il n'a pas gardé ses primes. Kylian Mbappé. Il grandit à Bondy, en Seine-Saint-Denis. Son père, Wilfried, entraîne les jeunes du club de la ville. Sa mère, Fayza, a joué au handball en première division. Le petit Kylian passe ses journées au stade, au bord du terrain de son père. Dans sa chambre, des posters de Cristiano Ronaldo. Été 2018, en Russie. Il marque quatre buts, dont un en finale. La France est championne du monde. Et là, on apprend un détail : ses primes de match de la Coupe du monde, il les donne. À une association, Premiers de Cordée, qui fait faire du sport à des enfants hospitalisés. Le gamin de Bondy n'avait pas oublié d'où il venait."},
    {"id": "fr_zidane_comeback", "title": "Zidane avait dit adieu aux Bleus. Puis il est revenu.", "lang": "fr",
     "genre": "sports", "sport": "soccer", "kind": "comeback", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Pháp – hồi sinh / tái xuất: kết luận ngay câu đầu → ngày giải nghệ, tuổi → đội sa sút → ngày trở lại → chuỗi trận bằng con số → câu kết lặp lại ý câu đầu.",
     "text": "Il avait dit adieu aux Bleus. Un an plus tard, il est revenu, et il a emmené la France jusqu'en finale. Zinédine Zidane. Été 2004, après l'Euro au Portugal, il annonce sa retraite internationale. Il a 32 ans. Sans lui, les Bleus galèrent en qualifications pour la Coupe du monde 2006. Des matchs nuls, une qualification en danger. Août 2005 : Zidane revient. Avec lui, Claude Makélélé et Lilian Thuram. La France se qualifie. Et en Allemagne, à 34 ans, il redevient Zidane. Un but contre l'Espagne en huitièmes. Un récital contre le Brésil en quarts. Le penalty de la victoire contre le Portugal en demie. En finale, il ouvre le score d'une panenka. La suite, vous la connaissez. Mais il repart avec le Ballon d'or du tournoi. Celui qui avait dit adieu n'avait pas fini."},
    {"id": "fr_giroud_farewell", "title": "Olivier Giroud est resté Olivier Giroud jusqu'au bout", "lang": "fr",
     "genre": "sports", "sport": "soccer", "kind": "farewell", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Pháp – chia tay: câu đầu = câu cuối → ngày chia tay → sự nghiệp theo năm (khởi đầu muộn) → điều đặc biệt của người đó (bị chê) → kỷ lục bằng con số → lặp lại câu đầu.",
     "text": "Olivier Giroud est resté Olivier Giroud jusqu'au bout. Été 2024, après l'Euro en Allemagne, il quitte l'équipe de France. Il y était arrivé tard. À 23 ans, il jouait encore en Ligue 2, à Tours. Puis Montpellier, champion de France en 2012. Puis Arsenal, Chelsea, l'AC Milan. Avec les Bleus, on l'a souvent critiqué. Trop lent, pas assez technique. En 2018, il devient champion du monde… sans marquer un seul but de tout le tournoi. Quatre ans plus tard, au Qatar, il dépasse Thierry Henry. Il devient le meilleur buteur de l'histoire des Bleus. 57 buts. Critiqué, moqué, mais toujours là. Olivier Giroud est resté Olivier Giroud jusqu'au bout."},
    {"id": "fr_cerdan_boxing", "title": "Marcel Cerdan, Édith Piaf et l'avion des Açores", "lang": "fr",
     "genre": "sports", "sport": "boxing", "kind": "zatsugaku", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Pháp – boxing, chuyện ít ai biết: sự thật gây sốc ngay câu đầu → nguồn gốc → đỉnh cao (ngày, nơi) → chuyện tình → thua, hẹn tái đấu → chi tiết 'c'est ce qu'on raconte' (giữ đúng mức chắc chắn) → kết + câu hỏi.",
     "text": "Le plus grand boxeur français est mort dans l'avion qui l'emmenait vers sa revanche. Marcel Cerdan. Né en Algérie, il grandit au Maroc, à Casablanca. Septembre 1948, aux États-Unis : il bat Tony Zale et devient champion du monde des poids moyens. En France, c'est un héros. À New York, il rencontre Édith Piaf. Leur histoire d'amour fait la une des journaux. Juin 1949 : blessé à l'épaule, il perd son titre contre Jake LaMotta. Une revanche est prévue. Fin octobre, Cerdan prend l'avion pour New York. Piaf lui aurait demandé de venir plus vite, c'est ce qu'on raconte. L'avion s'écrase aux Açores. Aucun survivant. Le soir même, selon le récit le plus connu, Piaf monte quand même sur scène. Et l'Hymne à l'amour, écrit pour lui, devient l'une des plus belles chansons françaises. Vous connaissiez cette histoire ?"},
    {"id": "gb_pickles_zatsugaku", "title": "The dog who found the World Cup", "lang": "en_gb",
     "genre": "sports", "sport": "soccer", "kind": "zatsugaku", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Anh (Anh) – chuyện ít ai biết: sự thật lạ ngay câu đầu → bối cảnh, ngày → điều tra thất bại → nhân vật bất ngờ → 'Here's the thing:' → kết quả bằng con số → câu kết dí dỏm + câu hỏi.",
     "text": "England's only World Cup was nearly lost before a ball was kicked. And a dog saved it. March 1966. Four months before the tournament, the Jules Rimet trophy is on show at an exhibition in Westminster. And one Sunday, it's gone. Stolen. The police are on it. A ransom demand turns up. Still no trophy. A week later, in south London, a man takes his dog for a walk. The dog's name is Pickles. And Pickles starts sniffing at a bundle wrapped in newspaper under a hedge. Inside: the World Cup. Here's the thing: four months later, England win it. Four–two against West Germany at Wembley, Geoff Hurst with a hat-trick. And Pickles? He gets invited to the celebration. The most important player of 1966 had four legs. Did you know that?"},
    {"id": "gb_rashford_money", "title": "The free school meals kid who changed the government's mind", "lang": "en_gb",
     "genre": "sports", "sport": "soccer", "kind": "money", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Anh (Anh) – tuổi thơ, gia đình & tiền: tương phản ngay câu đầu → tên, nơi lớn lên → mẹ, anh chị em, bữa ăn (câu rất ngắn, 'he's spoken about it himself' = nguồn) → năm, con số → hành động → kết nối lại tuổi thơ.",
     "text": "He scored for Manchester United at eighteen. A few years earlier, his mum sometimes skipped dinner so her kids could eat. Marcus Rashford. Wythenshawe, Manchester. His mum raises five children on her own. She works full-time, on minimum wage. Marcus gets free school meals. Some weeks, the family relies on food banks. He's spoken about all of it himself. February 2016: Rashford, eighteen, scores twice on his debut. Four years later, the government decides free school meal vouchers won't carry on over the summer holidays. Rashford writes an open letter to MPs. Within a day, the government changes its mind. Then he teams up with the charity FareShare and helps raise around twenty million pounds for food. The kid who needed free school meals made sure others still got them."},
    {"id": "gb_southgate_comeback", "title": "Gareth Southgate: from Euro 96 to waistcoats", "lang": "en_gb",
     "genre": "sports", "sport": "soccer", "kind": "comeback", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Anh (Anh) – hồi sinh / đứng dậy: kết luận ngay câu đầu → thất bại cụ thể (nơi, đối thủ) → chi tiết ít ai nhớ → 'Spoiler:' → chuỗi thành tích 'first since…' → câu kết nối lại câu đầu.",
     "text": "He missed the most painful penalty in English football. Twenty-two years later, he gave the country its best summer in decades. Gareth Southgate. Euro 96, Wembley, semi-final against Germany. Penalties. Southgate steps up… and it's saved. England are out. A few months later he's in a pizza advert about it, with a paper bag over his head. Spoiler: that wasn't the end. In 2016 he takes the England job. Hardly anyone expects much. World Cup 2018: England beat Colombia on penalties, their first ever World Cup shootout win. Then a semi-final, the first since 1990. Waistcoats sell out across the country. Three years later, England reach their first major final since 1966. And in 2024, another final. The man who missed in '96 took England further than anyone since Sir Alf Ramsey."},
    {"id": "gb_gerrard_farewell", "title": "Steven Gerrard was Liverpool until the very end", "lang": "en_gb",
     "genre": "sports", "sport": "soccer", "kind": "farewell", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Anh (Anh) – chia tay: câu đầu = câu cuối → ngày chia tay → sự nghiệp theo năm → khoảnh khắc đỉnh cao → nỗi tiếc lớn nhất → tổng số → lặp lại câu đầu.",
     "text": "Steven Gerrard was Liverpool until the very end. May 2015. After seventeen years in the first team, Gerrard plays his last game at Anfield. Born in Whiston, just outside Liverpool. He joins the club's academy as a boy. Debut in 1998. Captain at twenty-three. Then, Istanbul 2005. Champions League final, three–nil down at half-time against AC Milan. Gerrard heads the first goal. Liverpool win on penalties. In 2014, the league title is finally within reach. And then, the slip against Chelsea. He never gets that close again. More than 700 games for Liverpool. One club, one city, one dream that never quite came true. And Anfield sang his name anyway. Steven Gerrard was Liverpool until the very end."},
    {"id": "gb_cooper_boxing", "title": "The night Henry Cooper put Cassius Clay on the floor", "lang": "en_gb",
     "genre": "sports", "sport": "boxing", "kind": "zatsugaku", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Anh (Anh) – boxing, chuyện ít ai biết: sự thật lạ ngay câu đầu → ngày, nơi, đối thủ → khoảnh khắc đỉnh cao → 'And here's the thing:' + chi tiết còn tranh cãi ('so the story goes') → kết quả → về sau → câu kết + câu hỏi.",
     "text": "A British boxer knocked down Muhammad Ali. Before he was even called Muhammad Ali. Henry Cooper. June 1963, Wembley Stadium. His opponent: a loud young American called Cassius Clay, who's predicted he'll win in round five. End of round four. Cooper throws his left hook, the one the papers call 'Enry's 'Ammer. Clay goes down. He's saved by the bell. And here's the thing: in the break, Clay's glove is split. His corner needs time. Did they make the tear bigger on purpose? So the story goes. Nobody's ever proved it. Round five: Clay opens a deep cut over Cooper's eye. The fight is stopped. Clay wins, in round five, exactly as he said. Cooper never became world champion. But he did become Sir Henry. And for one bell, he had Ali on the floor. Did you know that?"},
    {"id": "de_klose_money", "title": "Vom Zimmermann zum WM-Rekordtorschützen: Miroslav Klose", "lang": "de",
     "genre": "sports", "sport": "soccer", "kind": "money", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Đức – tuổi thơ, gia đình & chuyện đời: kết cục + chi tiết đời thường ngay câu đầu → tên (câu ngắn) → "
             "kể theo thời gian bằng câu rất ngắn, có năm và tuổi → gia đình cụ thể → bước ngoặt → kết bằng con số nối lại câu đầu. "
             "Không kể diễn biến trận đấu.",
     "text": "Mit 20 hat er noch Dachstühle gebaut. Mit 36 war er Weltmeister. Miroslav Klose. Geboren in Polen. "
             "Die Mutter: Handball-Nationalspielerin. Der Vater: Fußballprofi, unter anderem in Frankreich bei AJ Auxerre. "
             "1986 zieht die Familie nach Deutschland, in die Pfalz. Miro ist noch ein Kind und spricht kaum Deutsch. "
             "Nach der Schule macht er keine Profikarriere. Er macht eine Lehre. Zimmermann. Morgens auf dem Bau, abends Training "
             "im Dorfverein. Ein Nachwuchsleistungszentrum hat er nie von innen gesehen. Erst mit 21 holt ihn der 1. FC Kaiserslautern. "
             "Nicht zu den Profis, sondern in die zweite Mannschaft. Ein Jahr später: Bundesliga. Zwei Jahre später: WM in Japan und Südkorea. "
             "Fünf Tore, alle mit dem Kopf. Und 2014 in Brasilien trifft er zum 16. Mal bei einer WM. Rekord. Mehr als Ronaldo. "
             "Der Junge vom Bau steht ganz oben."},
    {"id": "de_goetze_comeback", "title": "Mario Götze war noch nicht fertig", "lang": "de",
     "genre": "sports", "sport": "soccer", "kind": "comeback", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Đức – hồi sinh: kết luận ngay câu đầu → đỉnh cao (ngày, phút, tuổi) → sa sút theo năm → "
             "'Aber' + bước ngoặt cụ thể → ngày trở lại bằng con số ('fünf Jahre nach…') → câu kết lặp lại câu đầu.",
     "text": "Er hat das wichtigste Tor der deutschen Fußballgeschichte geschossen. Danach ging es bergab. Mario Götze. "
             "13. Juli 2014, Rio de Janeiro, 113. Minute. Götze nimmt den Ball mit der Brust an und trifft. Deutschland ist Weltmeister. "
             "Er ist 22 Jahre alt. Und dann? Bei Bayern sitzt er oft draußen. 2016 geht er zurück nach Dortmund. "
             "Anfang 2017 die Diagnose: eine Stoffwechselstörung. Monatelang kein Fußball. Das Nationalteam plant ohne ihn. "
             "2020 läuft sein Vertrag aus, und er findet monatelang keinen neuen Verein. Der Weltmeister ist arbeitslos. "
             "Aber Götze hört nicht auf. Er geht in die Niederlande, zur PSV Eindhoven. Er spielt wieder, Woche für Woche. "
             "2022 holt ihn Eintracht Frankfurt. Und im November 2022 steht er wieder im WM-Kader. "
             "Fünf Jahre nach seinem letzten Länderspiel. Das Tor von Rio ist lange her. Aber Mario Götze war noch nicht fertig."},
    {"id": "de_mueller_farewell", "title": "Thomas Müller war bis zum Schluss Thomas Müller", "lang": "de",
     "genre": "sports", "sport": "soccer", "kind": "farewell", "sample": True, "only_lang": True,
     "note": "Mẫu tiếng Đức – chia tay giải nghệ: câu đầu = câu cuối ('X war bis zum Schluss X') → ngày chia tay → "
             "sự nghiệp theo năm bằng con số → điều đặc biệt của người đó → trận / ngày cuối → tổng số → lặp lại câu đầu.",
     "text": "Thomas Müller war bis zum Schluss Thomas Müller. Im Sommer 2025 endet nach 25 Jahren eine Ära beim FC Bayern. "
             "Mit zehn kommt er aus Weilheim in die Jugend des FC Bayern. 2008 sein erstes Bundesligaspiel. "
             "Zwei Jahre später, WM in Südafrika: fünf Tore, Torschützenkönig, mit 20. 2014 wird er Weltmeister. "
             "Schnell war er nie. Dribbeln konnte er auch nicht besonders. Er nannte sich selbst einen Raumdeuter. "
             "Und genau damit hat er alle anderen überdauert. 13 deutsche Meisterschaften, so viele wie kein anderer Spieler. "
             "Zweimal die Champions League. Mehr als 750 Pflichtspiele für Bayern, Vereinsrekord. "
             "Beim letzten Heimspiel in München bekommt er die Meisterschale, die Kurve singt seinen Namen, "
             "und Müller macht, was er immer gemacht hat: Er redet, er lacht, er macht Witze. "
             "Thomas Müller war bis zum Schluss Thomas Müller."},
]
DELETED = ROOT / "library" / "reference_scripts_deleted.json"


def load() -> list[dict]:
    with _lock:
        if not FILE.exists():
            FILE.parent.mkdir(parents=True, exist_ok=True)
            FILE.write_text(json.dumps(DEFAULTS, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            items = json.loads(FILE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return list(DEFAULTS)
        # bản cập nhật có mẫu mới → tự thêm vào thư viện (trừ mẫu bạn đã xóa)
        deleted = set(json.loads(DELETED.read_text(encoding="utf-8"))) if DELETED.exists() else set()
        have = {x.get("id") for x in items}
        new = [d for d in DEFAULTS if d["id"] not in have and d["id"] not in deleted]
        # mẫu có sẵn trong thư viện từ bản cũ → bổ sung nhãn mới (kiểu video, ghim) mà không đụng tới chữ bạn đã sửa
        defs, touched = {d["id"]: d for d in DEFAULTS}, False
        for x in items:
            d = defs.get(x.get("id"))
            for k in ("kind", "pin", "layout", "only_lang", "sample"):
                if d and k in d and x.get(k) != d[k]:
                    x[k] = d[k]
                    touched = True
        if new or touched:
            items += new
            FILE.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        return items


def _save(items: list[dict]) -> None:
    with _lock:
        FILE.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


def add(data: dict) -> dict:
    text = (data.get("text") or "").strip()
    if len(text) < 40:
        raise ValueError("Kịch bản quá ngắn")
    item = {"id": uuid.uuid4().hex[:8], "title": (data.get("title") or text[:20]).strip(),
            "lang": data.get("lang") or "ja", "genre": data.get("genre") or "sports",
            "sport": data.get("sport") or "", "views": str(data.get("views") or "").strip(),
            "note": (data.get("note") or "").strip(), "text": text, "added": int(time.time())}
    items = load()
    items.insert(0, item)
    _save(items)
    return item


def delete(rid: str) -> None:
    _save([x for x in load() if x["id"] != rid])
    if any(d["id"] == rid for d in DEFAULTS):        # nhớ mẫu có sẵn đã xóa → không tự thêm lại
        deleted = set(json.loads(DELETED.read_text(encoding="utf-8"))) if DELETED.exists() else set()
        DELETED.write_text(json.dumps(sorted(deleted | {rid})), encoding="utf-8")


STORY_GENRES = ("sports", "biography", "brand", "history")
FORMAT_SPORTS = ("horse",)
FORMAT_GENRES = ("history",)   # thể loại có giọng văn riêng (lịch sử = タメ口 kể chuyện): chỉ học mẫu cùng thể loại


def pick(lang: str, genre: str, sport: str | None = None, n: int = 3, kind: str | None = None,
         layout: str | None = None) -> list[dict]:
    """Chọn kịch bản mẫu gần nhất: cùng thể loại (thể thao ≈ tiểu sử) → cùng môn → cùng ngôn ngữ → mới thêm trước."""
    def close(g):
        return g == genre or (g in STORY_GENRES and genre in STORY_GENRES)
    items = [x for x in load() if close(x.get("genre")) and (not x.get("only_lang") or x.get("lang") == lang)]
    if kind != "incident":             # ⚡ kiểu sự cố đã bỏ → không gửi mẫu này cho video kiểu khác
        items = [x for x in items if x.get("kind") != "incident"]
    # mẫu gắn với một bố cục (VD 井上尚弥 = toàn màn hình): bố cục đó thì chỉ học mẫu này, bố cục khác thì bỏ mẫu này
    fmt = [x for x in items if layout and x.get("layout") == layout]
    if fmt and (not kind or kind == "zatsugaku"):
        return fmt[:n]
    items = [x for x in items if not x.get("layout") or x.get("layout") == layout]
    if genre in FORMAT_GENRES and any(x.get("genre") == genre for x in items):
        return sorted([x for x in items if x.get("genre") == genre],
                      key=lambda x: (x.get("lang") != lang, -int(x.get("added") or 0)))[:n]
    items = [x for x in items if x.get("genre") not in FORMAT_GENRES or x.get("genre") == genre]
    if kind and kind != "zatsugaku":
        # kiểu video (tiền & gia đình, hồi sinh…): học từ mẫu cùng kiểu – ưu tiên cùng môn, môn khác cũng được
        # (VD bóng đá / boxing kiểu "lương, gia đình & chuyện đời" học từ mẫu 辰己 của bóng chày)
        same = sorted([x for x in items if x.get("kind") == kind],
                      key=lambda x: (x.get("sport") != sport, x.get("lang") != lang))
        if not same and kind == "spend":     # 💸 chưa có mẫu riêng → học nhịp kể của mẫu 💴 (câu ngắn, phụ đề 2 dòng)
            same = sorted([x for x in items if x.get("kind") == "money"],
                          key=lambda x: (x.get("sport") != sport, x.get("lang") != lang))[:1]
        return same[:n]
    # môn có kiểu viết riêng (đua ngựa = tuyển tập chuyện vui): chỉ dùng mẫu cùng môn, môn khác không dùng mẫu này
    if sport in FORMAT_SPORTS and any(x.get("sport") == sport for x in items):
        items = [x for x in items if x.get("sport") == sport]
    else:
        items = [x for x in items if x.get("sport") not in FORMAT_SPORTS or x.get("sport") == sport]
    if kind:   # bóng chày: kiểu video (hồi sinh / chia tay / tiền & gia đình) → chỉ học từ mẫu cùng kiểu nếu có
        same = [x for x in items if x.get("kind") == kind]
        if same:
            return same[:n]
        if kind != "zatsugaku":
            return []      # kiểu này chưa có kịch bản mẫu (VD sumo: chanko, du lịch) → không gửi mẫu lạc đề (đỡ tốn chữ)
        items = [x for x in items if not x.get("kind") or x.get("kind") == "zatsugaku"]
    if kind in (None, "zatsugaku"):        # mẫu tiếng Đức của kiểu khác (💴 / 🔥 / 👋) → không dùng cho video chuyện ít ai biết
        items = [x for x in items if not (x.get("only_lang") and x.get("kind") not in (None, "zatsugaku"))]
    if kind in (None, "zatsugaku") and any(x.get("only_lang") and x.get("sport") == sport for x in items):
        # 🇩🇪 có mẫu viết đúng ngôn ngữ + đúng môn → đặt lên đầu (học giọng văn tiếng Đức thật, không dịch từ mẫu tiếng Nhật)
        own = [x for x in items if x.get("only_lang") and x.get("sport") == sport and x.get("kind") in (None, "zatsugaku")]
        rest = [x for x in items if x not in own and not x.get("only_lang")]
        return (own + rest)[:n]
    items.sort(key=lambda x: (x.get("genre") != genre, bool(sport) and x.get("sport") != sport,
                              not (x.get("pin") and x.get("sport") == sport and not kind),   # mẫu nổ view của kênh
                              x.get("lang") != lang, -int(x.get("added") or 0)))
    return items[:n]


def prompt_block(lang: str, genre: str, sport: str | None = None, kind: str | None = None,
                 layout: str | None = None) -> str:
    refs = pick(lang, genre, sport, kind=kind, layout=layout)
    if not refs:
        return ""
    parts = ["## 参考台本（再生数の多い人気チャンネルの実例）",
             "- 構成・フックの作り方・反転のタイミング・語り口・締め方だけを学ぶこと。",
             "- 内容・言い回し・独特な表現をコピーしない（題材が違うので、学んだ型を今回の題材で作り直す）。"]
    if any(r.get("lang") != lang for r in refs):
        parts.append("- 参考台本の言語が出力言語と違う場合も、型だけを学び、出力は指定の言語で自然に書く。")
    for i, r in enumerate(refs, 1):
        parts.append(f"\n### 参考{i}: {r.get('title', '')}" + (f"（{r['views']}回再生）" if r.get("views") else "")
                     + ("（この言語の語り口の見本。構成・文の長さ・言い回しの自然さを学ぶ）" if r.get("sample") else ""))
        parts.append(r["text"][:2500])
    return "\n".join(parts) + "\n"

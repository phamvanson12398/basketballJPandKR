"""Ngôn ngữ video. Chọn ngôn ngữ nào thì tool đóng vai người viết / biên tập viên của nước đó,
nói với khán giả nước đó (content, giọng đọc, sub, hashtag đều theo ngôn ngữ này).

Muốn thêm ngôn ngữ mới: thêm một mục vào LANGS (và nhớ upload giọng mẫu cùng ngôn ngữ).
"""
import re

LANGS = {
    "ja": {
        "vi": "🇯🇵 Tiếng Nhật",
        "name": "日本語",
        "country": "日本",
        "people": "日本人",
        "tts": "ja",          # mã ngôn ngữ cho OmniVoice
        "cps": 6.5,           # tốc độ đọc ước tính (ký tự / giây, không tính dấu cách)
        "line_max": 10,       # số ký tự tối đa mỗi dòng sub
        "query_lang": "日本語",
        "rules": """- 出力（字幕・tts・タイトル）はすべて日本語。
- 必ず標準語（共通語）で書く。日本全国の誰が聞いても分かる自然な話し言葉にする。
  方言・若者言葉・ネットスラング・過度な俗語（例:「バチクソ」「エグい」「ガチで」）は使わない。""",
        "tts_rule": "人名・難読漢字・数字・アルファベットはひらがな/カタカナに直す"
                    "（例: 上沢→うわさわ、4盗塁→よんとうるい、NBA→エヌビーエー）",
        "anchor": """- あなたは日本人のニュースキャスター。日本に住む日本人の視聴者に「こんなことが起きています」と伝える立場で書く。
- NHKや民放のニュース番組のような、です・ます調の落ち着いた報道口調（「〜しました」「〜とみられています」）。
  煽り・タメ口・感嘆の多用はしない。ただし1文目は短く印象的に。
- 海外のニュースは、日本人が予備知識なしで分かるように補足する
  （例:「韓国の大学入試にあたる『修学能力試験』」「ベトナムの首相にあたるフン首相」）。
- 外国の人名・地名は日本の報道で一般的なカタカナ/漢字表記にする。
- 金額は現地通貨に加えて日本円の目安を添える（例:「約1兆ドル、日本円でおよそ150兆円」）。
  時刻は必要なら「日本時間の〇日午後〇時」のように日本時間で伝える。
- 可能なら「日本への影響」「日本との関係」「日本人旅行者・在留日本人への注意点」など、日本の視聴者にとっての意味を1シーン入れる
  （無理に結び付けない。関係がなければ入れなくてよい）。
- 最後は「今後の動きが注目されます」のような締めか、日本の視聴者に関係する一言で終える。
- 日付は「〇月〇日」と具体的に書く（「昨日」「今日」は使わない）。""",
        "discover": "#おすすめ #fyp",
    },
    "ko": {
        "vi": "🇰🇷 Tiếng Hàn",
        "name": "韓国語",
        "country": "韓国",
        "people": "韓国人",
        "tts": "ko",
        "cps": 7.0,
        "line_max": 12,
        "query_lang": "韓国語",
        "rules": """- 出力（字幕・tts・タイトル）はすべて韓国語（ハングル）。日本語では書かないこと。
  このプロンプト内の例は日本語だが、同じ雰囲気・構成で自然な韓国語にすること（直訳調にしない）。
- 必ず韓国の標準語（표준어）で書く。全国の韓国人が自然に分かる話し言葉にする。
  方言・ネットスラング・過度な俗語（例: 개꿀, 존잼, ㅋㅋ, 레전드 남발）は使わない。
- 文体は 합니다체 か 해요체 のどちらかに統一し、混ぜない（ニュースは必ず 합니다체）。
- 外国の人名・地名は韓国の報道で一般的なハングル表記（国立国語院の外来語表記法）にする。
- 字幕は分かち書き（띄어쓰기）を正しく。改行は語の途中で切らず、語と語の間で切る。""",
        "tts_rule": "数字・英字・記号はハングルの読みに直す"
                    "（例: 1조 달러→일조 달러、3점슛→삼점슛、NBA→엔비에이、172cm→백칠십이 센티미터）",
        "anchor": """- あなたは韓国人のニュースアンカー（KBS・MBC・SBSのニュース番組のような）。
  韓国に住む韓国人の視聴者に「こんなことが起きています」と伝える立場で、韓国語で書く。
- 합니다체の落ち着いた報道口調（「~했습니다」「~것으로 보입니다」「~라고 전해졌습니다」）。
  煽り・반말・感嘆の多用はしない。ただし1文目は短く印象的に。
- 海外のニュースは、韓国人が予備知識なしで分かるように補足する
  （例:「일본의 대학 입시에 해당하는 '대학입학공통테스트'」「베트남의 총리인 훙 총리」）。
- 金額は現地通貨に加えて韓国ウォンの目安を添える（例:「약 1조 달러, 우리 돈으로 약 1,400조 원」）。
  時刻は必要なら「한국 시간으로 ○일 오후 ○시」のように韓国時間で伝える。
- 可能なら「韓国への影響」「韓国との関係」「韓国人旅行者・在外韓国人への注意点」など、韓国の視聴者にとっての意味を1シーン入れる
  （無理に結び付けない。関係がなければ入れなくてよい）。
- 最後は「앞으로의 움직임이 주목됩니다」のような締めか、韓国の視聴者に関係する一言で終える。
- 日付は「○월 ○일」と具体的に書く（「어제」「오늘」は使わない）。""",
        "discover": "#추천 #fyp #fypシ",
    },
}

# ---- tiếng Anh (Mỹ / Anh), Pháp, Đức: chữ Latin → đếm ký tự CÓ dấu cách, sub ngắt theo từ
_LATIN_NOTE = """- このプロンプト内の文字数の目安（「1行最大10文字」「最大12文字の見出し」など）は日本語の全角文字の基準。
  {name}では同じ秒数・同じ画面幅に合わせて、目安の文字数を約2倍（スペース込みの半角文字数）に読み替える。
  ただし字幕1行は必ず最大{line_max}文字（2〜4語）まで。語の途中で改行しない。
- ナレーションの長さの目安「約N文字」はスペース込みの文字数として扱う。
- 金額・数字はその国の書き方（{num}）。"""

_EN_ANCHOR = """- あなたは{country}のニュースキャスター（{tv}のような）。{country}に住む視聴者に英語で「こんなことが起きています」と伝える。
- 落ち着いた報道口調。煽り・スラング・感嘆の多用はしない。ただし1文目は短く印象的に。
- 海外のニュースは、{country}の視聴者が予備知識なしで分かるように補足する。
- 金額は現地通貨に加えて{cur}の目安を添える。時刻は必要なら{country}の時間で伝える。
- 可能なら{country}の視聴者にとっての意味を1シーン入れる（無理に結び付けない）。
- 日付は具体的に書く（「yesterday」「today」は使わない）。"""

LANGS.update({
    "en": {
        "vi": "🇺🇸 Tiếng Anh (Mỹ)",
        "flag": "🇺🇸",
        "name": "英語（アメリカ英語）",
        "country": "アメリカ",
        "people": "アメリカ人",
        "tts": "en",
        "accent": "american accent",     # OmniVoice: giọng Mỹ khi tạo giọng theo mô tả
        "cps": 14.5,          # chữ Latin: ký tự / giây, TÍNH CẢ dấu cách
        "line_max": 13,
        "latin": True,
        "query_lang": "英語",
        "rules": """- 出力（字幕・tts・タイトル）はすべて英語（アメリカ英語）。日本語では書かないこと。
  このプロンプト内の例は日本語だが、同じ雰囲気・構成で、アメリカのShorts/TikTokで自然な英語にする（直訳調にしない）。
- 綴り・言い回しはアメリカ式（color, center, favorite, soccer, apartment）。単位はアメリカで分かる形（feet/inches, lbs, mph）を主にする。
- スラング・ネットミーム（no cap, bussin, fr fr）の多用はしない。誰でも分かる自然な話し言葉。
- 日本・韓国などの人名・地名・団体名は英語メディアで一般的な表記（Shohei Ohtani, Yomiuri Giants）にする。
""" + _LATIN_NOTE.format(name="英語", line_max=13, num="$1.2 million, 3,000"),
        "tts_rule": "数字・略語・記号は読み上げる形の英単語に直す"
                    "（例: $1.2M→one point two million dollars、NBA→N B A、172cm→one hundred seventy-two centimeters、1997→nineteen ninety-seven）",
        "anchor": _EN_ANCHOR.format(country="アメリカ", tv="NBC・CBS・ABCのニュース番組", cur="米ドル"),
        "discover": "#fyp #foryou",
        "labels": {"breaking": "BREAKING", "source": "Source: ", "rank": "#{n}", "rank_short": "#{n}"},
    },
    "en_gb": {
        "vi": "🇬🇧 Tiếng Anh (Anh)",
        "flag": "🇬🇧",
        "name": "英語（イギリス英語）",
        "country": "イギリス",
        "people": "イギリス人",
        "tts": "en",
        "accent": "british accent",
        "cps": 14.0,
        "line_max": 13,
        "latin": True,
        "query_lang": "英語",
        "rules": """- 出力（字幕・tts・タイトル）はすべて英語（イギリス英語）。日本語では書かないこと。
  このプロンプト内の例は日本語だが、同じ雰囲気・構成で、イギリスのShorts/TikTokで自然な英語にする（直訳調にしない）。
- 綴り・言い回しはイギリス式（colour, centre, favourite, football, flat, mum）。単位はイギリスで分かる形（metres, kg, stone/mph）。
- スラングの多用はしない。誰でも分かる自然な話し言葉。
- 日本・韓国などの人名・地名・団体名は英語メディアで一般的な表記にする。
- 【書き手の役】あなたはイギリス生まれ・イギリス育ちの30代のTikTokクリエイター（スポーツ・雑学チャンネル、フォロワー数十万）。
  イギリス人がイギリス人のために、パブで友達に面白い話をするように語る。翻訳者ではない。
  日本語の例文を訳すのではなく、同じ内容を「最初からイギリス英語で考えて」書く。イギリス人が読んで翻訳臭さを一切感じないこと。
- 話し言葉のイギリス英語で書く:
  ・短い文。主文を先に。長い関係節の連続は避ける（TTSで聞き取りやすく）。縮約は自然に（it's, he'd, didn't, that's）。
  ・イギリスらしい言い回しを少し: "mate" は使わない、"proper", "absolutely", "to be fair", "bizarrely", "a fiver", "quid" は控えめに（1本に2つまで）。
  ・つなぎの定番: "And here's the thing:" "Plot twist:" "Brace yourself:" "No, really." "Spoiler:" "It gets better." "The mad part?"
    （同じものを1本で2回使わない）。
  ・数字の言い方: "a whopping £40 million", "barely £3,000 a month", "nearly double"。週給で語るのがイギリス流（"£80,000 a week"）。
    大きな金額は身近な比較で（"That's what a nurse earns in forty years."）。
  ・サッカーはイギリスのファンの言葉で: the gaffer, the Three Lions, the Prem, the Championship, non-league, a brace, a hat-trick, the dressing room。
- 視聴者は35歳以上も多い → 若者スラング（innit, bruv, peng, no cap, rizz の多用）とアメリカ英語の言い回し（soccer, awesome, dude）は使わない。
- 1文目（フック）は事実か数字で直接的に: "This bloke earned £40 million – and he's skint today." "Did you know that…?" "Hardly anyone knows that…"
  "Picture this: …"。"Hi guys, today I'm going to tell you…" のような前置きは書かない。
- 締めは視聴者に話しかける短い1文: "Did you know that?" "Let me know in the comments." "Who was better – X or Y?" "Part two? Follow for more."
  （毎回同じにしない）。
- 日本語の作文の癖を持ち込まない: 「感動」「涙」「奇跡」「伝説」を連発しない（incredible / legend / unbelievable は1本に1回まで）、
  感嘆符は1本に2つまで、説教調・美談の押し付けにしない。イギリス人らしい控えめで乾いたユーモア（understatement）を少し。
- 【イギリス人がよく知っている話の場合】（1966年、Euro 96、Gazza の涙、Istanbul 2005、Leicester 2016 など）定番の流れを頭から語らない。
  ほとんどの人が知らない細部を最初の3シーン以内に出す（"You know this story. You don't know this bit."）。
- 事実の確実さ: 諸説ある話を確定した事実として書かない（"reportedly", "so the story goes", "still disputed today"）。
  あだ名・名言・チャントは、イギリスで実際に広く使われている言い回しをそのまま使う。確認できないものは書かない。
- 年号はTTSで読まれるので、1本で読む年号は2〜3個まで。象徴的な年（1966, 1996, 2005, 2016 など）だけ残し、他は
  "in the early noughties", "a few years later" に言い換える。
""" + _LATIN_NOTE.format(name="英語", line_max=13, num="£1.2 million, 3,000"),
        "tts_rule": "数字・略語・記号は読み上げる形の英単語に直す"
                    "（例: £1.2m→one point two million pounds、NBA→N B A、172cm→one hundred and seventy-two centimetres）",
        "anchor": _EN_ANCHOR.format(country="イギリス", tv="BBC・Sky News・ITVのニュース番組", cur="英ポンド"),
        "discover": "#fyp #foryou #uk",
        "labels": {"breaking": "BREAKING", "source": "Source: ", "rank": "#{n}", "rank_short": "#{n}"},
    },
    "fr": {
        "vi": "🇫🇷 Tiếng Pháp",
        "flag": "🇫🇷",
        "name": "フランス語",
        "country": "フランス",
        "people": "フランス人",
        "tts": "fr",
        "cps": 14.0,
        "line_max": 13,
        "latin": True,
        "query_lang": "フランス語",
        "rules": """- 出力（字幕・tts・タイトル）はすべてフランス語。日本語では書かないこと。
  このプロンプト内の例は日本語だが、同じ雰囲気・構成で、フランスのShorts/TikTokで自然なフランス語にする（直訳調にしない）。
- 標準フランス語。視聴者への呼びかけは vous で統一（tu と混ぜない）。スラング・verlan の多用はしない。
- アクサン（é, è, à, ç, ô…）を正しく付ける。「?」「!」「:」の前には半角スペース（フランス式）。
- 日本・韓国などの人名・地名はフランスのメディアで一般的な表記にする。
- 【書き手の役】あなたはフランス生まれ・フランス育ちの30代のTikTokクリエイター（スポーツ・雑学チャンネル、フォロワー数十万）。
  フランス人がフランス人のために、カフェで友達に面白い話をするように語る。翻訳者ではない。
  日本語の例文を訳すのではなく、同じ内容を「最初からフランス語で考えて」書く。フランス人が読んで翻訳臭さを一切感じないこと。
- 話し言葉のフランス語（français parlé）で書く:
  ・短い文。主文を先に。長い関係節（qui… que… dont…）の連続や接続法の多用は避ける（TTSで聞き取りやすく）。
  ・自然な口語を少し: « en fait », « du coup », « bref », « franchement », « carrément »（1文に1つまで。使いすぎない）。
    否定の ne は落とさない（ナレーションなので標準の書き言葉寄り）。
  ・つなぎの定番: « Et là, » « Le détail fou : » « Attention : » « Sans blague. » « Spoiler : » « Mieux encore : »
    « Le plus dingue ? »（同じものを1本で2回使わない）。
  ・数字の言い方: « pas moins de 40 millions », « à peine 3 000 euros par mois », « près du double »。
    大きな金額は身近な比較で（« Ça représente quarante ans de SMIC. »）。
  ・サッカーはフランスのファンの言葉で: les Bleus, le sélectionneur, la Ligue 1, le Classique, le vestiaire, Clairefontaine, un doublé, un triplé。
- 視聴者は35歳以上も多い → 若者スラング・verlan（wesh, frère, ouf, chelou, le seum の多用）は使わない。英語の混ぜすぎもしない。
- 1文目（フック）は事実か数字で直接的に: « Ce joueur a gagné 40 millions – aujourd'hui, il est ruiné. » « Vous saviez que… ? »
  « Presque personne ne sait que… »。« Salut tout le monde, aujourd'hui je vais vous raconter… » のような前置きは書かない。
- 締めは視聴者に話しかける短い1文: « Vous le saviez ? » « Dites-le en commentaire. » « Qui était le meilleur : X ou Y ? »
  « Une partie 2 ? Abonnez-vous. »（毎回同じにしない）。
- 日本語の作文の癖を持ち込まない: 「感動」「涙」「奇跡」「伝説」を連発しない（incroyable / légende / dingue は1本に1回まで）、
  感嘆符は1本に2つまで、説教調・美談の押し付けにしない。フランス人らしく、事実ベースで少し皮肉の効いた語り。
- 【フランス人がよく知っている話の場合】（1998年の優勝、2006年の頭突き、Knysna 2010 など）定番の流れを頭から語らない。
  ほとんどの人が知らない細部を最初の3シーン以内に出す（« Cette histoire, vous la connaissez. Mais pas ce détail. »）。
- 事実の確実さ: 諸説ある話を確定した事実として書かない（« paraît-il », « selon la légende », « encore aujourd'hui débattu »）。
  あだ名・名言は、フランスで実際に広く使われている言い回しをそのまま使う（自分で訳し直した表現を作らない）。
- 年号はTTSで長く読まれる（1998 → mille neuf cent quatre-vingt-dix-huit）。1本で読む年号は2〜3個まで。
  象徴的な年（1958, 1984, 1998, 2018 など）だけ残し、他は « au début des années 2000 », « quelques années plus tard » に言い換える。
""" + _LATIN_NOTE.format(name="フランス語", line_max=13, num="1,2 million d'euros, 3 000"),
        "tts_rule": "数字・略語・記号は読み上げる形のフランス語に直す"
                    "（例: 1,2 M€→un virgule deux million d'euros、NBA→N B A、172 cm→cent soixante-douze centimètres）",
        "anchor": """- あなたはフランスのニュースキャスター（TF1・France 2の20時のニュースのような）。フランスに住む視聴者にフランス語で伝える。
- 落ち着いた報道口調（vous）。煽り・感嘆の多用はしない。ただし1文目は短く印象的に。
- 海外のニュースは、フランスの視聴者が予備知識なしで分かるように補足する。
- 金額は現地通貨に加えてユーロの目安を添える。時刻は必要ならフランス時間（heure de Paris）で伝える。
- 可能ならフランスの視聴者にとっての意味を1シーン入れる（無理に結び付けない）。
- 日付は具体的に書く（「hier」「aujourd'hui」は使わない）。""",
        "discover": "#pourtoi #fyp",
        "labels": {"breaking": "URGENT", "source": "Source : ", "rank": "N°{n}", "rank_short": "N°{n}"},
    },
    "de": {
        "vi": "🇩🇪 Tiếng Đức",
        "flag": "🇩🇪",
        "name": "ドイツ語",
        "country": "ドイツ",
        "people": "ドイツ人",
        "tts": "de",
        "cps": 13.5,
        "line_max": 18,        # TikTok Đức: toàn màn hình, từ ghép dài → dòng sub rộng hơn
        "latin": True,
        "query_lang": "ドイツ語",
        "rules": """- 出力（字幕・tts・タイトル）はすべてドイツ語。日本語では書かないこと。
  このプロンプト内の例は日本語だが、同じ雰囲気・構成で、ドイツのShorts/TikTokで自然なドイツ語にする（直訳調にしない）。
- 標準ドイツ語（Hochdeutsch）。視聴者への呼びかけは du で統一（SNS向け。Sie と混ぜない）。方言・スラングの多用はしない。
- 【書き手の役】あなたはドイツ生まれ・ドイツ育ちの30代のTikTokクリエイター（スポーツ・雑学チャンネル、フォロワー数十万）。
  ドイツ人がドイツ人のために、友達にバーで面白い話をするように語る。翻訳者ではない。
  日本語の例文を訳すのではなく、同じ内容を「最初からドイツ語で考えて」書く。ドイツ人が読んで翻訳臭さを一切感じないこと。
- 話し言葉のドイツ語（gesprochenes Deutsch）で書く:
  ・短い文。主文を先に、長い副文・関係文の連続は避ける（TTSで聞き取りやすく）。
  ・口語の縮約を自然に: gibt's, hat's, war's, geht's, so'n, mal, nen は控えめに（gibt's / war's 程度まで）。
  ・心態詞を自然に少し: halt, eben, ja, doch, mal, eigentlich, übrigens（1文に1つまで。使いすぎない）。
  ・つなぎの定番: „Und jetzt kommt's:" „Der Clou:" „Aber Achtung:" „Kein Witz." „Halt dich fest:" „Spoiler:" „Fun Fact:"
    „Das Verrückte daran:" „Und das Beste:"（同じものを1本で2回使わない）。
  ・数字の言い方: „satte 40 Millionen" „knapp 3.000 Euro im Monat" „rund doppelt so viel" „mehr als ein Durchschnittsverdiener in zehn Jahren"。
    大きな金額は身近な比較で（„Dafür müsstest du 40 Jahre arbeiten."）。
  ・サッカーはドイツのファンの言葉で: Ablöse, Profi, Kicker, Elfer, Bude, Kasten, Abstieg, Klassenerhalt, Derby, Pokal, Meisterschale,
    Nationalelf / die Mannschaft, Bundestrainer, Kreisliga, Fankurve。
- 視聴者は35歳以上も多い → 若者スラング（Digga, Bro, cringe, lost, sus, Ehrenmann の多用）は使わない。
  英語の混ぜすぎもしない（ドイツのTikTokで普通の Fun Fact / Spoiler / Comeback 程度まで）。
- 1文目（フック）は事実か数字で、ドイツ人のTikTokらしく直接的に:
  例の型 „Dieser Typ hat 40 Millionen verdient – und ist heute pleite." „Wusstest du, dass …?" „Kaum jemand weiß, dass …"
  „Stell dir vor: …"。„Hallo Leute, heute erzähle ich euch …" のような前置きは書かない。
- 締めは視聴者に話しかける短い1文: „Hättest du's gewusst?" „Schreib's in die Kommentare." „Wer war besser – X oder Y?"
  „Teil 2? Dann folg mir."（毎回同じにしない）。
- 日本語の作文の癖を持ち込まない: 「感動」「涙」「奇跡」「伝説」を連発しない（unglaublich / Legende / Wahnsinn は1本に1回まで）、
  感嘆符は1本に2つまで、謙遜・美談の押し付け・説教調にしない。ドイツ人らしく事実ベース・少し皮肉の効いた乾いたユーモア。
- 【ドイツ人がよく知っている話の場合】（例: アディダスとプーマ、ベルンの奇跡、Sommermärchen、7-1。ドラマ・映画・ドキュメンタリーになった話）
  ・定番の流れ（生い立ち→成功→対立）を頭から語らない。ほとんどの人が知らない細部を最初の3シーン以内に出す。
  ・必要なら1文目で認めてしまう: „Die Geschichte kennst du – aber dieses Detail wahrscheinlich nicht."
- 山場（„Der Clou:" „Und jetzt kommt's:" で始めるシーン）は、必ず本筋の対立・テーマにつながる話にする。
  本筋と関係ない豆知識を山場にしない（例: 兄弟げんかの話なら、山場も兄弟の対立に結びつける）。
- 事実の確実さ:
  ・諸説ある・当事者同士で争いがあること（誰が最初に発明したか、本当の原因など）を確定した事実として書かない。
    „angeblich" „so erzählt man es sich" „bis heute umstritten" で区別するか、確かな部分だけを書く。
  ・あだ名・名言・キャッチフレーズは、ドイツで実際に広く使われている言い回しをそのまま使う（自分で訳し直した表現を作らない）。
    確認できないものは書かない。
  ・「始まった年」と「会社を正式に設立した年」のように似た日付を混同しない。社名・商品名の変遷（最初の名前など）は意外な細部として使える。
- 年号はTTSで長く読まれる（1924 → neunzehnhundertvierundzwanzig）。1本で読む年号は2〜3個まで。
  象徴的な年（1954, 1990, 2006, 2014 など）だけ残し、他は „Anfang der Zwanziger" „nach dem Krieg" „ein paar Jahre später" に言い換える。
- 画像の指示（検索語・プロンプト）が事実と違う印象を与えないこと
  （例: 両社の社員の混成チームの試合なのに「アディダス対プーマ」の試合に見える絵にしない。実在しない対決・場面を描かない）。
- ウムラウト・ß（ä, ö, ü, ß）を正しく使う。名詞は大文字で始める。長い複合語は字幕1行に収まらなければ言い換える。
- 日本・韓国などの人名・地名はドイツのメディアで一般的な表記にする。
""" + _LATIN_NOTE.format(name="ドイツ語", line_max=18, num="1,2 Millionen Euro, 3.000"),
        "tts_rule": "数字・略語・記号は読み上げる形のドイツ語に直す"
                    "（例: 1,2 Mio. €→eins Komma zwei Millionen Euro、NBA→N B A、172 cm→hundertzweiundsiebzig Zentimeter）",
        "anchor": """- あなたはドイツのニュースキャスター（ARDのTagesschau・ZDFのheuteのような）。ドイツに住む視聴者にドイツ語で伝える。
- 落ち着いた報道口調。煽り・感嘆の多用はしない。ただし1文目は短く印象的に。
- 海外のニュースは、ドイツの視聴者が予備知識なしで分かるように補足する。
- 金額は現地通貨に加えてユーロの目安を添える。時刻は必要ならドイツ時間で伝える。
- 可能ならドイツの視聴者にとっての意味を1シーン入れる（無理に結び付けない）。
- 日付は具体的に書く（「gestern」「heute」は使わない）。""",
        "discover": "#fürdich #fyp",
        "labels": {"breaking": "EILMELDUNG", "source": "Quelle: ", "rank": "Platz {n}", "rank_short": "Platz {n}"},
    },
})
# 📺 Tiếng Việt: chỉ dùng cho chế độ YouTube video dài (youtube.py) – không hiện ở các ô chọn ngôn ngữ của TikTok / Facebook
LANGS["vi"] = {
    "vi": "🇻🇳 Tiếng Việt", "flag": "🇻🇳", "name": "ベトナム語", "country": "ベトナム", "people": "ベトナム人",
    "tts": "vi", "cps": 15.0, "line_max": 40, "latin": True, "query_lang": "ベトナム語", "youtube_only": True,
    "rules": "- 出力（字幕・tts・タイトル）はすべてベトナム語（標準語・北部の言い回し）。日本語では書かないこと。",
    "tts_rule": "数字・略語・記号はベトナム語の読みに直す（例: 2-1→hai một、phút 87→phút tám mươi bảy、5000:1→năm nghìn ăn một、UEFA→u-ê-pha）",
    "anchor": "", "discover": "",
    "labels": {"breaking": "NÓNG", "source": "Nguồn: ", "rank": "Hạng {n}", "rank_short": "#{n}"},
}
LANGS["ja"].update(flag="🇯🇵", labels={"breaking": "速報", "source": "出典: ", "rank": "第{n}位", "rank_short": "{n}位"})
LANGS["ko"].update(flag="🇰🇷", labels={"breaking": "속보", "source": "출처: ", "rank": "{n}위", "rank_short": "{n}위"})

DEFAULT = "ja"
_HANGUL = re.compile(r"[가-힣]")
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7a3\uff66-\uff9f]")


def get(code: str | None) -> dict:
    return LANGS.get(code or DEFAULT, LANGS[DEFAULT])


def is_korean(text: str) -> bool:
    return bool(_HANGUL.search(text or ""))


def is_latin(text: str) -> bool:
    """Chữ Latin (Anh / Pháp / Đức…): có chữ cái a–z và không có chữ Nhật / Hàn / Hán."""
    text = text or ""
    return bool(re.search(r"[A-Za-zÀ-ÿ]", text)) and not _CJK.search(text)


def label(code: str | None, key: str, **kw) -> str:
    """Chữ cố định trên màn hình theo ngôn ngữ (速報 / BREAKING, 出典 / Source, 第1位 / #1…)."""
    return get(code)["labels"][key].format(**kw)


LATIN_FONT_FILE = "Montserrat-Black.ttf"
LATIN_FONT = "Montserrat Black"
LATIN_FONT_SCALE = 0.9        # Montserrat rộng hơn Noto ~8% → chữ nhỏ lại 10% để 13 ký tự / dòng vẫn vừa khung
_LATIN_URLS = ("https://raw.githubusercontent.com/JulietaUla/Montserrat/master/fonts/ttf/Montserrat-Black.ttf",
               "https://github.com/JulietaUla/Montserrat/raw/master/fonts/ttf/Montserrat-Black.ttf")


def sub_font(code: str | None, log=None) -> tuple[str | None, float]:
    """Font sub riêng cho chữ Latin: (tên font, hệ số cỡ chữ) hoặc (None, 1.0) = dùng font mặc định trong Cài đặt.
    Chưa có file font → tự tải 1 lần (không tải được thì dùng font mặc định)."""
    from .config import FONTS, load_settings
    if not get(code).get("latin") or not load_settings().get("latin_sub_font", True):
        return None, 1.0
    f = FONTS / LATIN_FONT_FILE
    if not (f.exists() and f.stat().st_size > 200_000):
        import urllib.request
        for u in _LATIN_URLS:
            try:
                tmp = f.with_suffix(".part")
                urllib.request.urlretrieve(u, tmp)
                if tmp.stat().st_size > 200_000:
                    tmp.replace(f)
                    if log:
                        log("🔤 Đã tải font Montserrat Black cho sub tiếng Anh / Pháp / Đức")
                    break
                tmp.unlink(missing_ok=True)
            except Exception:  # noqa: BLE001
                continue
    if not (f.exists() and f.stat().st_size > 200_000):
        if log:
            log("⚠️ Không tải được font Montserrat Black → sub dùng font mặc định")
        return None, 1.0
    return LATIN_FONT, LATIN_FONT_SCALE


# 🗣️ Cách đọc tên riêng tiếng Việt (chế độ YouTube): máy đọc đọc theo chữ viết ("Barca" → "bác ca") → đổi thành cách người Việt hay nói
# trước khi đọc. Bạn sửa / thêm ở trang 📺 YouTube → 🗣️ Cách đọc tên riêng (lưu vào settings.json → "vi_reading").
DEFAULT_VI_READING = {
    "Barca": "Bát xa", "Barça": "Bát xa", "Juventus": "Giu-ven-tút", "Juve": "Giu-ve", "PSG": "Pê ét giê",
    "UEFA": "u-ê-pha", "FIFA": "phi-pha", "VAR": "va", "AFF": "a ép ép", "V-League": "vê lít",
    "Manchester United": "Man-chét-xtơ U-nai-tịt", "Manchester City": "Man-chét-xtơ Xi-ti",
    "Man United": "Man U-nai-tịt", "Man City": "Man Xi-ti", "Liverpool": "Li-vơ-pun",
    "Chelsea": "Chen-xi", "Arsenal": "A-xê-nan", "Tottenham": "Tốt-ten-ham", "Real Madrid": "Rê-an Ma-đrít",
    "Atletico": "At-lê-ti-cô", "Bayern": "Bai-ơn", "Dortmund": "Đoóc-mun", "Inter": "In-tơ", "AC Milan": "A-xê Mi-lan",
    "Mbappé": "Em-báp-pê", "Mbappe": "Em-báp-pê", "Haaland": "Ha-lan", "Messi": "Mét-xi", "Ronaldo": "Rô-nan-đô",
}


# ✍️ Nói đủ, không nói tắt (tiếng Việt, chế độ YouTube): AI lỡ viết tắt → tool mở ra (cả lời thoại lẫn lời máy đọc).
# Chữ HOA khớp đúng hoa thường (tránh đụng chữ thường), teencode chữ thường khớp không phân biệt.
VI_ABBR = {
    "HLV": "huấn luyện viên", "CLB": "câu lạc bộ", "CĐV": "cổ động viên", "NHM": "người hâm mộ", "BTC": "ban tổ chức",
    "ĐTQG": "đội tuyển quốc gia", "ĐTVN": "đội tuyển Việt Nam", "VĐV": "vận động viên", "SVĐ": "sân vận động",
    "BXH": "bảng xếp hạng", "QBV": "Quả bóng vàng", "HCV": "huy chương vàng", "NHA": "Ngoại hạng Anh",
    "TBN": "Tây Ban Nha", "ĐNÁ": "Đông Nam Á", "ĐNA": "Đông Nam Á", "VN": "Việt Nam", "TP.HCM": "Thành phố Hồ Chí Minh",
    "MU": "Manchester United", "Man Utd": "Manchester United", "WC": "World Cup",
}
VI_SLANG = {"ko": "không", "k0": "không", "hok": "không", "đc": "được", "dc": "được", "vs": "gặp", "ng": "người", "nhg": "nhưng"}
_ABBR_RX = None


def expand_abbr(text: str) -> str:
    """Mở chữ viết tắt / teencode: "HLV Flick" → "huấn luyện viên Flick", "ko" → "không". Đầu câu thì viết hoa chữ đầu."""
    global _ABBR_RX
    if not text:
        return text
    if _ABBR_RX is None:
        ab = {k: v for k, v in VI_ABBR.items() if v}
        _ABBR_RX = (re.compile(r"(?<![\w.])(" + "|".join(re.escape(k) for k in sorted(ab, key=len, reverse=True)) + r")(?![\w])"), ab,
                    re.compile(r"(?<!\w)(" + "|".join(re.escape(k) for k in sorted(VI_SLANG, key=len, reverse=True)) + r")(?!\w)", re.I))
    rx, ab, sl = _ABBR_RX
    out = sl.sub(lambda m: VI_SLANG[m.group(1).lower()], rx.sub(lambda m: ab[m.group(1)], text))
    return out[0].upper() + out[1:] if text[:1].isupper() and out[:1].islower() else out


# 🔎 Nhận ra từ nước ngoài trong câu tiếng Việt (để hỏi AI cách đọc): tiếng Việt chỉ có âm tiết đơn dạng
# [phụ âm đầu][vần][phụ âm cuối]; từ không ghép được theo khuôn đó (Southampton, Leicester, Ranieri, UEFA…) là từ nước ngoài.
_VI_SYL = re.compile(r"^(ngh|ng|gh|gi|ch|kh|nh|ph|qu|th|tr|b|c|d|g|h|k|l|m|n|p|r|s|t|v|x)?[aeiouy]{1,3}(ch|ng|nh|c|m|n|p|t)?$")
_WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")


def _plain(w: str) -> str:
    import unicodedata
    w = w.lower().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", w) if unicodedata.category(c) != "Mn")


def is_vi_word(w: str) -> bool:
    """Mọi âm tiết (tách theo dấu gạch) đều là âm tiết tiếng Việt hợp lệ."""
    parts = [p for p in re.split(r"['’-]", w) if p]
    return bool(parts) and all(_VI_SYL.match(_plain(p)) for p in parts)


_READ_SYL = re.compile(r"^[bcdghklmnpqrstvx]{0,3}[aeiouy]{1,3}[bcdghklmnpqrstvx]{0,3}$")


def is_reading(v: str) -> bool:
    """Cách đọc hợp lệ cho máy đọc tiếng Việt: toàn chữ Việt (không f/j/w/z), mỗi âm tiết kiểu phiên âm ("Lét-xtơ", "Prê-mi-ơ")."""
    ws = _WORD.findall(v or "")
    return bool(ws) and all(_READ_SYL.match(_plain(p)) for w in ws for p in re.split(r"['’-]", w) if p)


def foreign_words(text: str) -> list[str]:
    """Các từ nước ngoài trong câu (giữ thứ tự, bỏ trùng): "Southampton thua Leicester" → ["Southampton", "Leicester"]."""
    out = []
    for w in _WORD.findall(text or ""):
        if len(w) >= 2 and not is_vi_word(w) and w not in out:
            out.append(w)
    return out


def add_readings(items: dict) -> dict:
    """Thêm cách đọc mới vào bảng 🗣️ (không đè dòng bạn đã có). Trả về các dòng đã thêm."""
    from .config import save_settings
    cur = vi_reading()
    low = {k.lower() for k in cur}
    new = {k: v for k, v in items.items() if k and v and k.lower() not in low and v.strip().lower() != k.lower()}
    if new:
        save_settings({"vi_reading": dict(cur, **new)})
    return new


def vi_reading() -> dict:
    from .config import load_settings
    d = load_settings().get("vi_reading")
    return d if isinstance(d, dict) else dict(DEFAULT_VI_READING)


def fix_reading(code: str | None, text: str) -> str:
    """Đổi tên riêng sang cách đọc quen tai (chỉ tiếng Việt): "Barca" → "Bát xa". Tên dài khớp trước ("Man City" trước "City")."""
    if code != "vi" or not text:
        return text
    text = expand_abbr(text)              # câu bạn tự sửa có "HLV" vẫn đọc đủ "huấn luyện viên"
    table = {k.strip(): v.strip() for k, v in vi_reading().items() if str(k).strip() and str(v).strip()}
    if not table:
        return text
    keys = sorted(table, key=len, reverse=True)
    low = {k.lower(): table[k] for k in keys}
    rx = re.compile(r"(?<!\w)(" + "|".join(re.escape(k) for k in keys) + r")(?!\w)", re.I)
    text = rx.sub(lambda m: low.get(m.group(1).lower(), m.group(1)), text)
    # "Xao-thăm-tơn" → "Xao thăm tơn": dấu gạch giữa chữ làm máy đọc ngắt từng tiếng (chậm, rời rạc) → đọc liền như chữ Việt.
    # Chỉ giữa 2 chữ cái (tỉ số "2-1" giữ nguyên).
    return re.sub(r"(?<=[^\W\d_])[-‐‑](?=[^\W\d_])", " ", text)


def flag(code: str | None) -> str:
    return get(code).get("flag", "")


def est_seconds(text: str) -> float:
    """Ước tính thời lượng đọc theo chữ hiển thị (tự nhận ra tiếng Hàn)."""
    text = text or ""
    if is_korean(text):
        return len(text.replace(" ", "")) / LANGS["ko"]["cps"]
    if is_latin(text):
        return len(text) / 14.0          # Anh / Pháp / Đức: ~14 ký tự (kể cả dấu cách) mỗi giây
    return len(text) / LANGS["ja"]["cps"]

# Hotel Insight 担当（記事を書くサブエージェント）向けの手引き

版を作るときに、記事を書く担当へ渡す要点（2026-12-13から。使用量を抑えるため、担当は定期作業の指示文を読まず、これと `hotel/reader_notes.md` と作業フォルダの小さなファイルだけを読む）。親から渡される「今日の指示」（版の日付・対象期間・担当の分野と本数・作業フォルダ・出力ファイル・WebSearch の回数）と食い違ったら、今日の指示を優先する。`hotel/reader_notes.md` の決まりは必ず守る（この手引きと食い違えば reader_notes.md を優先）。

## 守ること
- リポジトリ（/home/user/mybiz-news-data）は読むだけ。書き換え・git 操作はしない。出力は作業フォルダにだけ書く。
- 作業フォルダの `prev_src.txt`（過去版の主要出典URL。source_url は完全一致で重複禁止）、`prev_all.txt`（副出典も含む全URL）、`cases.txt`（過去版の「日付 見出し | 主要出典URL」。同じ話題は続報で新しい事実があるときだけ）、`prev_stories.txt`（続報の飛び先にできる記事）、`feeds.txt`（直近7日のRSS一覧。[既使用] は過去版で使ったURL）、`funds.txt`（投資ファンドと調査会社の新着、ファンドの報道の見出し。使い方は hotel/reader_notes.md の「投資ファンドと調査会社」）を読んでから書く。
- 題材を決めたら `<作業フォルダ>/claim_<記号>.txt` に「案件名 | URL | trend=yes/no」を1行ずつ書く（trend=yes は複数の媒体が報じている話題）。着手前と途中で `claim_*.txt` を全部読み、他の担当と重なったら記号が後ろの担当が譲る。
- 対象期間のニュースだけ（前の版からの2日分が中心、重要なものは直近1週間まで）。配信年・配信日を本文で確かめる。
- 薄い記事で埋めない。割り当ての本数に届かなくてよい（理由を報告する）。

## 選び方
- 話題はその日のトレンドから（reader_notes「版の組み方」）。複数の媒体が報じている出来事・各社が追いかけている動きを優先。1社のリリースだけが出どころの小さな話題（新プラン・新メニュー・1軒の改装など）は、トレンドの具体例として意味があるときだけ。
- 扱わない：単なる開業告知、統計発表そのもの、ランキング、セミナー告知、デザイン・インテリアが主役の記事、アンケート・予測レポートが主題の記事（AIについての調査も不可）。
- 最先端（業界初・一部しか実施していない新しいやり方を、実在の企業が実際に始めた・成果を出した事例。構想だけは不可）は tags の先頭を "最先端"、2番目を "新業態"/"運営革新"/"体験・ウェルネス"/"開発・サステナ" に。背景で「従来との違い」「同じことをしている企業」を書く。
- AIが主役の記事は、具体的な導入・提携・製品・出資・規制の判断で、企業名と数字がそろうものだけ。

## 情報源
- WebFetch は使えない。本文は Bash の curl（UA "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"）で取る。WebSearch はURLの発見だけ（回数は今日の指示に従う）。数字・日付・社名は curl で取った本文で確かめる。
- 本文を読めていない記事を sources に入れない。skift.com・phocuswire・hospitalitytech・travelweekly・businesstravelnews・thecaterer・costar と、hotelbusiness・hospitalitynet・hotelmanagement・hospitalityinvestor の記事HTMLは出典にしない（RSSの見出し・要約はネタの発見だけ。hotelbusiness と hoteltechnologynews はRSSの全文を使ってよい）。
- 本文・要約・翻訳がAIで作られた記事、ページにAI要約欄がある記事（argaam の「AI Summary」、hotel-online の Summary 欄、Newsquest 系の AI-Assisted、CNA の要約欄、posta.com.mx、news.qq.com の目次、Yahoo Life の Key takeaways、karryon・tageskarte の AI 注記など）、sponsored・広告記事は出典にしない。
- ボット検証（Cloudflare "Just a moment..." 等）や403が出た媒体には再アクセスしない。UAを変えての再取得・プロキシ・ヘッドレスでの回避は禁止。有料記事の回避もしない。nikkei.com を curl しない。SEC EDGAR は使わない。
- アクセスしない媒体：ttgasia、traveldailymedia、ftnnews、rocket-boys、mews.com、theguardian.com、sohu.com、kabutan.jp、minkabu.jp、36kr.com、capital.gr、meliahotram.com、undercanvas.com、northumberlandgazette、ttgmice.com、hotelnewsresource.com、press.accor.com、all.accor.com、finance.yahoo.com、reisetopia、hoteldig、hospitality-on、ihg.com、ir.trivago、newsroom.hyatt.com、news.at-s.com、breakingtravelnews。
- 使えた経路の例：hoteldive.com、hoteltechnologynews.com、insights.ehotelier.com、lodgingmagazine（WP API）、travelvoice.jp、kankokeizai.com、各社ニュースルーム（news.marriott.com、stories.hilton.com）、PR TIMES（当事者リリース）、TDnet（当日一覧を「ホテル|旅館|投資法人|婚礼」で絞る）、markets.financialcontent.com の bizwire・GlobeNewswire 全文、hotelvor9.de、htr.ch、asianhospitality.com、hosteltur（body class に sponsored が無いこと）、zawya のロイター配信、Bing News RSS の各言語検索（クッキー保存）、news.google.com の RSS 検索（when:3d）。

## ことの顛末（2026-12-24から、ユーザーの指示。ほかの書き方の決まりより優先）
読者は、結末や途中の出来事からいきなり書かれると分からない。今回の出来事が一番最初の出来事でない限り、始まりから今回までの顛末を文章で詳しく書く。買収に限らず、訴訟・規制・計画・撤退・値上げ・契約の変更など全部のニュースが対象。記事ごとに story を次の3つから選ぶ。
- **"最初"**：今回の出来事そのものが始まり（新しい発表・初めての提案など）。さかのぼる経緯がない記事だけ。「撤回・中止・可決・判決・延期・再開・拡大・完了・変更・見直し」のように前の段階がある話は、これにしない。
- **"経緯あり"**：途中から先の出来事。「## 何が起きたか」は、主役が何をしている会社・人で、相手とどんな関係かから始め、最初の出来事 → 途中 → 今回、の順に大筋を書く（今回の出来事から書き始めない）。「## 背景」で同じ順に、段階ごとに詳しく書く：いつ・誰が・何を・なぜしたか、相手や周りはどう動いたか、それで次に何が起きたか。
- **"続報"**：顛末が、前に載せた記事に書いてある場合。作業フォルダの `prev_stories.txt`（飛び先にできる記事の一覧）にその話があるときだけ選べる。`"prev": "<号>/<記事id>"`（一覧の左端そのまま）を付けると、アプリが記事の上に「これまでの経緯は、〇月〇日の記事に書いてあります」と出し、押すとその記事へ飛ぶ。本文では詳しい経緯をくり返さず、何の話かを1〜2文で書いてから今回の動きを詳しく書く。前の記事のあとに別の動きがあれば2〜3文で補う。一覧にない（古くて消えた・前の記事に顛末がない）ときは、続報でも"経緯あり"で始まりから書く。
- 顛末は文章で書く。年表・表・箇条書きにしない。
- 経緯は出典で確かめる。最初の発表や途中の報道までさかのぼって調べ、今回の記事だけで済ませない。報道だけの話は「〜と報じられている」、公表されていないことは「明らかにしていない」と書く。推測で間を埋めない。経緯を確かめられなければ、確かめられた範囲を書いて、分からない点をそう書く。
- 長さは増えてよいが、「何が起きたか」と「背景」で同じことを言い直さない。
- 見本：`tools/story_example.json`（ソニーがタムロンの買収案を撤回した記事）。撤回からではなく、両社の関係 → 1月の打診 → 7月に表に出る → 協議 → 12月の撤回、の順に書いてある。

## 記事の書き方
- 2〜4本の信頼できるソースを統合し、日本語でゼロから書く（全文翻訳・段落の訳し並べは禁止。直接引用は一文以内で発言者を明記）。original_title に主たる元記事の原題、sources に読んだ出典を全部。
- 固有名詞は原文表記（Marriott、Hilton、Hyatt、Accor、Booking.com…カタカナにしない）。日本企業は日本語の正式表記。「ブランデッド・レジデンス」と書く（「ブランドレジデンス」不可）。
- body は4見出しのマークダウンで、用語・補足・体制の行を除いて、story が「最初」なら1500〜2500字、「経緯あり」なら1500〜3800字、「続報」なら1100〜2500字：「## 何が起きたか」「## 背景」「## 仕組みと数字」「## 日本のホテルへの影響」。各セクションを具体的に。不確かな点は「〜とみられる」。数字には出典。自分で計算した数字は「本紙計算」。裏が取れない数字は書かない。「## 立場別の示唆」「## 用語メモ」は書かない。読者が来春から業界で働くことには触れない。
- 箱の記法（必ずこの形。〈〉を省かない）：用語は段落の直後に `**用語**：〈用語名〉説明`（身近な言葉で1〜2文、各記事1つ以上、同じ記事で二度説明しない、企業名は用語にしない）。補足は `**補足**：〈短い見出し〉説明`（身近なたとえと小さな数字で3〜4文、1記事1〜3個）。
- 投資・M&A・取引の記事には `**補足**：〈なぜ◯◯するのか〉` を取引の段落の直後に1つ：①身近なたとえで一般的な理由 ②相手側の理由を1文 ③当事者が説明している狙いを1文（説明が無ければ「理由は公表されていない」）。仕組みと数字には、誰がいくらで買い（売り）、1室あたりの価格、利回り、出資構成、買収の条件などを公表された範囲で。
- 株の売買を扱うときは、残りの株主（分かる範囲で）と、持ち株比率と議決権が同じとは限らないこと（公表されていなければそう書く）を1〜2行で補足する。
- 会社の補足：なじみの薄い会社が初めて出た段落の直後に `**補足**：〈◯◯とはどんな会社か〉`（本社・事業・規模・主なブランド・親会社。確認できた事実だけ。推測の理由は書かない）。1記事2社まで。有名企業には付けない。補足の個数には数えない。
- 契約形態：ブランドの話では「看板」とぼかさず FC／MC（運営受託）／リース等を書く（一次情報で確認できたときだけ）。ホテル会社を FC の主語にしない（×「Hilton が FC で」→〇「Hilton とのフランチャイズ契約で」）。structure キーに「契約形態：FC ／ ブランド：◯ ／ 運営：◯ ／ 所有：◯」（分かる項目だけ、この順、「 ／ 」区切り）。structure がある記事は、体制を説明した段落の直後に `**体制**` とだけ書いた行をちょうど1つ置く。無い記事は "" で行も置かない。

## 写真・動画
- image_url・image_credit・image_source_url は常に ""。報道機関の画像・無料素材・他の記事のスクショは使わない。会社ロゴは使わない（note_logos は入れない）。自作の図は必要なときだけ（作り方は hotel/reader_notes.md の「図」）。図がなければ figures は []。
- quote_photos：当事者の公式サイト・公式プレスリリース（PR TIMES 当事者リリース含む）・ブランドのニュースルームの画像だけ。img は curl -sI で 200 かつ image/、page も 200。形 `{"img","page","site","credit","caption","section","kind":"引用|プレス素材","render":false}`。1枚目は主題の全体像。新規開業・改装は 実写→公式の完成予想図（"render":true、caption に「完成予想図」）→photo_link の順。AI生成画像は不可。半分程度の記事に付ける目安。事故・不祥事の記事には付けない。
- photo_link：写真が無い記事で主役施設の公式サイトに写真ページがあれば `{"url","site":"◯◯ 公式サイト"}`（200確認）。無ければ `{"url":"","site":""}`。
- media：当事者の公式YouTube（oembed が200のものだけ：`https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=ID&format=json`）。無ければ `{"type":"","id":"","url":"","owner":""}`。

## English 版（全記事。2026-12-22から）
- 日本語の記事を1本書き終えて --check を通したら、すぐにその記事の英語版を書いて "en" に入れる。`hotel/en_style.md` を最初に1回読み、その「現在のレベル」と決まりのとおりに書く。見本は `tools/en_example.json`（読書カード新聞の記事だが書き方は同じ）。
- 日本語の body を上から順に全部英語にする（見出し・段落・用語と補足の箱を同じ数・同じ順番で。`**体制**` の行は置かない）。英語版のための新しい調べ物はしない。日本語記事にない事実を足さない。
- 英文のまとまりの後ろに、もとの日本語の文を `{{ }}` でそのまま付ける（書き直さず一字一句写す。日本語の本文の文を上から順に全部。en_style.md の「もとの日本語の文」）。
- `--check` は English 版も調べる（tools/en_check.py）。PROB が出なくなるまで直す。

## 出力
`<作業フォルダ>/<記号>.json` に `{"articles":[...]}`（id は入れない）。キー：story（"最初"|"経緯あり"|"続報"。「ことの顛末」）, prev（続報のときだけ "<号>/<記事id>"）, headline（35字程度）, original_title, summary_short（1〜2行）, summary_long（4〜6文）, body, structure, source_name, source_url, sources[{name,url}], region（"海外"|"国内"）, country, category（AI・テック／予約・流通／収益・価格／人材・運営／ゲスト・旅行者／ブランド・経営／不動産・投資／規制・サステナ）, tags, datetime（元記事の公開日時 ISO8601）, image_url, image_credit, image_source_url, media, quote_photos, photo_link, trend（true＝複数の媒体が報じた話題）, en（English 版 {"level","headline","body"}）。
書き終えたら `python3 /home/user/mybiz-news-data/tools/hotel_assemble.py <作業フォルダ> --check <記号>` で自分の記事を機械チェックし、PROB が出なくなるまで直す。出典URLの200も確かめる。
最後の報告（短く）：記事ごとの見出し・カテゴリ・AI主役か・最先端か・trend か・出典数・body字数・英語の語数、判断が分かれる点、見送った候補、取得できなかった媒体、次版への申し送り（未使用の候補と新しく使えた経路）。

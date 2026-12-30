#!/usr/bin/env python3
"""Hotel Insight の話題の順位表を作る（2026-12-27、読者の指示。tools/hotel_prep.py の後に使う）。

使い方:
  python3 tools/hotel_trends.py <作業フォルダ> [日数=2]
      大手を含むニュース検索の見出しと feeds.txt を合わせ、似た見出しをまとめて「何媒体が報じたか」で並べる → topics.txt
  python3 tools/hotel_trends.py <作業フォルダ> --save <版の日付>
      親が書いた <作業フォルダ>/ranking.md を hotel/ranking.md の先頭に足す（7版分だけ残す）
数え方: 同じ媒体は1と数える。Yahoo!ニュースなどの転載は、題の終わりの（社名）を元の媒体とみなす。
        プレスリリース配信・ポータルは数えない。日本語と英語の見出しは自動ではまとまらないので、親が合わせる。
"""
import sys, os, re, html, math, time, subprocess, email.utils, datetime, collections, urllib.parse as U

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
JA, EN = "hl=ja&gl=JP&ceid=JP:ja", "hl=en-US&gl=US&ceid=US:en"
# 続けて引くと 429（回数の制限）になるので、数を絞り、間を空ける。429 が出たら引き直さない
QUERIES = [
    ("(観光 OR ホテル OR 訪日 OR 旅行) (site:nikkei.com OR site:nhk.or.jp OR site:yomiuri.co.jp OR site:asahi.com OR site:mainichi.jp OR site:jiji.com OR site:sankei.com) -\"PR TIMES\" -プレスリリース -適時開示", JA),
    ("(hotel OR hotels OR tourism OR tourists OR travel) (site:reuters.com OR site:apnews.com OR site:bbc.com OR site:bloomberg.com OR site:ft.com OR site:wsj.com OR site:cnbc.com OR site:nytimes.com)", EN),
    ("訪日客 OR インバウンド OR オーバーツーリズム OR 宿泊税 OR 民泊", JA),
    ("ホテル OR 旅館 OR 温泉", JA),
    ("観光客 OR 観光庁 OR 旅行会社 OR 国際線", JA),
    ("hotels OR hotelier OR \"hotel chain\" OR Airbnb OR \"Booking.com\"", EN),
    ("tourism OR tourists OR \"tourist tax\" OR overtourism", EN),
]
# 買収・提携の見出しだけを集める検索（2026-12-30、読者の指示）。Google は回数が増えると止められるので Bing ニュースを使う。
# 件数が少ないので直近7日で引き、順位とは別の欄に出す
DEALS = [(q, "ja-JP") for q in ("ホテル 買収", "ホテル 筆頭株主", "旅館 事業承継", "リゾート 譲渡", "スキー場 買収", "旅行会社 買収", "観光 資本業務提携", "ホテル 株主提案")] + \
        [(q, "en-US") for q in ("hotel company takeover", "hotel activist investor", "travel company acquires", "hotel technology acquisition", "resort operator merger", "cruise OR airline takeover bid", "hotel deal collapses")]
MAJOR = ["日本経済新聞", "日経", "NHK", "読売新聞", "朝日新聞", "毎日新聞", "時事", "共同通信", "産経", "Reuters", "ロイター", "AP News", "AFP",
         "BBC", "Bloomberg", "ブルームバーグ", "Financial Times", "Wall Street Journal", "WSJ", "New York Times", "Washington Post", "CNBC"]
SKIP = re.compile(r"PR ?TIMES|PRワイヤー|Newswire|PRNewswire|Business Wire|アットプレス|@Press|ウォーカープラス|とれまが|公式|大学|openPR|Magzter|HotelBank|^Yahoo!|^MSN|Infoseek|Excite|ニコニコ|ライブドア|Webポータル|AOL|dメニュー", re.I)
JUNK = re.compile(r"Market Size|CAGR|市場規模|ランキング［|独自調査|占い|クーポン|セール|競馬|試合|天気|プレスリリース|PR TIMES|適時開示|Test Day|Boxing Day Test|フェア」|アフタヌーンティー|キャンペーン|ビュッフェ|プラン」")
STOP = set("""with from that this after over into will have been says said more than your what when where their they about amid could would
hotel hotels travel tourism tourist tourists news first year years para como desde hotelera hoteles turismo sobre christmas holiday best""".split())
JSTOP = {"観光", "ホテ", "テル", "旅行", "旅館", "ニュ", "ュー", "ース", "日本", "訪日", "行客", "光客", "日客", "年末", "末年", "年始", "温泉", "発表", "20", "02", "26", "27", "12", "月2"}


def curl(u):
    return subprocess.run(["curl", "-sL", "-m", "30", "-A", UA, "-w", "\n%{http_code}", u], capture_output=True).stdout.decode("utf-8", "ignore")


def tag(x, t):
    m = re.search(r"(?s)<%s[^>]*>(.*?)</%s>" % (t, t), x)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1)))).strip() if m else ""


def is_major(s):
    return any(m.lower() in s.lower() for m in MAJOR)


def norm(s):
    s = re.sub(r"(NEWS ?WEB|ニュース(?=$)|デジタル|オンライン|on MSN|電子版|webunプラス|\(ヴァーグ\))", "", s).strip()
    for m in ("NHK", "日本経済新聞", "読売新聞", "朝日新聞", "毎日新聞", "BBC", "Reuters", "AFP"):
        if m in s: return m
    if "時事" in s: return "時事通信"
    if "産経" in s: return "産経新聞"
    if "TRAICY" in s: return "トライシー"
    return {"news.web": "NHK", "AP": "AP News"}.get(s, s)


def is_release(it):
    """時事・産経・毎日・朝日のサイトに載るプレスリリースの転載。題がほとんど同じ宣伝が、その4社にだけ出る"""
    srcs = {x[1] for x in it}
    key = [re.sub(r"[\W_]", "", x[2])[:24] for x in it]
    return len(srcs) >= 2 and srcs <= {"時事通信", "産経新聞", "毎日新聞", "朝日新聞"} and (len(set(key)) < len(key) or any(x[2].startswith(("【", "［")) for x in it))


def grams(t):
    ja = len(re.findall(r"[ぁ-んァ-ヶ一-龥]", t)) > 5
    if ja:
        out = set()
        for run in re.findall(r"[ァ-ヶー一-龥A-Za-z0-9]+", t):
            out |= {run[i:i + 2] for i in range(len(run) - 1)}
        return {"j" + g for g in out if g not in JSTOP}
    return {"e" + w for w in re.findall(r"[a-zà-ÿ]{4,}", t.lower()) if w not in STOP}


def collect(work, days):
    cut = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    rows, log = [], []
    for i, (q, loc) in enumerate(QUERIES):
        if i: time.sleep(8)
        r = curl("https://news.google.com/rss/search?q=%s&%s" % (U.quote(q + " when:%dd" % days), loc))
        its = re.findall(r"(?s)<item>(.*?)</item>", r)
        log.append("%s %d件 %s" % (r[-3:], len(its), q[:40]))
        for x in its:
            try: dt = email.utils.parsedate_to_datetime(tag(x, "pubDate"))
            except Exception: continue
            s, t = tag(x, "source"), tag(x, "title")
            if s and t.endswith(" - " + s): t = t[:-len(s) - 3]
            m = re.search(r"[（(]([^（）()]{2,25})[）)]$", t)
            if m and re.search(r"Yahoo|goo|MSN|dメニュー|Infoseek|ライブドア|ニコニコ|Excite", s): s, t = (m.group(1) if "掲載" not in m.group(1) else s), t[:m.start()]
            if dt >= cut: rows.append((dt, norm(s), t, tag(x, "link")))
    p = os.path.join(work, "feeds.txt")
    if os.path.exists(p):
        L = open(p, encoding="utf-8").read().split("\n")
        y = datetime.datetime.now(datetime.timezone.utc)
        for i, l in enumerate(L):
            m = re.match(r"(\d\d)-(\d\d) \[\w+\] (.{22}) (.*)", l)
            if not m: continue
            d = datetime.datetime(y.year, int(m[1]), int(m[2]), 23, tzinfo=datetime.timezone.utc)
            if d > y + datetime.timedelta(days=2): d = d.replace(year=y.year - 1)
            if d >= cut: rows.append((d, m[3].strip(), m[4].replace("[既使用] ", "★既使用 "), (L[i + 1].split() or [""])[0]))
    return rows, log


D_TRAVEL = re.compile(r"ホテル|旅館|リゾート|スキー場|温泉|旅行|観光|遊園地|テーマパーク|宿泊|民泊|航空|空港|クルーズ|フェリー|\bhotels?\b|resort|travel|tourism|cruise|airline|ferry|theme park|\bski\b|hospitality|casino|\binn\b|hostel", re.I)
D_DEAL = re.compile(r"買収|子会社化|TOB|ＴＯＢ|資本業務提携|事業承継|事業譲|譲渡|譲受|筆頭株主|株主提案|出資|引き継|引継|再建|破産|倒産|統合|合併|MBO|非公開化|閉鎖危機|acqui|takeover|take-private|merger|activist|proxy fight|stake|\bbid\b|buyout|administration|liquidation|bankrupt|\bbuys\b|\bsells?\b", re.I)
D_PR = re.compile(r"[&?]g=prt|/pr2/|/prs/|/pressrelease/|prtimes|press-release|news-release|straightpress|/release/")


def deals(days=7):
    cut = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    out, bad, seen = [], [], set()
    for q, mkt in DEALS:
        time.sleep(2)
        r = curl("https://www.bing.com/news/search?q=%s&format=rss&mkt=%s&qft=%s" % (U.quote(q), mkt, U.quote('interval="8"')))
        its = re.findall(r"(?s)<item>(.*?)</item>", r)
        if not its: bad.append("%s（%s）" % (q, r[-3:]))
        for x in its:
            try: dt = email.utils.parsedate_to_datetime(tag(x, "pubDate"))
            except Exception: continue
            s, t, l = tag(x, "News:Source"), tag(x, "title"), tag(x, "link")
            m = re.search(r"[?&]url=([^&]+)", l)
            k = re.sub(r"[\W_]", "", t)[:22]
            u, d = U.unquote(m.group(1)) if m else l, t + " " + re.sub(r"<[^>]+>", " ", tag(x, "description"))
            if dt < cut or k in seen or SKIP.search(s) or JUNK.search(t) or D_PR.search(u): continue
            if not (D_TRAVEL.search(t) and D_DEAL.search(d)) and not (D_DEAL.search(t) and D_TRAVEL.search(d)): continue   # 題にどちらか、題か概要にもう片方
            seen.add(k); out.append((dt, norm(s), t, u))
    return sorted(out, reverse=True), ["買収の検索 %d回・見出し%d件%s" % (len(DEALS), len(out), "・0件：" + "、".join(bad) if bad else "")]


def cluster(rows):
    rows = [r for r in rows if not SKIP.search(r[1]) and not JUNK.search(r[2])]
    G = [grams(r[2]) for r in rows]
    df = collections.Counter(g for s in G for g in s)
    idf = {g: math.log((len(rows) + 1) / n) for g, n in df.items()}
    w = lambda s: sum(idf[g] ** 2 for g in s)
    par = list(range(len(rows)))
    cl = []   # 先頭の見出しと、入っている見出しの平均の両方に似ているときだけ同じ話題にする
    for i in sorted(par, key=lambda i: rows[i][0], reverse=True):
        if len(G[i]) < 3: continue
        best, bs = None, 0
        for c in cl:
            sc = [w(G[i] & G[j]) / math.sqrt(w(G[i]) * w(G[j])) for j in c]
            v = (max(sc) + sum(sc) / len(sc)) / 2
            if v > bs: best, bs = c, v
        if best is not None and bs >= 0.27: best.append(i)
        else: cl.append([i])
    out = []
    for c in cl:
        if is_release([rows[j] for j in c]): continue
        srcs = list(dict.fromkeys(rows[j][1] for j in c))
        out.append((len(srcs), sum(is_major(s) for s in srcs), srcs, [rows[j] for j in c]))
    out.sort(key=lambda t: (t[0] + t[1], t[3][0][0]), reverse=True)
    return out


def main():
    work = sys.argv[1]
    if "--save" in sys.argv:
        date = sys.argv[sys.argv.index("--save") + 1]
        new = open(os.path.join(work, "ranking.md"), encoding="utf-8").read().strip()
        p = os.path.join(ROOT, "hotel/ranking.md")
        old = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
        secs = [s for s in re.split(r"(?m)^(?=## \d{4}-)", old)[1:] if not s.startswith("## " + date)]
        new = re.sub(r"(?m)^#+ .*\n", "", new, count=1) if new.startswith("#") else new
        head = "# Hotel Insight 話題の順位表（tools/hotel_trends.py が7版分だけ残す。決まりは hotel/reader_notes.md）\n\n"
        open(p, "w", encoding="utf-8").write(head + "\n".join(s.strip() + "\n" for s in (["## %s の版\n%s" % (date, new.strip())] + secs)[:7]))
        print("hotel/ranking.md に保存（%d版分）" % min(7, len(secs) + 1)); return
    days = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    rows, log = collect(work, days)
    top = cluster(rows)
    out = ["話題の順位（直近%d日、見出し%d件）。◎は大手。日本語と英語の同じ話題は親が合わせる" % (days, len(rows))] + ["  検索 " + l for l in log] + [""]
    multi = [t for t in top if t[0] >= 2]
    for n, (k, mj, srcs, it) in enumerate(multi[:60], 1):
        out.append("%d. %d媒体（大手%d） %s" % (n, k, mj, it[0][2]))
        out.append("   " + "、".join(("◎" if is_major(s) else "") + s for s in srcs[:12]))
        out += ["   - %s %s" % (x[1], x[2][:90]) for x in it[1:4]]
    out += ["", "大手1媒体だけが報じた見出し（重要なら拾う）"]
    out += ["- %s %s" % (s[0], it[0][2][:100]) for k, mj, s, it in top if k == 1 and mj and not it[0][2].startswith(("【", "［"))][:70]
    dl, dlog = deals()
    log += dlog
    out += ["", "買収・提携の見出し（直近7日。◎は大手。決まりは reader_notes の「面白い買収の探し方」）"] + ["  " + l for l in dlog]
    out += ["- %s %s%s %s\n    %s" % (d.strftime("%m-%d"), "◎" if is_major(x) else "", x, t[:110], u) for d, x, t, u in dl]
    open(os.path.join(work, "topics.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("topics.txt 見出し%d件 → 2媒体以上の話題%d件" % (len(rows), len(multi)))
    for l in log: print("  " + l)


if __name__ == "__main__":
    main()

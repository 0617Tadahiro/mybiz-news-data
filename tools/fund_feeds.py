#!/usr/bin/env python3
"""投資ファンドの買収・売却・出資と、ホテル・不動産の調査会社の新着を集める（2026-12-30、読者の指示）。

使い方: python3 tools/fund_feeds.py <作業フォルダ> [日数=7] [--hotel]
  <作業フォルダ>/funds.txt を作る。news_prep.py と hotel_prep.py から自動で呼ばれる。
  --hotel を付けると、ホテル・観光の調査会社とリートも見て、ホテル・観光に関係する行を先に並べる。
  <作業フォルダ>/used_urls.txt か prev_all.txt があれば、過去の号で使ったURLに [既使用] を付ける。
読書カード新聞（reading-cards）と Hotel Insight（mybiz-news-data）で同じファイル。直すときは両方そろえる。

決まり
- 機械での読み取りを断っているサイト（Blackstone・Carlyle・Ares・Warburg Pincus・CBRE・Colliers・Horwath HTL など）は、ここに足さない。
  その会社の話は「報道」の欄（Googleニュースの見出し）から拾い、元の記事か、売買の相手の発表で確かめる。
- 途中で 403 や "Just a moment" が出たサイトは、その回は飛ばすだけにする（引き直さない）。
- EQT・Lone Star・J-STAR は一覧が画面の動きで作られていて取れないので、報道の欄で拾う。
"""
import concurrent.futures as F, datetime, email.utils, html, os, re, subprocess, sys, time, urllib.parse as U

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
# (名前, 新着の一覧, 記事のURLの形)
FUNDS = [
    ("KKR", "https://www.kkr.com/insights", r"kkr\.com/insights/[\w-]{8,}"),
    ("Fortress", "https://www.fortress.com/news", r"fortress\.com/news/20"),
    ("Apollo", "https://www.apollo.com/insights-news", r"apollo\.com/insights-news/(insights|pressreleases)/.*20\d\d/"),
    ("Brookfield", "https://www.brookfield.com/news-insights", r"brookfield\.com/(news|views|insights)[\w-]*/.+/"),
    ("TPG", "https://www.tpg.com/news/", r"tpg\.com/news/[\w-]{12,}"),
    ("Bain Capital", "https://www.baincapital.com/news", r"baincapital\.com/news/[\w-]{12,}"),
    ("Starwood Capital", "https://www.starwoodcapital.com/feed/", "RSS"),
    ("CVC", "https://www.cvc.com/media/news/", r"cvc\.com/media/news/20\d\d/"),
    ("Gaw Capital", "https://www.gawcapital.com/news", r"gawcapital\.com/news/(pressrelease|groupnews)/"),
    ("Permira", "https://www.permira.com/news-and-insights/announcements", r"permira\.com/news-and-insights/announcements/.{8,}"),
    ("Advent", "https://www.adventinternational.com/news/", r"adventinternational\.com/news/.{12,}"),
    ("Cinven", "https://www.cinven.com/news-insights/", r"cinven\.com/news-insights/.{12,}"),
    ("CD&R", "https://www.cdr.com/news", r"cdr\.com/news/.{12,}"),
    ("Thoma Bravo", "https://www.thomabravo.com/press-releases", r"thomabravo\.com/press-releases/.{8,}"),
    ("アドバンテッジパートナーズ", "https://www.advantagepartners.com/news/", r"advantagepartners\.com/news/20\d{6}"),
    ("インテグラル", "https://www.integralkk.com/news/", r"integralkk\.com/20\d\d/"),
    ("丸の内キャピタル", "https://www.marunouchi-capital.com/news/", r"marunouchi-capital\.com/wp-content/uploads/20"),
    ("産業革新投資機構", "https://www.j-ic.co.jp/jp/news", r"j-ic\.co\.jp/jp/news/.+"),
]
HOTEL = [
    ("HVS", "https://www.hvs.com/", r"hvs\.com/article/"),
    ("WTTC", "https://wttc.org/feed/", "RSS"),
    ("AHLA", "https://www.ahla.com/rss.xml", "RSS"),
    ("クッシュマン", "https://www.cushmanwakefield.com/ja-jp/japan/insights", r"ja-jp/japan/insights/[\w-]{8,}"),
    ("サヴィルズ", "https://www.savills.co.jp/insight-and-opinion/", r"savills\.co\.jp/(research_articles|insight-and-opinion)/.*\d{5}"),
    ("日本不動産研究所", "https://reinet.or.jp/", r"reinet\.or\.jp/\?p="),
    ("ARES", "https://www.ares.or.jp/", r"ares\.or\.jp/news/20"),
    ("日本交通公社", "https://www.jtb.or.jp/", r"jtb\.or\.jp/(book|researchers|tourism-culture)/.+/.+/|jtb\.or\.jp/news/20"),
    ("インヴィンシブル", "https://www.invincible-inv.co.jp/", r"invincible-inv\.co\.jp/news/upd/"),
    ("ジャパン・ホテル・リート", "https://www.jhrth.co.jp/", r"jhrth\.co\.jp/file/news-|jhrth\.co\.jp/.*review"),
]
JA, EN = "hl=ja&gl=JP&ceid=JP:ja", "hl=en-US&gl=US&ceid=US:en"
NEWS = [
    ("(KKR OR ブラックストーン OR カーライル OR ベインキャピタル OR フォートレス OR アポロ OR CVC OR EQT OR MBKパートナーズ OR 日本産業パートナーズ OR インテグラル OR アドバンテッジパートナーズ) (買収 OR 売却 OR TOB OR 出資 OR 非公開化)", JA),
    ("(ポラリス OR ユニゾン OR ローンスター OR サーベラス OR PAG OR ウォーバーグ OR ブルックフィールド OR TPG OR ペルミラ OR アドベント) (ファンド) (買収 OR 売却 OR TOB OR 出資)", JA),
    ("(投資ファンド OR 買収ファンド) (買収 OR 売却 OR TOB OR MBO OR 非公開化 OR 再上場)", JA),
    ("(KKR OR Blackstone OR Carlyle OR \"Bain Capital\" OR Apollo OR TPG OR CVC OR EQT OR \"Warburg Pincus\") (acquire OR acquisition OR buyout OR takeover OR \"to sell\")", EN),
    ("(\"Silver Lake\" OR \"Thoma Bravo\" OR \"Hellman & Friedman\" OR \"Clayton Dubilier\" OR \"General Atlantic\" OR Cerberus OR Ardian OR Brookfield OR \"Fortress Investment\") (acquire OR acquisition OR buyout OR takeover)", EN),
    ("\"private equity\" (buyout OR takeover OR \"take private\" OR IPO) (site:reuters.com OR site:bloomberg.com OR site:ft.com OR site:wsj.com OR site:cnbc.com OR site:bbc.com OR site:apnews.com)", EN),
]
MAJOR = re.compile(r"日本経済新聞|日経|NHK|読売|朝日|毎日|産経|時事|共同|Reuters|ロイター|Bloomberg|ブルームバーグ|Financial Times|Wall Street Journal|WSJ|CNBC|BBC|AP News|New York Times", re.I)
DROP = re.compile(r"PR ?TIMES|Newswire|Business Wire|アットプレス|openPR|MarketBeat|marketscreener|simplywall|TipRanks|Defense World|Stock Titan|株探|みんかぶ|shares (sold|bought|acquired) by|price target|適時開示|law firm|shareholder alert|class action|Kalkine|StockTitan|TradingView|TIKR|MarketWatch|Seeking Alpha|Zacks|GuruFocus|Invezz|Buy, Hold or Sell|Stock Quote|SEC Filing|Globe and Mail|EnergyNow|gas price|Range Resource|Apollo (Micro|Hospital|Tyres|Pharmac)|Apollo’s C&F|scanx|BigGo|Investing\.com|とれまが|kabu|Yahoo!ファイナンス|ｄメニュー", re.I)
DEAL = re.compile(r"acqui|buyout|buy-out|takeover|take.?private|stake|merger|M&A|private equity|\bPE\b|\bIPO|\bbid\b|\bbuy(s|ing)?\b|\bsell(s|ing)?\b|\bsale\b|\bdeal|\boffer|invest(s|ment) in|買収|売却|TOB|ＴＯＢ|MBO|ＭＢＯ|出資|公開買|非公開化|非上場|再上場|子会社化|投資ファンド|買収ファンド|PE業界|譲渡|株主", re.I)
HOT = re.compile(r"hotel|resort|hospitality|lodging|leisure|touris|travel|airline|cruise|theme park|ホテル|旅館|宿泊|観光|旅行|リゾート|温泉|航空|テーマパーク", re.I)
NAV = re.compile(r"^(read more|learn more|view|more|see all|続きを読む|詳しく|一覧|もっと見る|pdf|download|next|previous)\b.{0,12}$", re.I)
MON = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
M = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DATES = [(re.compile(r"(20\d\d)\s?[./年-]\s?(\d{1,2})\s?[./月-]\s?(\d{1,2})"), "ymd"), (re.compile(M + r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d\d)", re.I), "mdy"),
         (re.compile(r"(\d{1,2})(?:st|nd|rd|th)?\s+" + M + r",?\s+(20\d\d)", re.I), "dmy")]
TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()


def curl(u, t=25):
    r = subprocess.run(["curl", "-sL", "-m", str(t), "-A", UA, "-w", "\n%{http_code}", u], capture_output=True).stdout.decode("utf-8", "ignore")
    return r[:-4], r[-3:]


def text(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", x or ""))))).strip()


def mkdate(k, m):
    try:
        g = m.groups()
        if k == "ymd": d = (int(g[0]), int(g[1]), int(g[2]))
        elif k == "mdy": d = (int(g[2]), MON[g[0][:3].lower()], int(g[1]))
        else: d = (int(g[2]), MON[g[1][:3].lower()], int(g[0]))
        return datetime.date(*d)
    except ValueError:
        return None


def dates(s):
    """文字列の中の日付を (位置, 日付) で返す"""
    out = []
    for r, k in DATES:
        for m in r.finditer(s):
            d = mkdate(k, m)
            if d: out.append((m.start(), d))
    return sorted(out)


def url_date(u):
    m = re.search(r"/(20\d\d)[/-]?(\d\d)[/-]?(\d\d)", u)
    return mkdate("ymd", m) if m else None


def old_url(u, cut):
    """URLの年月（/2025/09/ など）が期間より前なら、目立つ所に置かれた昔の記事"""
    m = re.search(r"/(20\d\d)/(\d\d)/", u)
    return bool(m) and (int(m[1]), int(m[2])) < (cut.year, cut.month)


def page_date(u):
    """一覧に日付がない記事は、記事のページで公開日を確かめる"""
    if u.lower().split("?")[0].endswith(".pdf"): return None, ""
    s, code = curl(u)
    if code != "200": return None, ""
    t = re.search(r'property="og:title"[^>]*content="([^"]+)"|content="([^"]+)"[^>]*property="og:title"', s)
    t = text((t[1] or t[2]) if t else (re.search(r"(?s)<title[^>]*>(.*?)</title>", s) or [0, ""])[1])
    m = re.search(r'(?:article:published_time"[^>]*content="|"datePublished"\s*:\s*"|<time[^>]*datetime=")(20\d\d-\d\d-\d\d)', s)
    if m: return datetime.date.fromisoformat(m[1]), t
    b = text(re.sub(r"(?s)<(script|style|header|nav|footer)\b.*?</\1>", " ", s))[:2500]
    ds = [d for _, d in dates(b) if d <= TODAY]
    return (ds[0] if ds else None), t


def rss(raw):
    out = []
    for it in re.findall(r"(?s)<item>(.*?)</item>", raw):
        f = lambda k: text((re.search(r"(?s)<%s[^>]*>(.*?)</%s>" % (k, k), it) or [0, ""])[1])
        try: d = email.utils.parsedate_to_datetime(f("pubDate")).date()
        except Exception: d = (dates(f("pubDate")) or [(0, None)])[0][1]
        out.append((d, f("title"), f("link"), f("source")))
    return out


def site(row, cut):
    name, base, pat = row
    s, code = curl(base)
    if code != "200" or "Just a moment" in s[:3000]: return name, "読めない(%s)" % code, []
    if pat == "RSS":
        its = [(d, t, u) for d, t, u, _ in rss(s)]
        return name, "%d件" % len(its), [x for x in its if x[0] and x[0] >= cut and "/events/" not in x[2]]
    s = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", s)
    A = [(m.start(), m.end(), U.urljoin(base, html.unescape(m[1])).split("#")[0], text(m[2])) for m in re.finditer(r'(?s)<a\b[^>]*?href="([^"#]+)[^"]*"[^>]*>(.*?)</a>', s)]
    got, sure = {}, set()   # sure = 日付がURLか題に入っている記事
    A = [a for a in A if re.search(pat, a[2]) and a[2].rstrip("/") != base.rstrip("/")]
    for i, (b, e, u, t) in enumerate(A):
        lo = max([x[1] for x in A if x[1] <= b and x[2] != u] + [b - 500, 0])   # 隣の記事の日付を拾わない
        hi = min([x[0] for x in A if x[0] >= e and x[2] != u] + [e + 500, len(s)])
        d = url_date(u) or (dates(t) or [(0, None)])[0][1]
        if d: sure.add(u)
        if not d:
            pre, post = dates(text(s[lo:b])), dates(text(s[e:hi]))
            d = pre[-1][1] if pre else post[0][1] if post else None
        o = got.get(u, (None, "", u))
        got[u] = (o[0] or d, t if len(t) > len(o[1]) and not NAV.match(t) else o[1], u)
    its = list(got.values())
    # 日付がはっきりしない記事（隣の記事の日付かもしれない）は、記事のページで確かめる。1サイト8件まで
    chk = [x for x in its if (x[2] not in sure and (not x[0] or x[0] >= cut)) or (len(x[1]) < 12 and (not x[0] or x[0] >= cut))][:8]
    for x in chk:
        d, t = page_date(x[2])
        its[its.index(x)] = (x[0] if x[2] in sure else d or x[0], x[1] if len(x[1]) >= 12 else t, x[2])
    n = len(its)
    its = [x for x in its if len(x[1]) >= 8 and (x[2] in sure or not old_url(x[2], cut))]
    return name, "%d件%s" % (n, "" if not n or any(x[0] for x in got.values()) or any(x[0] for x in its) else "・日付が取れない"), [x for x in its if x[0] and cut <= x[0] <= TODAY + datetime.timedelta(days=1)]


def news(days):
    out, log = [], []
    for i, (q, loc) in enumerate(NEWS):
        if i: time.sleep(8)   # 1つの検索に名前を入れすぎると when:（日数）が効かなくなるので、増やすときは検索を分ける。続けて引くと 429（回数の制限）になる。出たら引き直さない
        s, code = curl("https://news.google.com/rss/search?q=%s&%s" % (U.quote(q + " when:%dd" % days), loc))
        its = rss(s)
        log.append("%s %d件 %s" % (code, len(its), q[:40]))
        for d, t, u, src in its:
            if src and t.endswith(" - " + src): t = t[:-len(src) - 3]
            if d and d >= TODAY - datetime.timedelta(days=days + 1) and DEAL.search(t) and not DROP.search(src + " " + t): out.append((d, src, t))
    seen, uniq = set(), []
    for x in sorted(out, key=lambda x: (not MAJOR.search(x[1]), -x[0].toordinal())):
        k = re.sub(r"\W", "", x[2].lower())[:22]
        if k not in seen: seen.add(k); uniq.append(x)
    return uniq, log


def run(work, days=7, hotel=False):
    cut = TODAY - datetime.timedelta(days=days)
    used = set()
    for f in ("used_urls.txt", "prev_all.txt"):
        p = os.path.join(work, f)
        if os.path.exists(p): used |= set(open(p, encoding="utf-8").read().split())
    with F.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda r: _safe(r, cut), FUNDS + (HOTEL if hotel else [])))
    heads, log = news(min(days, 3))
    L = ["ファンド・調査会社の新着（直近%d日。[既使用] は過去の号で使ったURL）" % days]
    rows = sorted(((d, n, t, u) for n, _, its in res for d, t, u in its), key=lambda x: x[0], reverse=True)
    if hotel: rows.sort(key=lambda x: not HOT.search(x[2] + x[3]))
    for d, n, t, u in rows:
        L.append("%s %s%s %s%s\n      %s" % (d.strftime("%m-%d"), "☆" if HOT.search(t + u) else "", n, "[既使用] " if u in used else "", t[:120], u))
    if hotel: heads.sort(key=lambda x: not HOT.search(x[2]))
    L += ["", "報道の見出し（直近%d日。◎は大手。Googleニュースの見出しなので出典にしない。元の記事を探して読む）" % min(days, 3)]
    L += ["%s %s%s %s" % (d.strftime("%m-%d"), "◎" if MAJOR.search(s) else "", s, t[:110]) for d, s, t in heads[:80]]
    L += ["", "集めた結果: " + "、".join("%s %s" % (n, st) for n, st, _ in res)] + ["  検索 " + l for l in log]
    open(os.path.join(work, "funds.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    bad = [n for n, st, _ in res if "読めない" in st or "取れない" in st or st.startswith("0件")]
    print("  funds.txt 新着%d件・報道%d件%s" % (len(rows), min(80, len(heads)), "（取れなかった: " + "、".join(bad) + "）" if bad else ""))


def _safe(r, cut):
    try: return site(r, cut)
    except Exception as e: return r[0], "読めない(%s)" % type(e).__name__, []


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    run(a[0], int(a[1]) if len(a) > 1 else 7, "--hotel" in sys.argv)

#!/usr/bin/env python3
"""Hotel Insight の版を作る前の下ごしらえ。担当に渡す小さなファイルを作業フォルダに作る。

使い方: python3 tools/hotel_prep.py <作業フォルダ> [RSSの日数=7]
作るもの:
  prev_src.txt … 過去版の主要出典URL（source_url。1行1件）
  prev_all.txt … 過去版の副出典も含む全URL
  cases.txt    … 過去版の「日付 見出し | 主要出典URL | tags」（新しい順）
  prev_stories.txt … 続報の飛び先にできる記事（tools/story.py）。1行 = 号/id | 見出し | 要約
  funds.txt    … 投資ファンドとホテル・不動産の調査会社の新着、ファンドの報道の見出し（tools/fund_feeds.py。1分ほど）。☆はホテル・観光
  feeds.txt    … 直近N日のRSS一覧（[既使用] は過去版で使ったURL）
過去版は hotel/articles.json・hotel/archive/*.json と、git 履歴にある hotel/articles.json の全版から集める。
"""
import json, glob, os, sys, subprocess, re, html, email.utils, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import story, fund_feeds

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
FEEDS = [("Hotel Business", "https://hotelbusiness.com/feed/", "full"),
         ("Hotel Technology News", "https://hoteltechnologynews.com/feed/", "full"),
         ("eHotelier", "https://insights.ehotelier.com/feed/", "html"),
         ("Skift", "https://skift.com/feed/", "html"),
         ("Hotel Dive", "https://www.hoteldive.com/feeds/news/", "html"),
         ("LODGING", "https://www.lodgingmagazine.com/feed/", "summary"),
         ("Hospitality Net", "https://www.hospitalitynet.org/rss/news.xml", "brief"),
         ("Hotel Management", "https://www.hotelmanagement.net/rss.xml", "summary"),
         ("Hospitality Investor", "https://www.hospitalityinvestor.com/rss.xml", "summary"),
         ("FTC", "https://www.ftc.gov/feeds/press-release.xml", "html"),
         ("EU Commission", "https://ec.europa.eu/commission/presscorner/api/rss?language=en", "html"),
         ("トラベルボイス", "https://www.travelvoice.jp/feed", "html"),
         ("観光経済新聞", "https://www.kankokeizai.com/feed/", "html"),
         ("訪日ラボ", "https://honichi.com/feed/", "html"),
         ("トライシー", "https://www.traicy.com/feed", "html"),
         ("Hosteltur", "https://www.hosteltur.com/feed", "html")]


def issues():
    seen = {}
    files = [os.path.join(ROOT, "hotel/articles.json")] + sorted(glob.glob(os.path.join(ROOT, "hotel/archive/20*.json")))
    for f in files:
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        seen.setdefault((d.get("generated_at") or "")[:10], d)
    revs = subprocess.run(["git", "-C", ROOT, "log", "--format=%H", "--", "hotel/articles.json"],
                          capture_output=True, text=True).stdout.split()
    for h in revs:
        t = subprocess.run(["git", "-C", ROOT, "show", h + ":hotel/articles.json"], capture_output=True, text=True).stdout
        try:
            d = json.loads(t)
        except Exception:
            continue
        seen.setdefault((d.get("generated_at") or "")[:10], d)
    return seen


def main(work, days):
    os.makedirs(work, exist_ok=True)
    src, allu, cases = [], [], []
    iss = issues()
    for g, d in iss.items():
        for a in d.get("articles", []):
            u = a.get("source_url")
            if u:
                src.append(u); allu.append(u)
            for s in a.get("sources") or []:
                if s.get("url"):
                    allu.append(s["url"])
            cases.append("%s %s | %s | tags=%s" % (g, a.get("headline", ""), u or "", ",".join((a.get("tags") or [])[:3])))

    def w(fn, L):
        L = list(dict.fromkeys(L))
        open(os.path.join(work, fn), "w", encoding="utf-8").write("\n".join(L) + "\n")
        print("  %s %d件" % (fn, len(L)))
    w("prev_src.txt", src); w("prev_all.txt", allu); w("cases.txt", sorted(cases, reverse=True))
    story.write_list("hotel", work)
    ds = sorted(k for k in iss if k)
    print("過去版 %d版（%s〜%s）" % (len(ds), ds[0], ds[-1]))
    used = set(allu)
    cut = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)

    def c(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(s or ""))).strip()

    def f(it, k):
        m = re.search(r"(?s)<%s[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</%s>" % (k, k), it)
        return m.group(1) if m else ""
    rows = []
    for name, url, kind in FEEDS:
        raw = subprocess.run(["curl", "-s", "-m", "30", "-L", "-A", UA, url], capture_output=True, text=True).stdout
        for it in re.findall(r"(?s)<item>(.*?)</item>", raw):
            d = f(it, "pubDate").strip()
            try:
                dt = email.utils.parsedate_to_datetime(d)
            except Exception:
                try:   # トラベルボイスは「2026-12-25 14:33:54 +0900」の形
                    dt = datetime.datetime.strptime(d, "%Y-%m-%d %H:%M:%S %z")
                except Exception:
                    continue
            if dt < cut:
                continue
            rows.append((dt, name, kind, c(f(it, "title")), c(f(it, "link")), c(f(it, "content:encoded")) or c(f(it, "description"))))
    rows.sort(reverse=True)
    out = ["計 %d 件（直近%d日）" % (len(rows), days)]
    for dt, name, kind, title, link, body in rows:
        out.append("%s [%s] %-22s %s%s" % (dt.strftime("%m-%d"), kind, name[:22], "[既使用] " if link in used else "", title[:92]))
        out.append("      %s  (body %d字)" % (link, len(body)))
    open(os.path.join(work, "feeds.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("  feeds.txt", out[0])
    try:
        fund_feeds.run(work, 7, hotel=True)
    except Exception as e:   # 取れなくても版づくりは続ける
        print("  funds.txt を作れなかった:", e)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 7)

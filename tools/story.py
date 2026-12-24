"""記事の顛末の区分（story）と、前の記事への案内（prev）。Hotel Insight と読書カード新聞で同じファイルを使う。

担当が書く値:
  "story": "最初"     … 今回の出来事そのものが始まり。さかのぼる経緯がない
  "story": "経緯あり" … 途中から先の出来事。始まりから今回までの顛末を、この記事の本文に詳しく書いた
  "story": "続報"     … 顛末は前の記事に書いてある。"prev": "<号>/<記事id>"（作業フォルダの prev_stories.txt の左端）を付ける
まとめるときに prev を {issue, id, headline, headline_en, at} に置き換える（アプリが記事の上に案内を出す）。
飛び先にできるのは、公開中の号（最新号と archive の号）にある、story が「最初」か「経緯あり」の記事だけ。
保存期間が過ぎた記事や、story のない記事（2026-12-24まで）は飛び先にできないので「経緯あり」で書く。
"""
import glob, json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KINDS = ("最初", "経緯あり", "続報")
KEEP = 7   # tools/archive.py の KEEP と同じ


def published(app):
    """公開中の号のうち、新しい号を出したあとも残るもの {号: (リポジトリ内のパス, 中身)}。app は "news" か "hotel"。"""
    d = json.load(open(os.path.join(ROOT, app, "articles.json"), encoding="utf-8"))
    out = {d["generated_at"][:10]: (app + "/articles.json", d)}
    for p in glob.glob(os.path.join(ROOT, app, "archive/20*.json")):
        out.setdefault(os.path.basename(p)[:-5], (app + "/archive/" + os.path.basename(p), json.load(open(p, encoding="utf-8"))))
    return {k: out[k] for k in sorted(out, reverse=True)[:KEEP]}


def targets(app):
    out = {}
    for issue, (path, d) in published(app).items():
        for a in d["articles"]:
            if a.get("story") in ("最初", "経緯あり"):
                out[issue + "/" + a["id"]] = (path, a)
    return out


def write_list(app, work):
    t = targets(app)
    L = ["%s | %s | %s" % (k, a["headline"], a["summary_short"].replace("\n", " ")) for k, (_, a) in t.items()]
    open(os.path.join(work, "prev_stories.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("  prev_stories.txt %d件（続報の飛び先にできる記事）" % len(L))


def check(app, a, t=None):
    s, p = a.get("story"), a.get("prev")
    if s not in KINDS:
        return ["story が「最初・経緯あり・続報」のどれでもない"]
    if s != "続報":
        return ["story が「%s」なのに prev がある" % s] if p else []
    key = p if isinstance(p, str) else "%s/%s" % (p.get("issue"), p.get("id")) if p else ""
    if key not in (targets(app) if t is None else t):
        return ["続報の prev「%s」が prev_stories.txt にない（なければ「経緯あり」にして顛末を本文に書く）" % key]
    return []


def resolve(app, a, t=None):
    """prev の "号/id" をアプリ用の形にする。at は、号が archive から消えたあとも開けるように、今のコミットの中の場所。"""
    p = a.get("prev")
    t = targets(app) if t is None else t
    if not isinstance(p, str) or p not in t:
        return
    path, b = t[p]
    sha = subprocess.run(["git", "-C", ROOT, "rev-parse", "origin/main"], capture_output=True, text=True).stdout.strip() or "main"
    issue, i = p.split("/")
    a["prev"] = {"issue": issue, "id": i, "headline": b["headline"], "headline_en": (b.get("en") or {}).get("headline", ""), "at": sha + "/" + path}

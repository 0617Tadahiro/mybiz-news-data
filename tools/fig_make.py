#!/usr/bin/env python3
"""記事の数字や流れから、日本語と英語の図（SVG）を2枚組で作る（2026-12-31、読者の指示「全部の記事に画像を。文中にも」）。

使い方: python3 tools/fig_make.py <指定.json> <出力フォルダ>
  <出力フォルダ>/<name>.svg（日本語）と <name>-en.svg（英語）ができる。記事には figures の1件として
  {"src":"figs/<name>.svg","src_en":"figs/<name>-en.svg","caption":"…","caption_en":"…","source":"…","section":"差し込む見出し名"} を書く。
指定.json は次の形の一覧。文字は [日本語, 英語] の組。どれも題（title）を付ける。
  棒　　 {"name":"n001","type":"bar","title":[..],"unit":["円"," yen"],"items":[[ja,en,値(,"hi")(,[表示ja,表示en])], …]}   2〜6本。目立たせる1本に "hi"
  折れ線 {"name":..,"type":"line","title":..,"unit":..,"x":["2021",…],"y":[値,…],"y2":[値,…](任意),"names":[[ja,en],[ja,en]](2本のとき)}   値は null 可
  割合　 {"name":..,"type":"split","title":..,"rows":[[ja,en,[[ja,en,%],…]], …]}   1行の合計を100にする
  流れ　 {"name":..,"type":"flow","title":..,"steps":[[題ja,題en,(説明ja,説明en)], …]}   2〜5段。上から下へ番号が付く。順番のない並べ書きなら "plain":true（番号と矢印が消える）
  関係　 {"name":..,"type":"rel","title":..,"nodes":{"a":[列0〜1,行0〜,ja,en,(説明ja,説明en)(,"hi")],…},"links":[["a","b",ja,en(,"dash")],…]}   矢印に起きた順の番号が付き、説明は図の下に並ぶ。dash は実現していない動き
数字は記事の本文にあるものだけを使う。作ったら画像にして、重なり・はみ出しがないか目で確かめる。
読書カード新聞（reading-cards）と Hotel Insight（mybiz-news-data）で同じファイル。直すときは両方そろえる。
"""
import json, os, sys
from html import escape

NAVY, INK, GRAY, PALE, GOLD, CREAM = "#2b4a6f", "#1d2b3a", "#5b6470", "#eef3f9", "#c08a1e", "#fdf3dc"
FONT = "'Hiragino Sans','Noto Sans JP','Noto Sans CJK JP',Arial,sans-serif"
W = 600


def tw(s, fs): return sum(fs * (1.0 if ord(c) > 0x2e7f or c in "①②③④⑤⑥→％" else 0.3 if c in " .,'il:;|" else 0.6) for c in s)


def wrap(s, fs, w):
    """幅に収まるように折る。英語は単語、日本語は文字の単位"""
    out, cur = [], ""
    toks = s.split(" ") if all(ord(c) < 0x2e80 or c in "①②③④⑤⑥" for c in s) else list(s)
    sep = " " if toks and " ".join(toks) == s and len(toks) > 1 and all(ord(c) < 0x2e80 or c in "①②③④⑤⑥" for c in s) else ""
    for t in toks:
        n = cur + (sep if cur else "") + t
        if cur and tw(n, fs) > w and t not in "、。）」％%": out.append(cur); cur = t.strip() or ""
        else: cur = n
    if cur: out.append(cur)
    if len(out) > 1 and not sep and len(out[-1]) == 1: out[-1] = out[-2][-1] + out[-1]; out[-2] = out[-2][:-1]
    return out


class S:
    def __init__(s): s.b, s.h = [], 0
    def t(s, x, y, x_, fs=20, bold=0, fill=INK, a="start"): s.b.append('<text x="%.0f" y="%.0f" font-size="%d"%s fill="%s"%s>%s</text>' % (x, y, fs, ' font-weight="700"' if bold else "", fill, "" if a == "start" else ' text-anchor="%s"' % a, escape(x_)))
    def r(s, x, y, w, h, fill, st=None, rx=6): s.b.append('<rect x="%.0f" y="%.0f" width="%.1f" height="%.0f" rx="%d" fill="%s"%s/>' % (x, y, w, h, rx, fill, ' stroke="%s" stroke-width="3"' % st if st else ""))
    def title(s, x):
        y = 34
        for l in wrap(x, 24, W - 40): s.t(20, y, l, 24, 1); y += 32
        return y + 4
    def out(s, h): return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %.0f" font-family="%s">\n<defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="%s"/></marker></defs>\n<rect width="%d" height="%.0f" fill="#fff"/>\n%s\n</svg>\n' % (W, h, FONT, NAVY, W, h, "\n".join(s.b))


def num(v): return "{:,}".format(v) if v == int(v) else ("{:,.2f}".format(v)).rstrip("0").rstrip(".")


def bar(f, L):
    s = S(); y = s.title(f["title"][L]); its = f["items"]; mx = max(abs(i[2]) for i in its) or 1
    vals = []
    for i in its:
        d = [x for x in i[3:] if isinstance(x, list)]; vals.append(d[0][L] if d else num(i[2]) + f["unit"][L])
    room = W - 40 - max(tw(v, 22) for v in vals) - 16
    for i, v in zip(its, vals):
        for l in wrap(i[L], 20, W - 40): s.t(20, y + 20, l, 20); y += 26
        w = max(4, room * abs(i[2]) / mx); hi = "hi" in i[3:]
        s.r(20, y + 4, w, 34, GOLD if hi else NAVY, rx=4); s.t(20 + w + 10, y + 29, v, 22, 1, GOLD if hi else INK); y += 56
    return s.out(y + 4)


def line(f, L):
    s = S(); y0 = s.title(f["title"][L]) + 34; H = 250; X0, X1 = 50, W - 50; ys = [f["y"]] + ([f["y2"]] if f.get("y2") else [])
    if len(ys) > 1:
        x = 20
        for k, c in enumerate((NAVY, GOLD)): s.r(x, y0 - 30, 26, 8, c, rx=3); s.t(x + 34, y0 - 19, f["names"][k][L], 20, 1, c); x += 60 + tw(f["names"][k][L], 20)
        y0 += 26
    al = [v for q in ys for v in q if v is not None]; lo, hi = min(al), max(al); lo = 0 if lo > 0 and lo < hi * .5 else lo - (hi - lo) * .25; n = len(f["x"])
    P = lambda i, v: (X0 + (X1 - X0) * i / max(1, n - 1), y0 + H - (H - 20) * (v - lo) / ((hi - lo) or 1))
    s.b.append('<path d="M20 %d H%d" stroke="#c9ced6" stroke-width="3"/>' % (y0 + H + 4, W - 20))
    for k, q in enumerate(ys):
        c = (NAVY, GOLD)[k]; pts = [P(i, v) + (v,) for i, v in enumerate(q) if v is not None]
        s.b.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="5" stroke-linejoin="round"/>' % (" ".join("%.0f,%.0f" % p[:2] for p in pts), c))
        for x, y, v in pts:
            s.b.append('<circle cx="%.0f" cy="%.0f" r="7" fill="%s"/>' % (x, y, c)); up = not (len(ys) > 1 and k == 1)
            tx = num(v) + f["unit"][L]; h2 = tw(tx, 20) / 2
            s.b.append('<g paint-order="stroke" stroke="#fff" stroke-width="6" stroke-linejoin="round">'); s.t(min(max(x, h2 + 6), W - h2 - 6), y - 16 if up else y + 32, tx, 20, 1, c, "middle"); s.b.append("</g>")
    for i, x in enumerate(f["x"]): s.t(P(i, lo)[0], y0 + H + 34, x[L] if isinstance(x, list) else x, 20, 0, GRAY, "middle")
    return s.out(y0 + H + 52)


def split(f, L):
    s = S(); y = s.title(f["title"][L]); cs = [NAVY, GOLD, "#8fa6bf", "#d9dee5"]
    for r in f["rows"]:
        for l in wrap(r[L], 20, W - 40): s.t(20, y + 20, l, 20, 1); y += 28
        x = 20
        for k, g in enumerate(r[2]): w = (W - 40) * g[2] / 100; s.r(x, y + 4, w - 2, 44, cs[k % 4], rx=3); x += w
        y += 60
        for k, g in enumerate(r[2]):
            s.r(20, y + 2, 20, 20, cs[k % 4], rx=3)
            for j, l in enumerate(wrap("%s %s%%" % (g[L], num(g[2])), 20, W - 80)): s.t(50, y + 19, l, 20); y += 28
        y += 16
    return s.out(y)


def flow(f, L):
    s = S(); y = s.title(f["title"][L]); n = len(f["steps"])
    for k, q in enumerate(f["steps"]):
        a = wrap(q[L], 22, W - 130); b = wrap(q[2 + L], 20, W - 130) if len(q) > 3 else []; h = 24 + 28 * len(a) + 26 * len(b)
        last = k == n - 1 and not f.get("plain"); tx = 50 if f.get("plain") else 88; s.r(20, y, W - 40, h, CREAM if last else PALE, GOLD if last else NAVY, 10)
        if f.get("plain"): s.r(20, y, 12, h, NAVY, rx=4)
        else: s.b.append('<circle cx="54" cy="%.0f" r="18" fill="%s"/>' % (y + h / 2, GOLD if last else NAVY)); s.t(54, y + h / 2 + 8, str(k + 1), 22, 1, "#fff", "middle")
        yy = y + 34
        for l in a: s.t(tx, yy, l, 22, 1); yy += 28
        for l in b: s.t(tx, yy - 2, l, 20, 0, GRAY); yy += 26
        y += h
        if f.get("plain"): y += 14
        elif not last: s.b.append('<path d="M%d %.0f V%.0f" stroke="%s" stroke-width="4" marker-end="url(#a)"/>' % (W // 2, y + 5, y + 29, NAVY)); y += 34
    return s.out(y + 14)


def rel(f, L):
    s = S(); y0 = s.title(f["title"][L]) + 4; BW, GAP = 226, 92; N = {}; rows = {}
    for k, n in f["nodes"].items():
        a = wrap(n[2 + L], 22, BW - 20); b = wrap(n[4 + L], 20, BW - 20) if len(n) > 5 else []; rows[n[1]] = max(rows.get(n[1], 0), 24 + 28 * len(a) + 26 * len(b)); N[k] = [n, a, b]
    top, y = {}, y0
    for r in sorted(rows): top[r] = y; y += rows[r] + GAP
    H = y - GAP + 20; box = {}
    for k, (n, a, b) in N.items():
        x = 20 + (W - 40 - BW) * n[0]; h = rows[n[1]]; hi = "hi" in n; box[k] = (x, top[n[1]], BW, h)
        s.r(x, top[n[1]], BW, h, CREAM if hi else PALE, GOLD if hi else NAVY, 10); yy = top[n[1]] + (h - 28 * len(a) - 26 * len(b)) / 2 + 23
        for l in a: s.t(x + BW / 2, yy, l, 22, 1, INK, "middle"); yy += 28
        for l in b: s.t(x + BW / 2, yy - 2, l, 20, 0, GRAY, "middle"); yy += 26
    ds = []
    for i, q in enumerate(f["links"]):   # 矢印には番号だけを付け、説明は図の下に並べる
        (x1, y1, w1, h1), (x2, y2, w2, h2) = box[q[0]], box[q[1]]; dash = ' stroke-dasharray="9 8"' if "dash" in q[4:] else ""
        pair = [j for j, z in enumerate(f["links"]) if {z[0], z[1]} == {q[0], q[1]}]; off = 0 if len(pair) < 2 else (-1 if pair.index(i) == 0 else 1)
        if abs(y1 - y2) < 2:
            r = x2 > x1; yy = y1 + h1 / 2 + off * 20; a = (x1 + w1 + 4 if r else x1 - 4, yy); b = (x2 - 6 if r else x2 + w2 + 6, yy)
        else:
            d = y2 > y1; dx = off * 50; a = (x1 + w1 / 2 + dx, y1 + h1 + 4 if d else y1 - 4); b = (x2 + w2 / 2 + dx + (0 if abs(x1 - x2) < 2 else 40 if x1 > x2 else -40), y2 - 6 if d else y2 + h2 + 6)
        s.b.append('<path d="M%.0f %.0f L%.0f %.0f" stroke="%s" stroke-width="4" fill="none"%s marker-end="url(#a)"/>' % (a + b + (NAVY, dash)))
        ds.append(((a[0] * .55 + b[0] * .45), (a[1] * .55 + b[1] * .45)))
    for i, (x, y) in enumerate(ds): s.b.append('<circle cx="%.0f" cy="%.0f" r="17" fill="%s" stroke="#fff" stroke-width="3"/>' % (x, y, GOLD)); s.t(x, y + 7, str(i + 1), 20, 1, "#fff", "middle")
    y = H + 8
    for i, q in enumerate(f["links"]):
        s.b.append('<circle cx="37" cy="%.0f" r="15" fill="%s"/>' % (y + 13, GOLD)); s.t(37, y + 20, str(i + 1), 18, 1, "#fff", "middle")
        for l in wrap(q[2 + L] + (("（実現していない）", " (not done)")[L] if "dash" in q[4:] else ""), 20, W - 90): s.t(62, y + 20, l, 20); y += 27
        y += 10
    return s.out(y + 8)


def main(fn, out):
    os.makedirs(out, exist_ok=True)
    for f in json.load(open(fn, encoding="utf-8")):
        for L, suf in enumerate(("", "-en")):
            open(os.path.join(out, f["name"] + suf + ".svg"), "w", encoding="utf-8").write({"bar": bar, "line": line, "split": split, "flow": flow, "rel": rel}[f["type"]](f, L))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

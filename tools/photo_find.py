#!/usr/bin/env python3
"""公式ページから、記事に使えそうな写真を拾って一覧の画像にする（2026-12-31、読者の指示「写真を増やして」）。

使い方: python3 tools/photo_find.py <出力.jpg> <公式ページのURL> [<URL> ...]
  番号・大きさ・代替文・画像のURL・ページのURLを表示し、番号つきの一覧画像を作る。一覧画像を見て選び、選んだ画像の URL を quote_photos の img に入れる。
  出てくるのは、アプリから直接表示できるもの（200・image/・横600px以上・ほかのサイトへの表示を断っていない）だけ。
  403 やボット確認が出たページは飛ばすだけにする（回避しない）。報道機関のページや素材サイトには使わない。
読書カード新聞（reading-cards）と Hotel Insight（mybiz-news-data）で同じファイル。直すときは両方そろえる。
"""
import concurrent.futures as F, html, io, re, subprocess, sys, urllib.parse as U
from PIL import Image, ImageDraw

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
APP = "https://0617tadahiro.github.io/"
SKIP = re.compile(r"logo|icon|sprite|banner|bnr|btn|button|arrow|avatar|favicon|qr|badge|blank|spacer|loading|map\b|sns|twitter|facebook|line_|pixel|\.svg|\.gif|data:", re.I)


def get(u, ref="", head=False, t=25):
    r = subprocess.run(["curl", "-sL", "-m", str(t), "-A", UA] + (["-e", ref] if ref else []) + ["-D", "-", u], capture_output=True).stdout
    h = b""
    while r.startswith(b"HTTP/") and b"\r\n\r\n" in r:   # 転送や中継の見出しを読み飛ばす
        h, r = r.split(b"\r\n\r\n", 1)
    return h.decode("latin1"), r


def page(u):
    h, b = get(u)
    s = b.decode("utf-8", "ignore")
    if not re.match(r"HTTP/\S+ 200", h) or "Just a moment" in s[:3000]:
        print("開けない:", u, h.split("\r\n")[0]); return []
    out, seen = [], set()
    def add(x, alt=""):
        x = U.urljoin(u, html.unescape(x.strip()))
        if x.startswith("http://"): x = "https://" + x[7:]
        if x.startswith("https://") and x not in seen and not SKIP.search(x.rsplit("/", 1)[-1]): seen.add(x); out.append((x, html.unescape(alt).strip()[:60], u))
    for m in re.finditer(r'<meta[^>]+(?:og:image|twitter:image)["\'][^>]*content=["\']([^"\']+)', s): add(m[1], "og:image")
    for m in re.finditer(r"<(?:img|source)\b[^>]*>", s):
        g = m[0]; alt = (re.search(r'alt=["\']([^"\']*)', g) or [0, ""])[1]
        ss = re.search(r'(?:data-)?srcset=["\']([^"\']+)', g)
        if ss:
            c = [x.strip().split() for x in re.split(r",\s+", ss[1]) if x.strip()]
            c.sort(key=lambda x: float(re.sub(r"[^\d.]", "", x[1]) or 0) if len(x) > 1 else 0)
            if c: add(c[-1][0], alt)
        for k in ("data-src", "data-lazy-src", "data-original", "src"):
            x = re.search(r'\b%s=["\']([^"\']+)' % k, g)
            if x and not x[1].startswith("data:"): add(x[1], alt); break
    for m in re.finditer(r"url\(\s*[\"']?([^\"')]+\.(?:jpe?g|png|webp)[^\"')]*)", s): add(m[1], "背景")
    for m in re.finditer(r'href=["\']([^"\']+\.(?:jpe?g|png|webp))["\']', s): add(m[1], "リンク")
    return out[:45]


def pic(c):
    try:
        h, b = get(c[0], APP)
        ct = re.search(r"(?im)^content-type:\s*(\S+)", h); corp = re.search(r"(?im)^cross-origin-resource-policy:\s*(\S+)", h)
        if not re.match(r"HTTP/\S+ 200", h) or not ct or not ct[1].startswith("image/") or (corp and corp[1] != "cross-origin"): return None
        im = Image.open(io.BytesIO(b)); w, hh = im.size
        if w < 600 or hh < 300 or not 0.5 < w / hh < 3.2: return None
        im = im.convert("RGB"); im.thumbnail((300, 210))
        return c + (w, hh, len(b) // 1024, im)
    except Exception:
        return None


def main(out, urls):
    with F.ThreadPoolExecutor(6) as ex:
        cs = [c for l in ex.map(page, urls) for c in l]
        ps, seen = [], set()
        for p in ex.map(pic, cs):   # 同じ絵の大きさ違いは、いちばん先に出てきた1枚だけ
            if not p: continue
            k = tuple(v // 24 for v in p[6].convert("L").resize((6, 6)).tobytes())
            if k not in seen: seen.add(k); ps.append(p)
    if not ps: print("使える写真なし"); return
    W = 5; sheet = Image.new("RGB", (W * 310, (len(ps) + W - 1) // W * 240), "white"); d = ImageDraw.Draw(sheet)
    for i, p in enumerate(ps):
        x, y = i % W * 310 + 5, i // W * 240 + 24
        sheet.paste(p[6], (x, y)); d.text((x, y - 18), "#%d  %dx%d" % (i, p[3], p[4]), fill="black", font_size=16)
        print("#%d %dx%d %dKB %s\n   %s\n   page %s" % (i, p[3], p[4], p[5], p[1], p[0], p[2]))
    sheet.save(out, quality=80)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])

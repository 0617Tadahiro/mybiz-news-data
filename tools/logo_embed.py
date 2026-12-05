#!/usr/bin/env python3
"""図（SVG）に会社のロゴを添えるための補助。

図は <img> で表示するので、図の中から外部のファイルは読めない。そこで logos/ に保存したロゴファイルを
加工せずにそのまま data URI にして、図の SVG に <image> として埋め込む。
縦横比はロゴの元の比率から計算し（preserveAspectRatio="xMidYMid meet"）、色・形・切り抜きは一切変えない。

使い方（図を作る Python から）:
    from logo_embed import logo_image
    svg += logo_image("hotel/logos/example.svg", x=40, y=100, h=26)   # 高さ26pxで、幅は元の比率どおり
コマンドで確かめる:
    python3 tools/logo_embed.py hotel/logos/example.svg 40 100 26
"""
import base64, re, struct, sys

def _size(path, data):
    p = path.lower()
    if p.endswith(".svg"):
        t = data.decode("utf-8", "ignore")
        m = re.search(r'viewBox\s*=\s*["\']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', t)
        if m: return float(m.group(1)), float(m.group(2))
        w = re.search(r'<svg[^>]*\swidth\s*=\s*["\']([\d.]+)', t); h = re.search(r'<svg[^>]*\sheight\s*=\s*["\']([\d.]+)', t)
        if w and h: return float(w.group(1)), float(h.group(1))
        raise ValueError("SVGの大きさ（viewBox か width/height）が読めない")
    if p.endswith(".png"):
        return struct.unpack(">II", data[16:24])
    if p.endswith((".jpg", ".jpeg")):
        i = 2
        while i < len(data):
            if data[i] != 0xFF: i += 1; continue
            mk = data[i+1]
            if mk in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i+5:i+9]); return w, h
            i += 2 + struct.unpack(">H", data[i+2:i+4])[0]
    raise ValueError("対応していない形式（svg / png / jpg）")

MIME = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}

def logo_image(path, x, y, h, w=None):
    """ロゴを高さ h（w を渡したときは w×h の枠に収まる最大の大きさ）で置く <image> 要素を返す。"""
    data = open(path, "rb").read()
    iw, ih = _size(path, data)
    if w is None: w = h * iw / ih
    else:
        s = min(w / iw, h / ih); w, h = iw * s, ih * s
    ext = path[path.rfind("."):].lower()
    uri = "data:%s;base64,%s" % (MIME[ext], base64.b64encode(data).decode())
    return '<image x="%.1f" y="%.1f" width="%.1f" height="%.1f" preserveAspectRatio="xMidYMid meet" href="%s"/>' % (x, y, w, h, uri)

if __name__ == "__main__":
    f, x, y, h = sys.argv[1], *map(float, sys.argv[2:5])
    s = logo_image(f, x, y, h); print(s[:160] + ("…" if len(s) > 160 else ""))

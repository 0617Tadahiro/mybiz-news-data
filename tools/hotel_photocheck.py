#!/usr/bin/env python3
"""版の写真（quote_photos の img）と photo_link を確かめ、表示できないものを外す。

使い方: python3 tools/hotel_photocheck.py <issue.json か hotel/articles.json>
img は 200 かつ Content-Type が image/ のものだけ残す。photo_link は 200 でなければ空にする。
"""
import json, sys, subprocess

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def main(fn):
    d = json.load(open(fn, encoding="utf-8")); rm = 0
    for a in d["articles"]:
        keep = []
        for p in a.get("quote_photos", []):
            r = subprocess.run(["curl", "-s", "-L", "-o", "/dev/null", "-D", "-", "-m", "40", "-A", UA, "-e", "https://0617tadahiro.github.io/", p["img"]], capture_output=True, text=True).stdout
            codes = [l.split()[1] for l in r.splitlines() if l.startswith("HTTP/") and len(l.split()) > 1]
            ct = [l.split(":", 1)[1].strip() for l in r.splitlines() if l.lower().startswith("content-type:")]
            ok = bool(codes) and codes[-1] == "200" and bool(ct) and ct[-1].startswith("image/")
            print("OK " if ok else "NG ", a["id"], a["headline"][:24], codes[-1:], ct[-1:])
            if ok: keep.append(p)
            else: rm += 1
        a["quote_photos"] = keep
        u = (a.get("photo_link") or {}).get("url")
        if u:
            c = subprocess.run(["curl", "-sL", "-o", "/dev/null", "-w", "%{http_code}", "-m", "30", "-A", UA, u], capture_output=True, text=True).stdout
            print("PL", c, a["id"], u)
            if c != "200": a["photo_link"] = {"url": "", "site": ""}
    json.dump(d, open(fn, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写真付き記事 %d/%d本, 外した写真 %d枚" % (sum(1 for a in d["articles"] if a["quote_photos"]), len(d["articles"]), rm))


if __name__ == "__main__":
    main(sys.argv[1])

#!/usr/bin/env python3
"""English 版（記事の "en"）の機械チェック。Hotel Insight と読書カード新聞で同じファイルを使う。

使い方:
  python3 tools/en_check.py <記事のJSON>        … {"articles":[...]} の全記事を調べる（担当の出力ファイルでも articles.json でもよい）
  ほかのスクリプトからは check_en(記事, レベル) を呼ぶ（問題のリストを返す）。
レベルは hotel/en_style.md か news/en_style.md の「現在のレベル: N」を読む。
決まりは en_style.md。全記事に en を付け、日本語の本文の見出し・用語・補足の箱を同じ数だけ英語にする。
英文のまとまりごとに、もとになった日本語の文の番号を {{3}}・{{3-4}} のように後ろに付ける（アプリで英文をタップすると、その日本語の文が出る）。
  python3 tools/en_check.py --ja <ファイル> <記事のidか番号>  … 日本語の本文を文に分けて番号付きで出す（番号はこれに合わせる）
問題があれば PROB 行を出して終了コード1。
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# レベルごと：1文の平均語数の上限, 1文の最長, 100語あたりの意味を付ける語の数（下限, 上限）
LEVELS = {1: (15, 26, 1.5, 3.5), 2: (20, 32, 1.0, 2.5), 3: (25, 40, 0.8, 2.0), 4: (30, 50, 0.4, 1.5)}
HEADS = {"何が起きたか": "What happened", "背景": "Background", "仕組みと数字": "How it works",
         "日本のホテルへの影響": "What it means for hotels in Japan", "本で読み解く": "What the book says"}
JA = re.compile(r"\{\{([^}]*)\}\}")
GLOSS = re.compile(r"\[\[([^|\]]+)\|([^|\]]*)(?:\|([^\]]*))?\]\]")


def level():
    for p in ("hotel/en_style.md", "news/en_style.md"):
        f = os.path.join(ROOT, p)
        if os.path.exists(f):
            m = re.search(r"現在のレベル:\s*(\d)", open(f, encoding="utf-8").read())
            if m:
                return int(m.group(1))
    return 1


def plain(t):
    t = JA.sub("", t)
    t = GLOSS.sub(lambda m: m.group(1), t)
    return re.sub(r"\*\*(Term|Note)\*\*:\s*〈([^〉]*)〉", r"\2.", t).replace("**", "")


def words(t):
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'’.,%$€£¥-]*", t)


def sentences(t):
    t = re.sub(r"\b(U\.S|U\.K|Inc|Co|Corp|Ltd|Mr|Ms|Dr|St|No|vs|e\.g|i\.e)\.", lambda m: m.group(0).replace(".", "·"), t)
    return [s for s in re.split(r"(?<=[.!?])[\"”’)]*\s+(?=[\"“‘(]?[A-Z0-9])", t) if words(s)]


def check_en(a, lv=None):
    lv = lv or level()
    e = a.get("en")
    if not isinstance(e, dict) or not e.get("body") or not e.get("headline"):
        return ["en が無い（全記事に付ける）"]
    p = []
    b, jb = e["body"], a.get("body", "")
    if e.get("level") != lv:
        p.append("en.level が %s（今のレベルは %d）" % (e.get("level"), lv))
    jh = re.findall(r"^## (.+)$", jb, re.M)
    eh = re.findall(r"^## (.+)$", b, re.M)
    if len(jh) != len(eh):
        p.append("見出しの数が日本語 %d・英語 %d" % (len(jh), len(eh)))
    else:
        for j, x in zip(jh, eh):
            if j.strip() in HEADS and x.strip() != HEADS[j.strip()]:
                p.append("見出し「%s」は「%s」にする（今は「%s」）" % (j, HEADS[j.strip()], x))
    for jk, ek in (("用語", "Term"), ("補足", "Note")):
        nj = len(re.findall(r"^\*\*%s\*\*：" % jk, jb, re.M))
        ne = len(re.findall(r"^\*\*%s\*\*: 〈[^〉]+〉 ?\S" % ek, b, re.M))
        if nj != ne:
            p.append("%sの箱が日本語 %d・英語 %d（形は **%s**: 〈題〉本文）" % (jk, nj, ne, ek))
    for l in b.split("\n"):
        if re.match(r"^\*\*(Term|Note)\*\*", l) and not re.match(r"^\*\*(Term|Note)\*\*: 〈[^〉]+〉 ?\S", l):
            p.append("箱の形: " + l[:40])
        if re.search(r"[ぁ-んァ-ヶ一-龠]", JA.sub("", GLOSS.sub("", l)).replace("〈", "").replace("〉", "")):
            p.append("英文に日本語が混じっている: " + l[:40])
    gl = GLOSS.findall(b)
    seen = set()
    for w, mean, ipa in gl:
        if not mean.strip() or not ipa.strip():
            p.append("[[%s]] に意味か発音記号が無い" % w)
        if "/" in ipa:
            p.append("[[%s]] の発音記号に / を付けない" % w)
        k = w.lower()
        if k in seen:
            p.append("[[%s]] を2回囲んでいる（最初の1回だけ）" % w)
        seen.add(k)
    body = "\n".join(l for l in b.split("\n") if not l.startswith("## "))
    n = len(words(plain(body)))
    if n < 120:
        p.append("英語が %d語しかない（本文全体を英語にする）" % n)
    avg_max, long_max, glo, ghi = LEVELS.get(lv, LEVELS[1])
    ss = [len(words(s)) for para in plain(body).split("\n") for s in sentences(para)]
    if ss:
        avg = sum(ss) / len(ss)
        if avg > avg_max + 1.5:
            p.append("1文の平均 %.1f語（レベル%dは%d語まで）" % (avg, lv, avg_max))
        longs = [x for x in ss if x > long_max]
        if longs:
            p.append("長すぎる文が%d個（%s語。レベル%dは%d語まで）" % (len(longs), ",".join(map(str, longs[:4])), lv, long_max))
    per = len(gl) * 100 / max(n, 1)
    if per < glo * 0.7 or per > ghi * 1.4:
        p.append("意味を付けた語 %d個＝100語あたり%.1f（レベル%dは%.1f〜%.1f）" % (len(gl), per, lv, glo, ghi))
    for y in set(re.findall(r"\b(19\d\d|20\d\d)\b", plain(b))):
        if y not in jb:
            p.append("年 %s が日本語の本文に無い（数字を確かめる）" % y)
    p += check_ja(b, jb)
    return p


def norm(t):
    return re.sub(r"\s|\*\*", "", t)


def ja_sentences(jb):
    """日本語の本文を文に分けて番号を振る（アプリの news/index.html・hotel/index.html の jaSents と同じ分け方）。"""
    out = []
    for l in jb.split("\n"):
        if not l.strip() or l.startswith("## ") or re.match(r"^\*\*体制\*\*\s*$", l):
            continue
        l = re.sub(r"^\*\*(用語|補足)\*\*：〈[^〉]*〉", "", l).replace("**", "")
        out += [x for x in re.findall(r"[^。]+。?", l) if x.strip()]
    return out


def check_ja(b, jb):
    """英文のまとまりの後ろの {{番号}}（日本語の本文の何文目か。{{3-4}} のように範囲も可）が、
    1文目から最後の文まで、抜けも重なりもなく順番どおりに並んでいるか。"""
    p, nxt = [], 1
    js = ja_sentences(jb)
    for l in b.split("\n"):
        if not l.strip() or l.startswith("## "):
            continue
        t = re.sub(r"^\*\*(Term|Note)\*\*: 〈[^〉]*〉", "", l)
        tail = JA.split(t)[-1]
        if words(GLOSS.sub(lambda m: m.group(1), tail)):
            p.append("{{番号}} が付いていない英文がある: " + tail.strip()[:40])
        for m in JA.finditer(t):
            r = re.fullmatch(r"\s*(\d+)\s*(?:[-–]\s*(\d+))?\s*", m.group(1))
            if not r:
                p.append("{{%s}} は日本語の文の番号（例 {{3}} {{3-4}}）にする" % m.group(1)[:20]); continue
            a1, a2 = int(r.group(1)), int(r.group(2) or r.group(1))
            if a1 != nxt or a2 < a1:
                p.append("{{%s}} の番号が飛んでいるか前後している（ここは %d から）" % (m.group(1), nxt))
            nxt = max(nxt, a2 + 1)
    if nxt - 1 != len(js):
        p.append("日本語の文は %d 文あるのに、{{番号}} は %d 文目までしか無い（多すぎる）" % (len(js), nxt - 1)
                 if nxt - 1 < len(js) else "日本語の文は %d 文なのに {{番号}} が %d まである" % (len(js), nxt - 1))
    return p


def stats(a):
    e = a.get("en") or {}
    b = e.get("body", "")
    body = "\n".join(l for l in b.split("\n") if not l.startswith("## "))
    return len(words(plain(body))), len(GLOSS.findall(b))


def main():
    if sys.argv[1] == "--ja":
        d = json.load(open(sys.argv[2], encoding="utf-8"))
        arts = d["articles"] if isinstance(d, dict) else d
        k = sys.argv[3]
        a = next((x for x in arts if x.get("id") == k), None) or arts[int(k) - 1]
        for n, t in enumerate(ja_sentences(a["body"]), 1):
            print(n, t)
        return
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    arts = d["articles"] if isinstance(d, dict) else d
    lv, bad = level(), 0
    for i, a in enumerate(arts, 1):
        ps = check_en(a, lv)
        n, g = stats(a)
        print("%-5s %4d語 単語%2d  %s" % (a.get("id") or i, n, g, (a.get("en") or {}).get("headline", "")[:50]))
        for x in ps:
            print("PROB %s %s: %s" % (a.get("id") or i, a.get("headline", "")[:20], x)); bad = 1
    print("レベル%d・%d本・%s" % (lv, len(arts), "PROB あり" if bad else "PROB なし"))
    sys.exit(bad)


if __name__ == "__main__":
    main()

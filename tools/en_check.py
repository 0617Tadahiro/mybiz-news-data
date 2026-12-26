#!/usr/bin/env python3
"""English 版（記事の "en"）の機械チェック。Hotel Insight と読書カード新聞で同じファイルを使う。

使い方:
  python3 tools/en_check.py <記事のJSON>        … {"articles":[...]} の全記事を調べる（担当の出力ファイルでも articles.json でもよい）
  ほかのスクリプトからは check_en(記事, レベル) を呼ぶ（問題のリストを返す）。
レベルは hotel/en_style.md か news/en_style.md の「現在のレベル: N」を読む。
決まりは en_style.md。全記事に en を付け、日本語の本文の見出し・用語・補足の箱を同じ数だけ英語にする。
英文のまとまりごとに、もとの日本語の文をそのまま {{ }} で後ろに付ける（アプリで英文を長押し・右クリックすると出る。訳の抜け・ずれの確かめにも使う）。
単語の意味 [[語|意味|発音]] は付けない（2026-12-24から。アプリが辞書を引いて出す）。
問題があれば PROB 行を出して終了コード1。
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# レベルごと：1文の平均語数の上限, 1文の最長
LEVELS = {1: (15, 26), 2: (20, 32), 3: (25, 40), 4: (30, 50)}
SHORT = {2: 14, 3: 17}   # 平均がこれより短いと、レベルより易しすぎる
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
    if gl:
        p.append("単語の意味 [[ ]] が%d個ある。付けない（語だけを残して書く）: %s" % (len(gl), "、".join(g[0] for g in gl[:4])))
    body = "\n".join(l for l in b.split("\n") if not l.startswith("## "))
    n = len(words(plain(body)))
    if n < 120:
        p.append("英語が %d語しかない（本文全体を英語にする）" % n)
    avg_max, long_max = LEVELS.get(lv, LEVELS[1])
    ss = [len(words(s)) for para in plain(body).split("\n") for s in sentences(para)]
    if ss:
        avg = sum(ss) / len(ss)
        if avg > avg_max + 1.5:
            p.append("1文の平均 %.1f語（レベル%dは%d語まで）" % (avg, lv, avg_max))
        if avg < SHORT.get(lv, 0):
            p.append("1文の平均 %.1f語。レベル%dには短すぎる（%d語以上。短い文をつなぐ）" % (avg, lv, SHORT[lv]))
        longs = [x for x in ss if x > long_max]
        if longs:
            p.append("長すぎる文が%d個（%s語。レベル%dは%d語まで）" % (len(longs), ",".join(map(str, longs[:4])), lv, long_max))
    for y in set(re.findall(r"\b(19\d\d|20\d\d)\b", plain(b))):
        if y not in jb:
            p.append("年 %s が日本語の本文に無い（数字を確かめる）" % y)
    p += check_ja(b, jb)
    p += check_phrases(plain(body))
    p += check_pairs(b)
    return p


def check_phrases(t):
    """熟語（動詞＋out・up など）が、タップの辞書にあるかを確かめる。"""
    for f in ("news/dict/phrases.json", "hotel/dict/phrases.json"):
        f = os.path.join(ROOT, f)
        if os.path.exists(f):
            break
    else:
        return []
    d = json.load(open(f, encoding="utf-8"))
    irr = d.get("i", {})
    verbs = {k.split()[0] for k, v in d["p"].items() if len(v) > 2 and re.search(r" (out|up|off|down|away|back)$", v[0])}
    bad = []
    for v, q in re.findall(r"\b([A-Za-z]+) (out|up|off|down|away|back)\b(?!-)(?! to \d| \d|\s*\d)", t):
        k = _stem(v, irr)
        if k in verbs and k + " " + q not in d["p"] and v + " " + q not in bad:
            bad.append(v + " " + q)
    return ["タップの辞書にない熟語。易しい言い方にする: " + "、".join(bad[:5])] if bad else []


def _stem(w, irr):
    """tools/dict_build.py の stem() と同じ規則。"""
    w = w.lower()
    w = irr.get(w, w)
    if len(w) > 4 and re.search(r"(ies|ied)$", w): return w[:-3] + "y"
    if len(w) > 5 and w.endswith("ing"): w = w[:-3]
    elif len(w) > 4 and w.endswith("ed"): w = w[:-2]
    elif len(w) > 4 and re.search(r"(ss|sh|ch|x)es$", w): w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"): w = w[:-1]
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiouls": w = w[:-1]
    if len(w) > 3 and w.endswith("e"): w = w[:-1]
    return w


def norm(t):
    return re.sub(r"\s|\*\*", "", t)


def check_ja(b, jb):
    """英文のまとまりの後ろの {{日本語}} が、日本語の本文の文をそのまま順番どおりに写したものか。"""
    p, pos = [], 0
    jn = norm(jb)
    for l in b.split("\n"):
        if not l.strip() or l.startswith("## "):
            continue
        t = re.sub(r"^\*\*(Term|Note)\*\*: 〈[^〉]*〉", "", l)
        tail = JA.split(t)[-1]
        if words(GLOSS.sub(lambda m: m.group(1), tail)):
            p.append("{{日本語}} が付いていない英文がある: " + tail.strip()[:40])
        for m in JA.finditer(t):
            j = norm(m.group(1))
            k = jn.find(j, pos)
            if not j:
                p.append("{{}} が空")
            elif k < 0:
                p.append("{{%s}} が日本語の本文にそのまま無いか、順番が前後している" % m.group(1)[:25])
            else:
                pos = k + len(j)
    body = "\n".join(re.sub(r"^\*\*(用語|補足)\*\*：〈[^〉]*〉", "", l) for l in jb.split("\n")
                     if l.strip() and not l.startswith("## ") and not re.match(r"^\*\*体制\*\*\s*$", l))
    got = sum(len(norm(m.group(1))) for m in JA.finditer(b))
    if got < len(norm(body)) * 0.95:
        p.append("{{日本語}} が日本語の本文の%d%%しか無い（全部の文を当てる）" % (got * 100 // max(1, len(norm(body)))))
    return p


def _nums(t, ja):
    """文の中の12より大きい数（万・億・割・million などは直して）の集まり。"""
    t = GLOSS.sub(lambda m: m.group(1), t)
    out = set()
    if ja:
        t = t.replace(",", "").replace("，", "")
        t = re.sub(r"(\d+)円(\d+)銭", lambda m: "%d.%02d円" % (int(m.group(1)), int(m.group(2))), t)
        unit = {"兆": 1e12, "億": 1e8, "万": 1e4, "千": 1e3, "割": 10, "": 1}
        for m in re.finditer(r"(?:\d+(?:\.\d+)?[兆億万千割]?)+", t):
            ps = re.findall(r"(\d+(?:\.\d+)?)([兆億万千割]?)", m.group())
            out.add(sum(float(n) * unit[u] for n, u in ps))
            out.update(float(n) for n, u in ps)
            if m.group().endswith("千") and t[m.end():m.end() + 1] == "万":
                out.add(float(ps[-1][0]) * 1e7)
    else:
        unit = {"trillion": 1e12, "billion": 1e9, "million": 1e6, "": 1}
        for n, u in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(trillion|billion|million)?", t.replace("COVID-19", "")):
            out.add(float(n.replace(",", "")) * unit[u])
    return out


def check_pairs(b):
    """英文と {{日本語}} の組がずれていないか、数字で確かめる。続けて2組以上合わなければ、ずれていると見なす。"""
    bad, prev = [], None
    near = lambda x, s: any(abs(x - y) <= max(abs(x), 1) * 1e-3 for y in s)
    pos = 0
    for i, m in enumerate(JA.finditer(b)):
        e, j = _nums(b[pos:m.start()], False), _nums(m.group(1), True)
        pos = m.end()
        be, bj = [x for x in e if x > 12], [x for x in j if x > 12]
        if (be and not any(near(x, j) for x in be)) or (bj and not be and not any(near(x, e) for x in bj)):
            if prev == i - 1:
                bad.append(m.group(1)[:20])
            prev = i
    return ["英文と {{日本語}} の数字が続けて合わない。組が1つずつずれていないか確かめる: " + " / ".join(bad[:3])] if bad else []


def stats(a):
    e = a.get("en") or {}
    b = e.get("body", "")
    body = "\n".join(l for l in b.split("\n") if not l.startswith("## "))
    return (len(words(plain(body))),)


def main():
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    arts = d["articles"] if isinstance(d, dict) else d
    lv, bad = level(), 0
    for i, a in enumerate(arts, 1):
        ps = check_en(a, lv)
        n, = stats(a)
        print("%-5s %4d語  %s" % (a.get("id") or i, n, (a.get("en") or {}).get("headline", "")[:50]))
        for x in ps:
            print("PROB %s %s: %s" % (a.get("id") or i, a.get("headline", "")[:20], x)); bad = 1
    print("レベル%d・%d本・%s" % (lv, len(arts), "PROB あり" if bad else "PROB なし"))
    sys.exit(bad)


if __name__ == "__main__":
    main()

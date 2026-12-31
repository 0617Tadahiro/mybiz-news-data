#!/usr/bin/env python3
"""担当が書いた記事をまとめて1版にし、機械チェックする。

使い方:
  python3 tools/hotel_assemble.py <作業フォルダ> --check <記号>   … 担当が自分の <記号>.json だけをチェック（担当用）
  python3 tools/hotel_assemble.py <作業フォルダ> [--order 3,1,2,...] … 作業フォルダの大文字1字の .json（{"articles":[...]}）を全部まとめる
    --order は、まとめた順の番号（1始まり）を重要な順に並べたもの。省くと担当ごとに1本ずつ交互に並べる。
出力: <作業フォルダ>/issue.json（そのまま hotel/articles.json に置ける形。generated_at は今の日本時間）
English 版（en）も tools/en_check.py で調べる（hotel/en_style.md）。
用語・補足の箱の〈〉抜け（「**用語**：語　説明」の形）は自動で直す。
問題があれば PROB 行を出して終了コード1（issue.json は書く）。
"""
import json, glob, os, re, sys, datetime, shutil
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import en_check, story
from collections import Counter

KEYS = ["headline", "original_title", "summary_short", "summary_long", "body", "structure", "source_name", "source_url",
        "sources", "region", "country", "category", "tags", "datetime", "image_url", "image_credit", "image_source_url",
        "media", "quote_photos", "photo_link", "figures"]
CATS = {"AI・テック", "予約・流通", "収益・価格", "人材・運営", "ゲスト・旅行者", "ブランド・経営", "不動産・投資", "規制・サステナ"}
KATA = ["ブッキング", "アコー", "ハイアット", "ヒルトン", "マリオット", "ウィンダム", "エアビー", "グーグル", "エクスペディア", "アマデウス"]
HEADS = ["## 何が起きたか", "## 背景", "## 仕組みと数字", "## 日本のホテルへの影響"]
AIRE = r"AI|生成|エージェント|ChatGPT|Gemini|Perplexity|LLM|OpenAI|Copilot|チャットボット"
NOTE = "個人利用前提。本文は海外・国内の報道をもとにしたオリジナルの日本語解説。原文の翻訳転載は含まない。写真・動画は当事者の公式アカウントの埋め込み（YouTube／Instagram／X）と、公式サイト・プレス素材からの出典付き引用。"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blen(b):
    t = "\n".join(l for l in b.split("\n") if not re.match(r"^(\*\*(用語|補足|体制)\*\*|## )", l))
    return len(re.sub(r"\s", "", t))


def fixboxes(b):
    L = b.split("\n")
    for i, l in enumerate(L):
        m = re.match(r"^(\*\*(?:用語|補足)\*\*：)(?!〈)(.*)$", l)
        if m and "　" in m.group(2):
            name, rest = m.group(2).split("　", 1)
            L[i] = m.group(1) + "〈" + name.strip() + "〉" + rest.strip()
        m2 = re.match(r"^(\*\*(?:用語|補足)\*\*：〈[^〉]*〉)[\s　]+(.*)$", L[i])
        if m2:
            L[i] = m2.group(1) + m2.group(2)
    return "\n".join(L)


def check(o, prev):
    b = o["body"]; p = []
    for h in HEADS:
        if h not in b: p.append("見出しが無い:" + h)
    if "## 立場別の示唆" in b or "## 用語メモ" in b: p.append("廃止した見出しがある")
    n = blen(b)
    lo, hi = {"経緯あり": (1500, 3900), "続報": (1100, 2600)}.get(o.get("story"), (1500, 2600))
    if not lo <= n <= hi: p.append("body %d字（%d〜%d）" % (n, lo, hi - 100))
    p += story.check("hotel", o)
    # 買収・投資の記事は読書カード新聞と同じ書き方（hotel/agent_spec.md「買収・投資の記事の書き方」。2026-12-30）
    deal = re.search(r"買収|買い取|取得|売却|出資|TOB|MBO|合併|筆頭株主|子会社|上場", o["headline"]) and o["category"] in ("不動産・投資", "ブランド・経営", "AI・テック", "予約・流通")
    if deal:
        for need in ("**補足**：〈なぜ", "お金の流れをまとめると"):
            if need not in b: p.append("買収・投資の記事に足りない:" + need)
        for l in re.findall(r"^\*\*(?:用語|補足)\*\*：.*$", b, re.M):
            m = re.search(r"のようなもの|に似てい|と似て|と考えるとよい|思い浮かべ|にたとえ|に近い", l)
            if m: p.append("買収・投資の記事の箱にたとえ:" + l[max(0, m.start() - 20):m.end()])
    elif o["category"] != "不動産・投資" and not re.search(r"^\*\*用語\*\*：〈", b, re.M): p.append("用語の箱が無い")
    for l in b.split("\n"):
        if re.match(r"^\*\*(用語|補足)\*\*：", l) and not re.match(r"^\*\*(用語|補足)\*\*：〈[^〉]+〉\S", l):
            p.append("箱の形:" + l[:30])
    nt = len(re.findall(r"^\*\*体制\*\*\s*$", b, re.M))
    if nt != (1 if o["structure"] else 0): p.append("体制の行が%d（structure %s）" % (nt, "あり" if o["structure"] else "なし"))
    txt = b + o["summary_long"] + o["summary_short"] + o["headline"] + " ".join(x.get("caption", "") for x in o["quote_photos"]) + " ".join(o["tags"])
    if "ブランドレジデンス" in txt: p.append("ブランドレジデンス（ブランデッド・レジデンスに）")
    for m in re.finditer("看板", txt): p.append("看板（比喩以外は契約形態かブランド名に）:" + txt[max(0, m.start() - 12):m.end() + 6])
    if re.search(r"(が|は)(FC|フランチャイズ)(で|として)", txt): p.append("ホテル会社がFCの主語?")
    for w in KATA:
        if w in txt: p.append("カタカナ社名?" + w)
    if o["category"] not in CATS: p.append("category:" + str(o["category"]))
    if not o["sources"] or not o["source_url"]: p.append("出典が無い")
    if o["source_url"] in prev: p.append("主要出典が過去版と重複")
    for x in o["quote_photos"]:
        if x.get("render") and "完成予想図" not in x.get("caption", ""): p.append("render の caption に「完成予想図」が無い")
    if len(o.get("figures") or []) > 2: p.append("図は2枚まで")
    if not o.get("figures") and not any(x.get("section") for x in o["quote_photos"][1:]): p.append("文中に画像がない（tools/fig_make.py で図を1枚作るか、2枚目の写真を section つきで入れる）")
    for x in o["quote_photos"]:
        if not x.get("caption_en"): p.append("写真に caption_en がない: " + x.get("caption", ""))
    p += ["English 版: " + x for x in en_check.check_en(o)]
    return p


def load(work, sym):
    d = json.load(open(os.path.join(work, sym + ".json"), encoding="utf-8"))
    L = d["articles"] if isinstance(d, dict) else d
    out = []
    for a in L:
        o = {}
        for k in KEYS:
            o[k] = a.get(k, [] if k in ("sources", "tags", "quote_photos", "figures") else "")
        for k in ("image_url", "image_credit", "image_source_url"): o[k] = ""
        if not isinstance(o["media"], dict): o["media"] = {"type": "", "id": "", "url": "", "owner": ""}
        if not isinstance(o["photo_link"], dict): o["photo_link"] = {"url": "", "site": ""}
        if o["sources"] and not o["source_url"]:
            o["source_url"] = o["sources"][0].get("url", ""); o["source_name"] = o["sources"][0].get("name", "")
        o["body"] = fixboxes(o["body"])
        o["trend"] = bool(a.get("trend", False))
        o["story"] = a.get("story", "")
        if a.get("prev"): o["prev"] = a["prev"]
        if a.get("en"): o["en"] = a["en"]
        o["_from"] = sym
        out.append(o)
    return out


def main(argv):
    work = argv[1]
    pf = os.path.join(work, "prev_src.txt")
    prev = set(open(pf).read().split()) if os.path.exists(pf) else set()
    if "--check" in argv:
        sym = argv[argv.index("--check") + 1]
        bad = 0
        for i, o in enumerate(load(work, sym), 1):
            for p in check(o, prev):
                print("PROB %s-%d %s: %s" % (sym, i, o["headline"][:24], p)); bad = 1
        print("OK" if not bad else "")
        return bad
    syms = sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(work, "*.json")) if re.fullmatch(r"[A-Z]\.json", os.path.basename(f)))
    groups = [load(work, s) for s in syms]
    for s, g in zip(syms, groups): print("  %s.json: %d本" % (s, len(g)))
    flat = [o for g in groups for o in g]
    if "--order" in argv:
        idx = [int(x) for x in argv[argv.index("--order") + 1].split(",")]
        assert sorted(idx) == list(range(1, len(flat) + 1)), "order は 1..%d を1回ずつ" % len(flat)
        arts = [flat[i - 1] for i in idx]
    else:
        arts = []
        for k in range(max(len(g) for g in groups)):
            for g in groups:
                if k < len(g): arts.append(g[k])
    bad = 0
    srcs = [o["source_url"] for o in arts]
    imgs = [x["img"] for o in arts for x in o["quote_photos"]]
    meds = [o["media"]["url"] for o in arts if o["media"].get("url")]
    for i, o in enumerate(arts, 1):
        o["id"] = "h%03d" % i
        ps = check(o, prev)
        if srcs.count(o["source_url"]) > 1: ps.append("主要出典がこの版の中で重複")
        for p in ps:
            print("PROB %s(%s) %s: %s" % (o["id"], o["_from"], o["headline"][:24], p)); bad = 1
        story.resolve("hotel", o)
        for k, fg in enumerate(o.get("figures") or [], 1):
            src = os.path.join(work, fg.get("src", ""))
            try:
                ET.parse(src)
            except Exception as e:
                print("PROB %s 図が読めない: %s %s" % (o["id"], fg.get("src"), e)); bad = 1; continue
            day = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d")
            new = "figs/%s-%s-%d.svg" % (day, o["id"], k)
            os.makedirs(os.path.join(ROOT, "hotel", "figs"), exist_ok=True)
            shutil.copyfile(src, os.path.join(ROOT, "hotel", new))
            fg["src"] = new
            pe = os.path.join(work, fg.get("src_en") or "-")
            if not os.path.exists(pe) or not fg.get("caption_en"):
                print("PROB %s 英語の図（src_en）か caption_en がない" % o["id"]); bad = 1
            else:
                fg["src_en"] = new[:-4] + "-en.svg"; shutil.copyfile(pe, os.path.join(ROOT, "hotel", fg["src_en"]))
    if len(imgs) != len(set(imgs)): print("PROB 写真の img が重複"); bad = 1
    if len(meds) != len(set(meds)): print("PROB media の url が重複"); bad = 1
    print("合計 %d本" % len(arts))
    print("カテゴリ", dict(Counter(o["category"] for o in arts)))
    ai = [o["headline"] for o in arts if re.search(AIRE, o["headline"] + o["summary_short"], re.I)]
    print("AI候補（見出し・要約に語がある）%d本" % len(ai)); [print("   -", h) for h in ai]
    print("最先端 %d本 %s" % (sum(1 for o in arts if o["tags"][:1] == ["最先端"]), dict(Counter(o["tags"][1] for o in arts if o["tags"][:1] == ["最先端"] and len(o["tags"]) > 1))))
    ew = [en_check.stats(o) for o in arts if o.get("en")]
    print("顛末", {k: sum(1 for o in arts if o.get("story") == k) for k in story.KINDS})
    print("English 版 %d本・合計%d語" % (len(ew), sum(x[0] for x in ew)))
    print("trend %d本 / なぜの箱 %d本 / 体制 %d本" % (sum(1 for o in arts if o["trend"]), sum(1 for o in arts if "**補足**：〈なぜ" in o["body"]), sum(1 for o in arts if o["structure"])))
    for o in arts:
        print("%s %s %s 写真%d %s" % (o["id"], o["_from"], o["category"], len(o["quote_photos"]), o["headline"]))
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat(timespec="seconds")
    d = {"generated_at": now, "app": "Hotel Insight", "version": 1, "note": NOTE,
         "articles": [{k: v for k, v in o.items() if k != "_from"} for o in arts]}
    json.dump(d, open(os.path.join(work, "issue.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("issue.json を書きました。" + ("PROB があるので終了コード1です（PROB を直して再実行する。--order の有無は関係ない）" if bad else "PROB なし"))
    return bad


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""Phrases and proverbs of the Dizionario Giaglionese (dizionariogiaglionese.it), the online
dictionary of the Francoprovençal of Giaglione (Val di Susa, Piedmont), read from the WordPress API
of the site (posts of the categories Giaglionese-Italiano and Proverbi - favole - modi di dire).

    python fetch/giaglionese.py <data> [--download]

A dictionary entry gives the headword as title and its Italian senses, with usage phrases in
italics followed by their Italian ("(v.) ..., faře ina réflâ fare un respiro."): the pair is the
italic phrase with the text after it up to the next comma, semicolon, full stop or bracket; a
phrase with no Italian after it (the Italian came before), or an Italian side with the letters of
the patois (ř, â, ê, ... : the italics were the Italian), is left out. A proverb post gives the
Giaglionese in one paragraph and the Italian in italics in the next. The fables of the same
category come in two separate posts per language and are not used. clean=0, group = headword.
"""
import gzip, html, json, re, sys, time, urllib.error, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://www.dizionariogiaglionese.it/wp-json/wp/v2/posts?categories={}&per_page=100&page={}"
CATS = {3: "dizionario", 37: "proverbi"}
OUT = data_dir() / "francoprovenzale" / "giaglionese"
RAW = OUT / "raw" / "posts.jsonl.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(RAW, "wt") as f:
        for cat in CATS:
            for page in range(1, 1000):
                try:
                    req = urllib.request.Request(API.format(cat, page), headers=UA)
                    posts = json.load(urllib.request.urlopen(req, timeout=120))
                except urllib.error.HTTPError as e:
                    if e.code == 400:                  # past the last page
                        break
                    raise
                for p in posts:
                    f.write(json.dumps({"id": p["id"], "cat": CATS[cat], "title": p["title"]["rendered"],
                                        "content": p["content"]["rendered"]}, ensure_ascii=False) + "\n")
                time.sleep(1.1)
                if len(posts) < 100:
                    break


def plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ").split())


TAG = re.compile(r"^(s|v|agg|avv|p|pp|prep|cong|pron|inter|loc|tr|intr|rifl|m|f|pl|sing|fig|escl)\b[.\s]", re.I)
FRP_MARK = re.compile(r"[řêâôûîàèìòùéó]|lh|ts|dz|eu\b")
EM = re.compile(r"<em>(.*?)</em>\s*\)?\s*([^<(]*)", re.S)

rows = []
for l in gzip.open(RAW, "rt", encoding="utf-8"):
    p = json.loads(l)
    head, body = plain(p["title"]), p["content"]
    if p["cat"] == "proverbi":
        paras = [plain(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", body, re.S)]
        paras = [x for x in paras if x]
        ems = [plain(x) for x in re.findall(r"<p[^>]*>\s*<em>(.*?)</em>\s*</p>", body, re.S)]
        if len(paras) == 2 and len(ems) == 1 and paras[1] == ems[0]:
            rows.append(("frp", paras[0], "it", paras[1], "", 0, head))
        continue
    for m in EM.finditer(body):
        frp = re.sub(r"^.*\)\s*;?", "", plain(m.group(1))).strip(" ,.;:()")
        it = re.split(r"[,;.:]|\s[eo]\s(?=\()", html.unescape(m.group(2)))[0].strip(" ,.;:)")
        it = " ".join(it.split())
        if TAG.match(frp + " ") or len(frp.split()) < 2 or not it or len(it.split()) > 15:
            continue
        if FRP_MARK.search(it) or not FRP_MARK.search(frp + " " + head):
            continue                                   # the Italian in italics, or no patois at all
        rows.append(("frp", frp, "it", it, "", 0, head))
write(OUT, rows)

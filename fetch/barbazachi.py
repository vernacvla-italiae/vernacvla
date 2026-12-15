"""Phrases of the vocabulary "A moda at Punt" of Barba Zachi (barbazachi.it, edited by Giacomo
Castagna): the Francoprovençal of Pont Canavese and of the Orco and Soana valleys (Piedmont) with
Italian, in two-column tables (Italiano / A moda at Punt and the reverse), plus the pages of
characteristic expressions, months and seasons, numbers and nursery words.

    python fetch/barbazachi.py <data> [--download]

Each table row is a pair; rows whose Pontese side is a single word or a list of synonyms (the
bulk of the vocabulary) are left out, except on the page of expressions, so that the pairs are
phrases. clean=0, group = page.
"""
import gzip, html, json, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://www.barbazachi.it"
LISTS = ["/index.php/a-moda-at-punt/vucabulare?limit=0",
         "/index.php/a-moda-at-punt/vocabolario-a-moda-at-punt-italiano?limit=0"]
OUT = data_dir() / "francoprovenzale" / "barbazachi"
RAW = OUT / "raw" / "pages.jsonl.gz"


def get(path):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(BASE + path, headers=UA), timeout=60).read().decode()


if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    paths = []
    for l in LISTS:
        base = l.split("?")[0]
        paths += [p for p in re.findall(r'href="(%s/[^"?]+)"' % re.escape(base), get(l)) if p not in paths]
    with gzip.open(RAW, "wt") as f:
        for p in paths:
            page = get(p)
            m = re.search(r'itemprop="articleBody"(.*?)</div>', page, re.S)
            f.write(json.dumps({"path": p, "body": m.group(1) if m else ""}, ensure_ascii=False) + "\n")


def cell(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " ").split())


rows = []
for l in gzip.open(RAW, "rt", encoding="utf-8"):
    p = json.loads(l)
    page = p["path"].rsplit("/", 1)[-1]
    expressions = page == "espressioni-caratteristiche"
    it_col = None
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", p["body"], re.S):
        cells = [cell(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
        cells = [c for c in cells if c]
        if len(cells) != 2:
            continue
        up = [c.upper() == c and "ITALIANO" in c for c in cells]
        if any(up):
            it_col = up.index(True)
            continue
        if it_col is None:
            it_col = 0 if "vocabolario-a-moda-at-punt-italiano" in p["path"] else 1
        it, frp = cells[it_col], cells[1 - it_col]
        if (len(frp.split()) < 2 or "," in frp or ";" in frp) and not expressions:
            continue
        rows.append(("frp", frp, "it", it, "", 0, page))
write(OUT, rows)

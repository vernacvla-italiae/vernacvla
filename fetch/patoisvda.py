"""Francoprovençal - Italian tables of PatoisVdA, the site of the Guichet linguistique of the Region of the
Aosta Valley (patoisvda.org): idiomatic phrases (variety of Aymavilles), the proverbs of Calepeun and any
other page of the Italian part of the site with a table whose columns are Francoprovençal and Italian.

    python fetch/patoisvda.py <data> [--download]

--download walks the Italian pages (/it/...) two links deep from the home page and the page of legends,
rhymes, proverbs and idioms, one request a second, keeping as raw/<page>.html.gz only the pages with a
table; robots.txt disallows /*_*_4/, which is skipped. A row gives a pair when one cell is under a
Francoprovençal (or patois) header and another under an Italian one, or, in a table of two columns
without header (rhymes, lullabies, tongue twisters), the left cell and the right one; group = the page. The tables of
first names and of word endings (nomi-propri, indicazioni) are left out.
"""
import gzip, html, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "francoprovenzale", "patoisvda")
RAW = os.path.join(D, "raw")
SITE = "https://www.patoisvda.org"
START = ["/it/", "/it/leggende-filastrocche-proverbi-frasi-idiomatiche-francoprovenzale/",
         "/it/frasi-idiomatiche-francoprovenzale/", "/it/calepeun-proverbi/"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SKIP = re.compile(r"/[^/]*_[^/]*_4/|/it/(?:dizionario|glossario|cerca|ricerca)|\.(?:jpg|png|pdf|cfm)")


def get(path):
    try:
        return urllib.request.urlopen(urllib.request.Request(SITE + path, headers=UA), timeout=60).read().decode(
            "utf-8", "replace")
    except (urllib.error.URLError, OSError):
        return ""


def name(path):
    return path.strip("/").replace("/", "_") or "it"


if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    seen, level = set(START), list(START)
    for depth in range(3):
        nxt = []
        for path in level:
            page = get(path)
            time.sleep(1)
            if "<table" in page:
                gzip.open(os.path.join(RAW, name(path) + ".html.gz"), "wt", encoding="utf-8").write(page)
            if depth < 2:
                for h in re.findall(r'href="(/it/[^"#?]*)"', page):
                    if h not in seen and not SKIP.search(h):
                        seen.add(h)
                        nxt.append(h)
        print(depth, len(level), "pages", file=sys.stderr)
        level = nxt


def cells(row):
    return [" ".join(html.unescape(re.sub(r"<br\s*/?>", " ", re.sub(r"<(?!br)[^>]*>", "", c))).split())
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]


rows = []
for f in sorted(os.listdir(RAW)):
    if not f.endswith(".html.gz") or re.search(r"nomi-propri|indicazioni", f):  # first names; word endings
        continue
    page = gzip.open(os.path.join(RAW, f), "rt", encoding="utf-8").read()
    for table in re.findall(r"<table.*?</table>", page, re.S):
        trs = re.findall(r"<tr.*?</tr>", table, re.S)
        if not trs:
            continue
        head = [c.lower() for c in cells(trs[0])]
        fp = next((i for i, c in enumerate(head) if re.search(r"francoproven|patoi|patoué", c)), None)
        it = next((i for i, c in enumerate(head) if c.startswith("italian")), None)
        body = trs[1:]
        if (fp is None or it is None) and len(cells(trs[0])) == 2 and "cookie" not in f:
            fp, it, body = 0, 1, trs        # rhymes and sayings: Francoprovençal left, Italian right, no header
        if fp is None or it is None:
            continue
        for tr in body:
            c = cells(tr)
            if len(c) > max(fp, it) and c[fp] and c[it]:
                rows.append(("frp", c[fp], "it", re.sub(r"^\d+\s*-\s*", "", c[it]), "", 0, f[:-8]))  # "8 - otto"
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

"""Pages of the site of the Bersntoler Kulturinstitut / Istituto Culturale Mòcheno (bersntol.it) that have a
Mòcheno version, paired with their Italian one through the open data API (allowed by its robots.txt);
public body, no license stated.

    python fetch/bersntol.py <data> [--download]

Each text field of an object is paired with the same field in Italian, title with title and paragraph
with paragraph, only when the two have the same number of paragraphs and differ (many Mòcheno fields
are copies of the Italian).
"""
import html, json, os, re, sys, time, urllib.parse, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "mocheno", "bersntol")
API = "https://www.bersntol.it/api/opendata/v2/content/search/"
HITS = os.path.join(D, "raw", "hits.json")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(HITS), exist_ok=True)
    hits, off = [], 0
    while True:
        req = urllib.request.Request(API + urllib.parse.quote("limit 100 offset %d" % off),
                                     headers={"User-Agent": "Mozilla/5.0 (research corpus builder)"})
        d = json.load(urllib.request.urlopen(req, timeout=60))
        hits += d["searchHits"]
        off += 100
        time.sleep(1)
        if off >= d["totalCount"]:
            break
    json.dump(hits, open(HITS, "w", encoding="utf-8"), ensure_ascii=False)


def clean(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def paras(v):
    return [clean(p) for p in re.split(r"</p>|<br\s*/?>|</li>|</h\d>", v) if clean(p)]


def keep(a, b):
    return a != b and min(sum(c.isalpha() for c in a), sum(c.isalpha() for c in b)) >= 3 and 1 / 3 <= len(a) / len(b) <= 3


rows, seen = [], set()
for h in json.load(open(HITS, encoding="utf-8")):
    d = h["data"]
    if "moc-IT" not in d or "ita-IT" not in d:
        continue
    m, i = d["moc-IT"], d["ita-IT"]
    for k, v in m.items():
        if not (isinstance(v, str) and isinstance(i.get(k), str) and v.strip() and v != i[k]):
            continue
        pm, pi = paras(v), paras(i[k])
        if len(pm) == len(pi):
            for a, b in zip(pm, pi):
                if keep(a, b) and (a, b) not in seen:
                    seen.add((a, b))
                    rows.append(["mhn", a, "it", b, "", "0", str(h["metadata"]["id"])])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

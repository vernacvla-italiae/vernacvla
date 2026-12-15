"""Phraseological examples of DEIZE, the Italian - Genoese dictionary of the Conseggio pe-o patrimònio
linguistico ligure (conseggio-ligure.org), each Italian example with its Genoese translation; no license
stated, research use only, not redistributed (permission requested from the Conseggio).

    python fetch/deize.py <data> [--download]

The list of entries is the search index the site itself loads (/scripts/deize-index.js); each entry is a
static page whose examples are <div class="example"> blocks, the Italian in <p class="nohl"> and the Genoese
in <p class="hl">. --download fetches the index and the pages (one request a second), keeping of each page
only the entry section, appended as one JSON line {"path", "html"} to raw/pages.jsonl.gz (one gzip member
a page); pages already there are not fetched again, so the download can be stopped and resumed.
"""
import gzip, html, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ligure", "deize")
P = os.path.join(D, "raw", "pages.jsonl.gz")
IDX = os.path.join(D, "raw", "deize-index.js.gz")
SITE = "https://conseggio.pages.dev"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return b""
        sys.exit(f"{url}: HTTP {e.code}, stopping")


def target(label, overrides):
    """The page of a label, as targetForLabel in /scripts/deize-search.js (without the #sense)."""
    if label in overrides:
        return overrides[label].split("#")[0]
    n = unicodedata.normalize("NFC", " ".join(re.split(r"[\s\x1c-\x1f]+", label.strip())))
    return n.replace(" ", "_").lower() + ("-" if n[:1].isupper() else "")


def entries():
    if not os.path.exists(IDX):
        os.makedirs(os.path.dirname(IDX), exist_ok=True)
        with gzip.open(IDX, "wb") as g:
            g.write(get(SITE + "/scripts/deize-index.js"))
        time.sleep(1)
    js = gzip.open(IDX).read().decode("utf-8")
    labels = json.loads(re.search(r"labels = (\[.*?\]);", js, re.S).group(1))
    overrides = json.loads(re.search(r"overrides = (\{.*?\});", js, re.S).group(1))
    return sorted(set(target(l, overrides) for l in labels))


def pages():
    """The pages downloaded so far (a line cut by an interrupted download is ignored)."""
    if not os.path.exists(P):
        return
    try:
        for line in gzip.open(P, "rt", encoding="utf-8"):
            try:
                yield json.loads(line)
            except ValueError:
                pass
    except EOFError:
        pass


if "--download" in sys.argv:
    done = set(p["path"] for p in pages())
    todo = [p for p in entries() if p not in done]
    print(len(todo), "pages to fetch", file=sys.stderr)
    for i, path in enumerate(todo):
        page = get(SITE + "/it/dizionario/deize/" + urllib.parse.quote(path)).decode("utf-8")
        m = re.search(r'<section id="deize-entry">.*?</section>', page, re.S)
        with gzip.open(P, "at", encoding="utf-8") as g:
            g.write(json.dumps({"path": path, "html": m.group(0) if m else ""}, ensure_ascii=False) + "\n")
        time.sleep(1)
        if i % 500 == 0:
            print(i, path, file=sys.stderr)


def plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split()).strip()


WORD = re.compile(r"[^\W\d_]+", re.U)
rows, seen = [], set()
n = 0
for p in pages():
    n += 1
    sec = p["html"]
    h = re.search(r"<h1>(.*?)</h1>", sec, re.S)
    head = plain(h.group(1)) if h else ""
    for ex in re.findall(r'<div class="example">(.*?)</div>', sec, re.S):
        it = [plain(x) for x in re.findall(r'<p class="nohl">(.*?)</p>', ex, re.S)]
        lij = [plain(x) for x in re.findall(r'<p class="hl">(.*?)</p>', ex, re.S)]
        if len(it) != 1 or not lij:
            continue
        for g in lij:
            if not WORD.search(g) or g.lower() == it[0].lower() or (g, it[0]) in seen:
                continue
            seen.add((g, it[0]))
            rows.append(["lij", g, "it", it[0], "", "0", head])
os.makedirs(D, exist_ok=True)
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(n, "pages,", len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

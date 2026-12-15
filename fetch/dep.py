"""Phrases of DEP, the Dizionario Elettronico Piemontese of the Fondazione Enrico Eandi (piemunteis.it/dep),
each Piedmontese phrase with its Italian translation; research use only, not redistributed (permission
requested from the Fondazione).

    python fetch/dep.py <data> [--download]

The phrases are read from the JSON search API the site itself uses (/wp-json/wpweb-dep-api/v1/searchphrases
and searchphrasesit), which finds the phrases containing a string and returns at most 10000 of them in
pages: searching each vowel on both sides covers the whole collection. The endpoint of a single phrase
(frase?fraseId=) is not used, since every call to it records a view in the site's statistics. A page that
the server fails to return is fetched again in pages of 10 and then of 1, leaving out the phrases that fail
alone. --download fetches the pages (one request a second) into raw/<side>-<string>/<start>-<rows>.json.gz;
pages already there are not fetched again. The Italian explanation of a figurative phrase, in square
brackets after the literal translation or after a semicolon, is left out; group = the first headword the
phrase is linked to.
"""
import gzip, json, os, re, sys, time, urllib.parse, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "piemontese", "dep")
R = os.path.join(D, "raw")
API = "https://piemunteis.it/wp-json/wpweb-dep-api/v1/"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
QUERIES = [(side, v) for side in ("searchphrases", "searchphrasesit") for v in "aeiou"] + \
          [("searchphrases", v) for v in "ëöü"]
ROWS, CAP = 50, 10000


def page(side, text, start, rows):
    """The phrases of one page, or None if the server fails on it (the failure is cached too)."""
    f = os.path.join(R, f"{side}-{text}", f"{start:05d}-{rows}.json.gz")
    if not os.path.exists(f):
        if "--download" not in sys.argv:
            return None
        url = API + side + "?" + urllib.parse.urlencode({"text": text, "rows": rows, "start": start})
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except urllib.error.HTTPError as e:
            body = b""
            if e.code in (403, 429):
                sys.exit(f"{url}: HTTP {e.code}, stopping")
        time.sleep(1)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with gzip.open(f, "wb") as g:
            g.write(body)
    try:
        d = json.loads(json.loads(gzip.open(f).read()))
        return d["phrases"], d["count"]
    except (ValueError, KeyError, TypeError):
        return None


def phrases(side, text):
    """All the phrases a search finds, by pages of ROWS, falling back to pages of 10 and then 1."""
    first = page(side, text, 0, ROWS)
    if first is None:
        return
    n = min(first[1], CAP)

    def window(start, rows, size):
        for s in range(start, min(start + rows, n), size):
            p = page(side, text, s, size)
            if p is not None:
                yield from p[0]
            elif size > 1:
                yield from window(s, size, 10 if size > 10 else 1)
    yield from window(0, n, ROWS)


def plain(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return " ".join(s.split()).strip()


rows, seen, ids = [], set(), set()
for side, text in QUERIES:
    before = len(ids)
    for p in phrases(side, text):
        if p["id"] in ids:
            continue
        ids.add(p["id"])
        pms = plain(p.get("sentence"))
        it = plain(re.sub(r"\s*\[[^\]]*\]\s*\.?$", "", p.get("sentence_it") or ""))
        if ";" in it and ";" not in pms:
            it = it.split(";")[0].strip()          # "Essere chiaro come l'ambra; esser evidente"
        if not pms.endswith((".", "!", "?")):
            it = it.rstrip(" .")
        if not pms or not it or pms.lower() == it.lower() or (pms, it) in seen:
            continue
        seen.add((pms, it))
        rel = [re.sub(r"\s*\(\d+\)$", "", r["lemma"]["lemma"]) for r in p.get("relations") or [] if r.get("lemma")]
        rows.append([p["id"], ["pms", pms, "it", it, "", "0", rel[0] if rel else ""]])
    print(side, text, len(ids) - before, "new phrases", file=sys.stderr)
os.makedirs(D, exist_ok=True)
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for _, r in sorted(rows):
        f.write("\t".join(r) + "\n")
print(len(ids), "phrases,", len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

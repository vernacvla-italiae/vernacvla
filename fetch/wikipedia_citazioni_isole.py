"""Sicilian and Sardinian quotations with their Italian translation in it.wikipedia (CC BY-SA 4.0): the
{{Citazione}} templates with lingua=scn (Sicilian) or lingua=sc / srd (Sardinian), which give the Italian
translation as first parameter and the original as a later one (verses of Meli, Veneziano, Mereu, Murenu, Montanaru,
folk songs and proverbs, inscriptions, the hymn of F. I. Mannu in the version of Sebastiano Satta, ...), and the
two-column tables "testo originale | versione in italiano" of the articles in TABLES (Deus ti salvet Maria)
-> comuni/wikipedia-citazioni-isole.

    python fetch/wikipedia_citazioni_isole.py <data> [--download]

--download finds the articles with CirrusSearch (insource:"lingua=scn", "lingua=sc", "lingua=srd") and keeps their
wikitext, gzipped, in raw/. A quotation is paired stanza by stanza when its two sides have as many stanzas, and a
stanza line by line when both have the same 4 lines or fewer, whole when both have the same 5 to 10 lines (the
verse translations move words across the couplets); a quotation of at most 3 lines is paired whole; the others are
left out. Quotations in Gallurese, Sassarese or Algherese (named
in the quotation or in the 300 characters before it) are left out, and so are the pairs that comuni/
wikipedia-dialetti-isole already has. clean=0, group = article title.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikipedia.org/w/api.php?"
OUT = data_dir() / "comuni" / "wikipedia-citazioni-isole"
RAW = OUT / "raw" / "articles.json.gz"
LANG = {"scn": "scn", "sc": "srd", "srd": "srd"}
TABLES = ["Deus ti salvet Maria"]
NORTH = re.compile(r"(?i)gallur|sassares|algheres|alguer|tabarchin|catalan")


def api(**q):
    time.sleep(1.1)
    q.update(format="json", formatversion=2)
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                             timeout=120).read())


def download():
    titles = set(TABLES)
    for code in LANG:
        off = 0
        while off is not None:
            d = api(action="query", list="search", srsearch=f'insource:"lingua={code}"', srlimit=100, sroffset=off,
                    srnamespace=0)
            titles |= {s["title"] for s in d["query"]["search"]}
            off = d.get("continue", {}).get("sroffset")
    pages, titles = {}, sorted(titles)
    for k in range(0, len(titles), 50):
        d = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[k:k + 50]))
        pages.update({p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in d["query"]["pages"]
                      if "revisions" in p})
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def templates(text, name):
    """(start, body) of every {{name|...}}, nested templates included in the body."""
    for m in re.finditer(r"\{\{\s*" + name + r"\s*\|", text, re.I):
        depth, k = 2, m.end()
        while k < len(text) and depth:
            if text.startswith("{{", k):
                depth, k = depth + 2, k + 2
            elif text.startswith("}}", k):
                depth, k = depth - 2, k + 2
            else:
                k += 1
        yield m.start(), text[m.end():k - 2]


def params(body):
    """Positional and named parameters, splitting on the | that are not inside [[...]] or {{...}}."""
    parts, depth, cur, k = [], 0, "", 0
    while k < len(body):
        two = body[k:k + 2]
        if two in ("{{", "[["):
            depth, cur, k = depth + 1, cur + two, k + 2
        elif two in ("}}", "]]"):
            depth, cur, k = depth - 1, cur + two, k + 2
        elif body[k] == "|" and depth == 0:
            parts.append(cur)
            cur, k = "", k + 1
        else:
            cur, k = cur + body[k], k + 1
    parts.append(cur)
    pos, named = [], {}
    for p in parts:
        m = re.match(r"\s*([a-zA-Z0-9]+)\s*=(.*)", p, re.S)
        if m and not m[1].isdigit():
            named[m[1].lower()] = m[2].strip()
        elif m:
            while len(pos) < int(m[1]) - 1:
                pos.append("")
            pos.append(m[2].strip())
        else:
            pos.append(p.strip())
    return pos, named


def plain(s):
    s = re.sub(r"(?s)<ref.*?</ref>|<ref[^>]*/>|\{\{[^{}]*\}\}", " ", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"'''?\d+\.'''?|'{2,}|<[^>]+>", "", s)
    s = html.unescape(s).replace("’", "'").replace("«", "").replace("»", "").replace("“", "").replace("”", "")
    return " ".join(s.split()).strip(" -")


def lines(s):
    s = re.sub(r"(?s)<ref.*?</ref>|<ref[^>]*/>", "", s)
    s = re.sub(r"(?i)<br\s*/?>\s*\n?", "\n", s).replace("<poem>", "").replace("</poem>", "")
    return [plain(l) for l in s.split("\n") if plain(l)]


def stanzas(s):
    s = re.sub(r"(?s)<ref.*?</ref>|<ref[^>]*/>", "", s).replace("<poem>", "").replace("</poem>", "")
    return [b for b in (lines(b) for b in re.split(r"\n\s*\n", s.strip())) if b]


def pair(orig, ita):
    """Stanza by stanza when both sides have the same stanzas; a stanza of up to 4 lines line by line, a longer one
    whole (the verse translations move words across the couplets), a quotation of up to 3 lines whole."""
    a, b = stanzas(orig), stanzas(ita)
    if len(a) != len(b):
        a, b = [sum(a, [])], [sum(b, [])]
    out = []
    for x, y in zip(a, b):
        if len(x) == len(y) and len(x) <= 4:
            out += zip(x, y)
        elif len(x) == len(y) and len(x) <= 10 or len(x) <= 3 and len(y) <= 3:
            out.append((" / ".join(x), " / ".join(y)))
    return out


def citations(text):
    for start, body in templates(text, "citazione"):
        pos, named = params(body)
        lang = LANG.get(named.get("lingua", "").strip().lower())
        if not lang or len(pos) < 3:
            continue
        ita = pos[0]
        orig = pos[3] if len(pos) > 3 and pos[3].strip() else next(
            (p for p in pos[2:][::-1] if len(plain(p)) >= 0.4 * len(plain(ita))), "")
        if not orig or NORTH.search(text[max(0, start - 300):start] + body):
            continue
        for x, y in pair(orig, ita):
            yield lang, x, y


def tables(text):
    for t in re.findall(r"(?s)\{\|.*?\n\|\}", text):
        for row in re.split(r"\n\|-[^\n]*", t)[1:]:
            cells = [c for c in re.split(r"\n\|(?!\})", "\n" + row.strip()) if c.strip()]
            if len(cells) == 2 and "'''" not in cells[0][:40]:
                yield from (("srd", x, y) for x, y in pair(cells[0], cells[1]))


def main():
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    have = set()
    old = OUT.parent / "wikipedia-dialetti-isole" / "pairs.tsv"
    if old.exists():
        have = {l.split("\t")[1] for l in old.read_text(encoding="utf-8").splitlines()[1:]}
    rows = []
    for title, text in pages.items():
        found = list(citations(text)) + (list(tables(text)) if title in TABLES else [])
        rows += [(lang, x, "it", y, "", 0, title) for lang, x, y in found if x not in have and x.lower() != y.lower()]
    write(OUT, rows)


if __name__ == "__main__":
    main()

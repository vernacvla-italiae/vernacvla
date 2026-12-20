"""Songs in Emilian, Romagnol, Romanesco and the dialects of Lazio, Tuscany, the Marche and Umbria, and in
Corsican, of Canzoni contro la guerra / Antiwar Songs (antiwarsongs.org), each with the Italian and English
versions that the site prints on the same page, aligned by stanza and by line.

    python fetch/antiwarsongs_centro.py <data> [--download]

--download reads the site's lists (i) of the songs whose language is Corso (langcode cos), (ii) of the
songs whose original is filed as "Italiano (<dialect>)" with one of the dialects of DIALS (the site's
search matches a part of the dialect name, so "Laziale" also finds "Laziale Romanesco"), and (iii) of the
songs with a version in Corsican or in one of those dialects, and fetches every song page (one request a
second) into raw/pages/<id>.html.gz; pages already there are not fetched again, so an interrupted download
can be resumed. Page parsing and alignment are those of antiwarsongs_isole.py, the choice of the pairs
(case a, the original in our area with its Italian and English versions; case b, a version in our area of
a song whose original is in standard Italian, with that original) and the similarity filter those of
antiwarsongs_nap.py.

A box is in our area when its language is Corso (cos), or Italiano with a dialect in brackets: Emilian and
Romagnol dialects give eml, those of Lazio, Tuscany, the Marche and Umbria give cit; boxes of mixed
dialects (with a comma, or naming also a dialect of another area) are left out. The similarity filter is
applied to each version box (so that a free rewriting among close versions goes alone), and also left out
are (i) the songs whose dialect side is standard Italian, i.e., at least 90% of its words are read 20 times
or more in the Italian side of the other sources, (ii) the songs of DROP, (iii) the Italian pairs whose two
sides are near-identical (difflib ratio above 0.95 on lowercased words) or, for the varieties of central
Italy (cit, close to Italian), too far apart to be aligned (ratio below 0.35), and (iv) the pairs over 600
characters; the editors' glosses "[= ...]" are stripped from the translations. The texts are songs of the
17th to 21st century, many of them protected, and the translations are by the site's contributors: clean=0,
group = aws-<song id>.
"""
import difflib, gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _periodvocab import italian_lexicon, WORD
from antiwarsongs_isole import SITE, PIVOTS, get, versions, align, foreign
from antiwarsongs_nap import similar

DIALS = ["Emiliano", "Romagnolo", "Bolognese", "Reggiano", "Parmigiano", "Piacentino", "Ferrarese", "Laziale",
         "Romanesco", "Ciociaro", "Sabino", "Viterbese", "Toscano", "Fiorentino", "Livornese", "Pisano", "Senese",
         "Marchigiano", "Anconetano", "Umbro", "Perugino"]
BY_SUB = [(re.compile(r"(?i)emilian|romagn|bologn|reggian|parmigian|piacentin|ferrares|modenes|mirandoles|"
                      r"ravenna|riminese|forliv|cesenat|faentin|imoles"), "eml"),
          (re.compile(r"(?i)lazial|romanesc|ciociar|sabin|viterbes|toscan|fiorentin|livornes|pisan|senes|"
                      r"aretin|lucches|marem|pistoies|pratese|marchigian|anconetan|ancon|ascolan|macerates|"
                      r"fermano|umbr|perugin|ternan|folignat|eugubin"), "cit")]
DROP = {"722",       # a Romanesco rewriting of Bella ciao (other words), paired with the original lyrics
        "57461",     # Tuscan folk song written in standard Italian, with the English version
        "38960",     # a Tuscan Cecilia, nearly Italian, paired with another version of the song
        "10493"}     # a Pratese rewriting of a Guccini song (other words), paired with the original
GLOSS = re.compile(r"\s*\[=[^\]]*\]")
MAX_LEN = 600
OTHER = re.compile(r"(?i),|\+|lombard|ligur|genoves|venet|piemont|napol|campan|abruzz|molis|lucan|pugli|"
                   r"calabr|sicil|sard|friul|trentin|mantovan|maccheronic|finto|italiano")


def download(raw):
    pages = raw / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    urls = {"cos": f"{SITE}do_search.php?lang=it&langcode=cos&stessaling=1",
            "vers-cos": f"{SITE}do_search_vers.php?langcode_vers=cos&lang=it"}
    for d in DIALS:
        urls["dial-" + d] = f"{SITE}do_search.php?lang=it&dial={urllib.parse.quote(d)}&stessodial=1"
        urls["vers-" + d] = f"{SITE}do_search_vers.php?lang=it&dial_vers={urllib.parse.quote(d)}"
    ids = set()
    for name, url in urls.items():
        f = raw / f"list-{re.sub(r'[^a-z0-9]+', '_', name.lower())}.html.gz"
        if not f.exists():
            f.write_bytes(gzip.compress(get(url)))
            time.sleep(1)
        ids |= set(re.findall(rb'canzone\.php\?id=(\d+)', gzip.decompress(f.read_bytes())))
    for i in sorted(ids, key=int):
        f = pages / f"{i.decode()}.html.gz"
        if f.exists():
            continue
        f.write_bytes(gzip.compress(get(f"{SITE}canzone.php?id={i.decode()}&lang=it")))
        time.sleep(1)


def area(lang, sub):
    """lang code of a box in our area, None otherwise."""
    if lang == "Corso":
        return None if sub and OTHER.search(sub) else "cos"
    if lang == "Italiano" and sub and not OTHER.search(sub):
        for rx, code in BY_SUB:
            if rx.search(sub):
                return code
    return None


def pivot(lang, sub):
    return PIVOTS.get(lang) if not sub else None


def songs(raw):
    ids = set()
    for f in raw.glob("list-*.html.gz"):
        ids |= set(re.findall(r'canzone\.php\?id=(\d+)', gzip.open(f, "rt", encoding="utf-8").read()))
    for i in sorted(ids, key=int):
        f = raw / "pages" / f"{i}.html.gz"
        if not f.exists():
            continue
        vs = versions(gzip.open(f, "rt", encoding="utf-8", errors="replace").read())
        if not vs or not vs[0][3]:
            continue
        first = area(vs[0][0], vs[0][1])
        out, case = [], "a" if first else "b"         # out: the pairs of each version box
        if first:                                   # (a) the original is in our area
            orig, code = vs[0][3], first
            for lang, sub, _, st in vs[1:]:
                c = area(lang, sub)
                if c:
                    orig, code = st, c
                elif pivot(lang, sub) and orig and st and not foreign(st):
                    out.append([(code, text, pivot(lang, sub), ref, "", 0, f"aws-{i}")
                                for text, ref in align(orig, st)])
        elif vs[0][0] == "Italiano" and not vs[0][1]:   # (b) versions in our area of an Italian song
            for lang, sub, _, st in vs[1:]:
                c = area(lang, sub)
                if c and st:
                    out.append([(c, text, "it", ref, "", 0, f"aws-{i}") for text, ref in align(st, vs[0][3])])
        yield i, case, out


def words(s):
    return " ".join(WORD.findall(s.lower()))


def rows(raw, lex):
    for i, case, boxes in songs(raw):
        if i in DROP:
            continue
        pairs = [p for box in boxes if similar(box, 0.2 if case == "b" else 0.08) for p in box]
        langs = {p[0] for p in pairs}
        for lang in langs:                          # standard Italian on the dialect side
            ws = [w for p in pairs if p[0] == lang for w in WORD.findall(p[1].lower())]
            if sum(lex[w] >= 20 for w in ws) >= 0.9 * len(ws):
                pairs = [p for p in pairs if p[0] != lang]
        for lang, text, piv, ref, *rest in pairs:
            ref = GLOSS.sub("", ref)
            if len(text) > MAX_LEN or len(ref) > MAX_LEN:
                continue
            r = difflib.SequenceMatcher(None, words(text), words(ref)).ratio() if piv == "it" else 0.5
            if r > 0.95 or (lang == "cit" and r < 0.35):
                continue
            yield (lang, text, piv, ref, *rest)


def main():
    d = data_dir() / "comuni/antiwarsongs-centro-corsica"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw", italian_lexicon(d.parents[1], exclude=[d])))


if __name__ == "__main__":
    main()

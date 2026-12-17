"""Songs in the dialects of Apulia, the Salento and Calabria and in Griko of Canzoni contro la guerra /
Antiwar Songs (antiwarsongs.org), each with the Italian and English versions that the site prints on the
same page, aligned by stanza and by line.

    python fetch/antiwarsongs_sud.py <data> [--download]

--download reads the site's lists of the songs whose original (do_search.php?dial=...) or one of whose
versions (do_search_vers.php?dial_vers=...) is in one of the dialects of DIALS (the site's own names, a
search by substring), and fetches every song page (one request a second) into raw/pages/<id>.html.gz;
pages already there are not fetched again, so an interrupted download can be resumed. Page parsing and
alignment are those of antiwarsongs_isole.py, the two cases (a) original in our area, paired with the
Italian and English versions after it, and (b) a version in our area of a song in standard Italian,
paired with the original, those of antiwarsongs_nap.py.

The variety in brackets after the language (Italiano, Napoletano or Siciliano, as the site files them;
"Greco moderno (Griko salentino)" for the Greek of the Salento) gives the lang: sal for Salentino,
Leccese, Brindisino and the Pugliese of the Salento, alt for Altamurano, apu for the rest of Apulia
(Barese, Tarantino, Foggiano, Garganico...), cal for Calabrese, grk for Griko and Grecanico; boxes of
mixed or doubtful varieties ("calabrese, siciliano, pugliese, lucano", "simil-calabrese") are left out. The texts are songs of
the 19th to 21st century, many of them protected, and the translations are by the site's contributors:
clean=0, group = aws-<song id>. As in antiwarsongs_nap.py a song is kept only when the mean letter-trigram
similarity of its dialect-Italian pairs is at least 0.08 (0.2 for case b; Griko is not measured), and
songs whose introduction names Cilento, Campania, Naples, Basilicata, Abruzzo, Molise or Sicily are left
out (the site files some Cilentan songs as Pugliese); Griko transcribed in Greek letters is skipped; footnote marks and numbers at line end are dropped.
"""
import gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from antiwarsongs_isole import SITE, PIVOTS, get, versions, align
from antiwarsongs_nap import similar

DIALS = ["Pugliese", "Calabrese", "Salentino", "Barese", "Tarantino", "Foggiano", "Griko", "Grecanico",
         "Leccese", "Reggino", "Cosentino", "Catanzarese", "Brindisino", "Altamurano", "Garganico", "Grico"]
BY_SUB = [(re.compile(r"(?i)grik|grico|grecanic|greco[- ]?(salent|calabr)|bovese"), "grk"),
          (re.compile(r"(?i)salent|lecc|brindis|gallipol|nard|otrant"), "sal"),
          (re.compile(r"(?i)altamur"), "alt"),
          (re.compile(r"(?i)pugli|bares|tarant|foggi|garg|bitont|molfett|andri|barlett|cerign|lucer|"
                      r"sanseve|manfredon|monopol|martines|grottagl|manduri"), "apu"),
          (re.compile(r"(?i)calabr|reggin|cosent|catanz|crotones|vibones|lametin|silan"), "cal")]
MIXED = re.compile(r"(?i)lucan|campan|napol|sicil|siculo|toscan|romanesc|maccheronic|finto|simil|,|/")
GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
ELSEWHERE = re.compile(r"(?i)cilent|campan|napol|basilicat|lucan|abruzz|molis|sicilia")
AREA_LANGS = {"Italiano", "Napoletano", "Siciliano", "Griko", "Grecanico", "Greco moderno"}


def download(raw):
    pages = raw / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    urls = {}
    for d in DIALS:
        q = urllib.parse.quote(d)
        urls["dial-" + d] = f"{SITE}do_search.php?lang=it&dial={q}&stessodial=1"
        urls["vers-" + d] = f"{SITE}do_search_vers.php?lang=it&dial_vers={q}"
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
    if lang in ("Griko", "Grecanico"):
        return "grk"
    if lang not in AREA_LANGS or not sub:
        return None
    hits = [code for rx, code in BY_SUB if rx.search(sub)]
    if not hits:
        return None
    if hits[0] != "grk" and MIXED.search(sub):
        return None
    return hits[0]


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
        if not vs or not vs[0][3] or ELSEWHERE.search(vs[0][2][:400]):
            continue
        first = area(vs[0][0], vs[0][1])
        out, case = [], "a" if first else "b"
        if first:                                   # (a) the original is in our area
            orig, code = vs[0][3], first
            for lang, sub, _, st in vs[1:]:
                c = area(lang, sub)
                if c and GREEK.search(" ".join(sum(st, []))):
                    continue                        # Griko in Greek letters: the Latin text is kept
                if c:
                    orig, code = st, c
                elif pivot(lang, sub) and orig and st:
                    out += [(code, text, pivot(lang, sub), ref, "", 0, f"aws-{i}")
                            for text, ref in align(orig, st)]
        elif vs[0][0] == "Italiano" and not vs[0][1]:   # (b) versions in our area of an Italian song
            for lang, sub, _, st in vs[1:]:
                c = area(lang, sub)
                if c and st:
                    out += [(c, text, pivot(vs[0][0], vs[0][1]), ref, "", 0, f"aws-{i}")
                            for text, ref in align(st, vs[0][3])]
        yield i, case, out


def rows(raw):
    for i, case, pairs in songs(raw):
        pairs = [(c, re.sub(r"\s+\d+$", "", t), p, re.sub(r"\s*\*+|\s+\d+$", "", r), *rest)
                 for c, t, p, r, *rest in pairs]
        roman = [x for x in pairs if x[0] != "grk"]       # Griko shares too few letters with Italian
        if similar(roman, 0.2 if case == "b" else 0.08):
            yield from pairs


def main():
    d = data_dir() / "comuni/antiwarsongs-puglia-calabria"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))


if __name__ == "__main__":
    main()

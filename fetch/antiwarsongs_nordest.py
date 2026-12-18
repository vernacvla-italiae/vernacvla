"""Songs in Friulian, Venetian (with Trieste, Trentino and Istria), Dolomitic Ladin and Cimbrian of Canzoni
contro la guerra / Antiwar Songs (antiwarsongs.org), each with the Italian and English versions that the site
prints on the same page, aligned by stanza and by line.

    python fetch/antiwarsongs_nordest.py <data> [--download]

--download reads the site's lists (i) of the songs whose language is Friulano (langcode fur), (ii) of the songs
whose original is in one of the dialects below (filed by the site as "Italiano (Veneto)" and so on), and (iii) of
the songs with a version in Friulian or in one of the dialects, and fetches every song page (one request a second)
into raw/pages/<id>.html.gz; pages already there are not fetched again, so an interrupted download can be resumed.
Page parsing, alignment and the trigram check are those of antiwarsongs_isole.py and antiwarsongs_nap.py.

A box of the page is in our area when its language is Friulano (fur), or Italiano, Ladino or Reto-Romanzo with a
variety of the north-east in brackets, or Tedesco (Cimbro): Venetian, Venetian of Venice, Treviso, Padua, Vicenza, Verona, Belluno,
the Polesine, Trieste, Istria, Trentino (vec), Ladin of the Dolomites (lld_misc unless the valley is named: the
"Reto-Romanzo (Ladino)" songs are of Comelico) and Cimbrian (cim); Judeo-Spanish, Judeo-Venetian and boxes that
name a dialect of another region ("Lombardo, Veneto") are left out. A box in our area is paired (a) when it is the
original, with each Italian (standard) or English version printed after it; (b) when it is a version of a song
whose original is in standard Italian, with that original. The texts are songs of the 19th to 21st century, many
of them protected, and the translations are by the site's contributors: clean=0, group = aws-<song id>. A song is
kept only when the mean letter-trigram similarity of its dialect-Italian pairs is at least 0.08 (0.2 in case b);
Cimbrian songs, too far from Italian for the measure, are kept as aligned.
"""
import gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from antiwarsongs_isole import SITE, get, versions
from antiwarsongs_nap import pivot, similar, align

DIALS = ["Veneto", "Veneziano", "Trentino", "Triestino", "Bellunese", "Vicentino", "Padovano", "Veronese",
         "Trevigiano", "Istriano", "Polesano", "Ladino", "Cimbro"]
DIALS_VERS = ["Veneto", "Veneziano", "Triestino", "Trentino", "Cimbro", "Padovano", "Istriano"]
BY_SUB = [(re.compile(r"(?i)cimbr|lusern|lusérn|sette comuni|tredici comuni"), "cim"),
          (re.compile(r"(?i)gardena|gherd"), "lld_gherd"),
          (re.compile(r"(?i)fassa|fassan"), "lld_fassan"),
          (re.compile(r"(?i)badia|badiot|marebb"), "lld"),
          (re.compile(r"(?i)ladin|ampezz|fodom|livinal|cadorin|comelic|anaun|nones"), "lld_misc"),
          (re.compile(r"(?i)friul|carnic"), "fur"),
          (re.compile(r"(?i)venet|venez|trevig|padov|vicent|veron|bellun|feltr|polesan|rovig|chiogg|triest|istri"
                      r"|bisiac|trentin|roveret|giulian|dalmat|fium"), "vec")]
MIXED = re.compile(r"(?i)lombard|emilian|piemont|toscan|napol|sicil|maccheronic|finto")
ELSEWHERE = re.compile(r"(?i)sefard|giudeo|giudaic|spagnol")


def download(raw):
    pages = raw / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    urls = {"fur": f"{SITE}do_search.php?lang=it&langcode=fur&stessaling=1",
            "vers-fur": f"{SITE}do_search_vers.php?langcode_vers=fur&lang=it"}
    for d in DIALS:
        urls["dial-" + d] = f"{SITE}do_search.php?lang=it&dial={urllib.parse.quote(d)}&stessodial=1"
    for d in DIALS_VERS:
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
    if lang == "Friulano":
        return None if MIXED.search(sub) else "fur"
    if lang in ("Italiano", "Ladino", "Reto-Romanzo", "Tedesco") and sub and not MIXED.search(sub) \
            and not ELSEWHERE.search(sub):
        for rx, code in BY_SUB:
            if rx.search(sub) and (lang != "Tedesco" or code == "cim"):
                return code
    return None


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
        out, case = [], "a" if first else "b"
        if first:                                   # (a) the original is in our area
            orig, code = vs[0][3], first
            for lang, sub, _, st in vs[1:]:
                c = area(lang, sub)
                if c:
                    orig, code = st, c
                elif pivot(lang, sub) and orig and st:
                    out += [(code, text, pivot(lang, sub), ref, "", 0, f"aws-{i}")
                            for text, ref in align(orig, st)]
        elif vs[0][0] == "Italiano" and not vs[0][1]:   # (b) versions in our area of an Italian song
            for lang, sub, _, st in vs[1:]:
                c = area(lang, sub)
                if c and st:
                    out += [(c, text, "it", ref, "", 0, f"aws-{i}") for text, ref in align(st, vs[0][3])]
        yield i, case, out


def rows(raw):
    for i, case, pairs in songs(raw):
        # Cimbrian shares too few letter trigrams with Italian to be measured: its songs are kept as aligned
        if all(p[0] == "cim" for p in pairs) or similar(pairs, 0.2 if case == "b" else 0.08):
            yield from pairs


def main():
    d = data_dir() / "comuni/antiwarsongs-nordest"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))


if __name__ == "__main__":
    main()

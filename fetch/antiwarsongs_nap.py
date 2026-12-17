"""Songs in Neapolitan and in the dialects of Campania, Abruzzo, Molise and Basilicata of Canzoni contro la
guerra / Antiwar Songs (antiwarsongs.org), each with the Italian and English versions that the site prints
on the same page, aligned by stanza and by line.

    python fetch/antiwarsongs_nap.py <data> [--download]

--download reads the site's lists (i) of the songs whose language is Napoletano (langcode nap), (ii) of the
songs whose original is in one of the dialects below (filed by the site as "Italiano (Abruzzese)" and so
on), and (iii) of the songs with a version in Neapolitan or in one of the dialects, and fetches every song
page (one request a second) into raw/pages/<id>.html.gz; pages already there are not fetched again, so an
interrupted download can be resumed. Page parsing and alignment are those of antiwarsongs_isole.py.

A box of the page is in our area when its language is Napoletano, or Italiano with a dialect in brackets;
the dialect gives the lang (luc for Lucanian and Potenza, abr for Abruzzese, mol for Molisan, nap for
Neapolitan, Campanian, Irpinian and Cilentan) and boxes of mixed or other dialects ("Napoletano, Pugliese
Foggiano", "calabro-lucano") are left out. A box in our area is paired (a) when it is the original, with
each Italian (standard) or English version printed after it; (b) when it is a version of a song whose
original is in standard Italian, with that original (versions of songs in other languages are left out).
Songs whose introduction places them in Calabria, Apulia, Salento or Sicily (without Naples) are left out.
The texts are songs of the 17th to 21st century, many of them protected, and the translations are by the
site's contributors: clean=0, group = aws-<song id>. Since many versions are free adaptations and some
translations are cut differently, a song is kept only when the mean letter-trigram similarity of its
dialect-Italian pairs is at least 0.08 (0.2 for versions of an Italian song, case b), which drops 4 songs
aligned on the wrong lines.
"""
import gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from antiwarsongs_isole import SITE, PIVOTS, get, versions, align

DIALS = ["Abruzzese", "Abruzzese Aquilano", "Abruzzese pescarese", "lucano", "Lucano Materano",
         "Lucano Bernaldese", "Lucano Pisticese", "Molisano", "Campano", "Cilentano", "Campano Cilentano",
         "Campano Salernitano", "Irpino Calitrano", "Lucano Campano Cilentano"]
DIALS_VERS = ["Abruzzese", "Abruzzese Chietino", "Abruzzese Pescarese", "Abruzzese / Montesilvanese",
              "Potentino", "Lucano", "Lucano Moliternese", "Campano"]
BY_SUB = [(re.compile(r"(?i)lucan|potentin|materan|bernald|pistic|moliter"), "luc"),
          (re.compile(r"(?i)abruzz|aquilan|pescares|chietin|montesilvan|teraman|vastes"), "abr"),
          (re.compile(r"(?i)molis|campobass|isern"), "mol"),
          (re.compile(r"(?i)napol|campan|cilent|irpin|calitran|salernit|sorrent|ischi|procid"), "nap")]
MIXED = re.compile(r"(?i)lucano campano|pugli|calabr|sicil|siculo|salent|foggian|toscan|romanesc|maccheronic|"
                   r"finto|romani |francesizz|,")
ELSEWHERE = re.compile(r"(?i)calabr|salent|lecce|pugli|bares|tarant|foggi|garg|sicil")


def download(raw):
    pages = raw / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    urls = {"nap": f"{SITE}do_search.php?lang=it&langcode=nap&stessaling=1",
            "vers-nap": f"{SITE}do_search_vers.php?langcode_vers=nap&lang=it"}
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
    if lang == "Napoletano":
        if MIXED.search(sub):
            return None
        for rx, code in BY_SUB:
            if rx.search(sub):
                return code
        return "nap"
    if lang == "Italiano" and sub and not MIXED.search(sub):
        for rx, code in BY_SUB:
            if rx.search(sub):
                return code
    return None


def pivot(lang, sub):
    return PIVOTS.get(lang) if not sub else None


def trigrams(s):
    s = re.sub(r"[^\w]+", " ", " " + s.lower() + " ")
    return {s[k:k + 3] for k in range(len(s) - 2)}


def similar(pairs, least):
    """Mean letter-trigram Jaccard of the Italian pairs of a song; English pairs are not measured."""
    sims = [len(trigrams(t) & trigrams(r)) / max(1, len(trigrams(t) | trigrams(r)))
            for _, t, p, r, *_ in pairs if p == "it"]
    return not sims or sum(sims) / len(sims) >= least


def rows(raw):
    for i, case, pairs in songs(raw):
        if similar(pairs, 0.2 if case == "b" else 0.08):
            yield from pairs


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
        intro = vs[0][2][:400]
        if ELSEWHERE.search(intro) and not re.search(r"(?i)napol", intro):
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
                    out += [(c, text, pivot(vs[0][0], vs[0][1]), ref, "", 0, f"aws-{i}")
                            for text, ref in align(st, vs[0][3])]
        yield i, case, out


def main():
    d = data_dir() / "comuni/antiwarsongs-centro-sud"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))


if __name__ == "__main__":
    main()

"""Songs in Piedmontese, Ligurian, Lombard, Alpine Occitan and Francoprovençal of Canzoni contro la guerra /
Antiwar Songs (antiwarsongs.org), each with the Italian and English versions that the site prints on the same
page, aligned by stanza and by line.

    python fetch/antiwarsongs_nw.py <data> [--download]

--download reads the site's lists (i) of the songs whose original is in one of the dialects of DIALS (filed by the
site as "Italiano (Piemontese)" and so on), (ii) of the songs whose language is Occitano (langcode oci), and (iii)
of the songs with a version in one of those dialects, in Occitan or in Francoprovençal, and fetches every song page
(one request a second) into raw/pages/<id>.html.gz; pages already there are not fetched again, so an interrupted
download can be resumed. Page parsing, alignment and the trigram check are those of antiwarsongs_isole.py and
antiwarsongs_nap.py, the two cases (a) and (b) those of antiwarsongs_nordest.py.

A box of the page is in our area when its language is Italiano or Lombardo (and so on) with a variety of the
north-west in brackets: Piedmontese with Monferrino, Novarese of the Piedmontese side, Astigiano, Cuneese (pms);
Ligurian, Genoese, Spezzino, Tabarchino, Monegasque (lij); Lombard, Milanese, Brianzolo, Comasco, Varesotto,
Ticinese, Pavese, Lodigiano (lmo); Bergamasque, Brescian, Cremasco, Camuno, "lombardo orientale" (lmo_east);
Francoprovençal or Valdôtain (frp; the Francoprovençal of Faeto and Celle in Apulia, "daunio", is left out). An
Occitan box is in our area only when its variety or the song's introduction names the Occitan valleys of Piedmont
(Val Varaita, Maira, Stura, Vermenagna, Po, Pellice, Chisone, Germanasca, Susa, the province of Cuneo, the groups
Lou Dalfin, Lou Seriol, Gai Saber, Lou Tapage, Lou Quinse Jouns) and not Guardia Piemontese (Calabria), since most
Occitan songs of the site are from France. Boxes that name another region ("Lombardo, Veneto", "venetopiemontese",
"lombardo di Sicilia", "lombardo mantovano") or a macaronic text are left out. A box in our area is paired (a) when it
is the original, with each Italian (standard) or English version printed after it; (b) when it is a version of a
song whose original is in standard Italian, with that original. The texts are songs of the 19th to 21st century,
many of them protected, and the translations are by the site's contributors: clean=0, group = aws-<song id>.

Filters. A song is kept only when the mean letter-trigram similarity of its dialect-Italian pairs is at least 0.12
(0.08 for Occitan and Francoprovençal songs, 0.2 in case b). Since a page often gives several dialect versions and
translations of different ones, each Italian box is also checked on its own against the dialect version above it
and paired only when that mean is at least 0.12 (0.06 for Occitan and Francoprovençal, further from Italian). An
"Italiano" box more than 40% of whose pairs are near copies of the original (difflib ratio 0.9 or more), or written
with the circumflexes and diaereses of a dialect spelling, is another transcription in the dialect (Creuza de mä has
three) and is not paired; a song is left out when its Italian pairs are such copies overall (the dialect is an
Italian text with a few dialect words), and the remaining copies (ratio 0.95) are dropped. Lines with guitar chords
("Mi- FA# SI") are dropped, and so are the songs of SKIP, read by eye.
"""
import difflib, gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from antiwarsongs_isole import SITE, get, versions
from antiwarsongs_nap import pivot, similar, align

DIALS = ["Piemontese", "Genovese", "Ligure", "Lombardo", "Milanese", "Bergamasco", "Bresciano", "Comasco",
         "Ticinese", "Brianzolo", "Novarese", "Monferrino", "Francoprovenzale", "Cremasco", "Varesotto"]
DIALS_VERS = ["Piemontese", "Lombardo", "Genovese", "Ligure", "Milanese"]
BY_SUB = [(re.compile(r"(?i)franco-?provenzal|arpitan|valdostan|patois"), "frp"),
          (re.compile(r"(?i)bergam|bresc|cremasc|camun|valcamonic|orobic|lombardo orientale"), "lmo_east"),
          (re.compile(r"(?i)lombard|milanes|brianz|comasc|varesott|ticines|pavese|lodigian|bustocc|insubr"
                      r"|valtellin|lecches|ossolan"), "lmo"),
          (re.compile(r"(?i)piemont|monferr|astigian|cuneese|torines|biellese|canavese|vercelles|langhe|novares"),
           "pms"),
          (re.compile(r"(?i)ligur|genoves|zeneize|spezzin|tabarchin|monegasc|sanremas|savones|imperies"), "lij")]
MIXED = re.compile(r"(?i)venet|emilian|toscan|napol|sicil|sard|friul|romagn|mantovan|maccheronic|finto|daunio|faet| e ")
CHORD = re.compile(r"\b(?:DO|RE|MI|FA|SOL|LA|SI)#?\b|\b(?:Do|Re|Mi|Fa|Sol|La|Si)#?(?:-|7)\B|"
                   r"\b(?:Do|Re|Mi|Fa|Sol|La|Si)#?7\b")
SKIP = {"41290"}  # Porta Romana: variants in Italian with a few Milanese words, aligned across versions
ALPINE = re.compile(r"(?i)varaita|val maira|valle maira|valmaira|val stura|valle stura|vermenagna|val pellice|"
                    r"chisone|germanasca|val di susa|valle di susa|valsusa|alta valle po|valle po|cuneo|cuneese|"
                    r"vivaro.?alpin|occitano alpino|valli occitane|lou dalfin|lou seriol|gai saber|"
                    r"lou tapage|quinse jouns|sergio berardo|limonetto|entracque|valdes|valdenses|vaudois")


def download(raw):
    pages = raw / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    urls = {"oci": f"{SITE}do_search.php?lang=it&langcode=oci&stessaling=1",
            "vers-oci": f"{SITE}do_search_vers.php?langcode_vers=oci&lang=it",
            "vers-frp": f"{SITE}do_search_vers.php?langcode_vers=frp&lang=it"}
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


def area(lang, sub, intro):
    """lang code of a box in our area, None otherwise; intro is the text of the song's first box comment."""
    if lang == "Occitano":
        if MIXED.search(sub) or re.search(r"(?i)guardia piemontese", sub + " " + intro):   # Occitan of Calabria
            return None
        return "oci_alp" if ALPINE.search(sub + " " + intro) else None
    if lang in ("Francoprovenzale", "Arpitano") or lang == "Romanza" and "francoprovenzal" in sub:
        return None if MIXED.search(sub) else "frp"
    if lang in ("Italiano", "Lombardo", "Piemontese", "Ligure") and sub and not MIXED.search(sub):
        for rx, code in BY_SUB:
            if rx.search(sub):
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
        page = gzip.open(f, "rt", encoding="utf-8", errors="replace").read()
        vs = versions(page)
        if not vs or not vs[0][3]:
            continue
        intro = re.sub(r"<[^>]+>", " ", page[:page.find('class="boxlingua"')] if 'class="boxlingua"' in page else "")
        intro += " " + vs[0][2]
        first = area(vs[0][0], vs[0][1], intro)
        out, case = [], "a" if first else "b"
        if first:                                   # (a) the original is in our area
            orig, code = vs[0][3], first
            for lang, sub, comment, st in vs[1:]:
                c = area(lang, sub, comment)
                if c:
                    orig, code = st, c
                elif pivot(lang, sub) and orig and st:
                    box = [(code, text, pivot(lang, sub), ref, "", 0, f"aws-{i}") for text, ref in align(orig, st)]
                    if copies(box) or box and box[0][2] == "it" and dialectal(box):
                        continue            # another transcription in the dialect filed as Italiano
                    if similar(box, 0.06 if code in ("oci_alp", "frp") else 0.12):
                        out += box          # (a translation of another version of the song is not)
        elif vs[0][0] == "Italiano" and not vs[0][1]:   # (b) versions in our area of an Italian song
            for lang, sub, comment, st in vs[1:]:
                c = area(lang, sub, comment)
                if c and st:
                    out += [(c, text, "it", ref, "", 0, f"aws-{i}") for text, ref in align(st, vs[0][3])]
        yield i, case, out


def close(p, least=0.9):
    return difflib.SequenceMatcher(None, p[1].lower(), p[3].lower()).ratio() >= least


def copies(pairs):
    """True when more than 40% of the pairs are near copies (difflib ratio 0.9 or more)."""
    return bool(pairs) and sum(map(close, pairs)) > 0.4 * len(pairs)


def dialectal(pairs):
    """True when the pivot side is written with the circumflexes and diaereses of a dialect spelling (âêîôû, äëöü,
    which Italian does not use) on more than 1% of its letters."""
    letters = [c for p in pairs for c in p[3].lower() if c.isalpha()]
    return sum(c in "âêîôûäëöü" for c in letters) > 0.01 * len(letters)


def rows(raw):
    for i, case, pairs in songs(raw):
        if i in SKIP:
            continue
        pairs = [p for p in pairs if len(CHORD.findall(p[1] + " " + p[3])) < 2]
        if copies([p for p in pairs if p[2] == "it"]):
            continue                    # the dialect is an Italian text with a few dialect words
        far = all(p[0] in ("oci_alp", "frp") for p in pairs)
        if similar(pairs, 0.2 if case == "b" else 0.08 if far else 0.12):
            yield from (p for p in pairs if not close(p, 0.95))


def main():
    d = data_dir() / "comuni/antiwarsongs-nw"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))


if __name__ == "__main__":
    main()

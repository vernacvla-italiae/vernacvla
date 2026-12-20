"""Dialect poems of Emilia-Romagna, the Marche, Umbria and Rome with their Italian versions, from the trilingual
anthologies of Luigi Bonaffini (Brooklyn College), whose PDFs are on his page: "Dialect Poetry of Northern &
Central Italy" (edited with Achille Serrao, New York, Legas, 2001) and "Via terra" (Legas, 1999).

    python fetch/bonaffini_centro.py <data> [--download]

The parsing is that of bonaffini_puglia_calabria.py, whose code this converter repeats: each poem is printed in
dialect, then in Italian as one paragraph whose lines are separated by "/", then in English verse; the dialect
lines are paired with the Italian segments one to one when their numbers are equal, otherwise aligned in order on
letter trigrams keeping only confident one-to-one links, and the English versions are left out. Only the poets
of POETS below are taken, with the code of the town given in the poet's note (Emilia, Romagna and the
Gallo-Italic Marche of Pesaro and Fano eml; Ancona, Osimo, Umbria and Rome cit); the poets of the north (Italian
Switzerland to Liguria) are left to the converters of those areas. group = poet surname. clean=0 (literary verse).

--download fetches the PDFs, keeps only their text (pdftotext -layout) gzipped in raw/, and deletes them.
"""
import gzip, os, re, subprocess, sys, tempfile, time, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "bonaffini-centro")
BASE = "https://userhome.brooklyn.cuny.edu/bonaffini/DP/"
BOOKS = ["central", "viaterra"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
# poet (as in the headings of the books) -> code, from the town given in the poet's note
POETS = {"RENZO PEZZANI": "eml",                # Parma
         "CESARE ZAVATTINI": "eml",             # Luzzara (Reggio Emilia)
         "TONINO GUERRA": "eml",                # Santarcangelo di Romagna
         "TOLMINO BALDASSARRI": "eml",          # Castiglione di Cervia
         "RAFFAELLO BALDINI": "eml",            # Santarcangelo di Romagna
         "EMILIO RENTOCCHINI": "eml",           # Sassuolo (Modena)
         "GIOVANNI NADIANI": "eml",             # Cotignola, Faenza
         "NEVIO SPADONI": "eml",                # Ravenna (Via terra)
         "ODOARDO GIANSANTI (A.K.A. PASQUALON)": "eml",   # Pesaro
         "GIULIO GRIMALDI": "eml",              # Fano
         "GABRIELE GHIANDONI": "eml",           # Fano
         "FRANCO SCATAGLINI": "cit",            # Ancona
         "LEONARDO MANCINO": "cit",             # Osimo
         "GAIO FRATINI": "cit",                 # Città del Pieve
         "FRANCA RONCHI FRANCARDI": "cit", "ANTONIO CARLO PONTI": "cit", "RENZO ZUCCHERINI": "cit",
         "FERRUCCIO RAMADORI": "cit", "ALESSANDRO PRUGNOLA": "cit",    # Umbria
         "MAURO MARÈ": "cit"}                   # Rome (Via terra)
REGIONS = {"ABRUZZO", "MOLISE", "APULIA", "PUGLIA", "CAMPANIA", "BASILICATA", "CALABRIA", "SICILY", "SICILIA",
           "SARDEGNA", "PIEDMONT", "LIGURIA", "LOMBARDIA", "LOMBARDY", "VENETO", "MARCHE", "THE MARCHES", "UMBRIA",
           "LAZIO", "TOSCANA", "EMILIA ROMAGNA", "EMILIA-ROMAGNA", "ITALIAN SWITZERLAND", "VALLE D’AOSTA",
           "TRENTINO-ALTO ADIGE", "FRIULI-VENEZIA GIULIA", "FRIULI- VENEZIA GIULIA", "BIBLIOGRAPHY"}

if "--download" in sys.argv:
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for b in BOOKS:
            pdf = os.path.join(tmp, b + ".pdf")
            with open(pdf, "wb") as f:
                f.write(urllib.request.urlopen(urllib.request.Request(BASE + b + ".pdf", headers=UA), timeout=600).read())
            subprocess.run(["pdftotext", "-layout", pdf, pdf + ".txt"], check=True)
            with open(pdf + ".txt", encoding="utf-8") as t, \
                    gzip.open(os.path.join(D, "raw", b + ".txt.gz"), "wt", encoding="utf-8") as g:
                g.write(t.read())
            time.sleep(1)

PAGE = re.compile(r"^\s*\d{1,4}\s*$")
NOTE = re.compile(r"^\s*\(\s*(?:da |from |Inedit|Unpublished|Traduzione|Trad\.|Translated|in )", re.I)
TRAD = re.compile(r"^\s*\(\s*(?:Traduzione|Trad\.|Versione)", re.I)
ENG_END = re.compile(r"^\s*\(\s*(?:Translated|Translation|Trans\.)", re.I)
WORD = re.compile(r"[^\W\d_]+", re.U)


def grams(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = " " + re.sub(r"[^a-z ]", "", s) + " "
    return {s[k:k + 3] for k in range(len(s) - 2)}


def sim(a, b):
    ga, gb = grams(a), grams(b)
    return 2 * len(ga & gb) / (len(ga) + len(gb) or 1)


def align(xs, ys, pen=0.2):
    n, m = len(xs), len(ys)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    for a in range(n + 1):
        for b in range(m + 1):
            if a == b == 0:
                continue
            best = (-1e9, None)
            if a and b:
                best = max(best, (S[a - 1][b - 1] + sim(xs[a - 1], ys[b - 1]) - pen, "d"))
            if a:
                best = max(best, (S[a - 1][b], "a"))
            if b:
                best = max(best, (S[a][b - 1], "b"))
            S[a][b], B[a][b] = best
    out, a, b = [], n, m
    while a or b:
        t = B[a][b]
        if t == "d":
            out.append((xs[a - 1], ys[b - 1]))
            a, b = a - 1, b - 1
        elif t == "a":
            a -= 1
        else:
            b -= 1
    return out[::-1]


def good(d, i):
    nd, ni = len(WORD.findall(d)), len(WORD.findall(i))
    return sim(d, i) >= 0.3 and d.lower() != i.lower() and abs(nd - ni) <= 3 and 0.6 <= len(d) / len(i) <= 1.6


def clean(l):
    return " ".join(l.replace("’", "'").replace("‘", "'").split())


def poems(lines):
    """(poet, dialect lines, Italian segments, English lines) for each poem with a "(Traduzione" line."""
    poet = None
    k = 0
    while k < len(lines):
        s = lines[k].strip()
        if s in REGIONS and lines[k].startswith("        "):
            poet = None                               # a region heading (Via terra names the poets in mixed case)
        if s.upper() in POETS and lines[k].startswith("        "):
            poet = s.upper()
        elif s in POETS or (s.isupper() and len(s.split()) >= 2 and len(s) < 40 and not re.search(r"\d", s)
                          and lines[k].startswith("   ")):
            poet = s
        if not re.search(r"\s/{1,2}(?:\s|$)", lines[k]) or NOTE.match(lines[k]):
            k += 1
            continue
        if k and lines[k - 1].strip() and not NOTE.match(lines[k - 1]) and " ─ " in lines[k - 1]:
            k -= 1                                    # "Title ─ first words" on the line before
        j, end = k - 1, k                             # the Italian paragraph: to "(Traduzione" or a gap
        while end < len(lines):
            if TRAD.match(lines[end]):
                break
            if not lines[end].strip():
                nxt = end
                while nxt < len(lines) and not lines[nxt].strip():
                    nxt += 1
                if nxt < len(lines) and PAGE.match(lines[nxt]) and nxt + 1 < len(lines) \
                        and lines[nxt + 1].strip() and not lines[nxt + 1].startswith("        "):
                    end = nxt + 1                     # a page break inside the paragraph
                    continue
                break
            end += 1
        ita = " ".join(l.strip() for l in lines[j + 1:end] if l.strip() and not PAGE.match(l))
        ita = re.sub(r"(\w)- (\w)", r"\1\2", ita)
        m = re.match(r"^([^/]{1,80}?)\s+─\s+(.*)$", ita)  # "Title ─ text"
        if m:
            ita = m.group(2)
        ita = re.sub(r"^(?:[^/.]{1,60}\s\.|[A-ZÀ-Ý' ]{3,60}\.)\s+", "", ita)  # Via terra: "Title . text"
        ita = ita.replace("[...]", " ")
        segs = [clean(x) for x in re.split(r"\s*/{1,2}\s*", ita) if x.strip()]
        d = j                                         # dialect: back from the source note to the title
        while d >= 0 and (NOTE.match(lines[d]) or not lines[d].strip()):
            d -= 1
        dia = []
        while d >= 0:
            l = lines[d]
            if PAGE.match(l):
                d -= 1
                continue
            if not l.strip():
                if d >= 1 and lines[d - 1].strip() and not PAGE.match(lines[d - 1]) \
                        and len(lines[d - 1]) - len(lines[d - 1].lstrip()) < 8:
                    d -= 1                            # a blank line between stanzas
                    continue
                # blank before a title or a page number: look further only past the page number
                e = d - 1
                while e >= 0 and not lines[e].strip():
                    e -= 1
                if e >= 0 and PAGE.match(lines[e]):
                    d = e - 1
                    continue
                break
            if len(l) - len(l.lstrip()) >= 8:         # the centred title (or "*", "(cont.d)")
                break
            if not NOTE.match(l) and not re.match(r"^\s*\(?da [A-Z].*\d{4}\)?\s*$", l):
                dia.append(clean(l).rstrip("*").strip())
            d -= 1
        dia = [x for x in dia[::-1] if x.strip(" .[]…")]
        e = end + 1 if end < len(lines) and TRAD.match(lines[end]) else end
        eng = []                                      # English: from its title to "(Translated by"
        while e < len(lines) and (not lines[e].strip() or PAGE.match(lines[e]) or NOTE.match(lines[e])):
            e += 1
        if e < len(lines) and len(lines[e]) - len(lines[e].lstrip()) >= 8:
            e += 1
            while e < len(lines) and not ENG_END.match(lines[e]) and not TRAD.match(lines[e]) \
                    and len(eng) < 3 * len(dia) + 10:
                if lines[e].strip() and not PAGE.match(lines[e]):
                    if len(lines[e]) - len(lines[e].lstrip()) >= 8:
                        break                         # the next poem's title: no "(Translated by" line
                    if lines[e].strip(" .[]…"):
                        eng.append(clean(lines[e]))
                e += 1
            if e < len(lines) and TRAD.match(lines[e]):
                eng = []
        yield poet, dia, segs, eng
        k = end + 1


rows = []
for b in BOOKS:
    lines = gzip.open(os.path.join(D, "raw", b + ".txt.gz"), "rt", encoding="utf-8").read().replace("\f", "").split("\n")
    for poet, dia, segs, eng in poems(lines):
        if poet not in POETS or not dia or not segs or max(len(x) for x in segs) > 150:
            continue
        ws = [w.lower() for x in dia for w in WORD.findall(x)]
        if sum(w in ("the", "and", "of", "is", "his", "was") for w in ws) > 0.05 * len(ws):
            continue                                  # a note on the poet, not a poem
        lang, group = POETS[poet], "Giansanti" if "GIANSANTI" in poet else poet.split()[-1].title()
        if len(dia) == len(segs):
            pairs = [(x, y) for x, y in zip(dia, segs) if 0.4 <= len(x) / max(len(y), 1) <= 2.5]
        else:
            pairs = [(x, y) for x, y in align(dia, segs) if good(x, y) and sim(x, y) < 0.9]
        pairs = [(x, re.sub(r"^[^–—]{1,60}?\s*[–—]\s+", "", y) if not re.search("[–—]", x) else y) for x, y in pairs]
        rows += [(lang, x, "it", y, "", 0, group) for x, y in pairs]   # (a title "Title – " left before the line)
        # the English versions are not used: they are rhymed or run on, and even with as many lines
        # they often shift by half a line or a line against the dialect
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

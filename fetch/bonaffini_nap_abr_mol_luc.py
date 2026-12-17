"""Dialect poems of Campania, Abruzzo, Molise and Basilicata with the Italian version printed after each poem, from
the trilingual books of Luigi Bonaffini (Brooklyn College), whose PDFs are on his page: "Dialect Poetry of Southern
Italy" (Legas, 1997) and "Via terra" (Legas, 1999) for the poets of these four regions (the Apulian and Calabrian
ones are in comuni/bonaffini-puglia-calabria), "The Bread and the Rose" (Neapolitan poetry from the 16th century to
today, ed. A. Serrao and L. Bonaffini, Legas 2004), "Poesia dialettale del Molise" (ed. L. Bonaffini, G. Faralli,
S. Martelli, Isernia, Marinelli, 1993), Giose Rimanelli's "Moliseide", the selected poems of Eugenio Cirese,
and Giuseppe Jovine, Achille Serrao's "Cantalesia" and Mariano Bàino's "Ônne 'e terra".

    python fetch/bonaffini_nap_abr_mol_luc.py [<data>] [--download]

--download fetches the PDFs, keeps only their text (pdftotext -layout) gzipped in raw/ and deletes them; the
text of southern.pdf and viaterra.pdf is read from comuni/bonaffini-puglia-calabria/raw when it is there.

The text is cut into blocks at blank lines (page numbers dropped). The Italian version of a poem is a block whose
lines hold " / " between the verses ("Quella notte d'estate ─ Quella notte d'estate, tutta stelle... / E un ragazzo
sperduto / ..."), possibly with the title before " ─ ", " = " or ". "; its dialect is the run of verse blocks just
before it, back to the title (a line indented 8 or more), a note or an English block. The dialect verses and the
Italian segments are paired one to one when their numbers are equal and the verses look alike on letter trigrams
(mean similarity 0.25 or more), otherwise aligned in order on letter trigrams keeping only confident one-to-one links
(as in bonaffini_puglia_calabria.py, whose alignment code is repeated here); in "Poesia dialettale del Molise",
whose dialect lines the PDF often rewraps, an aligned link needs a similarity of 0.4 and lengths within a third.
Lines with "@" (a misread quotation mark of the critical essays) are left out. The English versions are left out
(rhymed or run on). The variety comes from the book or, in the two anthologies, from the region heading (CAMPANIA
nap, ABRUZZO abr, MOLISE mol, BASILICATA luc); group = book/poet or book/page. Literary verse: clean=0.
"""
import gzip, re, subprocess, sys, tempfile, time, unicodedata, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "comuni" / "bonaffini-nap-abr-mol-luc"
RAW = OUT / "raw"
SHARED = DATA / "comuni" / "bonaffini-puglia-calabria" / "raw"
BASE = "https://userhome.brooklyn.cuny.edu/bonaffini/DP/"
# book -> fixed variety, or None when it comes from the region headings
BOOKS = {"southern": None, "viaterra": None, "breadandrose": "nap", "cantalesia": "nap", "onneterra": "nap",
         "molise": "mol", "moliseide": "mol", "ciresepoems": "mol", "jovinepoems": "mol"}
REGIONS = {"CAMPANIA": "nap", "ABRUZZO": "abr", "MOLISE": "mol", "BASILICATA": "luc"}
OTHER = {"PIEDMONT", "LIGURIA", "LOMBARDIA", "VENETO", "EMILIA ROMAGNA", "MARCHE", "UMBRIA", "LATIUM", "LAZIO",
         "APULIA", "PUGLIA", "CALABRIA", "SICILY", "SICILIA", "SARDINIA", "SARDEGNA", "WORKS CITED",
         "NATIONAL ANTHOLOGIES", "TRANSLATORS", "DIALECTS", "ARIA DEI MATI"}
PAGE = re.compile(r"^\s*(?:\d{1,4}|[XVILC]{1,7})\s*$")
WORD = re.compile(r"[^\W\d_]+")
ENGLISH = {"the", "and", "of", "is", "his", "was", "with", "my", "you", "your", "that", "it", "in", "to", "he",
           "she", "on", "for", "like", "from", "are", "where", "when", "what", "who", "all", "into", "by"}
NOTE = re.compile(r"^\s*\(?\s*(?:da |from |Inedit|Unpublished|Traduzione|Trad\.|Tr\.|Translated|Translation|"
                  r"Versione|All texts|Italian transl)", re.I)


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for b in BOOKS:
            if (RAW / f"{b}.txt.gz").exists() or (SHARED / f"{b}.txt.gz").exists():
                continue
            pdf = Path(tmp) / f"{b}.pdf"
            pdf.write_bytes(urllib.request.urlopen(urllib.request.Request(BASE + b + ".pdf", headers=UA),
                                                   timeout=600).read())
            subprocess.run(["pdftotext", "-layout", str(pdf), str(pdf) + ".txt"], check=True)
            (RAW / f"{b}.txt.gz").write_bytes(gzip.compress(Path(str(pdf) + ".txt").read_bytes()))
            pdf.unlink()
            time.sleep(1)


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
    l = l.replace("’", "'").replace("‘", "'").replace("´", "'").replace("¬", "")
    l = re.sub(r"[═─_=]{3,}|=\s*$", " ", l)
    return " ".join(l.split()).strip(" *")


def english(text):
    ws = [w.lower() for w in WORD.findall(text)]
    return bool(ws) and sum(w in ENGLISH for w in ws) > 0.12 * len(ws)


def blocks(lines):
    """(first line number, lines) of the runs of non-blank lines; page numbers end a block."""
    cur, start = [], 0
    for k, l in enumerate(lines + [""]):
        if not l.strip() or PAGE.match(l):
            if cur:
                yield start, cur
            cur = []
            continue
        if not cur:
            start = k
        cur.append(l)


def slashed(block):
    return sum(bool(re.search(r"\S\s*/{1,2}\s*\S|/\s*$|^\s*/", l)) for l in block) >= 1 and \
        len(" ".join(block).split("/")) >= 3


def poems(lines, fixed):
    region, poet = None, None
    bl = list(blocks(lines))
    for n, (start, block) in enumerate(bl):
        for l in block:
            s = l.strip()
            if s in REGIONS and l.startswith("      "):
                region, poet = REGIONS[s], None
            elif s in OTHER and l.startswith("      "):
                region, poet = None, None
            elif re.fullmatch(r"[A-ZÀ-Ý][A-ZÀ-Ý'. ]{4,38}", s) and len(s.split()) >= 2 and l.startswith("      "):
                poet = s.title()
            elif re.fullmatch(r"[A-ZÀ-Ý][a-zà-ÿ]+(?: [A-ZÀ-Ý]['a-zà-ÿ]+){1,2}", s) and l.startswith(" " * 40):
                poet = s                                 # Via terra: the poet in mixed case, centred
        lang = fixed or region
        block = [l for l in block if not NOTE.match(l) and not re.match(r"^\s*\(?da [A-Z].*\d{4}\)?\s*$", l)]
        if not lang or not block or not slashed(block) or english(" ".join(block)):
            continue
        i = next(k for k, l in enumerate(block) if "/" in l or " ─ " in l)
        pre, block = block[:i], block[i:]          # verses printed right above the version, no blank line
        if pre and (min(len(x) - len(x.lstrip()) for x in pre) >= 8 or max(len(x.strip()) for x in pre) > 90):
            pre = []
        ita = " ".join(l.strip() for l in block)
        ita = re.sub(r"(\w)[-¬] (\w)", r"\1\2", ita).replace("¬", "")
        ita = re.sub(r"^[^/]{1,80}?\s+(?:─|=)\s+", "", ita)                       # "Title ─ text"
        ita = re.sub(r"^(?:[^/.]{1,60}\s\.|[A-ZÀ-Ý' ]{3,60}\.|[^/]{1,60}[IVX]+\.\))\s+", "", ita)
        ita = ita.replace("[...]", " ")
        segs = [clean(x) for x in re.split(r"\s*/{1,2}\s*", ita) if clean(x).strip(" .:…")]
        dia, m = [clean(x) for x in pre if not re.fullmatch(r"\s*\w?\)?\s*", x)], n - 1
        while m >= 0:
            b2 = [l for l in bl[m][1] if not NOTE.match(l) and not re.match(r"^\s*\(?da [A-Z].*\d{4}\)?\s*$", l)]
            m -= 1
            if not b2:
                if dia:
                    break
                continue                                 # a note between the poem and its version
            if slashed(b2) or english(" ".join(b2)):
                break
            if min(len(x) - len(x.lstrip()) for x in b2) >= 8 or max(len(x.strip()) for x in b2) > 90:
                break                                    # the title, or prose
            dia = [clean(x) for x in b2] + dia
        dia = [x for x in dia if x.strip(" .[]…") and not re.fullmatch(r"[IVX]+\.?|\d+", x)]
        if not dia or not segs or max(len(x) for x in segs) > 150:
            continue
        yield lang, poet, start, dia, segs


def rows():
    out = []
    for b, fixed in BOOKS.items():
        fn = RAW / f"{b}.txt.gz"
        if not fn.exists():
            fn = SHARED / f"{b}.txt.gz"
        lines = gzip.open(fn, "rt", encoding="utf-8").read().replace("\f", "\n").split("\n")
        for lang, poet, start, dia, segs in poems(lines, fixed):
            if len(dia) == len(segs) and sum(sim(x, y) for x, y in zip(dia, segs)) / len(dia) >= 0.25:
                pairs = [(x, y) for x, y in zip(dia, segs) if 0.4 <= len(x) / max(len(y), 1) <= 2.5]
            elif b == "molise":                           # its dialect lines are often rewrapped
                pairs = [(x, y) for x, y in align(dia, segs)
                         if good(x, y) and 0.4 <= sim(x, y) < 0.9 and 0.75 <= len(x) / len(y) <= 1.33]
            else:
                pairs = [(x, y) for x, y in align(dia, segs) if good(x, y) and sim(x, y) < 0.9]
            group = f"{b}/{poet}" if fixed is None and poet else f"{b}/{start}"
            pairs = [(x.strip(" ─)"), y.strip(" ─)")) for x, y in pairs]
            out += [(lang, x, "it", y, "", 0, group) for x, y in pairs if x.lower() != y.lower() and "@" not in x + y]
    return out


def main():
    if "--download" in sys.argv:
        download()
    OUT.mkdir(parents=True, exist_ok=True)
    counts = write(OUT, rows())
    print(sum(counts.values()), "pairs ->", OUT / "pairs.tsv")


if __name__ == "__main__":
    main()

"""Glosses of the footnotes of Vittorio Imbriani, XII conti pomiglianesi, con varianti avellinesi, montellesi,
bagnolesi, milanesi, toscane, leccesi, ecc. (Napoli, Detken e Rocholl, 1876): the words and phrases of the tales of
Pomigliano d'Arco (and of the Avellino, Montella and Bagnoli Irpino variants) that Imbriani translates in his notes
("'Mmieze 'a via, in mezzo alla strada.", "Scupà, spazzare, scopare.", "Fiuto, fuggito."), from the OCR of the two
Google scans on the Internet Archive.

    python fetch/imbriani_pomiglianesi.py <data> [--download]

A note opens with a note mark (the superscript numbers come out of the OCR as *, ^, ', •) at the start of a line
and runs to the next note, an empty line or a page number. The pages of the Milanese, Tuscan, Venetian, Lecce and
Novoli variants and of the long quotations (Straparola, Basile, Costo, Morosi ...) are skipped by page number (the
index of the book). Each sentence of a note of the form "Dialect, Italian." (the comma after the italic dialect is
often read ^ or \\) is a pair when the dialect side has at most 4 words, each word of 3 letters or more read at
least twice in the same scan, not all of them common Italian words, and the Italian side has at most 5 words, each
found 3 times in the Italian side of the other sources. Pairs read in either scan are kept, the one of the scan
with fewer OCR traces when both read it; DROP lists the pairs found wrong on reading. clean=0, group = page.
"""
import collections, gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
D = os.path.join(DATA, "napoletano", "imbriani-pomiglianesi")
IDS = ["xiiiedodicicont00imbrgoog", "xiicontipomigli00imbrgoog"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
# pages of the book (printed numbers) holding texts in other varieties or long quotations
SKIP = [(83, 109), (136, 187), (213, 217), (227, 231), (250, 264), (267, 272), (276, 276), (280, 287)]
DROP = {"Cafè", "Signure", "Fora M barcone", "JS cheste", "Ifo' nze", "Prejato da prejarsi", "Sse fC addunarene",
        "Jccossì", "Iscarieddo", "'Iscarieddo", "Scenco", "Minievano"}   # comments or OCR errors, found on reading

if "--download" in sys.argv:
    for i in IDS:
        raw = os.path.join(D, "raw", i + ".txt.gz")
        os.makedirs(os.path.dirname(raw), exist_ok=True)
        req = urllib.request.Request(f"https://archive.org/download/{i}/{i}_djvu.txt", headers=UA)
        gzip.open(raw, "wb").write(urllib.request.urlopen(req, timeout=120).read())

ITLEX = italian_lexicon(DATA, exclude=[D])
PAGE = re.compile(r"^[—–-]\s*([0-9IlO]{1,3})\s*[—–-]?$")
MARK = re.compile(r"^(?:\*{1,2}|\^|'|•|\"\*?|’)\s+(.*)")


def skipped(p):
    return any(a <= p <= b for a, b in SKIP)


def notes(text):
    """(page, note text) for every note of the pages kept."""
    out, cur, page = [], None, 0
    for ln in text.split("\n"):
        ln = " ".join(ln.split())
        m = PAGE.match(ln)
        if m:
            n = int(m.group(1).replace("I", "1").replace("l", "1").replace("O", "0"))
            if page < n <= page + 6:
                page = n
            if cur:
                out.append(cur)
            cur = None
            continue
        m = MARK.match(ln)
        if m:
            if cur:
                out.append(cur)
            cur = (page, m.group(1))
        elif cur is not None:
            if not ln or "Digitized" in ln:
                out.append(cur)
                cur = None
            else:
                cur = (cur[0], cur[1] + " " + ln)
    if cur:
        out.append(cur)
    return [(p, n) for p, n in out if p and not skipped(p)]


def nap_lexicon():
    """Word counts of the Neapolitan side of the other nap sources."""
    c = collections.Counter()
    base = os.path.join(DATA, "napoletano")
    for f in sorted(os.listdir(base)):
        path = os.path.join(base, f, "pairs.tsv")
        if f == os.path.basename(D) or not os.path.exists(path):
            continue
        for ln in open(path, encoding="utf-8"):
            c.update(w.lower() for w in WORD.findall(ln.split("\t")[1] if "\t" in ln else ""))
    return c


NAPLEX = nap_lexicon()


def known(w, book):
    """A dialect word read twice in the scan or used by the other Neapolitan sources."""
    return len(w) < 3 or book[w] >= 2 or NAPLEX[w] >= 2


def glosses(text):
    book = collections.Counter(w.lower() for w in WORD.findall(text))
    found = {}
    for page, n in notes(text):
        n = n.replace("’", "'").replace("^", ",").replace("\\", ",").lstrip(",*•\" ")
        # an italic word followed by a comma is often read with a final y or f: GliuommirOy gomitolo
        m = re.match(r"^([A-Z'][\w']*?)[OoaeiyY]?[yf] ([a-zàèéìòù])", n)
        if m and n.split()[0][:-1].lower() in NAPLEX and not ITLEX[n.split()[0].lower()]:
            n = n.split()[0][:-1] + ", " + n.split(" ", 1)[1]
        for s in re.split(r"(?<=[.;])\s+", n):
            s = re.sub(r"\s*\([^)]*\)", "", s.strip()).lstrip(",*•\" ")
            m = re.fullmatch(r"([A-ZÀ-Ý'][\w' ]{1,40}?)\s*,\s*([a-zàèéìòù][a-zàèéìòù' ]{1,50}?)[.;]", s)
            if not m:
                continue
            d, i = m.group(1).strip(), m.group(2).strip()
            dw, iw = [w.lower() for w in WORD.findall(d)], [w.lower() for w in WORD.findall(i)]
            if not dw or len(dw) > 4 or len(iw) > 5 or d in DROP:
                continue
            if any(ITLEX[w] < 3 for w in iw) or not all(known(w, book) for w in dw):
                continue
            if all(ITLEX[w] >= 20 for w in dw):        # an Italian sentence of the commentary
                continue
            found.setdefault(d.lower(), (d, i, page))
    return found


texts = []
for i in IDS:
    t = gzip.open(os.path.join(D, "raw", i + ".txt.gz"), "rt", encoding="utf-8", errors="replace").read()
    texts.append(re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", t))
merged = {}
for t in texts:
    for k, v in glosses(t).items():
        merged.setdefault(k, v)
rows = [("nap", d, "it", i, "", 0, f"p{p}") for d, i, p in sorted(merged.values(), key=lambda v: (v[2], v[0]))]
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

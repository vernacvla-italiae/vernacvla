"""Entries of Domenico Contursi, Dizionario domestico italo-napoletano, ossia esercitazioni pratiche di
lingua ordinate per categorie, 2nd ed. (Napoli, Marchese, 1868), a school nomenclature printed in two
columns, Italian on the left and Neapolitan on the right ("Dormir sodo", "Dormire a suonno chino";
"I peperoni acconci o in aceto", "Peparuoli all'acito"), from the OCR of the Getty scan on the Internet
Archive.

    python fetch/contursi_domestico.py <data> [--download]

The word coordinates of the OCR (_djvu.xml) give each line its column and its height on the page: a line
starting in the left third is Italian, one starting past 44% of the width is Neapolitan, and the
centred headings in between are dropped. An indented line continues the entry above it, and an
Italian entry is paired with the Neapolitan entry whose first line is at the same height (within 30
pixels, the lines are about 53 apart). A leading dash repeats the entry above it without its last
word ("Dormire bocconi", "- supino" = "Dormire supino"; "Carne tenera", "- tosta" = "Carne tosta"),
which is right for most of the series. Grammar tags ("v. ass.") and the notes after a full stop
("Gnuoccoli. Cibo de' Romani.") are removed. OCR errors are left in, clean=0, group = page.
"""
import gzip, html, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "contursi-domestico")
ID = "dizionariodomest00contiala"
RAW = os.path.join(D, "raw", ID + "_djvu.xml.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.xml", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=300).read())

XMLWORD = re.compile(r'coords="(\d+),(\d+),(\d+),(\d+)[^>]*>([^<]*)<')
TAG = re.compile(r",?\s*\b(?:v\.\s*(?:ass|att|a|n|r|neut|intr|rifl)\.?|s\.\s*[mf]\.?|agg\.|avv\.)\s*$")


def lines(page):
    """(x0, top, text) of the lines of one page."""
    for l in re.findall(r"<LINE>(.*?)</LINE>", page, re.S):
        ws = XMLWORD.findall(l)
        if ws:
            text = html.unescape(" ".join(w[4].strip() for w in ws if w[4].strip()))
            yield min(int(w[0]) for w in ws), min(int(w[3]) for w in ws), text


def entries(col, width):
    """[top, text] of the entries of one column, joining the indented continuation lines."""
    if not col:
        return []
    xs = sorted(x for x, _, _ in col)
    margin = xs[len(xs) // 10]
    out = []
    for x, top, t in sorted(col, key=lambda c: c[1]):
        if out and x > margin + 0.025 * width:
            p = out[-1][1]
            out[-1][1] = p[:-1] + t if p.endswith("-") else p + " " + t
        else:
            out.append([top, t])
    return out


def clean(t):
    t = re.sub(r"\s+", " ", t.replace("^", "'").replace("’", "'")).strip(" ,;:")
    t = re.sub(r"\s+([,;])", r"\1", t)
    t = re.sub(r"(?<=\w)\.\s+[A-ZÀ-Ý].*$", "", t)          # "Gnuoccoli. Cibo de' Romani."
    t = re.sub(r",?\s+ec\.?$", "", TAG.sub("", t)).strip(" ,;:.")
    return t


def expand(entries):
    """Replace the leading dash with the last full entry minus its last word."""
    base = None
    for top, t in entries:
        t = clean(t)
        m = re.match(r"^[—\-–~*]+\s*(.*)", t)
        if m:
            if base is None or not m[1]:
                yield top, None
                continue
            yield top, base + " " + m[1]
        else:
            w = t.split()
            base = " ".join(w[:-1]) if len(w) > 1 else t
            yield top, t


def ok(t):
    if t is None or len(t) < 3 or re.search(r"[\d§/\\|<>{}\[\]#@=+_—]", t):
        return False
    letters = sum(c.isalpha() for c in t)
    return letters >= 0.75 * len(t.replace(" ", "")) and not re.search(r"[a-zà-ÿ][A-Z]", t)


# Italian function words that the Neapolitan of the book does not use (it writes lo, li, de, co, pe, na)
IT_ONLY = set("il gli del della dello dei degli delle al alla allo ai agli nel nella nello per con un uno una "
              "che chi si serve quando dove ove sono suo sua cui quale fatto sul sulla sullo nei nelle ogni".split())


def italian(t, lex):
    """A right-column text that is an Italian explanation rather than Neapolitan (the right column holds
    both): an Italian function word, an Italian clitic infinitive ("Sparlarne, vituperarlo"), more than 5
    words, or fewer than half of the words of 3 letters or more unknown to the Italian side of the other
    sources (which also drops the words spelt as in Italian, "Vespa", "La vespa")."""
    ws = [w.lower() for w in WORD.findall(t)]
    if len(ws) > 5 or any(w in IT_ONLY for w in ws) or any(re.search(r"r(?:sene|selo|sela|seli|lo|la|li|le|gli|vi|visi|ne)$", w) for w in ws):
        return True
    long = [w for w in ws if len(w) >= 3]
    return not long or 2 * sum(lex[w] < 3 for w in long) < len(long)


def misread(t, lex, side):
    """OCR debris: a stray letter, or (Italian side) more than one word unknown to the other sources."""
    ws = WORD.findall(t)
    if any(len(w) == 1 and w.lower() not in "aeiolò" for w in ws):
        return True
    if side == "it":
        return sum(lex[w.lower()] < 2 for w in ws if len(w) >= 4) > (len(ws) >= 4)
    return False


LEX = italian_lexicon(os.path.dirname(os.path.dirname(D)), exclude=[D])
xml = gzip.open(RAW, "rt", encoding="utf-8").read()
rows = []
for n, page in enumerate(re.split(r"<OBJECT", xml)[1:]):
    width = int(re.search(r'width="(\d+)"', page)[1])
    L = list(lines(page))
    left = [l for l in L if l[0] < 0.30 * width]
    right = [l for l in L if l[0] >= 0.44 * width]
    if len(left) < 8 or len(right) < 8:                  # not a two-column page
        continue
    it = list(expand(entries(left, width)))
    nap = list(expand(entries(right, width)))
    for top, i in it:
        near = [(abs(t - top), x) for t, x in nap if abs(t - top) < 30]
        if not near:
            continue
        x = min(near)[1]
        if x and re.search(r"\bnap\.\s*\w", x):                # "Senza sapore, nap. sciapito"
            x = re.split(r"\bnap\.\s*", x)[-1].strip(" ,;.)")
        if x:                                              # "Gierro -, albero", "Cotugno; albero e frutto"
            x = re.sub(r"\s*[-;,]*\s*(?:-\s*,|;|,)\s*(?:albero|alb\.).*$", "", x).strip(" -,;")
        if i and re.search(r"(?:\s|\w)-$|\s(?:il|la|lo|i|gli|le|della|del|delle|degli|dei)$", i):
            continue                                       # the Italian lost its last word
        if ok(i) and ok(x) and x.lower() != i.lower() and not italian(x, LEX) \
                and not misread(i, LEX, "it") and not misread(x, LEX, "nap"):
            rows.append(("nap", x, "it", i, "", 0, f"contursi-p{n}"))

write(D, rows)

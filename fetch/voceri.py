"""Corsican voceri (funeral laments) with their facing French translation, from J.-B. F. Ortoli,
Les voceri de l'île de Corse (Paris, Leroux, 1887, public domain), scanned on the Internet Archive
-> corso/voceri-ortoli. (A. L. A. Fée, Voceri: chants populaires de la Corse, 1850, has the same
layout, but its OCR merges and misreads too many words, so it is not taken; add it to BOOKS as
"fee": ("vocerichantspop00fegoog", "voceri-fee") to try a better OCR.)

    python fetch/voceri.py <data> [--download]

The book prints the Corsican text on the left page and a literal French translation, line for
line, on the right one. The OCR word coordinates (djvu.xml) give the lines of each page; a page
judged Corsican followed by a page judged French is a spread. Its verse lines (page numbers,
running heads and titles in capitals dropped) are cut into stanzas at the wider vertical gaps; when
the two pages have the same stanzas with the same line counts the lines are paired one to one and
joined two by two (a couplet, so that a French line moved by one place stays in its pair), when a
stanza differs by one line (split or joined by the OCR) whole stanzas are paired. Spreads with
notes or with different stanza counts are left out.
The OCR misreads some accents and letters, so the pairs are not clean; group is the book and the
page (scan index) of the Corsican text.
"""
import gzip, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = args[0] if args else "data"
BOOKS = {"ortoli": ("lesvocerideliled00unse_0", "voceri-ortoli")}
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
FR = set("le les et je mon ma vous pas ne qui est du des au mes ton il elle sur pour dans que nous tu "
         "ta ses sa son leur avec comme sont".split())
CO = set("lu li di chi nun me' u cun so mi ti vo' bogliu una quandu quillu tuttu ùn è i e' ghié chì "
         "cume tù to' nu".split())


def raw(book):
    return os.path.join(DATA, "corso", BOOKS[book][1], "raw", BOOKS[book][0] + "_djvu.xml.gz")


if "--download" in sys.argv:
    for book, (ident, _) in BOOKS.items():
        os.makedirs(os.path.dirname(raw(book)), exist_ok=True)
        time.sleep(1)
        url = f"https://archive.org/download/{ident}/{ident}_djvu.xml"
        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()
        with open(raw(book), "wb") as f:
            f.write(gzip.compress(data))


def pages(path):
    root = ET.fromstring(gzip.open(path).read())
    for i, obj in enumerate(root.iter("OBJECT")):
        lines = []
        for ln in obj.iter("LINE"):
            words = [(w.text or "").strip() for w in ln.iter("WORD")]
            cs = [list(map(int, w.get("coords").split(","))) for w in ln.iter("WORD")]
            if cs:
                lines.append((" ".join(w for w in words if w), max(c[2] for c in cs) - min(c[0] for c in cs),
                              max(c[1] for c in cs)))
        yield i, int(obj.get("width")), lines


def lang(lines):
    ws = re.findall(r"[^\W\d_]+'?", " ".join(l[0] for l in lines).lower())
    f, c = sum(w in FR for w in ws), sum(w in CO for w in ws)
    return "fr" if f > 1.5 * c and f > 2 else "co" if c > f and c > 2 else "?"


def verse(lines, width):
    """The stanzas (lists of lines, split at the wider vertical gaps) of a page, or None when the page
    holds prose (notes, introduction)."""
    out = []
    for text, w, y in lines:
        t = text.strip()
        if not re.search(r"[a-zà-ÿ]{2}", t) or re.fullmatch(r"[\W\dIVXLC]*(?:VOCERI|CHANTS|NOTES?)?[\W\dIVXLC]*", t):
            continue                                  # page numbers, running heads, titles in capitals
        if re.search(r"(?i)chants popul|voceri,?\s*\d|^\d+\s|\s\d+\.?$|google", t):
            continue
        out.append((t, w, y))
    if not out:
        return None
    top = max(w for _, w, _ in out)                   # justified lines of the same width are prose
    if sum(w > 0.96 * top for _, w, _ in out) > 3 or any(t.endswith(("¬", "-")) for t, _, _ in out):
        return None
    if any(sum(len(x) == 1 for x in t.split()) > len(t.split()) / 2 for t, _, _ in out):
        return None                                   # letter-spaced lines the OCR cannot read
    if len(out) < 2:
        return [[t for t, _, _ in out]] if out else None
    gaps = sorted(b[2] - a[2] for a, b in zip(out, out[1:]))
    step = gaps[len(gaps) // 4]                       # the spacing of two lines of one stanza
    stanzas = [[out[0][0]]]
    for a, b in zip(out, out[1:]):
        if b[2] - a[2] > 1.45 * step:
            stanzas.append([])
        stanzas[-1].append(b[0])
    return stanzas


def fix(s, book):
    s = s.replace("’", "'").replace("‘", "'")
    if book == "fee":                                 # Fée's accents: "t6", "c6re" are tò, còre
        s = re.sub(r"(?<=[^\W\d_])6|6(?=[^\W\d_])", "ò", s)
    s = re.sub(r"\s+([,;:.!?])", r"\1", s)
    return re.sub(r"\s+", " ", s).strip(" ,;")


def bad(s):
    return re.search(r"[\d\\^*%$#@<>{}\[\]|~=+/_»«■•]|[a-zà-ÿ][A-ZÀ-Ý]", s) or len(re.findall(r"[^\W\d_]+", s)) < 2


for book in BOOKS:
    pg = list(pages(raw(book)))
    rows, kept = [], 0
    for (i, w, a), (j, w2, b) in zip(pg, pg[1:]):
        if lang(a) == "fr" or lang(b) != "fr":
            continue
        ca, fb = verse(a, w), verse(b, w2)
        if not ca or not fb or lang([(l,) for s in ca for l in s]) != "co":
            continue
        na, nb = [len(s) for s in ca], [len(s) for s in fb]
        if na == nb:                                  # same stanzas: couplets inside each
            chunks = [(s[k:k + 2], t[k:k + 2]) for s, t in zip(ca, fb) for k in range(0, len(s), 2)]
        elif len(ca) == len(fb) and all(abs(x - y) <= 1 for x, y in zip(na, nb)):
            chunks = list(zip(ca, fb))                # a line split or joined by the OCR: whole stanzas
        else:
            continue
        kept += 1
        for x, y in chunks:
            co, fr = fix(" ".join(x), book), fix(" ".join(y), book)
            if bad(co) or bad(fr) or not 1 / 2 <= len(co) / len(fr) <= 2:
                continue
            rows.append(("cos", co, "fr", fr, "", "0", f"{book}-p{i}"))
    out = os.path.join(DATA, "corso", BOOKS[book][1])
    seen = set()
    with open(os.path.join(out, "pairs.tsv"), "w", encoding="utf-8") as f:
        f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
        n = 0
        for r in rows:
            if r[1:4] not in seen:
                seen.add(r[1:4]); n += 1
                f.write("\t".join(r) + "\n")
    print(book, kept, "spreads,", n, "pairs ->", out)

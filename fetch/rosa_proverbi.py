"""Proverbs, phrases and idioms of Bergamo and Brescia with Italian translation from G. Rosa, Dialetti,
costumi e tradizioni delle provincie di Bergamo e di Brescia (3rd edition, Brescia, 1870; public domain,
Rosa died in 1897).

    python fetch/rosa_proverbi.py <data> [--download]

The chapter "Proverbii" (book pages 205-244) prints each proverb in two columns, the dialect on the
left and the Italian on the right, each item starting with an indented line at the same height on both
sides; the chapter "Frasi, idiotismi o modi speciali di dire" (pages 244-252) prints one phrase per
item across the page, "dialect - Italian", with the continuation lines indented. The converter reads the
word coordinates of the OCR of the Google scan on the Internet Archive (djvu.xml), splits each page at
the gutter, cuts each column into items at the indented lines, pairs the left and right items that
start at the same height, and drops Rosa's comments (in parentheses, or after "Ed i", "dicono"),
the origin labels ("berg.", "bres.") and the footnotes. All the pairs are lmo_east (Bergamasque and
Brescian, written in Rosa's spelling). Only the proverbs are written: the phrases mostly get an Italian
explanation rather than a translation, and a proverb whose dialect ends with a comma or has fewer than
half the words of the Italian is cut and dropped. The OCR damages about 2 proverbs in 5, so every
proverb kept was checked by hand against the page images of the scan: corrections.tsv, next to
pairs.tsv, maps the dialect side as the OCR reads it to the text and translation as printed (an empty
text drops the pair: an Italian dialect column, or an explanation instead of a translation).
clean=0, group = rosa-proverbi.
--download fetches the djvu.xml into raw/ (gzipped).
"""
import gzip, re, sys, pathlib, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "dialetticostumi00rosagoog"
D = data_dir() / "lombardo" / "rosa-proverbi"
RAW = D / "raw" / "rosa_djvu.xml.gz"
FIX = D / "corrections.tsv"                # hand corrections against the scan: ocr, text, ref
FIRST, PHRASES, LAST = 211, 247, 253     # leaves: proverbs from FIRST, phrases begin on PHRASES

if "--download" in sys.argv or not RAW.exists():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{IA}/{IA}_djvu.xml", headers=UA)
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=300).read()))


def load():
    pages = []
    for obj in ET.parse(gzip.open(RAW)).getroot().iter("OBJECT"):
        lines = []
        for ln in obj.iter("LINE"):
            ws = []
            for w in ln.iter("WORD"):
                x0, y1, x1, y0 = map(int, w.get("coords").split(",")[:4])
                if (w.text or "").strip():
                    ws.append((x0, x1, y0, y1, w.text.strip()))
            if ws:
                lines.append(ws)
        pages.append(lines)
    return pages


def gutter(lines, narrow=False):
    """x of the gutter: the centre of the longest strip, in the middle of the text block, crossed by
    the fewest words (only the headings and footnotes cross it); None if the page has one column."""
    words = [w for l in lines for w in l]
    lo, hi = min(w[0] for w in words), max(w[1] for w in words)
    if narrow:                                      # leave out the lines across the page
        lines = [l for l in lines if l[-1][1] - l[0][0] < 0.6 * (hi - lo)]
        words = [w for l in lines for w in l]
    if len(lines) < 8:
        return None
    cov = [0] * (hi - lo + 1)
    for w in words:
        for x in range(w[0] - lo, w[1] - lo + 1):
            cov[x] += 1
    a, b = int(0.3 * len(cov)), int(0.7 * len(cov))
    low = max(min(cov[a:b]) + 2, sorted(cov[a:b])[(b - a) // 2] // 5)
    best, run, start = (0, None), 0, 0
    for x in range(a, b):
        if cov[x] <= low:
            if run == 0:
                start = x
            run += 1
            if run > best[0]:
                best = (run, lo + start + run // 2)
        else:
            run = 0
    if best[0] >= 30:
        return best[1]
    return None if narrow else gutter(lines, True)


def join(lines):
    out = ""
    for t in lines:
        if out.endswith("-") and t[:1].islower():
            out = out[:-1] + t
        else:
            out = (out + " " + t).strip()
    return out


def items(col, out, leaf, hanging=False):
    """col: [(x0, y0, text)] of one column of a page, in reading order; appends to out the items
    [(leaf, y0), [lines]], an item starting at an indented line (or, with hanging=True, at a line on
    the margin); the lines at the top of a page before the first item continue the last item of out."""
    if not col:
        return
    xs = sorted(c[0] for c in col)
    margin = xs[len(xs) // 5]
    first = True
    for x0, y0, t in col:
        new = (x0 - margin > 50) != hanging
        if new:
            out.append([(leaf, y0), [t]])
        elif first and out and out[-1][0][0] == leaf - 1:
            out[-1][1].append(t)
        elif not first:
            out[-1][1].append(t)
        first = first and not new


LABEL = r"(?:berg|bres|bresc|ber|tos|B\.\s*B|R\.\s*di\s*S|ital)\.?"


def clean_dial(s):
    s = re.sub(r"^[\W\d_]+(?=\w|')", "", s.replace("•", "").replace("*", "")).strip()
    s = re.sub(r"[,.;]?\s*(?:\b" + LABEL + r"\s*)+$", ".", s).strip()
    s = re.sub(r",\s*" + LABEL + r"\s*(?=-|$)", "", s)
    return s.strip(" -")


def clean_it(s):
    s = re.sub(r"^\W*(?:" + LABEL + r"\s*)+", "", s)
    s = re.split(r"\(|\{|\bEd? i \w|\bdicono\b|\bonde\b|\bcome\b", s)[0]
    return s.strip(" .,;:-") + ("." if s.strip().endswith(".") else "")


BAD = re.compile(r"[\d■|<>^_«»\\/{}\[\]@#%&=+]")


def good(d, i):
    if BAD.search(d + i) or re.search(r"[():]", d) or " onde " in d or len(d.split()) < 2 or len(i.split()) < 1:
        return False
    if len(d.split()) > 22 or len(i.split()) > 26 or re.search(r"proverb", d + i, re.I):
        return False                                # an item run on into the prose of the chapter
    return sum(c.isalpha() for c in i) >= 4


pages = load()
L, R, W = [], [], []
for leaf in range(FIRST, LAST + 1):
    lines = [l for l in pages[leaf] if l[0][2] > 600 or sum(c.isalpha() for w in l for c in w[4]) > 6]
    g = gutter(lines) if leaf <= PHRASES else None
    left, right, wide, phr = [], [], [], leaf > PHRASES
    for l in lines:
        y0 = min(w[2] for w in l)
        text = " ".join(w[4] for w in l)
        if leaf == PHRASES and re.search(r"Frasi.*idiotismi", text):
            phr = True
            continue
        if phr:
            wide.append((l[0][0], y0, text))
            continue
        if g is None:
            continue
        if any(w[0] < g < w[1] for w in l):
            if re.match(r"\W{0,2}\(\W?[\d*•■]", text):
                break                               # the footnotes
            continue                                # a heading across the page
        lw = [w for w in l if (w[0] + w[1]) / 2 < g]
        rw = [w for w in l if (w[0] + w[1]) / 2 >= g]
        if lw:
            left.append((lw[0][0], min(w[2] for w in lw), " ".join(w[4] for w in lw)))
        if rw:
            right.append((rw[0][0], min(w[2] for w in rw), " ".join(w[4] for w in rw)))
    items(left, L, leaf)
    items(right, R, leaf)
    items(wide, W, leaf, hanging=True)

fix = {}
for ln in FIX.read_text(encoding="utf-8").splitlines()[1:]:
    ocr, text, ref = ln.split("\t")
    fix[ocr] = (text, ref)
rows = []
for (leaf, y), ts in L:
    cand = [t for (lf, yy), t in R if lf == leaf and abs(yy - y) < 45]
    if len(cand) != 1:
        continue
    d, i = clean_dial(join(ts)), clean_it(join(cand[0]))
    if d.endswith(",") or len(d.split()) < len(i.split()) / 2:
        continue                                    # an item cut on the dialect side
    if good(d, i) and 0.6 <= len(i.split()) / len(d.split()) <= 1.8:
        d, i = fix.get(d, (d, i))
        if d:
            rows.append(("lmo_east", d, "it", i, "", 0, "rosa-proverbi"))
D.mkdir(parents=True, exist_ok=True)
print(sum(write(D, rows).values()), "pairs ->", D / "pairs.tsv")

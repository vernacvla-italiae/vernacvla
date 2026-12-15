"""Dialoghi piacevoli in dialetto vernacolo triestino colla versione italiana of Giuseppe Mainati
(Trieste, 1828): dialogues in Tergestine, the extinct Friulian-type Romance speech of old Trieste,
with the Italian version in the facing column, from the OCR (djvu.xml, with word coordinates) of
the Google scan on the Internet Archive.

    python fetch/mainati.py <data> [--download]

Each page has the Tergestine column on the left and the Italian one on the right, and each turn of
the dialogue starts on the same line in both, with the speaker's name out in the margin ("Ja. Dola
la jera prima?" / "Già. E prima di quel tempo dov'era?"). A paragraph starts at a line that begins
at the margin of its column; the paragraphs of the two columns that start at the same height are
paired, and a paragraph that runs over to the next page takes the lines at the top of that page.
Only turns that open with a speaker's name in both columns are kept (the
letters of the bishops of Trieste printed at the end of the book are left out). Speaker names, running heads, page numbers and the Google stamp are dropped. The OCR has errors
and the Italian is a free version, so the pairs are not clean; group is the page of the first line.
"""
import gzip, html, json, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "bub_gb_XnJR7ndp73oC"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "friulano" / "mainati-tergestino"
RAW = D / "raw" / (ID + "_djvu.xml.gz")

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.xml"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA)).read()))

WORD = re.compile(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>([^<]*)</WORD>')
TAG = re.compile(r"^(?:[A-ZÀ-Ý][\w]{0,8}|[MS])[.,]?(?:\s*[.'’r]+)?(?:\s+[A-ZÀ-Ý][\w]{0,4})?\.\s+")
JUNK = re.compile(r"Digitized|Google|DIALOGO|^[\W\d]*$")


def columns(page):
    """[(column, y, starts_paragraph, text)] of the lines of a page."""
    W = int(re.search(r'width="(\d+)"', page).group(1))
    out = []
    for line in re.findall(r"(?s)<LINE>(.*?)</LINE>", page):
        ws = [(int(x0), int(y1), html.unescape(w)) for x0, y1, x1, y0, w in WORD.findall(line)]
        for col in (0, 1):
            cw = [w for w in ws if (w[0] >= W * 0.49) == bool(col)]
            if cw:
                out.append([col, cw[0][1], cw[0][0], " ".join(w[2] for w in cw)])
    res = []
    for col in (0, 1):
        ls = [l for l in out if l[0] == col and not JUNK.search(l[3])]
        if not ls:
            continue
        margin = min(l[2] for l in ls)
        res += [(col, y, x < margin + 30, t) for _, y, x, t in ls]
    return res


def tidy(s):
    s = s.replace("’", "'")
    s = re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", s)
    s = TAG.sub("", s + " ", count=1)
    s = re.sub(r"\s+([,.;:?!])", r"\1", " ".join(s.split()))
    return s.strip()


xml = gzip.open(RAW, "rt", encoding="utf-8").read()
pages = re.findall(r"(?s)<OBJECT.*?</OBJECT>", xml)
paras = {0: [], 1: []}          # per column: [page, y, [texts]]
for pn, page in enumerate(pages):
    for col, y, start, text in sorted(columns(page), key=lambda l: (l[0], l[1])):
        if start or not paras[col]:
            paras[col].append([pn, y, [text]])
        else:
            paras[col][-1][2].append(text)
right = {(p, y // 1): t for p, y, t in paras[1]}
rows = []
for p, y, t in paras[0]:
    match = [k for k in right if k[0] == p and abs(k[1] - y) < 30]
    if len(match) != 1:
        continue
    ra, rb = " ".join(t).replace("’", "'"), " ".join(right[match[0]]).replace("’", "'")
    if not (TAG.match(ra + " ") and TAG.match(rb + " ")):    # only turns of the dialogues
        continue
    a, b = tidy(ra), tidy(rb)
    if len(a.split()) < 2 or len(b.split()) < 2:
        continue
    rows.append(("fur", a, "it", b, "", 0, f"p{p}"))
write(D, rows)

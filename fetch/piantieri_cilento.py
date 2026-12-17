"""The dialogue between a master and his servant of Zuccagni-Orlandini's Raccolta di dialetti italiani (Firenze,
1864) translated into the dialect of the Cilento coast (province of Salerno) by Federico Piantieri, Del Cilento e
del suo dialetto: lettera ad Ernesto Palumbo (1870), Italian and Cilentan in facing columns ("Hai tu eseguite
tutte le commissioni che ti ho date?", "Ai fatto tutto chero che t'aggio comannato?"), from the OCR of the
Google scan on the Internet Archive.

    python fetch/piantieri_cilento.py <data> [--download]

The word coordinates of the OCR (_djvu.xml) split each page at the gutter between its two columns, the least
covered x between the column starts (the last page is read across the columns as one line, so the split is
made word by word); the left column is the Italian,
the right the Cilentan. Each column is read across the pages and cut into speeches at the speaker labels
(Padrone, Servitore, OCR-damaged as "Patir.", "Seri'.", "&ri'."), and the n-th speech of one column is paired
with the n-th of the other as long as the two speakers agree; the speeches of the last page, whose lines the OCR
reads across the two columns, are left out.
OCR errors are many and left in; clean=0, group = speech number.
"""
import gzip, html, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "piantieri-cilento")
ID = "bub_gb_hZThX57zpscC"
RAW = os.path.join(D, "raw", ID + "_djvu.xml.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.xml", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=300).read())

XMLWORD = re.compile(r'coords="(\d+),(\d+),(\d+),(\d+)[^>]*>([^<]*)<')
LABEL = re.compile(r"^\W{0,2}(P[a-zA-Z'’]{2,7}|S[a-zA-Z'’]{2,8}|Ner[a-z]?['’]?|&[a-zA-Z]{1,3}['’]?)\s*[.,]\s+(?=\S)")
NOISE = re.compile(r"^\W*[—-]\s*\w{1,3}\s*[—-]\W*$|^Digitized|^\W*$")


def columns(page):
    """(left lines, right lines) of a two-column page."""
    width = int(re.search(r'width="(\d+)"', page)[1])
    lines = [[(int(w[0]), int(w[2]), html.unescape(w[4]).strip()) for w in XMLWORD.findall(l) if w[4].strip()]
             for l in re.findall(r"<LINE>(.*?)</LINE>", page, re.S)]
    lines = [l for l in lines if l]
    starts = sorted(l[0][0] for l in lines)
    if not starts:
        return [], []
    lo, hi = starts[len(starts) // 10], starts[-max(1, len(starts) // 10)]
    if hi - lo < 0.15 * width:                         # one column only
        return [], []
    cover = [0] * (width + 1)                          # the gutter: the least covered x between the columns
    for l in lines:
        for x0, x1, _ in l:
            for x in range(x0, min(x1, width) + 1):
                cover[x] += 1
    span = range(int(lo + 0.08 * width), int(hi + 0.01 * width))
    cut = min(span, key=lambda x: (cover[x], -x))
    left, right = [], []
    for l in lines:
        a = " ".join(t for x, _, t in l if x < cut)
        b = " ".join(t for x, _, t in l if x >= cut)
        if a and not NOISE.match(a):
            left.append(a)
        if b and not NOISE.match(b):
            right.append(b)
    return left, right


def speeches(lines):
    """[speaker initial, text, last page] of one column, from the first label on; lines are (page, text)."""
    out = []
    for n, l in lines:
        m = LABEL.match(l)
        if m:
            out.append([m[1][0].replace("N", "S").replace("&", "S"), l[m.end():], n])
        elif out:
            t = out[-1][1]
            out[-1][1] = t[:-1] + l if re.search(r"\w-$", t) else t + " " + l
            out[-1][2] = n
    for o in out:
        o[1] = re.sub(r"(?<=\w)—\s*\w{1,3}\s*(?:—\s*)?\W?", "", o[1])  # running page numbers ("— 12 —"),
        o[1] = re.sub(r"\s[—-]\s*\w{1,3}\s*(?:[—-]\s)?", " ", o[1])   # also after a hyphenated word
    return out


xml = gzip.open(RAW, "rt", encoding="utf-8").read()
L, R = [], []
started = False
pages = re.split(r"<OBJECT", xml)[1:]
for n, page in enumerate(pages):
    a, b = columns(page)
    if not started:
        if not any(re.match(r"\W*(Padrone|Patr)", x) for x in a + b):
            continue
        started = True
        a = a[next(i for i, x in enumerate(a) if re.match(r"\W*Padrone", x)):] if any(re.match(r"\W*Padrone", x) for x in a) else a
    L += [(n, x) for x in a]
    R += [(n, x) for x in b]
last = max(n for n, _ in L)
it, nap = speeches(L), speeches(R)
print(len(it), "Italian speeches,", len(nap), "Cilentan", file=sys.stderr)
rows = []
for k, ((si, ti, pi), (sn, tn, pn)) in enumerate(zip(it, nap)):
    if si != sn or max(pi, pn) == last:               # out of step from here on, or the last page
        break
    if re.search(r"\s(?:P[a-z]{2,5}|S[a-z]{2,6})['’]?\.\s", " " + ti + " " + tn) or not 0.5 <= len(tn) / len(ti) <= 2:
        continue                                       # two speeches run together (the last page)
    rows.append(("nap", tn, "it", ti, "", 0, f"piantieri-{k + 1}"))
write(D, rows)

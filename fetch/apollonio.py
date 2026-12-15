"""Examples of the Grammatica del dialetto ampezzano of Bruno Apollonio (Trento, Tridentum, 1930),
each Ampezzan sentence with the Italian printed beside it, from the OCR with word coordinates
(djvu.xml) of the PHAIDRA (University of Padova) scan on the Internet Archive.

    python fetch/apollonio.py <data> [--download]

The examples stand in two columns, Ampezzan on the left and Italian on the right ("Chera tosa r'é
bela." / "Quella ragazza è bella."), with the lines after the first indented. A line of the OCR
that crosses the middle of the page with no wide gap is prose and is dropped; the others are cut
at the widest gap into the two columns. An example starts at a line that begins with a capital,
and runs over the following lines of its column; the examples of the two columns that start at
the same height are paired. Word lists and paradigms (lowercase) are not kept, nor pairs whose right side has an
accent inside a word or many words ending in a consonant (Ampezzan, as in the tables of
singular and plural). The OCR has errors,
so the pairs are not clean; group is the page.
"""
import gzip, html, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "Grammatica-del-dialetto-ampezzano-Osservazioni-sulla-parlata-ampezzana-con-relati-PHAIDRA_o_78197"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "ladino" / "apollonio-ampezzano"
RAW = D / "raw" / "apollonio_djvu.xml.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.xml"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA)).read()))

WORD = re.compile(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*"[^>]*>([^<]*)</WORD>')


def lines(page):
    """[(column, y, text)] of a page, prose lines left out."""
    W = int(re.search(r'width="(\d+)"', page).group(1))
    mid, out = W * 0.465, []
    for line in re.findall(r"(?s)<LINE>(.*?)</LINE>", page):
        ws = sorted((int(x0), int(x1), int(y), html.unescape(w)) for x0, y, x1, _, w in WORD.findall(line))
        ws = [w for w in ws if w[3].strip()]
        if not ws:
            continue
        left = [w for w in ws if w[0] < mid]
        right = [w for w in ws if w[0] >= mid]
        if left and right:
            gap = right[0][0] - left[-1][1]
            if gap < W * 0.03:                          # prose across the page
                continue
        for col, part in ((0, left), (1, right)):
            if part:
                out.append((col, part[0][2], " ".join(w[3] for w in part)))
    return out


ITA_C = set("non per il con in un del al nel dal col sul gran bel buon quel ad ed od tal qual san".split())


def italian(s):
    """Few words ending in a consonant, as Italian has (Ampezzan has many)."""
    ws = [w.lower() for w in re.findall(r"[^\W\d_]+", s)]
    cons = [w for w in ws if w[-1] not in "aeiouàèéìòóù" and w not in ITA_C and len(w) > 1]
    return ws and len(cons) <= len(ws) * 0.2


def tidy(s):
    s = s.replace("’", "'").replace("‘", "'")
    s = re.sub(r"(\w)[-¬=]\s+(\w)", r"\1\2", s)
    return re.sub(r"\s+([,.;:?!])", r"\1", " ".join(s.split())).strip()


xml = gzip.open(RAW, "rt", encoding="utf-8").read()
rows = []
for pn, page in enumerate(re.findall(r"(?s)<OBJECT.*?</OBJECT>", xml)):
    ex = {0: [], 1: []}
    for col, y, text in sorted(lines(page), key=lambda l: (l[0], l[1])):
        if text[:1].isupper() or text[:1] in "'’" and text[1:2].isupper():
            ex[col].append([y, [text], y])
        elif ex[col] and y - ex[col][-1][2] < 130:     # the next line of the same example
            ex[col][-1][1].append(text)
            ex[col][-1][2] = y
    for y, t, _ in ex[0]:
        m = [u for u in ex[1] if abs(u[0] - y) < 45]
        if len(m) != 1:
            continue
        a, b = tidy(" ".join(t)), tidy(" ".join(m[0][1]))
        if len(a.split()) < 2 or len(b.split()) < 2 or re.search(r"\d|[§{}\[\]|■]|—", a + b):
            continue
        if re.search(r"[àèéìíòóùú](?=\w)", b) or not italian(b) or (a.split()[0] == b.split()[0] and len(a.split()) <= 3):
            continue                    # two Ampezzan columns (singular, plural), or two headings
        rows.append(("lld_misc", a, "it", b, "", 0, f"p{pn}"))
write(D, rows)

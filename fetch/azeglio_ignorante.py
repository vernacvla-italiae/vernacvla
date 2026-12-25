"""Words, sayings and proverbs of Emanuele d'Azeglio, Studi di un ignorante sul dialetto piemontese (Torino, 1886),
each with the Italian printed beside it, from the word coordinates of the OCR (djvu XML) of the scan on the
Internet Archive.

    python fetch/azeglio_ignorante.py <data> [--download]

The book is a series of tables: "Parole prette piemontesi" (Piedmontese word | Italian), "Modi di dire" and
"Proverbi piemontesi" (keyword | Piedmontese saying | Italian), Piedmontese words modified from Italian, words from
French (Piedmontese | French | Italian), obsolete words, names of fabrics and clothes, and words of old Piedmontese
texts. On each page the columns are found by clustering the left edges of the OCR lines; a row starts at a line of
the leftmost column and takes the lines of the other columns down to the next row (wrapped lines and words cut at
the end of a line are joined), after shifting each column by the vertical offset that best
puts its capitalised lines on the row starts (the scans are skewed). The Piedmontese side is the middle column of the sayings and proverbs and the
leftmost one elsewhere, the Italian side the rightmost one. Alternatives after "Oppure", sources in parentheses
(Sant'Albino, Zalli) and the explanation after " : " are dropped. The Italian of the words is often a definition
(the first table lists words "to which no Italian word corresponds") and that of the proverbs a free paraphrase:
clean=0, group = section:keyword.
"""
import gzip, html, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "piemontese", "azeglio-ignorante")
RAW = os.path.join(D, "raw")
ID = "AzeglioStudiIgnoranteDialettoPiemontese"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    with gzip.open(os.path.join(RAW, ID + "_djvu.xml.gz"), "wb") as f:
        f.write(urllib.request.urlopen(urllib.request.Request(
            f"https://archive.org/download/{ID}/{ID}_djvu.xml", headers=UA)).read())

# page ranges (0-based leaf numbers of the scan) -> (section, Piedmontese column: 0 leftmost, 1 middle)
SECTIONS = [(range(6, 46), "parole", 0), (range(46, 90), "modi", 1), (range(90, 125), "proverbi", 1),
            (range(125, 129), "italianismi", 0), (range(129, 134), "francesismi", 0),
            (range(141, 156), "antiquate", 0), (range(157, 178), "antico", 0)]
HEADER = re.compile(r"(?i)parole|modi\b|prove|piemontes|frances|italiano$|antiquat|stoffe|esempi|^\W*\d+\W*$")


def page_lines(p):
    out = []
    for line in re.findall(r"<LINE>(.*?)</LINE>", p, re.S):
        ws = re.findall(r'<WORD coords="(\d+),(\d+),(\d+),(\d+)[^"]*">([^<]*)</WORD>', line)
        if ws:
            text = html.unescape(" ".join(w[4] for w in ws)).strip()
            out.append((int(ws[0][0]), int(ws[0][1]), text))
    return out


def columns(lines):
    """Clusters of left edges (gap > 100 px), each with at least 3 lines: list of (x_min, x_max)."""
    xs = sorted(x for x, _, _ in lines)
    groups, cur = [], [xs[0]] if xs else []
    for x in xs[1:]:
        if x - cur[-1] > 100:
            groups.append(cur)
            cur = [x]
        else:
            cur.append(x)
    if cur:
        groups.append(cur)
    return [(g[0], g[-1]) for g in groups if len(g) >= 3]


def join(parts):
    s = ""
    for t in parts:
        s = s[:-1] + t if re.search(r"\w[-¬]$", s) else (s + " " + t).strip()
    return re.sub(r"\s+", " ", s)


def rows_of_page(p, pcol):
    lines = page_lines(p)
    top = min((y for _, y, _ in lines), default=0)
    lines = [l for l in lines if l[1] > top + 40 or not HEADER.search(l[2])]       # running head, page number
    lines = [l for l in lines if not (HEADER.search(l[2]) and len(l[2].split()) <= 3)]
    cols = columns(lines)
    if len(cols) < 2 or (pcol == 1 and len(cols) < 3):
        return
    colof = lambda x: min(range(len(cols)), key=lambda k: 0 if cols[k][0] <= x <= cols[k][1] else
                          min(abs(x - cols[k][0]), abs(x - cols[k][1])))
    by = [[] for _ in cols]
    for x, y, t in sorted(lines, key=lambda l: l[1]):
        by[colof(x)].append((y, t))
    anchors = [y for y, _ in by[0]]
    for c in range(1, len(cols)):                     # the scans are skewed: shift each column onto the anchors
        starts = [y for y, t in by[c] if t[:1].isupper()]
        if starts and anchors:
            d = min(range(-70, 71, 2), key=lambda d: sum(min(abs(y - d - a) for a in anchors) for y in starts))
            by[c] = [(y - d, t) for y, t in by[c]]
    for k, y0 in enumerate(anchors):
        y1 = anchors[k + 1] if k + 1 < len(anchors) else 10 ** 6
        cell = lambda c: join(t for y, t in by[c] if y0 - 20 <= y < y1 - 20)
        yield by[0][k][1], cell(pcol), cell(len(cols) - 1)


def clean_pms(s):
    s = re.split(r"\.?\s*Oppure\b|\s\(\d\)", s)[0]
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s)            # "(an)", "(fé sue)": construction hints at the end
    return s.strip(" .,;:")


def clean_ita(s):
    s = re.sub(r"\((?:[^)]*(?:Albino|Zalli|Id\.?|Ponza|Pipino)[^)]*)\)", "", s)
    s = re.split(r"\s:\s|\s;\s", s)[0] if re.search(r"\s:\s", s) else s
    return s.strip(" .,;:")


def rows():
    pages = re.findall(r"<OBJECT.*?</OBJECT>",
                       gzip.open(os.path.join(RAW, ID + "_djvu.xml.gz"), "rt", encoding="utf-8").read(), re.S)
    for pages_range, name, pcol in SECTIONS:
        for pn in pages_range:
            for key, pms, ita in rows_of_page(pages[pn], pcol):
                pms, ita = clean_pms(pms), clean_ita(ita)
                if not pms or not ita or re.search(r"[|■«»<>{}\[\]*+=~^@#$%&\\/]|\d", pms + ita):
                    continue
                if name not in ("modi", "proverbi") and len(pms.split()) > 6:
                    continue
                if len(ita.split()) > 40 or len(pms.split()) > 40:
                    continue
                yield "pms", pms, "it", ita[0].upper() + ita[1:], "", 0, "%s:%s" % (name, clean_pms(key).lower())


if __name__ == "__main__":
    print(write(D, rows()), "->", os.path.join(D, "pairs.tsv"))

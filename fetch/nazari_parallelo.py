"""Parallelo fra il dialetto bellunese rustico e la lingua italiana of Giulio Nazari (Belluno,
Tissi, 1873; IA dates the scan 1894): the example sentences and the verb tables, Bellunese beside
Italian, from the OCR with word coordinates (djvu.xml) of the scan on the Internet Archive.

    python fetch/nazari_parallelo.py <data> [--download]

The examples stand in two columns, the numbered Italian sentences on the left and the Bellunese on
the right, while the verb tables give the Bellunese form on the left. As in fetch/apollonio.py, an
OCR line that crosses the middle of the page with no gap is prose and is dropped, an example
starts at a line that begins with a capital (on the left, after a number, or
in a short line of a table) and runs over the next lines of its column, and the
examples of the two columns that start at the same height are paired. The Bellunese side is told
from the Italian by function words and endings (Bellunese drops final vowels); pairs where the
two sides do not differ clearly are left out. Only the grammar part (before page 70) is used, and pairs
of more than 30 words (prose) or with headings are left out. In the verb tables the tense label
that runs into the Italian ("Erano coloro? perfetto") and stray endings of the Bellunese (" o", a
lone word after the full stop) are removed, "Clic"/"Cho" is read as "Che", and a table line is
dropped when it holds two clauses or two persons (two lines merged) or when its person differs from
that of the Italian (the subjunctive of page 33 lost a line, so the rows below are shifted); an
example whose Italian ends in a preposition or an article (cut short) is dropped too. The OCR has
errors, so the pairs are not clean; group is the page.
"""
import gzip, html, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "NazariParalleloDialettoBellunese"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "veneto" / "nazari-bellunese"
RAW = D / "raw" / (ID + "_djvu.xml.gz")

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
            if gap < W * 0.012:                          # prose across the page
                continue
        for col, part in ((0, left), (1, right)):
            if part:
                out.append((col, part[0][2], " ".join(w[3] for w in part)))
    return out


ITA_C = set("non per il con in un del al nel dal col sul gran bel buon quel ad ed od tal qual san".split())


def tidy(s):
    s = s.replace("’", "'").replace("‘", "'")
    s = re.sub(r"(\w)[-¬=]\s+(\w)", r"\1\2", s)
    return re.sub(r"\s+([,.;:?!])", r"\1", " ".join(s.split())).strip()


ITA_W = set("il io egli ella coloro questo questi quello di della delle degli dei sono siamo ànno anno è ò "
            "non nulla niente con molto voi lui lei".split())
BEL_W = set("mi ti te el al i lori noi oi no gnent an na de dele dei l'è la ghe sto sta co".split()) - ITA_W


def belluneseness(s):
    """Bellunese minus Italian evidence: function words, and final vowels (Bellunese drops them)."""
    n = 0
    for w in re.findall(r"[^\W\d_]+'?", s.lower()):
        if w in ITA_W or re.search(r"(?:iamo|ete|ate|ono|ano|ero|are|ere|ire|ato|uto|ito)$", w):
            n -= 1
        elif w in BEL_W or (len(w) > 2 and w[-1] not in "aeiouàèéìòóù" and w not in ITA_C):
            n += 1
    return n


PERS_B = {"mi": 1, "ti": 2, "te": 2, "el": 3, "al": 3, "'l": 3, "lu": 3, "noi": 4, "oi": 5, "i": 6, "lori": 6}
PERS_I = {"io": 1, "tu": 2, "egli": 3, "ella": 3, "lui": 3, "noi": 4, "voi": 5, "coloro": 6, "essi": 6}


def persons(s, table):
    return [table[w] for w in re.findall(r"'?[^\W\d_]+", s.lower()) if w in table]


def fix(a, b):
    """Tidy a table line or an example (a Bellunese, b Italian); None when it is to be dropped."""
    a = re.sub(r"^(?:Clic|Clio|Cho)\b[;,]?", "Che", a)
    b = re.sub(r"^(?:Clic|Clio|Cho)\b[;,]?", "Che", b)
    b = re.sub(r"\s+(?:(?:im)?perfetto|presente|futuro|passato|ini per fello)$", "", b)
    a = re.sub(r"(?<=[.!?])\s+[^\s.]{1,6}\.?$|,?\s+o$", "", a)
    if re.search(r"\s(?:di|da|de|a|ad|al|il|la|lo|le|un|una|del|della|con|per|in|e|ed|o)$", b):
        return None
    if len(a.split()) <= 10 and not re.search(r"[.!]$", a):     # a line of a verb table
        pa, pb = persons(a, PERS_B), persons(b, PERS_I)
        if len(re.findall(r"\b(?:Che|Clic|Clio|Cho)\b", a)) > 1 or len(set(pa)) > 1 \
                or pa and pb and pa[0] != pb[0]:
            return None
    return a, b


xml = gzip.open(RAW, "rt", encoding="utf-8").read()
rows = []
for pn, page in enumerate(re.findall(r"(?s)<OBJECT.*?</OBJECT>", xml)):
    ex = {0: [], 1: []}
    for col, y, text in sorted(lines(page), key=lambda l: (l[0], l[1])):
        num = col == 0 and re.match(r"\d{1,3}\s+(?=\S)", text)
        text = text[num.end():] if num else text               # numbered Italian sentences
        if (num or col == 1 or len(text.split()) <= 5) and (text[:1].isupper() or text[:1] in "'’" and text[1:2].isupper()):
            ex[col].append([y, [text], y])
        elif ex[col] and y - ex[col][-1][2] < 70:     # the next line of the same example
            ex[col][-1][1].append(text)
            ex[col][-1][2] = y
    for y, t, _ in ex[0]:
        m = [u for u in ex[1] if abs(u[0] - y) < 25]
        if len(m) != 1:
            continue
        b, a = tidy(" ".join(t)), tidy(" ".join(m[0][1]))   # Italian left, Bellunese right
        if pn >= 70:                    # the glossary, the names and the texts at the end are laid out otherwise
            break
        if not 2 <= len(a.split()) <= 30 or not 2 <= len(b.split()) <= 30 \
                or re.search(r"\d|[§{}\[\]|■^*]|—|\s-|-\s|\b[A-ZÀ-Ý]{3,}\b|\b(?:dialetto|lingua)\b", a + " " + b):
            continue
        if belluneseness(b) > belluneseness(a):   # the Bellunese column is the left one (verb tables)
            a, b = b, a
        if belluneseness(a) - belluneseness(b) < 2 or a.lower() == b.lower():
            continue                    # no sign of which side is Bellunese
        if fix(a, b):
            rows.append(("vec", *fix(a, b)[:1], "it", fix(a, b)[1], "", 0, f"p{pn}"))
write(D, rows)

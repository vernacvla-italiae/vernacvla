"""Entries of Vincenzo Bindoni, Vocabolarietto del dialetto trevigiano (Treviso, Zoppelli, 1884, public domain; the
author died in 1887), each Trevigiano word or phrase with the first Italian equivalent of its entry ("Bonaman" /
"Mancia", "Brincar" / "Ghermire", "— A un bòto" / "Al tocco"), from the ABBYY OCR of the scan on the Internet
Archive (identifier BindoniVocabolariettoDelDialettoTrevigiano).

    python fetch/bindoni_trevigiano.py <data> [--download]

--download fetches the _djvu.xml (one request) into raw/, gzipped. The book is printed in two columns, dialect on
the left and Italian on the right, and the plain OCR text loses their alignment, so the word coordinates of the
_djvu.xml are used: on each page a line belongs to the left column if it starts in the left 40% of the page, a
line that starts lowercase (or follows a line ending in a hyphen) continues the entry above, and a left entry is
paired with the right entry whose first line lies within 25 pixels of its own. Sub-entries "— <phrase>" are kept
with their phrase. On the dialect side the Italian notes after a full stop ("Caniòl. Strumento usato...") and the
alternative forms ("Altr. ...") and the Italian qualifiers ("nel senso di ...", "di scaffali") are cut, a phrase introduced by ".-" ("Bòro.-Noi ghe n'à un boro") replaces the
headword, and of a list "A, B" or "A o B" the first item is kept; on the Italian side the first equivalent
before a comma or full stop. Pairs with OCR debris (characters other than letters, spaces, apostrophes and
hyphens), the notes "— detto di ..." and the pages cut by the scan are dropped. Some headwords carry an Italian
qualifier ("Cao della matassa" / "Bandolo"), hence clean=0. group = page of the scan.
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "BindoniVocabolariettoDelDialettoTrevigiano"
D = data_dir() / "veneto" / "bindoni-trevigiano"
RAW = D / "raw" / f"{ID}_djvu.xml.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.xml"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))

WORDS = re.compile(r'coords="(\d+),(\d+),\d+,\d+[^"]*"[^>]*>([^<]*)<')
GOOD = re.compile(r"[A-Za-zÀ-ÿ’' -]+")


def column_entries(lines):
    ents = []
    for y, s in sorted(lines):
        if ents and (s[0].islower() or ents[-1][1].endswith(("¬", "-"))):
            prev = ents[-1][1]
            ents[-1][1] = prev[:-1] + s if prev.endswith(("¬", "-")) else prev + " " + s
        else:
            ents.append([y, s])
    return ents


def first_item(s):
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.split(r"[,;]|\s+o\s+(?=[A-ZÀ-Ý])", s)[0]
    return " ".join(s.split()).strip(" .-")


def dialect(s):
    sub = s.startswith(("—", "–"))
    s = s.lstrip("—– ").strip()
    if re.match(r"detto\b", s):
        return ""
    m = re.search(r"\.\s?-\s?(.+)", s)                   # "Bòro.-Noi ghe n'à un boro"
    if m and not sub:
        s = m.group(1)
    s = re.split(r"\.\s|\.$|\bAltr\b|\bAlt[ri]-|\bAllr\b|\bPiar\b|\bV\.", s)[0]
    s = re.split(r"\s(?:nel|nella|nei|cioè|detto|detta|quando|di|degli|delle|della)\s", s + " ")[0]   # Italian notes
    return first_item(s)


def italian(s):
    s = re.split(r"\.\s?-|\.\s|\.$|\bV\.", s)[0]
    return first_item(s)


rows = []
xml = gzip.open(RAW, "rt", encoding="utf-8").read()
for page, obj in enumerate(re.findall(r"<OBJECT.*?</OBJECT>", xml, re.S)):
    if page >= 100:                                      # the last page lost its left margin in the scan
        continue
    width = int(re.search(r'width="(\d+)"', obj).group(1))
    left, right = [], []
    for line in re.findall(r"<LINE>(.*?)</LINE>", obj, re.S):
        ws = WORDS.findall(line)
        if not ws:
            continue
        text = html.unescape(" ".join(w[2] for w in ws)).strip()
        if text:
            (left if int(ws[0][0]) < width * 0.4 else right).append((int(ws[0][1]), text))
    rights = column_entries(right)
    for y, s in column_entries(left):
        if not (s[0].isupper() or s[0] in "—–"):
            continue
        near = min(rights, key=lambda r: abs(r[0] - y), default=None)
        if not near or abs(near[0] - y) >= 25:
            continue
        vec, ita = dialect(s), italian(near[1])
        if not (GOOD.fullmatch(vec) and GOOD.fullmatch(ita)) or not ita[:1].isupper():
            continue
        vec = vec[0].lower() + vec[1:] if not vec[1:2].isupper() else vec
        ita = re.sub(r"\b(il|lo|la|i|gli|le|l’|l')( ?)([A-ZÀ-Ý])", lambda m: m.group(1) + m.group(2) + m.group(3).lower(),
                     ita[0].lower() + ita[1:] if not ita[1:2].isupper() else ita)
        rows.append(("vec", vec, "it", ita, "", 0, f"p{page}"))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

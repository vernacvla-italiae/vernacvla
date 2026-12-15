"""Phrases of the Vocabolario veneziano e padovano co' termini e modi corrispondenti toscani of
Gasparo Patriarchi (3rd edition, Padova, Tipografia del Seminario, 1821), from the OCR of the
University of Illinois scan on the Internet Archive.

    python fetch/patriarchi.py <data> [--download]

Each entry, word or phrase, opens a line and is followed by a period and its Tuscan equivalents
("Dar a rente. Dar rasente.", "Dar adosso. Investire, dare addosso."); sub-phrases follow "§"
with a period or a comma ("§ Dar mala voce, Insultare, biasimare"). A line starts a new entry when
it begins with a capital and the line before ends with a period. The Tuscan side is cut at its
first period or semicolon, the sources quoted after it (Sal., Ber., Cr.) and remarks in
parentheses are dropped, only entries of two words or more
are kept, and entries whose Venetian side reads as Italian (alcuno, della, il, ...) or carries a
remark (sost., e simili), or whose Tuscan side is a cross reference (v.), are left out. The OCR has errors, so
the pairs are not clean; group is the first word of the entry.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "vocabolariovenez00patr"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "veneto" / "patriarchi"
RAW = D / "raw" / (ID + ".txt.gz")

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    time.sleep(1)
    RAW.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))

BAD = re.compile(r"[\d{}\[\]<>|■=*•♦\\/^~#%&@_«»\"]|\bV\.|\bec\b|\bcioè\b")
ITA = re.compile(r"(?i)\b(?:alcuno|alla|alle|della|delle|degli|dello|gli|il|uno|essere|vale|figurar|"
                 r"sost|simili|dicesi|detto|cioè)\b")    # an Italian gloss or a remark on the Venetian side
SRC = re.compile(r"(?:\s+[A-Z][a-z]{0,5}\.)+\s*$")       # quoted sources: Sal. Ber. Malm.


def lines():
    t = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read().replace("’", "'")
    t = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", t)
    ls = [" ".join(l.split()) for l in t.split("\n")]
    start = next(i for i, l in enumerate(ls) if l.startswith("A brasza colo") or l.startswith("A brazzo"))
    return [l for l in ls[start - 5:] if l]


def entries(ls):
    cur = []
    for l in ls:
        if cur and l[:1].isupper() and re.search(r"[.!?]\s*$", cur[-1]):
            yield " ".join(cur)
            cur = []
        cur.append(l)
    if cur:
        yield " ".join(cur)


def split(e):
    """(Venetian, Tuscan) of 'Venetian. Tuscan...' or 'Venetian, Tuscan' (after §)."""
    e = re.sub(r"\s+([.,;:?!])", r"\1", e)
    m = re.match(r"(.+?[^.\s]{2}[?!]?)\.\s+(.+)", e)
    if not m:
        return None
    ven, it = m.group(1), m.group(2)
    it = re.split(r"(?<=[^\s.]{3})[.;]\s|§|à\s(?=[A-Z])", it + " ")[0]
    it = SRC.sub("", it.strip(" .,;:"))
    return ven, it


rows = []
for e in entries(lines()):
    parts = [p.strip() for p in re.split(r"\s§\s*", e)]
    head = parts[0].split()[0].strip(".,") if parts[0] else ""
    for k, p in enumerate(parts):
        if k and not re.match(r"[^.]+\.\s", p) and "," in p:
            p = p.replace(",", ".", 1)                    # "§ Dar mala voce, Insultare"
        r = split(p)
        if not r:
            continue
        ven, it = (re.sub(r"\([^()]*\)", " ", s) for s in r)
        ven, it = " ".join(ven.split()).strip(" .,;:"), " ".join(it.split()).strip(" .,;:")
        if len(ven.split()) < 2 or not it or BAD.search(ven + " " + it) or "(" in ven + it or ")" in ven + it:
            continue
        if ven.isupper() or not ven[:1].isupper() or re.search(r"\w[^\w\s']\w|^[A-Z] ", ven) \
                or re.search(r"[a-zà-ù][A-Z]|\b[A-Z]{2,}\b", ven + " " + it):        # OCR garbage
            continue
        if ITA.search(ven) or re.match(r"(?i)v\.|vale\b|dicesi\b", it) or re.search(r"\bv\.", it):
            continue
        rows.append(("vec", ven, "it", it, "", 0, head))
write(D, rows)

"""Headwords of Carlo Azzi, Vocabolario domestico ferrarese-italiano (Ferrara, 1857; public domain), from the OCR
of two scans of the same edition on the Internet Archive -> emiliano/azzi-ferrarese (lang eml).

    python fetch/azzi_ferrarese.py [<data>] [--download]

Each article gives the Ferrarese headword, often a few Ferrarese words saying where it is used, and the Italian
equivalent with a capital letter before the full stop ("Biassón, chi biassa, Biascione.", "Benàssar d'una casa,
d'una pussion, Benessere.", "BiANCH (ov, cambrì, carta), Bianco - ..."); what follows " - " (derivatives and
Italian phrases) is not used. The pair kept is the headword, in lower case, with the first Italian equivalent
(the last chunk of the main part that opens with a capital, up to " o "). The two OCRs read the small capitals of
the headwords differently, so a pair is kept only when both scans give it, and the Italian must be known to the
Italian side of the other sources; an Italian with a capital inside is the rendering of a phrase ("dar di
Spalla") and is left out, as is a headword with k, w, x or y (a misread à). clean=0, group = azzi.
"""
import gzip, re, sys, pathlib, urllib.request, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon

IDS = ("vocabolariodome00azzigoog", "vocabolariodome01azzigoog")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "azzi-ferrarese"

WORD = re.compile(r"[^\W\d_]+")
HEADW = re.compile(r"^[A-Za-zÀ-ÿ']+$")
TWO = set("a e o è i il lo la le di da in su un ai al ad ed ne ci si".split())


def download():
    for i in IDS:
        raw = D / "raw" / f"{i}_djvu.txt.gz"
        if raw.exists():
            continue
        raw.parent.mkdir(parents=True, exist_ok=True)
        u = f"https://archive.org/download/{i}/{i}_djvu.txt"
        raw.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))
        time.sleep(1)


def articles(text):
    """Joins the lines (and the words hyphenated at the line end) and cuts at a line that opens with a capital
    after a line that ends with a full stop."""
    cur = []
    for l in text.splitlines():
        l = " ".join(l.split())
        if not l or re.fullmatch(r"\W*\d*\W*|[A-ZÀ-Ý\W]{1,20}", l):     # page numbers, running heads
            continue
        if cur and cur[-1].endswith(".") and re.match(r"[A-ZÀ-Ý]", l):
            yield " ".join(cur)
            cur = []
        if cur and re.search(r"\w[-¬]$", cur[-1]):
            cur[-1] = cur[-1][:-1] + l
        else:
            cur.append(l)
    if cur:
        yield " ".join(cur)


def pairs(text):
    out = set()
    for a in articles(text):
        main = a.split(" - ")[0].rstrip(" .")
        m = re.match(r"([A-Za-zÀ-ÿ']+)(?=[\s,(])", main)
        if not m or len(m[1]) < 3 or not HEADW.match(m[1]) or m[1].startswith("'"):
            continue
        head = m[1].lower()
        chunks = [c.strip() for c in re.split(r"[,.;]\s+", main[m.end():]) if c.strip()]
        it = next((c for c in reversed(chunks) if re.match(r"[A-ZÀ-Ý][a-zà-ù]", c)), None)
        if not it or "(" in it or ")" in it:
            continue
        it = re.split(r"\s+[oe]\s+(?=[A-ZÀ-Ý])|;|:", it)[0].strip()
        out.add((head, it[:1].lower() + it[1:]))
    return out


def keep(head, it, lex):
    iw = [w.lower() for w in WORD.findall(it)]
    if not 1 <= len(iw) <= 4 or re.search(r"[^\w\s']|\d|.[A-ZÀ-Ý]", it) or re.search(r"[kwxy]", head):
        return False
    if any(len(w) <= 2 and w not in TWO for w in iw) or any(lex[w] < 3 for w in iw if len(w) >= 3):
        return False
    return True


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    sets = [pairs(gzip.decompress((D / "raw" / f"{i}_djvu.txt.gz").read_bytes()).decode("utf-8", "replace"))
            for i in IDS]
    lex = italian_lexicon(DATA, exclude=[D])
    both = sorted(p for p in sets[0] & sets[1] if keep(*p, lex))
    write(D, [("eml", h, "it", it, "", 0, "azzi") for h, it in both])
    print(len(sets[0]), len(sets[1]), len(both), file=sys.stderr)

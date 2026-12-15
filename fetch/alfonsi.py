"""Phrases of Il dialetto corso nella parlata balanina of Tommaso Alfonsi (Livorno, Giusti, 1932; Alfonsi died in
1947, so the book is in the public domain), a Corsican (Balagna) to Italian dictionary with the French in brackets,
from the OCR of the scan on the Internet Archive.

    python fetch/alfonsi.py [<data>] [--download]

Most entries gloss a single word ("Arracumandà — a. raccomandare (recommander)"); the pairs kept are the Corsican
phrases inside the entries, written "Corsican phrase, Italian (French)" or "Corsican phrase: Italian."
("Stà in cuccuricù, stare in alto (être perché)", "Minà u pane: rimenar la pasta."). A candidate is kept only when
the Corsican side contains the headword (its first letters), starts with a capital, holds no Italian-only word
(il, gli, della, ...) and no comment ("si dice", "detto", "usato"), and the Italian side starts lowercase; when
the Corsican side is "phrase, Italian" the part after the comma is taken as the Italian. The single-word glosses,
the grammar in front and the list of French loans at the end are left out. The OCR has errors (accents, "U" for
the article "u", which is restored), so the pairs are not clean; group is the headword.
"""
import gzip, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

ID = "AlfonsiDialettoCorsoNellaParlataBalanina"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "corso" / "alfonsi"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))

# "phrase, Italian (French)" and "phrase: Italian."
P1 = re.compile(r"(?:^|(?<=[.;:—)}!?]\s))([^.;:—(){}!?]{4,90}?)(?:,|:|\.)\s+([^.;:—(){}]{3,90}?)\s*[({]")
P2 = re.compile(r"(?:^|(?<=[.;—)}!?]\s))([^.;:—(){}!?]{4,90}?):\s+([^.;:—(){}]{3,90}?)(?=\s*(?:[.;—]|$))")
ITA = re.compile(r"\s-\s|\b(?:il|gli|della|delle|dello|degli|che ha|dove|quando)\b")
COMMENT = re.compile(r"\b(?:si dice|dicono|detto|vale|usato|significa|in alcuni|anche|per es|cioè|dal|da|freq|"
                     r"modo di dire|voce|francese|italiano|latino)\b", re.I)


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha() and ord(c) < 128)


def entries(text):
    """The dictionary entries, from "A — articolo" to the list of French loans, each joined over its lines."""
    start = re.search(r"^A\s+—\s+articolo", text, re.M).start()
    text = text[start:].split("UNA  FILZA  DI  FRANCESISMI")[0]
    text = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text)          # words cut at the end of a line
    cur = None
    for p in re.split(r"\n\s*\n", text):
        p = " ".join(p.split())
        if re.match(r"^\W{0,2}[A-ZÀ-Ý][^\s—]{0,25}(?:\s+\S+){0,4}?\s+—", p):
            if cur:
                yield cur
            cur = p
        elif cur and not re.fullmatch(r"\W*\d*\W*|[A-Z]{1,3}", p):    # page numbers and running heads
            cur += " " + p
    if cur:
        yield cur


def pairs(text):
    for e in entries(text):
        head, _, body = e.partition(" — ")
        head = head.strip(" .*■•")
        stem = plain(re.split(r"[\s(]", head)[0])[:4]
        if len(stem) < 3:
            continue
        has = lambda x: stem in plain(x) or any(plain(w).startswith(stem[:3]) for w in x.split())
        body = re.sub(r"^(?:[a-z]{1,4}\.\s*)+", "", body)            # part of speech
        for P in (P1, P2):
            for m in P.finditer(body):
                c, i = m[1].strip(" ,*•■|"), m[2].strip(" ,*•■|")
                if not has(c) or len(c.split()) < 2:
                    continue
                if not i[:1].islower() or not (c[:1].isupper() or c[:1] in "’'"):
                    continue
                if ITA.search(c) or COMMENT.search(c) or COMMENT.search(i) or "*" in c + i:
                    continue
                c = re.sub(r"(?<=\S )U(?= )", "u", c)                  # the article u read as U
                if ", " in c:                                         # "phrase, Italian (French)"
                    a, b = c.split(", ", 1)
                    if b[:1].islower() and not has(b) and has(a):
                        c, i = a, b
                if re.search(r"[^\w\s’'!?,]|\d", c + i) or re.match(r"(?:specie|per )", i) or re.search(r"dett[oiae]\b", c):
                    continue
                yield c, i, head


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    write(D, (("cos", c, "it", i, "", 0, h) for c, i, h in pairs(text)))

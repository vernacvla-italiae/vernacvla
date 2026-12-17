"""I miràcul del Signurìn (G. Tonucci, C. Bertini, Quaderni del Consiglio regionale delle Marche 384, Ancona, 2023):
the miracle stories of the four Gospels translated into the dialect of Fano (the speech of the Porto), aligned by
verse with the Diodati 1885 and the KJV -> emiliano/fanese-miracul (lang eml, as fanese_passione.py, by the same
translators: Fanese is a Gallo-Italic dialect of the northern Marche).

    python fetch/fanese_miracul.py [<data>] [--download]

The text is read from the PDF of the Consiglio regionale (pdftotext -layout), with the page cleaning of
fanese_passione.py (footnotes and their indented run-ons dropped). Each story opens with a title line and a header
such as "Mt 8,1-4 (Mc 1,40-45; Lc 5,12-16)", whose first reference gives book, chapter and first verse; the verse
numbers then follow in sequence, glued to the first word ("2E èca") or after a full stop ("la gènt.24 È"), and only
the number expected next (or the first verse of the next span of a header such as "Mc 11,12-14.20-25") opens a
verse. The note calls glued to a word ("Galiléa1", "mont8") and the other numbers are removed. The header
"Gv 24,1-14" of the book is John 21,1-14 (the catch of fish at Tiberias) and is read so; the verses of Luke 22 that
emiliano/fanese-passione already has are left out, as is a verse much longer or shorter than the Diodati. The
translators follow the Italian CEI text, so the Diodati differs in wording; clean=0, group = book chapter:verse.
Run fetch/biondelli_figliol_prodigo.py --download first for the Bible files.
"""
import re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from fanese_passione import download_pdf, pdf_text, body, bible

URL = "https://www.consiglio.marche.it/informazione_e_comunicazione/pubblicazioni/quaderni/pdf/384.pdf"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "fanese-miracul"
RAW = D / "raw" / "quaderno-384.pdf.gz"
PASSION = DATA / "emiliano" / "fanese-passione" / "pairs.tsv"
BOOKS = {"Mt": "MAT", "Mc": "MAR", "Lc": "LUK", "Gv": "JOH"}
HEAD = re.compile(r"(Mt|Mc|Lc|Gv)[\s,]+(\d+),\s*([\d.\-– ]+?)\s*(\(.*\))?")


def spans(s):
    """'12-14.20-25' -> [(12, 14), (20, 25)]; an end before its start (a misprint) is open."""
    out = []
    for p in s.replace(" ", "").replace("–", "-").split("."):
        a, _, b = p.partition("-")
        if a.isdigit():
            a, b = int(a), int(b) if b.isdigit() else int(a)
            out.append((a, b if b >= a else a + 30))
    return out


def stories(text):
    """(book, chapter, spans, joined text) of each story."""
    cur, out = None, []
    for page in text.split("\f"):
        for l in body(page):
            s = l.strip()
            m = HEAD.fullmatch(s)
            if m:
                if cur and cur[3]:
                    cur[3].pop()                                   # the title line of the new story
                cur = [BOOKS[m[1]], int(m[2]), spans(m[3]), []]
                if cur[0] == "JOH" and cur[1] == 24:
                    cur[1] = 21
                out.append(cur)
            elif cur and s and not re.fullmatch(r"\d+|I miràcul .*|- ?\d+ ?-", s) and len(l) - len(l.lstrip()) < 10:
                cur[3].append(s)
    for book, chap, sp, ls in out:
        yield book, chap, sp, re.sub(r"(\w)[-­]\s+(\w)", r"\1\2", " ".join(ls))


def verses(book, chap, sp, t):
    t = t.replace("­", "")
    t = re.sub(r"(?<=[^\W\d_])\d+", "", t)                         # note calls glued to a word
    order = [v for a, b in sp for v in range(a, b + 1)]
    if not order:
        return
    i, num, cur = 0, None, []
    # a number not glued to a letter and followed by a letter, a quote or a space: a verse number if expected
    for tok in re.split(r"((?<![\w,])\d{1,3}(?=\s*[«\"“'’\w]))", t):
        if tok and tok.isdigit():
            x = int(tok)
            if num is None and x in order[:4]:                     # the first verse may be lost or misread
                num, cur, i = x, [], order.index(x)
                continue
            if num is not None and x in order[i + 1:i + 4]:
                j = order.index(x)
                if j == i + 1:                                     # after a gap the verse before may hold the lost one
                    yield book, chap, num, " ".join(" ".join(cur).split())
                i, num, cur = j, x, []
            continue                                               # a note call or a stray number: dropped
        if num is not None and tok:
            cur.append(tok)
    if num is not None:
        yield book, chap, num, " ".join(" ".join(cur).split())


def clean(s):
    """The verse without the note calls left after a quote or a stop ("lora» 2.", "pèg85    84,"); None if a
    number is still there (a verse number misread, as "7*")."""
    if re.search(r"\d\*", s):
        return None
    s = re.sub(r"(?<=[^\W\d_])\d+|\s*(?<![\w])\d{1,3}(?=[\s,.;:!?»”’]|$)", "", s)
    s = re.sub(r"(?<=[,.;:!?»”])\d+(?=\w)", " ", s)
    s = re.sub(r"\s+([,.;:!?»”])", r"\1", " ".join(s.split()))
    s = re.sub(r"^[\s.,;:]+", "", s).strip()
    return None if re.search(r"\d", s) else s


if __name__ == "__main__":
    if "--download" in sys.argv:
        download_pdf(URL, RAW)
    it, en = bible("ita1885"), bible("eng-kjv")
    done = set()
    if PASSION.exists():
        done = {l.split("\t")[6].strip() for l in PASSION.read_text(encoding="utf-8").splitlines()[1:]}
    rows, seen = [], set()
    for st in stories(pdf_text(RAW)):
        for book, c, v, s in verses(*st):
            g = f"{book} {c}:{v}"
            s = clean(s)
            ref = it.get((book, c, v))
            if g in done or g in seen or not ref or not s or not 0.5 <= len(s) / len(ref) <= 2:
                continue
            seen.add(g)
            rows += [("eml", s, "it", ref, "", 0, g), ("eml", s, "en", en[book, c, v], "", 0, g)]
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

"""The Condaghe di San Nicola di Trullas (registers of the Camaldolese priory of Trullas, near
Semestene, 12th-13th century, old Logudorese), each register entry with the facing Italian
translation of Paolo Merci, aligned within the entry by clauses, from the PDF with text of the
Ilisso edition (Bibliotheca sarda 62, Nuoro, 2001) that the Regione Sardegna published on
SardegnaCultura.

    python fetch/condaghe_trullas.py <data> [--download]

The edition prints the text on the left page and the translation on the right, entry facing entry,
each opened by its number and a short title ("61 De balle Gitilesu" / "61 Balle de Gitilesu").
The two halves of each PDF page are read apart, the entries are matched by number, and within an
entry the text and the translation are aligned by clauses with the length-based aligner of
_align.py, merged into chunks that end a sentence on both sides. Folio marks ("/16r/"), the
editor's angle brackets and note calls are removed, the numerals between dots (".ii.") are
written between raised dots ("·ii·") so that the aligner does not split there, the square brackets of the translator's
additions are kept as plain text; entries with a lacuna ("…") or in Latin are left out. Old
Sardinian, not the modern language: clean=0, group = trullas-<entry>.
"""
import gzip, os, re, subprocess, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write
from _align import align_chunks

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "condaghe-trullas")
RAW = os.path.join(D, "raw", "trullas.txt.gz")
NAME = "7_26_20060401174021.pdf"
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
PAGES = (28, 105)

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    cdx = urllib.request.Request(f"https://web.archive.org/cdx/search/cdx?url=sardegnacultura.it/documenti/"
                                 f"{NAME}&filter=statuscode:200&limit=1&fl=timestamp", headers={"User-Agent": UA})
    ts = urllib.request.urlopen(cdx, timeout=120).read().decode().split()[0]
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "t.pdf")
        req = urllib.request.Request(f"https://web.archive.org/web/{ts}id_/http://www.sardegnacultura.it/"
                                     f"documenti/{NAME}", headers={"User-Agent": UA})
        open(pdf, "wb").write(urllib.request.urlopen(req, timeout=300).read())
        with gzip.open(RAW, "wt", encoding="utf-8") as out:
            for p in range(PAGES[0], PAGES[1] + 1):
                for side, x in (("L", 0), ("R", 340)):
                    t = subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), "-x", str(x), "-y",
                                        "0", "-W", "341", "-H", "474", pdf, "-"], capture_output=True,
                                       text=True).stdout
                    out.write(f"@@PAGE {p} {side}\n{t}\n")

HEAD = re.compile(r"^\s*(\d{1,3})\s{3,}(\S.*)$")
WORD = re.compile(r"[^\W\d_]+")
LATIN = set("quod autem sunt vel eius nisi omnibus omnium ut sed atque quam hoc hec illud ipsi "
            "eorum suis ecclesie habeat sit esse enim nostri quia quis".split())


def entries(side):
    cur, out, s = None, {}, None
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        m = re.match(r"@@PAGE \d+ ([LR])", l)
        if m:
            s = m.group(1)
            continue
        if s != side:
            continue
        l = l.rstrip()
        if not l.strip() or l.strip().startswith("IL CONDAGHE DI SAN NICOLA") or re.fullmatch(r"\s*\d+\s*", l):
            continue
        h = HEAD.match(l)
        if h:
            cur = int(h.group(1))
            out.setdefault(cur, [])
            continue
        if cur is not None:
            out[cur].append(l.strip())
    res = {}
    for k, ls in out.items():
        text = ""
        for l in ls:
            if text.endswith("-") and l[:1].isalpha():
                text = text[:-1] + l
            else:
                text += " " + l
        res[k] = text.strip()
    return res


def tidy(s):
    s = re.sub(r"/\d+[rv]/", "", s)                         # folio marks
    s = re.sub(r"[<>]", "", s)                              # editor's additions
    s = re.sub(r"(?<=[^\W\d_\]\)])\d{1,3}(?=[\s,.;:]|$)", "", s)   # note calls
    s = re.sub(r"[\[\]]", "", s)
    s = re.sub(r"(?<!\w)\.([ivxlcdm]+)\.(?!\w)", r"·\1·", s)   # numerals ".ii." as in the manuscript
    return re.sub(r"\s+([,;:.])", r"\1", " ".join(s.split()))


def rows():
    left, right = entries("L"), entries("R")
    for k in sorted(left):
        a, b = left[k], right.get(k)
        if not b or "…" in a or "..." in a or "…" in b:
            continue
        ws = [w.lower() for w in WORD.findall(a)]
        if sum(w in LATIN for w in ws) >= 2:
            continue
        for sa, sb in align_chunks(tidy(a), tidy(b)):
            yield "srd", sa, "ita", sb, "", 0, f"trullas-{k}"


if __name__ == "__main__":
    os.makedirs(D, exist_ok=True)
    write(D, rows())

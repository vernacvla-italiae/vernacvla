"""La creazione nei dialetti marchigiani e non solo (M. Baleani ed., Quaderni del Consiglio regionale delle Marche 365,
Ancona, 2022): Genesis 1-4 in Italian (Bibbia di Gerusalemme) and in dialect versions -> comuni/baleani-creazione.

    python fetch/baleani_creazione.py [<data>] [--download]

The text is read from the PDF of the Consiglio regionale (pdftotext -layout, kept gzipped in raw/; see
fanese_passione.py for the certificate). Each version opens with the name of the dialect in capitals and an asterisk ("JESINO*"), whose note
at the foot of the page gives the source; page numbers, the notes and the headings ("Prim dé", "CAPIDOLO 1") are
dropped. Only the prose versions are taken, each with the Italian of the chapters it covers: Jesino (Gen 1, cit),
Borghigiano of Fidenza (Gen 1-2 and 3-4, eml), Maceratese (Gen 2, cit), Fanese (Gen 3, eml) and Anconetano (Gen 4,
cit); the versions in verse (Belli, Cingolano, Romano, the Fanese poem) paraphrase, and the Friulian one is the
Bible of Bellina, already in friulano/bibie. A version and its Italian are aligned by clauses with
_align.align_chunks, and a chunk is kept only when it starts at about the same place (within a tenth of the length)
in both texts and shares a fifth of its word skeletons with the Italian (baleani_miracoli.cognates). The versions
are free at times (the Jesino one retells), so clean=0; group = dialect / chapters.
"""
import gzip, re, subprocess, sys, tempfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import align_chunks
from fanese_passione import UA, marche_context
from baleani_miracoli import cognates

URL = "https://www.consiglio.marche.it/informazione_e_comunicazione/pubblicazioni/quaderni/pdf/365.pdf"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "baleani-creazione"
RAW = D / "raw" / "quaderno-365.txt.gz"   # the text only: the PDF (25 MB) is mostly pictures
HEAD = re.compile(r"^\s{6,}([A-ZÀ-Ý][A-ZÀ-Ý ]+?)(?:\s*\([^)]*\))?\*\s*$")
# (dialect heading, its occurrence) -> (lang, name, Italian chapters)
TAKE = {("JESINO", 0): ("cit", "Jesino", "1"), ("BORGHIGIANO", 0): ("eml", "Borghigiano", "1-2"),
        ("MACERATESE", 0): ("cit", "Maceratese", "2"), ("FANESE", 1): ("eml", "Fanese", "3"),
        ("BORGHIGIANO", 1): ("eml", "Borghigiano", "3-4"), ("ANCONETANO", 0): ("cit", "Anconetano", "4")}


def download():
    pdf = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), context=marche_context(), timeout=600).read()
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf)
        f.flush()
        text = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, check=True).stdout
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(text))


def sections(text):
    """[(heading, k-th occurrence of it, prose lines)] in the order of the book."""
    out, seen, cur, skip = [], {}, None, False
    for line in text.replace("\f", "\n").split("\n"):
        m = HEAD.match(line)
        if m and m[1].strip() in ("ITALIANO", "JESINO", "ROMANESCO ANTICO", "FANESE", "FRIULANO", "CINGOLANO",
                                  "MACERATESE", "ROMANO", "BORGHIGIANO", "ANCONETANO", "INDICI"):
            name = m[1].strip()
            cur = (name, seen.get(name, 0), [])
            seen[name] = seen.get(name, 0) + 1
            out.append(cur)
            skip = False
            continue
        if cur is None:
            continue
        s = line.strip()
        if re.fullmatch(r"–\s*\d+\s*–", s):       # the printed page number: the note of the page is over
            skip = False
            continue
        if s == "*":                               # the source note at the foot of the page
            skip = True
            continue
        if skip or not s or re.fullmatch(r"\d+", s):
            continue
        cur[2].append(line)
    return out


def chapters(lines):
    """Italian lines -> {chapter: text}, cut at the headings of the Bibbia di Gerusalemme."""
    cut = {"La prova della libertà. Il paradiso": "2", "La caduta": "3", "Caino e Abele": "4"}
    ch, out = None, {}
    for l in lines:
        s = l.strip()
        if s in cut:
            ch = cut[s]
            continue
        if ch is None:
            ch = "1" if s.startswith("Primo racconto") or not out else ch
            if s.startswith("Primo racconto"):
                continue
        out.setdefault(ch, []).append(l)
    return out


def prose(lines):
    """Lines of running text: headings (short lines with no final punctuation) dropped, hyphenation joined."""
    keep = [l.strip() for l in lines if len(l.strip()) >= 40 or re.search(r"[.!?»”\"]$", l.strip())]
    t = "\n".join(keep)
    t = re.sub(r"(\w)-\n(\w)", r"\1\2", t)
    return " ".join(t.split())


def rows(text):
    secs = sections(text)
    italian = {}
    for name, k, lines in secs:
        if name == "ITALIANO":
            ch = chapters(lines)
            if k == 1:                             # the second part: Gen 3-4, numbered on from the first
                ch = {("3" if c in ("1", "3") else c): v for c, v in ch.items()}
            italian.update(ch)
    for name, k, lines in secs:
        if (name, k) not in TAKE:
            continue
        lang, label, chs = TAKE[(name, k)]
        ti = prose([l for c in chs.split("-") for l in italian.get(c, [])] if "-" not in chs else
                   [l for c in range(int(chs[0]), int(chs[-1]) + 1) for l in italian.get(str(c), [])])
        td = prose(lines)
        for d, i in align_chunks(td, ti):
            if 0.5 <= len(d) / len(i) <= 2 and abs(td.find(d) / len(td) - ti.find(i) / len(ti)) < 0.1 \
                    and cognates(d, i) >= 0.2:
                yield lang, d, "it", i, "", 0, f"{label} / Gen {chs}"


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    n = write(D, rows(gzip.decompress(RAW.read_bytes()).decode("utf-8")))
    print(n, "->", D / "pairs.tsv")

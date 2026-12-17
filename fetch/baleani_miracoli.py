"""I miracoli del Nuovo Testamento nei dialetti italiani (M. Baleani ed., Quaderni del Consiglio regionale delle Marche
398, Ancona, 2023): 80 miracle stories of the Gospels and the Acts, each printed in Italian (CEI) on one page and in
a dialect version on the next -> comuni/baleani-miracoli.

    python fetch/baleani_miracoli.py [<data>] [--download]

The text is read from the PDF of the Consiglio regionale (pdftotext -layout, see fanese_passione.py for the
certificate); the PDF page numbers are the printed ones. The "Indice generale" at the end lists each story with its
page and the dialect of the version with its page ("Guarigione di un paralitico 26", "- Spellano 27"): the Italian
is the pages from the story to the version, the version the pages from it to the next story. Titles, page numbers
and the note at the foot of the version (its source) are dropped. Only prose versions are taken (lines of 45
characters or more on average; the many sonnets in verse paraphrase the story), and only the dialects listed in
LANG: the "antico" versions are the Bonaparte Gospels and other old translations already in data/, the Genoese and
Friulian ones come from Bibles already in data/ (ligure/carlini-bibbia, friulano/bibie). A version and its Italian
are aligned by clauses with _align.align_chunks, and a chunk that does not start at about the same place (within a
tenth of the length) in both texts is dropped. A version is kept only when its chunks share on average a fifth of
their word skeletons (first three consonants of the words of 5 letters or more) with the Italian: the retellings and
the versions that the aligner loses fall below; three more versions that it shifts by one chunk are in SKIP.
Ligatures are unfolded, and the editor's "(Segue: ...)", "Omissis"
and the Gospel references "(Mt 9, 18-19)" are removed. clean=0 (the versions are free), group = dialect / page.
"""
import re, sys, pathlib, unicodedata
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import align_chunks
from fanese_passione import download_pdf, pdf_text

URL = "https://www.consiglio.marche.it/informazione_e_comunicazione/pubblicazioni/quaderni/pdf/398.pdf"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "baleani-miracoli"
RAW = D / "raw" / "quaderno-398.pdf.gz"
LANG = {"Anconetano": "cit", "Jesino": "cit", "Fabrianese": "cit", "Cingolano": "cit", "Portorecanatese": "cit",
        "Urbisagliese": "cit", "Serrano": "cit", "Ascolano": "cit", "Spellano": "cit", "Aretino": "cit",
        "Romano": "cit", "Romanesco": "cit", "Fanese": "eml", "Senigalliese": "eml", "Riminese": "eml",
        "Guastallese": "eml", "Borghigiano": "eml", "Napoletano": "nap", "Barese": "apu", "Milanese": "lmo",
        "Lodigiano": "lmo", "Atellano": "luc", "Crotonese": "cal", "Patois valdostano": "frp"}
# versions whose clauses the aligner shifts by one chunk (checked by eye)
SKIP = {"Napoletano / p103", "Lodigiano / p153", "Crotonese / p29"}
PAGE = re.compile(r"\s*[–-]\s*\d+\s*[–-]\s*")


def index(pages):
    """[(kind, name, page)] of the Indice generale: kind 'it' for a story, 'dia' for a version."""
    start = max(i for i, p in enumerate(pages) if "Indice Generale" in p or "Indice generale" in p.split("\n")[0])
    out = []
    for p in pages[start:]:
        for l in p.split("\n"):
            m = re.fullmatch(r"\s*(-?)\s*(.+?)\s+(\d{1,3})\s*", l)
            if m and not PAGE.fullmatch(l) and not m[2].startswith(("Indice", "Prefazione", "Nota", "Dal ", "Dagli")):
                out.append(("dia" if m[1] else "it", m[2].strip(), int(m[3])))
    return out


def clean_page(p, first):
    lines = [l for l in p.split("\n") if not PAGE.fullmatch(l)]
    while lines and not lines[-1].strip():
        lines.pop()
    # the note giving the source of a version: the last block, opening with its number
    blocks = "\n".join(lines).split("\n\n")
    if len(blocks) > 1 and re.match(r"\s*\d{1,3}\s+\S", blocks[-1].strip("\n")):
        blocks = blocks[:-1]
    lines = "\n".join(blocks).split("\n")
    if first:                                                     # the title or the dialect name
        while lines and not lines[0].strip():
            lines.pop(0)
        lines = lines[1:]
    return [l.strip() for l in lines if l.strip()]


SOURCE = re.compile(r"^\d{0,3}\s*[A-Z]\.?\s?[A-Z]?[^,]{0,40},.*(?:1[89]|20)\d\d\.?$")


def text(lines):
    out = []
    for l in lines:
        if SOURCE.match(l):                                       # the reference of the version, at its foot
            break
        out.append(l)
    t = unicodedata.normalize("NFKC", re.sub(r"(\w)-\s+(\w)", r"\1\2", " ".join(out)))
    t = re.sub(r"\((?:Segue|segue)[^)]*\)|\bOmissis\b|\((?:Mt|Mc|Lc|Gv|At)\s*\d+[^)]{0,20}\)?", " ", t)
    t = re.sub(r"(?<![\w'’])1(?=['’]\s*[^\W\d_])", "l", t)        # "1'è", "1’ha", "1’ s’è" for "l'..."
    t = re.sub(r"(?<=[^\W\d_])\d{1,3}\b|(?<=[.,;:!?»”’])\d{1,3}\b", "", t)  # note calls
    return " ".join(t.split())


def skeletons(s):
    """The first three consonants of the words of five letters or more, accents dropped, doubles single."""
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
    out = set()
    for w in re.findall(r"[a-z]{5,}", s):
        c = re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouyhj]", "", w))
        if len(c) >= 3:
            out.add(c[:3])
    return out


def cognates(d, i):
    """Share of the skeletons of the Italian chunk found in the dialect one."""
    x, y = skeletons(d), skeletons(i)
    return len(x & y) / max(1, len(y))


if __name__ == "__main__":
    if "--download" in sys.argv:
        download_pdf(URL, RAW)
    pages = pdf_text(RAW).split("\f")
    idx = index(pages)
    rows = []
    for k, (kind, name, page) in enumerate(idx):
        if kind != "dia" or k == 0 or idx[k - 1][0] != "it":
            continue
        lang = LANG.get(name)
        nxt = idx[k + 1][2] if k + 1 < len(idx) else page + 1
        it_lines = [l for j in range(idx[k - 1][2], page) for l in clean_page(pages[j], j == idx[k - 1][2])]
        dia_lines = [l for j in range(page, max(nxt, page + 1)) for l in clean_page(pages[j], j == page)]
        if not lang or not dia_lines or sum(map(len, dia_lines)) / len(dia_lines) < 45:
            continue
        # a heading of the version ("Guarisce l'indemoniato"): a short first line without a full stop
        if dia_lines and len(dia_lines[0]) < 40 and not re.search(r"[.,;:!?]$", dia_lines[0]):
            dia_lines = dia_lines[1:]
        td, ti = text(dia_lines), text(it_lines)
        chunks = [(d, i) for d, i in align_chunks(td, ti)       # a chunk far from the same place in the two texts
                  if 0.5 <= len(d) / len(i) <= 2 and abs(td.find(d) / len(td) - ti.find(i) / len(ti)) < 0.1]
        if f"{name} / p{page}" in SKIP:
            continue
        if chunks and sum(cognates(d, i) for d, i in chunks) / len(chunks) >= 0.2:
            rows += [(lang, d, "it", i, "", 0, f"{name} / p{page}") for d, i in chunks]
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

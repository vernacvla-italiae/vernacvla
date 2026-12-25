"""The Gospel passages of the Nativity in the dialects of Emilia, Romagna, the Marche and Umbria, from M. Baleani (ed.),
A Betlemme giunsero solo pastori, re magi, soldati. La Natività nei dialetti italiani (Quaderni del Consiglio
regionale delle Marche 338, Ancona, 2020) -> comuni/baleani-nativita-centro.

    python fetch/baleani_nativita_centro.py [<data>]

The book has three parts (the shepherds, Luke 2:8-20; the Magi, Matthew 2:1-12; the soldiers, Matthew 2:13-18),
each opening with the Italian text of the Bible of Jerusalem (section "ITALIA (Italiano)") and followed by
versions headed "PLACE – PROVINCE (Dialect)*", whose source is the note after the closing "*". Taken here are the
prose translations of the Gospel in the dialects of this area that are not already in data/: Fano, Fidenza and
Guastalla (Luke) as eml, Macerata (Luke), Serra San Quirico and Spello (Matthew 2:1-12) as cit. The Jesino version
of Luke is a retelling ("Volede sapé come farede a riconoscelo? Facile: ...") and the Riminese one of Matthew 2:13-17
leaves verses out, so the aligner pairs only two of its chunks, one of them wrongly; both are left out. The sonnets and tales of Ancona, Arezzo, Porto Recanati and Rome retell the story in verse
or prose and are left out, and so are the 19th-century versions (Romanesco and Faentino of the Bonaparte Gospels,
already in data/). Each version is aligned with the Italian of its part by clause chunks as in
baleani_miracoli.py (align_chunks, a chunk kept only near the same place in both texts); a chunk that shares no
word skeleton with its Italian is dropped (this removes the last four chunks of the Spellano version, which the
aligner shifts by one), and a version is kept if its chunks share on average at least 15% of their skeletons. clean=0 (the versions are free),
group = dialect / passage.

The text is the one kept by baleani_nativita.py in comuni/baleani-nativita/raw/338.txt.gz (pdftotext -layout of
https://www.consiglio.marche.it/informazione_e_comunicazione/pubblicazioni/quaderni/pdf/338.pdf); run that
converter with --download first if it is missing.
"""
import gzip, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import align_chunks
from baleani_miracoli import text, cognates

DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
SRC = DATA / "comuni" / "baleani-nativita" / "raw" / "338.txt.gz"
D = DATA / "comuni" / "baleani-nativita-centro"
LANG = {"Fanese": "eml", "Borghigiano": "eml", "Guastallese": "eml", "Maceratese": "cit", "Serrano": "cit",
        "Spellano": "cit"}
PASSAGE = ["Lc 2,8-20", "Mt 2,1-12", "Mt 2,13-18"]
HEAD = re.compile(r"^\f?([A-Z][A-Z ’']+?)(?:\s+[–-]\s+[A-Z]{2})?\s+\(([^)]+)\)\s?\*\s*$")
PAGENO = re.compile(r"^\s*[–-]\s*\d+\s*[–-]\s*$")


def sections(lines):
    """[(place, dialect, [lines])], the lines of each section up to its closing '*'."""
    out, cur = [], None
    for l in lines:
        m = HEAD.match(l)
        if m:
            cur = (m[1].strip(), m[2].strip(), [])
            out.append(cur)
            continue
        if cur is None or PAGENO.match(l):
            continue
        if l.strip() == "*":                       # the source note follows
            cur = None
            continue
        cur[2].append(l.lstrip("\f"))
    return out


def prose(lines):
    lines = [l.strip() for l in lines if l.strip()]
    lines = lines[1:]                              # the title or the Gospel reference
    t = text(lines)
    t = re.sub(r"(?<=[\s,.;:])\d{1,2}\s+(?=\S)", "", " " + t).strip()   # verse numbers
    return t


if __name__ == "__main__":
    secs = sections(gzip.open(SRC, "rt", encoding="utf-8").read().split("\n"))
    part, italian, rows = -1, None, []
    for place, dia, lines in secs:
        if dia == "Italiano" and place == "ITALIA":
            part += 1
            italian = prose(lines)
            continue
        lang = LANG.get(dia)
        if not lang or italian is None:
            continue
        td = prose(lines)
        chunks = [(d, i) for d, i in align_chunks(td, italian)
                  if 0.5 <= len(d) / len(i) <= 2 and abs(td.find(d) / len(td) - italian.find(i) / len(italian)) < 0.1
                  and cognates(d, i) > 0]
        score = sum(cognates(d, i) for d, i in chunks) / max(1, len(chunks))
        print(f"{dia:12} {PASSAGE[part]:10} {len(chunks):3} chunks, skeletons {score:.2f}", file=sys.stderr)
        if chunks and score >= 0.15:
            rows += [(lang, d, "it", i, "", 0, f"{dia} / {PASSAGE[part]}") for d, i in chunks]
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

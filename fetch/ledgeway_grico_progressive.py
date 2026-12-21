"""Griko (and a few Salentine) example sentences with their English translation from Ledgeway, Schifano and
Silvestri, "The expression of progressive aspect in Grico: mapping morphosyntactic isoglosses in an endangered
Italo-Greek variety" (author's version in the Cambridge repository, 2018) -> griko/ledgeway-progressive.

    python fetch/ledgeway_grico_progressive.py <data> [--download]

--download fetches the PDF from the Wayback Machine copy of the Cambridge repository (the repository itself
answers 503), converts it with `pdftotext -layout` and keeps only the text, gzipped, as raw/progressive.txt.gz
(the PDF is not kept).

The examples are interlinear: a numbered label "(n)", optional sub-labels "a", "b", "i.", the example line with
the place (and the source) in brackets ("(Calimera, Tommasi 2001:202)"), the gloss line and the free translation
in single quotes. For each translation the lines gathered since the previous one are read as example and gloss
lines in turn. An example is taken only if its place is a village of the Grecìa Salentina (grk) or a Salentine or
Apulian Romance place (sal, apu), it is not marked ungrammatical or doubtful (*, ?, #), gives no alternatives
(/), has no gap and does not run into the next example; a place printed on a line of its own, the headings of
the groups of examples ("steo + -onta (early attestations)") and page numbers are taken out of the example lines; footnote numbers stuck to words ("léonta12") and the brackets are removed. When an example
gives no place, the place of the previous example of the same number is used. clean=0, group = example number
and place.
"""
import gzip, re, subprocess, sys, tempfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "griko" / "ledgeway-progressive"
RAW = D / "raw" / "progressive.txt.gz"
URL = ("https://web.archive.org/web/20220524130055id_/https://www.repository.cam.ac.uk/bitstream/handle/"
       "1810/273203/Ledgeway%2C%20Schifano%2C%20Silvestri_progressive.pdf")
GRK = {"Calimera", "Martano", "Corigliano", "Sternatia", "Castrignano", "Zollino", "Martignano", "Soleto",
       "Melpignano", "Grico", "Otrantino", "Otr.", "Grecia salentina"}
ROM = {"Salentino": "sal", "Lecce": "sal", "Ostuni": "sal", "Taranto": "apu", "Pugliese": "apu"}
LABEL = re.compile(r"^\s{0,12}\((\d{1,3})\)\s+(.*)$")
SUB = re.compile(r"^\s*(?:[a-h]|[ivx]{1,4}\.)\s+")
TRANS = re.compile(r"^\s*[‘'](.*)$")
PLACE = re.compile(r"\(([A-Z][^(),]*?)(?:,[^()]*)?\)\s*$")


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    pdf = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=600).read()
    with tempfile.TemporaryDirectory() as tmp:
        p = pathlib.Path(tmp) / "a.pdf"
        p.write_bytes(pdf)
        txt = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, check=True).stdout
    gzip.open(RAW, "wb").write(txt)


def blocks(lines):
    """Yield (label, [content lines], translation) for every translation line inside an example."""
    label, buf, i = None, [], 0
    while i < len(lines):
        line = lines[i].rstrip()
        m = LABEL.match(line)
        if m:
            label, buf = m.group(1), [m.group(2)] if m.group(2).strip() else []
        elif label is None or not line.strip():
            pass
        elif not line.startswith(" "):  # prose: the example is over
            label, buf = None, []
        elif TRANS.match(line):
            t = TRANS.match(line).group(1).strip()
            while "’" not in t and i + 1 < len(lines) and lines[i + 1].startswith(" ") and lines[i + 1].strip() \
                    and not TRANS.match(lines[i + 1]):
                i += 1
                t += " " + lines[i].strip()
            yield label, buf, t
            buf = []
        else:
            buf.append(line)
        i += 1


def rows():
    lines = [l for l in gzip.open(RAW, "rt", encoding="utf-8").read().splitlines() if l.strip()]
    last = {}
    for label, buf, t in blocks(lines):
        cite = None
        keep = []
        for l in buf:
            if re.fullmatch(r"\s*\d+\s*", l) or "attestations" in l or " + " in l:
                continue  # page numbers and the headings of example groups
            m = re.fullmatch(r"\s*(\([A-Z][^()]*\))\s*\d*\s*", l)
            if m:  # the place printed on a line of its own
                cite = m.group(1)
                continue
            keep.append(l)
        buf = keep
        if not buf or len(buf) % 2:
            continue
        ex = " ".join(SUB.sub("", l.strip()) for l in buf[0::2])
        ex = re.sub(r"\)\s*\d{1,3}\s*$", ")", ex) + (" " + cite if cite else "")
        m = PLACE.search(ex)
        place = m.group(1).strip() if m else last.get(label)
        if m:
            ex = ex[:m.start()]
        last[label] = place
        code = "grk" if place in GRK else ROM.get(place)
        if not code:
            continue
        ex = re.sub(r"(?<=[^\W\d])\d{1,3}\b", "", ex)  # footnote numbers
        ex = re.sub(r"\s+", " ", ex).strip()
        m = re.match(r"(.*?)’\s*\)?\s*[.?!]?\s*(?:\(.*\))?\s*$", t.strip())
        if not m:
            continue
        en = re.sub(r"\s*\((?:lit\.|i\.e\.|cf\.)[^()]*\)", "", m.group(1)).strip()
        if re.search(r"\b(?:%s)\b|n\.s\.|s\.s\." % "|".join(map(re.escape, GRK | set(ROM))), ex):
            continue  # two examples run together
        if re.search(r"\b(?:Italian|English|lit)\b", ex):
            continue  # an Italian rendering printed beside the example
        if not ex or re.search(r"[*#/_Ø\[\]]|\?\?|^\?|\(\?", ex) or re.search(r"[/*_\[\]]", en):
            continue
        if len(en.split()) < 2 or len(ex.split()) < 2:
            continue
        ex, en = re.sub(r"[()]", "", ex), re.sub(r"[()]", "", en)
        yield code, ex, "en", en, "", 0, "ex%s:%s" % (label, place)


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(D, rows())

"""Apulian, Salentine and Calabrian example sentences with their English translation from D. Bentley, F. M. Ciconte
and S. Cruschina, *Existentials and Locatives in Romance Dialects of Italy* (Oxford University Press, 2015, open
access) -> comuni/bentley-esistenziali-puglia-calabria.

    python fetch/bentley_esistenziali.py <data> [--download]

--download fetches the PDF of the OAPEN copy on Internet Archive (oapen-20.500.12657-32739), converts it with
`pdftotext -layout` and keeps only the text, gzipped, as raw/existentials.txt.gz (the PDF is not kept).

The examples are interlinear: a numbered label "(n)", sub-labels "a." or turns "A:", the example line(s), the
gloss line(s) in turn, the place "(Martano, Apulia)" at the end of a line or on a line of its own, and the free
translation in single quotes; a translation printed once after two sub-examples serves both. Only the places of
Apulia and Calabria are kept (Salento -> sal, the rest of Apulia -> apu, Calabria -> cal); an item without its
place takes the place of the previous item of the same example. Ungrammatical or doubtful items (*, ?, #),
items with alternatives (/), optional or bracketed material, and items whose example and gloss lines do not pair
up are left out. clean=0, group = example number:place.
"""
import gzip, re, subprocess, sys, tempfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "comuni" / "bentley-esistenziali-puglia-calabria"
RAW = D / "raw" / "existentials.txt.gz"
URL = "https://archive.org/download/oapen-20.500.12657-32739/606709.pdf"
SAL = {"Martano", "Soleto", "Lecce", "Lecce I", "Lecce II", "Salento", "Francavilla Fontana"}
REGION = {"Apulia", "Calabria"}
LABEL = re.compile(r"^\s{0,3}\((\d{1,3}[a-z]?)\)\s+(.*)$")
SUB = re.compile(r"^\s+(?:[a-h]\.|[A-D]:)\s+(.*)$")
TRANS = re.compile(r"^\s*‘(.*)$")
PLACE = re.compile(r"\(([A-Z][^()]*?),\s*(?:[A-Z][a-z]+,\s*)?([A-Z][a-z]+(?: [A-Z][a-z]+)?)\)\s*$")


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    pdf = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=600).read()
    with tempfile.TemporaryDirectory() as tmp:
        p = pathlib.Path(tmp) / "a.pdf"
        p.write_bytes(pdf)
        txt = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, check=True).stdout
    gzip.open(RAW, "wb").write(txt)


def examples(lines, place=PLACE, indent=5):
    """Yield (label, items); an item is a dict with the content lines, the place and the translation. A line
    indented less than `indent`, or a plain line after the translation of the last item, ends the example."""
    PLACE = place
    label, items, pending, i = None, [], None, 0
    while i < len(lines):
        line = lines[i].rstrip()
        m = LABEL.match(line)
        only_place = PLACE.fullmatch(line.strip())
        if m:
            if label:
                yield label, items
            label, items = m.group(1), [{"lines": [], "place": pending, "trans": None}]
            pending = None
            rest = m.group(2)
            s = SUB.match("  " + rest)
            items[-1]["lines"].append(s.group(1) if s else rest)
        elif label is None:
            pending = only_place.groups() if only_place else (pending if not line.strip() else None)
        elif len(line) - len(line.lstrip()) < indent or (
                items[-1]["trans"] and not TRANS.match(line) and not SUB.match(line)):  # the example is over
            yield label, items
            label, items = None, []
            pending = only_place.groups() if only_place else None
        elif TRANS.match(line):
            t = TRANS.match(line).group(1).strip()
            while not re.search(r"’\s*[.?!]?\s*(?:\(.*\))?\s*$", t) and i + 1 < len(lines) and \
                    len(lines[i + 1]) - len(lines[i + 1].lstrip()) >= indent and not TRANS.match(lines[i + 1]) \
                    and not SUB.match(lines[i + 1]):
                i += 1
                t += " " + lines[i].strip()
            items[-1]["trans"] = t
        elif SUB.match(line):
            items.append({"lines": [SUB.match(line).group(1)], "place": None, "trans": None})
        elif only_place:
            items[-1]["place"] = only_place.groups()
        elif re.fullmatch(r"\s*\([^()]*\d{4}[^()]*\)\s*", line):
            pass  # source of a quoted example
        else:
            items[-1]["lines"].append(line.strip())
        i += 1
    if label:
        yield label, items


def rows():
    txt = gzip.open(RAW, "rt", encoding="utf-8").read().replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff")
    lines = [l for l in txt.splitlines() if l.strip()]
    for label, items in examples(lines):
        # a translation printed once after several sub-examples serves all of them
        for k in range(len(items) - 2, -1, -1):
            if items[k]["trans"] is None and items[k + 1]["trans"] and not items[k + 1]["lines"][0].startswith(
                    ("A:", "B:")):
                items[k]["trans"] = items[k + 1]["trans"]
        last = None
        for it in items:
            src = [l for l in it["lines"] if l]
            if src:
                for j, l in enumerate(src):
                    m = PLACE.search(l)
                    if m:
                        it["place"] = m.groups()
                        src[j] = l[:m.start()].rstrip()
            place = it["place"] or last
            last = place
            if not place or place[1] not in REGION or not it["trans"]:
                continue
            src = [l for l in src if l.strip()]
            if not src or len(src) % 2:
                continue
            ex = re.sub(r"\s+", " ", " ".join(src[0::2])).strip()
            ex = re.sub(r"(?<=[^\W\d])\d{1,2}\b", "", ex).lstrip("‘ ")  # footnote numbers
            ex = re.sub(r"\s*\.\s\.\s\.", "...", ex)
            t = it["trans"]
            m = re.match(r"(.*?)’\s*[.?!]?\s*(?:\(.*\))?\s*$", t)
            if not m:
                continue
            en = re.sub(r"\s*\((?:lit\.|i\.e\.|cf\.)[^()]*\)", "", m.group(1)).strip()
            en = re.sub(r"\s*\.\s*\.\s*\.\s*", "...", en).replace("o’ clock", "o’clock")
            if "..." in ex or re.search(r"[*#/_Ø\[\]()]|\?\?|^\?|’\s*‘", ex) or re.search(r"[*/_\[\]#]|’\s*‘", en):
                continue
            if len(en.split()) < 2 or len(ex.split()) < 2:
                continue
            code = "cal" if place[1] == "Calabria" else ("sal" if place[0] in SAL else "apu")
            yield code, ex, "en", en.replace("(", "").replace(")", ""), "", 0, "ex%s:%s" % (label, place[0])


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(D, rows())

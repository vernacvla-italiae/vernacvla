"""Griko (and a few Salentine and southern Calabrian) example sentences with their Italian translation from
A. Ledgeway, N. Schifano and G. Silvestri, "Il ruolo del contatto nell'aspetto perfettivo in griko: forme
sintetiche ed analitiche in competizione" (Firenze University Press, 2023, pp. 303-329, CC BY-SA 4.0)
-> griko/ledgeway-perfettivo.

    python fetch/ledgeway_griko_perfettivo.py <data> [--download]

--download fetches the chapter PDF of the OAPEN copy on Internet Archive (oapen-20.500.12657-85618), converts it
with `pdftotext -layout` and keeps only the text, gzipped, as raw/perfettivo.txt.gz (the PDF is not kept).

The interlinear examples are read with the parser of fetch/bentley_esistenziali.py; the variety is the
abbreviation in brackets after the example ("(gri., Sternatia, Rohlfs 1977: 197)" -> grk, "sal." -> sal,
"cal. meridionale" -> cal), and the examples of Italian and of other Greek varieties are left out. Ungrammatical
or doubtful items, items with alternatives (/) and items whose example and gloss lines do not pair up are left
out. clean=0, group = example number:place.
"""
import gzip, re, subprocess, sys, tempfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from bentley_esistenziali import examples

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "griko" / "ledgeway-perfettivo"
RAW = D / "raw" / "perfettivo.txt.gz"
URL = "https://archive.org/download/oapen-20.500.12657-85618/38413.pdf"
PLACE = re.compile(r"\(((?:gri|griko|sal|cal)\b[^()]*?)\)\s*(?:\d{1,2}\s*)?$")
CODE = {"gri": "grk", "griko": "grk", "sal": "sal", "cal": "cal"}


def download():
    (D / "raw").mkdir(parents=True, exist_ok=True)
    pdf = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=600).read()
    with tempfile.TemporaryDirectory() as tmp:
        p = pathlib.Path(tmp) / "a.pdf"
        p.write_bytes(pdf)
        txt = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, check=True).stdout
    gzip.open(RAW, "wb").write(txt)


def rows():
    txt = gzip.open(RAW, "rt", encoding="utf-8").read().replace("ﬁ", "fi").replace("ﬂ", "fl")
    lines = [l for l in txt.splitlines() if l.strip()]
    for label, items in examples(lines, place=PLACE, indent=4):
        for k in range(len(items) - 2, -1, -1):
            if items[k]["trans"] is None and items[k + 1]["trans"]:
                items[k]["trans"] = items[k + 1]["trans"]
        last = None
        for it in items:
            src = [l for l in it["lines"] if l.strip()]
            for j, l in enumerate(src):
                m = PLACE.search(l)
                if m:
                    it["place"] = m.groups()
                    src[j] = l[:m.start()].rstrip()
            src = [l for l in src if l.strip()]
            place = it["place"] or last
            last = place
            if not place or not it["trans"] or not src or len(src) % 2:
                continue
            parts = [p.strip() for p in place[0].split(",")]
            code = CODE.get(parts[0].split(".")[0])
            if not code:
                continue
            where = parts[1] if len(parts) > 1 and not re.search(r"\d", parts[1]) else parts[0]
            ex = re.sub(r"\s+", " ", " ".join(src[0::2])).strip()
            ex = re.sub(r"(?<=[^\W\d])\d{1,2}\b", "", ex)  # footnote numbers
            m = re.match(r"(.*?)’\s*[.?!]?\s*(?:\(.*\))?\s*$", it["trans"])
            if not m:
                continue
            it_ = re.sub(r"\s*\((?:lett\.|cioè|cfr\.)[^()]*\)", "", m.group(1)).strip()
            if re.search(r"[*#/_Ø\[\]()]|\?\?|^\?|’\s*‘", ex) or re.search(r"[*/_\[\]#]|’\s*‘", it_):
                continue
            if len(it_.split()) < 2 or len(ex.split()) < 2:
                continue
            yield code, ex, "it", it_.replace("(", "").replace(")", ""), "", 0, "ex%s:%s" % (label, where)


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(D, rows())

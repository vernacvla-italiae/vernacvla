"""The Gospel of Luke in Campidanese (Su santu Evangeliu de nostu Signori Gesù Cristu segundu Santu Luca
tradusiu in su dialettu sardu meridionali, translated by Giovanni Arbanasich, Firenze, Tipografia Claudiana,
1900), from the OCR of Internet Archive SuSantuEvangeliu, aligned by verse with the Italian Diodati 1885
and the English KJV (ebible.org ita1885, eng-kjv, public domain).

    python fetch/arbanasich_luca.py <data> [--download]

The book is set in two narrow columns and the OCR is poor: verse numbers are often misread ("so" for
50, "*°" for 10) and the first verse of a chapter has no number. The numbers are read in order: a
number is taken when it is at most 3 above the last one, or further on when the two numbers after it
continue the run, and a chapter starts at a 2 or 3 met near the end of the previous chapter. A verse
is kept only when both its number and the next one are read, and its length is close to that of the
Diodati verse. Running heads, section titles at the end of a verse and stray digits are removed;
OCR errors inside the words remain: clean=0, group = luca-<chapter>.
"""
import gzip, re, sys, time, zipfile, io, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
IA = "https://archive.org/download/SuSantuEvangeliu/SuSantuEvangeliu_djvu.txt"
VPL = {"it": "ita1885", "en": "eng-kjv"}
D = data_dir() / "sardo" / "arbanasich-luca"
RAW = D / "raw"


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / "luca_djvu.txt.gz").write_bytes(gzip.compress(get(IA)))
    for v in VPL.values():   # keep only Luke of each Bible
        z = zipfile.ZipFile(io.BytesIO(get(f"https://ebible.org/Scriptures/{v}_vpl.zip")))
        lines = z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines()
        (RAW / f"{v}_luk.txt.gz").write_bytes(gzip.compress("\n".join(l for l in lines if l.startswith("LUK ")).encode()))


def bible(v):
    out = {}
    for line in gzip.open(RAW / f"{v}_luk.txt.gz", "rt", encoding="utf-8"):
        m = re.match(r"LUK (\d+):(\d+) (.*)", line)
        if m:
            out[int(m[1]), int(m[2])] = m[3].replace("[", "").replace("]", "").strip()
    return out


def text():
    L = gzip.open(RAW / "luca_djvu.txt.gz", "rt", encoding="utf-8").read()
    t = ""
    for line in L[L.find("Prefazioni."):].split("\n"):
        s = line.strip()
        if not s or re.fullmatch(r"S\.\s*LUCA.*|\W*\d{1,3}\W*|.{0,3}", s):
            continue
        t = t[:-1] + s if t.endswith(("-", "¬")) else t + " " + s
    return re.sub(r"\s+", " ", t)


def tidy(s):
    s = re.sub(r"\b[SI5]?\.?\s*L?U?CA,\s*\d+\.?|\bIA, \d+\.", " ", s)          # running heads
    s = re.sub(r"(\w)[-¬] (\w)", r"\1\2", s)
    s = re.sub(r"(?<!\w)(?:\d{1,2}|[*\]\[|])(?!\w)", " ", s)                   # stray numbers and marks
    s = re.sub(r"\s+", " ", s).strip()
    # a section title closing the verse: a short capitalised phrase after the last full stop
    m = re.search(r"([.!?»;:])\s+([A-ZÀ-Ú][^.!?»«;:]{2,60}\.)$", s)
    if m and len(m[2].split()) <= 7:
        s = s[:m.start(2)].strip()
    return s


def verses(t, counts):
    toks = list(re.finditer(r"(?:(?<=\s)|^)[,*]?(\d{1,2})\s+(?=[A-Za-zÀ-ù«])", t))
    nums = [int(m[1]) for m in toks]
    c, v, prev, found = 1, 0, None, {}
    for i, m in enumerate(toks):
        n = int(m[1])
        if n in (2, 3) and c < 24 and v >= counts[c] - 8 and nums[i + 1:i + 2] == [n + 1]:
            c, v, prev = c + 1, n, (c + 1, n, m.end())
            continue
        if v < n <= v + 3 or (v < n <= counts[c] and nums[i + 1:i + 3] == [n + 1, n + 2]):
            if prev and prev[0] == c and prev[1] == n - 1:
                found[c, n - 1] = tidy(t[prev[2]:m.start()])
            v, prev = n, (c, n, m.end())
    return found


if __name__ == "__main__":
    refs = {p: bible(v) for p, v in VPL.items()}
    counts = {}
    for c, v in refs["en"]:
        counts[c] = max(counts.get(c, 0), v)
    rows = []
    for (c, v), s in sorted(verses(text(), counts).items()):
        it = refs["it"].get((c, v))
        if not it or not 0.7 <= len(s) / len(it) <= 1.5:
            continue
        for p, ref in refs.items():
            if (c, v) in ref:
                rows.append(("srd", s, p, ref[c, v], "", 0, f"luca-{c:02d}"))
    write(D, rows)

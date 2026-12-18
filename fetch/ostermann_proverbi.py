"""Friulian proverbs of Valentino Ostermann, Proverbi friulani raccolti dalla viva voce del popolo (Udine, 1876),
each with the Tuscan proverb printed after it, from the OCR of the scan on the Internet Archive.

    python fetch/ostermann_proverbi.py <data> [--download]

The book groups Friulian proverbs by theme and closes some groups with the equivalent Tuscan proverb marked
"(P. T.)" (from Giusti's Proverbi toscani): "Cui che messede vergons s' invisèe. / Chi tocca la pece s'imbratta.
(P. T.)". The Tuscan proverb is paired with the Friulian proverb just before it; a proverb is the run of lines up to
one that ends a sentence (the verses of a two-line proverb are on separate lines). The Tuscan proverb is an
equivalent, not a translation, and the OCR has errors (ç read as è or ò is restored before a, o, u): a pair is kept only if most words of the Tuscan side occur
in the Italian of the other sources of data/ and the Friulian side is not mostly Italian (a note or a heading).
The Venetian and Lombard equivalents "(P. V.)", "(P. L.)" are not kept. clean=0, group = printed page.
"""
import csv, gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "OstermannProverbiFriulani"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "friulano" / "ostermann-proverbi"
RAW = D / "raw" / (ID + ".txt.gz")

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    time.sleep(1)
    RAW.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))

WORD = re.compile(r"[^\W\d_]+")
csv.field_size_limit(1 << 30)
ita = set()
for f in data_dir().glob("*/*/pairs.tsv"):
    if f.parent == D:
        continue
    with open(f, encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r.get("pivot") == "it":
                ita.update(w.lower() for w in WORD.findall(r.get("ref") or ""))


def known(s):
    w = [x.lower() for x in WORD.findall(s)]
    return sum(x in ita for x in w) / len(w) if w else 0


text = gzip.decompress(RAW.read_bytes()).decode("utf-8")
lines, page = [], 0
for l in text.splitlines():
    s = re.sub(r"\s+", " ", l).replace("¬", "-").strip()
    if re.fullmatch(r"\d{1,3}", s):
        page = int(s)
        continue
    if not s or s.startswith("Digitized") or re.fullmatch(r"[^\w]*\w{0,2}[^\w]*", s):
        continue
    lines.append((page, s))

END = re.compile(r"[.!?»;:)]$")
rows = []
for i, (pg, s) in enumerate(lines):
    m = re.search(r"\(P\.\s*T\.?\)\s*$", s)
    if not m:
        continue
    k = i                                   # Tuscan block: back to the line after one that ends a sentence
    while k > 0 and not END.search(lines[k - 1][1]):
        k -= 1
    j = k - 1                               # Friulian block: the proverb that ends on line k-1
    if j < 0 or re.search(r"\((?:P\.\s*[TVL]\.?)\)\s*$", lines[j][1]):
        continue
    a = j
    while a > 0 and not END.search(lines[a - 1][1]) and j - a < 4:
        a -= 1
    fur = " ".join(x for _, x in lines[a:j + 1])
    tus = " ".join(x for _, x in lines[k:i + 1])
    tus = re.sub(r"\s*\(P\.\s*T\.?\)\s*$", "", tus).replace(" - ", ", ")
    fur = re.sub(r"\s*\([A-Z]\.(?:\s*[A-Z]\.)?\)\s*$", "", fur)   # source mark of the proverb
    fur = re.sub(r"\bGoog\w*\s*", "", fur)
    fur = re.sub(r"è(?=[aouàâòù])", "ç", fur)                # the OCR reads ç as è or ò
    fur = re.sub(r"(?<!\w)ò(?=a)", "ç", fur)
    fur, tus = fur.strip(" ."), tus.strip(" .")
    fur = re.sub(r"(\w)- (\w)", r"\1\2", fur)
    tus = re.sub(r"(\w)- (\w)", r"\1\2", tus)
    if re.match(r"(?:Lo|La|Si|Dicesi|Detto)\s+(?:dicono|dice|usa)", fur) or known(tus) < 0.8 or known(fur) > 0.75 or len(WORD.findall(fur)) < 3:
        continue
    rows.append(("fur", fur, "it", tus, "", 0, f"p. {pg}"))

write(D, rows)

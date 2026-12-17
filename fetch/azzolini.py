"""Phrases of the Vocabolario vernacolo-italiano pei distretti roveretano e trentino of Giambattista Azzolini
(Venezia, 1856, posthumous), from the OCR of the Google scan on the Internet Archive.

    python fetch/azzolini.py <data> [--download]

The phrases of an entry are set in capitals, often numbered, and followed by a comma and the Italian in roman type
("2. EL RAI DELL'ASEN, raglio."; "PASSAR A SGUAZ, passare a guado"). The OCR is joined across line breaks and a
phrase of two or more capitalised words is taken with the lowercase Italian that follows it up to the next stop,
comma or parenthesis. The Google OCR misreads many capitals, so a phrase is kept only if all its words occur in the
other Venetian sources of data/veneto (or their Italian), its Italian has only words known there, and the Italian
is not a grammatical label or an explanation ("sost.", "figur.", "cioè ...", "parlando di ..."). The phrase is
lowercased. Many Italian sides are a single word for a phrase ("la scorea verde", "mallo"): clean=0, group = the
phrase's first letter.
"""
import csv, gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "vocabolariovern00azzogoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "veneto" / "azzolini"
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
KNOWN = set()
for f in sorted(D.parent.glob("*/*.tsv")):
    if f.parent != D:
        for r in csv.reader(open(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(r) > 3:
                KNOWN.update(WORD.findall((r[1] + " " + r[3]).lower()))

t = gzip.decompress(RAW.read_bytes()).decode("utf-8")
t = re.sub(r"[-¬^]\s*\n\s*", "", t)
t = re.sub(r"\s*\n\s*", " ", t)
U = "A-ZÀÈÉÌÒÙ"
L = "a-zàèéìòù"
PAT = re.compile(rf"(?:\d\.\s*|[.;]\s+)([{U}][{U}' ]{{2,}}(?:\s+[{U}'’]+)+)\s*,\s*([{L}][{L}' ]{{2,}}?)(?=[.;,(]|\s[A-Z])")
LABEL = re.compile(r"^(?:sost|figur|fig|ecc|agg|avv|verb|sin|cioè|parlando\w*|detto|dicesi|vale|v|lo stesso|anche)\b")
MID = re.compile(r"\b(?:vale|dicesi|cioè|ecc|ft|ischerzo)\b|'\s")
END = re.compile(r"\b(?:il|lo|la|i|gli|le|un|una|di|a|in|con|da|per|e|o|del|al|che)$")

rows = []
for tri, ita in PAT.findall(t):
    tri, ita = " ".join(tri.lower().replace("’", "'").split()), " ".join(ita.split())
    ws, wi = WORD.findall(tri), WORD.findall(ita)
    if len(ws) < 2 or not wi or LABEL.match(ita) or MID.search(ita) or END.search(ita):
        continue
    if any(len(w) == 1 and w not in "aeio" for w in ws):        # a split word
        continue
    if any(w not in KNOWN for w in ws) or any(w.lower() not in KNOWN for w in wi):
        continue
    rows.append(("vec", tri, "it", ita, "", 0, tri[0]))
write(D, rows)

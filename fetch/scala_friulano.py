"""Headwords of Giacomo Scala, Piccolo vocabolario domestico friulano-italiano, con alcune voci attenenti ad arti e
mestieri (Pordenone, Gatti, 1870, public domain), each Friulian headword with the first Italian equivalent of its
entry ("Masanà, macinare.", "Ajarin, uzza: brezzolina frizzante..."), from two OCRs of the same Google scan on the
Internet Archive: bub_gb_8XP5VSpSXg8C (Google's) and piccolo-vocabolario-domestico-friulano-i (tesseract, 2025).

    python fetch/scala_friulano.py <data> [--download]

--download fetches the two _djvu.txt files (two requests, 1 s apart) into raw/, gzipped. An entry is a paragraph
that starts with a capitalized headword (one or two words), an optional variant in parentheses and a comma; the
first Italian equivalent is what comes before the first comma, colon, semicolon, full stop, parenthesis or dash,
kept when it is one to four lowercase words. Cross-references ("Zuche. V. coce.") are skipped. The headwords are
in bold type and both OCRs misread their vowels ("Zadis" for "Zudis", "Hueanadàrr" for "Masanadure"), so the
tesseract reading is kept only when (i) the Google OCR gives the same headword (accents ignored) for an entry with
the same Italian equivalent, or (ii) every word of the headword occurs at least twice on the Friulian side of the
cleaner friulano/ sources already in data/ (Bibie, ARLeF, Pirona, Lazzarini, Wiktionary, Culos, ...); and every
word of the Italian equivalent must occur on the Italian side of those sources. clean=0, group = first letter.
"""
import collections, gzip, re, sys, time, unicodedata, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = data_dir()
D = DATA / "friulano" / "scala-domestico"
IDS = {"tess": ("piccolo-vocabolario-domestico-friulano-i", "Piccolo_vocabolario_domestico_friulano_i_djvu.txt"),
       "google": ("bub_gb_8XP5VSpSXg8C", "bub_gb_8XP5VSpSXg8C_djvu.txt")}
LEXSRC = ["bibie", "arlef", "arlef-documenti", "lazzarini", "pirona", "wiktionary-glosse", "commedia-culos",
          "ostermann-proverbi", "pontoon", "atti", "consei-regjonal"]

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for ident, name in IDS.values():
        time.sleep(1)
        u = f"https://archive.org/download/{ident}/{name}"
        data = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
        (D / "raw" / f"{ident}_djvu.txt.gz").write_bytes(gzip.compress(data))

LOW = "a-zàèéìòóùâêîôûç'’"
ENTRY = re.compile(rf"^([A-ZÀ-Ý][{LOW}]+(?: [{LOW}]+)?)\s*[,.]\s*(?:\(([^)]{{1,30}})\)\s*,?\s*)?(.+)$")
WORD = re.compile(r"[^\W\d_]+")


def strip(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def entries(ident):
    t = gzip.open(D / "raw" / f"{ident}_djvu.txt.gz", "rt", encoding="utf-8").read()
    t = re.sub(r"-\s*\n\s*", "", t)                       # words split at the end of a line
    for para in re.split(r"\n\s*\n", t):
        m = ENTRY.match(" ".join(para.split()))
        if not m:
            continue
        head, _, rest = m.groups()
        if re.match(r"V\.?\s", rest):
            continue
        first = re.split(r"[,:;.()—–-]", rest)[0].strip()
        if re.fullmatch(r"[a-zàèéìòù' ]{2,40}", first) and len(first.split()) <= 4:
            yield head, first


fur, ita = collections.Counter(), collections.Counter()
for name in LEXSRC:
    for line in open(DATA / "friulano" / name / "pairs.tsv", encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) > 3 and p[0] == "fur":
            fur.update(strip(w) for w in WORD.findall(p[1]))
            if p[2] == "it":
                ita.update(strip(w) for w in WORD.findall(p[3]))

google = collections.defaultdict(set)
for head, first in entries(IDS["google"][0]):
    google[first].add(strip(head))
rows = []
for head, first in entries(IDS["tess"][0]):
    h = strip(head)
    if not all(ita[w] for w in strip(first).split()):
        continue
    if h in google.get(first, ()) or all(fur[w] >= 2 for w in h.split()):
        word = head[0].lower() + head[1:]
        rows.append(("fur", word, "it", first, "", 0, word[0]))
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

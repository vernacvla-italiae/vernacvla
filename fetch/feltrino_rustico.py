"""Headwords of Bruno Migliorini and Giovan Battista Pellegrini, Dizionario del feltrino rustico (Padova, Liviana,
1971), each Feltrino headword with the first Italian equivalent of its entry ("stuàr vb. spegnere", "buganza f.
gelone", "intabararse vb. avvolgersi nel tabarro"), from the OCR of the scan on the Internet Archive (identifier
dizionario-del-feltrino-rustico-migliorini). Not in the public domain: research use only, not redistributed.

    python fetch/feltrino_rustico.py <data> [--download]

--download fetches the OCR text (_djvu.txt, one request) into raw/, gzipped. Only the dictionary part is read
(from "abate" to the "Appendice di testi", whose old texts have no translation). An entry is a paragraph that
starts with a lowercase headword (up to three words, variants after a comma), then a part-of-speech label (m., f.,
agg., vb., avv., ...); the first Italian equivalent is what follows the label up to the first semicolon, colon,
comma or full stop, with parentheses removed, kept when it is one to five lowercase words. Cross-references
("v. ...") are skipped, and so are the dialect phrases inside the entries, whose boundary with their Italian
translation is marked only by the italic type that the OCR loses. Of the headword the first variant is kept. The
book writes /k/ as "k" and the sibilants with diacritics that the OCR often reads as "f" ("mafiéra" for the
sibilant of "masiéra"), hence clean=0. group = first letter of the headword.
"""
import gzip, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "dizionario-del-feltrino-rustico-migliorini"
NAME = "Dizionario del Feltrino Rustico, Migliorini_djvu.txt"
D = data_dir() / "veneto" / "feltrino-rustico"
RAW = D / "raw" / "feltrino_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    u = f"https://archive.org/download/{ID}/{urllib.parse.quote(NAME)}"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))

LOW = "a-zàèéìòóùâêîôûçšžđ'’()"
POS = (r"(?:m\.|f\.|agg\.|vb\.|avv\.|prep\.|cong\.|inter\.|pron\.|num\.|loc\.|sost\.|art\.|escl\.)(?:\s?pl\.)?"
       r"(?:\s?(?:e|o)\s?(?:m\.|f\.|agg\.))?")
ENTRY = re.compile(rf"^\*?([{LOW}]+(?:,? [{LOW}]+){{0,2}})\s+{POS}\s+(.+)$")

text = gzip.open(RAW, "rt", encoding="utf-8").read()
start = text.find("\nabate, abatin")
body = text[start:text.find("APPENDICE DI TESTI", start)]
body = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", body)          # words split at the end of a line
rows = []
for para in re.split(r"\n\s*\n", body):
    m = ENTRY.match(" ".join(para.split()))
    if not m:
        continue
    head, rest = m.groups()
    rest = re.sub(r"^ant\.\s*", "", rest)
    if rest.startswith("v. "):
        continue
    gloss = re.sub(r"\([^)]*\)", "", re.split(r"[;:]", rest)[0])
    gloss = re.split(r",|\.\s|\.$", gloss)[0].strip(" .")
    if not re.fullmatch(r"[a-zàèéìòù' ]{2,50}", gloss) or len(gloss.split()) > 5:
        continue
    head = re.sub(r"\([^)]*\)", "", head.split(",")[0]).strip()
    if head:
        rows.append(("vec", head, "it", gloss, "", 0, head[0]))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

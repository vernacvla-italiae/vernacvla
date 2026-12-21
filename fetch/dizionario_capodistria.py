"""Headwords of Giulio Manzini and Luciano Rocchi, Dizionario storico fraseologico etimologico del dialetto di
Capodistria (Rovigno, Centro di ricerche storiche, Collana degli Atti 12, 1995), the Venetian of Capodistria
(Koper), each headword with its first Italian equivalent ("abatù agg. - abbattuto, scoraggiato", "abrasàr v.
trans. - abbracciare"), from the OCR of the scan on the Internet Archive (identifier RovignoAtti-12-1995). Not
in the public domain: research use only.

    python fetch/dizionario_capodistria.py <data> [--download]

--download fetches the OCR text (_djvu.txt, one request) into raw/, gzipped. An entry is a paragraph "headword
part-of-speech - Italian, Italian ... — Dialect example. * Etymological note"; the equivalent is what comes
after the hyphen up to the first comma, semicolon, full stop or parenthesis (a "(bot.)"-like mark before it is
skipped, and so is a sense number "1)"), kept when it has one to three words. The examples after the long dash
have no separate translation and are not read; cross-references ("abocàto v. abocà") and notes in place of an
equivalent ("nella loc. ...") give no pair. clean=0, group = first letter of the headword.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "RovignoAtti-12-1995"
D = data_dir() / "veneto" / "dizionario-capodistria"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))

POS = (r"(?:s\.\s?[mf]\.(?:\s?pl\.)?(?:\s?e\s?agg\.)?|v\.\s?(?:trans|intr|rifl|impers)\.|agg\.|avv\.|cong\.|"
       r"prep\.|pron\.|inter\.|escl\.|loc\.(?:\s?avv\.)?|num\.)")
ENTRY = re.compile(rf"^([a-zà-ÿ][a-zà-ÿ’' ]{{0,30}}?)\s+(?:-\s*1\)\s*)?{POS}\s*-\s*(?:\d\)\s*)?(?:\([a-z. ]+\)\s*)?"
                   r"([a-zà-ÿ][^,;.()—]*)")

text = gzip.open(RAW, "rt", encoding="utf-8").read()
start = text.index("\nabasaménto s.m.")
body = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text[start:])
rows = []
for para in re.split(r"\n\s*\n", body):
    m = ENTRY.match(" ".join(para.split()))
    if not m:
        continue
    head, gloss = m.group(1).strip(), " ".join(m.group(2).split())
    if not 1 <= len(gloss.split()) <= 3 or not re.fullmatch(r"[a-zà-ÿ' ]+", gloss) or \
            re.match(r"(nella|nelle|nel|solo|anche|usato|detto|v|vedi|sin|var)\b", gloss):
        continue
    rows.append(("vec", head, "it", gloss, "", 0, head[0]))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

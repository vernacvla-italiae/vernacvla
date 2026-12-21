"""Headwords of Marino Dussich, Vocabolario della parlata di Buie d'Istria (Rovigno, Centro di ricerche storiche,
Collana degli Atti 29, 2009), the Istro-Venetian of Buie (Buje), each headword with its first Italian equivalent
("abasàr, ve. Abbassare, chinare", "abasùr, s.m. Paralume"), from the OCR of the scan on the Internet Archive
(identifier RovignoAtti-29-2009). Not in the public domain: research use only.

    python fetch/vocabolario_buie.py <data> [--download]

--download fetches the OCR text (_djvu.txt, one request) into raw/, gzipped. An entry is a paragraph "headword,
part-of-speech. Gloss, gloss." The book often defines rather than translates ("abitàr, ve. Vivere in un luogo"),
so only first equivalents of one or two words are kept (after a sense number "1." if any); cross-references
("Vedi ...") and the lists of compounds give no pair. clean=0, group = first letter of the headword.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "RovignoAtti-29-2009"
D = data_dir() / "veneto" / "vocabolario-buie"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))

ENTRY = re.compile(r"^([a-zà-ÿ][a-zà-ÿ’' ]{0,30}?),\s*(?:s\.\s?[mf]\.(?:\s?pl\.)?|ve\.|v\.|agg\.|avv\.|esc[l/]\.|"
                   r"prep\.|cong\.|pron\.|loc\.|inter\.)\s*(?:\d\.\s*)?([A-Z][^.;:(]*)")

text = gzip.open(RAW, "rt", encoding="utf-8").read()
start = text.index("\nabaìn, s.m.")
end = text.index("VIALARDI G.")
body = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text[start:end])
rows = []
for para in re.split(r"\n\s*\n", body):
    m = ENTRY.match(" ".join(para.split()))
    if not m:
        continue
    head, gloss = m.group(1).strip(), re.split(r",| - ", m.group(2))[0].strip()
    if gloss.startswith(("Vedi", "Anche")) or len(gloss.split()) > 2 or not re.fullmatch(r"[A-Za-zÀ-ÿ' ]+", gloss):
        continue
    rows.append(("vec", head, "it", gloss[0].lower() + gloss[1:], "", 0, head[0]))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

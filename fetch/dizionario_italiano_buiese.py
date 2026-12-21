"""Entries of Marino Dussich, Dizionario italiano-buiese (Rovigno, Centro di ricerche storiche, Collana degli Atti
46, 2019), Italian headwords with their equivalents in the Istro-Venetian of Buie (Buje), from the OCR of the scan
on the Internet Archive (identifier RovignoAtti-46-2019). Not in the public domain: research use only.

    python fetch/dizionario_italiano_buiese.py <data> [--download]

--download fetches the OCR text (_djvu.txt, one request) into raw/, gzipped. An entry is "italian, part-of-speech
— dialect, dialect: italian phrase — (part-of-speech) dialect phrase / italian phrase — (...) dialect phrase"
("abbandonare, v. — bandonàr, lasàr, inpiantàr: abbandonare gli studi — (v.) lasàr la scòla"). Pairs kept: the
Italian headword with the first dialect equivalent of the list (the others are near-synonyms of uneven
closeness: "abbastanza" — "abastànsa, a ùfa, ..., màsa, tànto"), and every Italian phrase with the first dialect
equivalent after its dash. Parenthesized marks ("(fig.)", "(s.f.)") and sense numbers are removed, and entries
whose equivalent is a cross-reference ("vd. ...") or a list of place names give no pair. clean=0, group =
Italian headword.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "RovignoAtti-46-2019"
D = data_dir() / "veneto" / "dizionario-italiano-buiese"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))

POS = r"(?:s\.\s?[mf]\.(?:\s?pl\.)?|v\.|agg\.|avv\.|escl\.|prep\.|cong\.|pron\.|loc\.(?:\s?avv\.)?|inter\.|num\.)"
START = re.compile(rf"(?m)^(?=[a-zà-ÿ][a-zà-ÿ' ]{{0,40}}(?:, [a-zà-ÿ' ]+)*,\s*{POS}\s*[—–-])")
ENTRY = re.compile(rf"^([a-zà-ÿ][a-zà-ÿ' ]{{0,40}})(?:, [a-zà-ÿ' ]+)*,\s*{POS}\s*[—–-]\s*(.*)$")
DIA = re.compile(r"[a-zà-ÿ’' ]+")


def first(s):
    s = re.sub(r"\([^)]*\)|\b\d\b", " ", s)
    s = re.split(r"[,;]", s)[0]
    return " ".join(s.split()).strip(" .")


text = gzip.open(RAW, "rt", encoding="utf-8").read()
start = text.index("\nabbaco, abbecedario")
body = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text[start:])
rows = []
for chunk in START.split(body):
    m = ENTRY.match(" ".join(chunk.split()))
    if not m:
        continue
    head, rest = m.group(1).strip(), m.group(2)
    if "(top.)" in rest:
        continue
    parts = rest.split(":", 1)
    main = first(parts[0])
    if main and DIA.fullmatch(main) and not main.startswith("vd"):
        rows.append(("vec", main, "it", head, "", 0, head))
    if len(parts) > 1:
        for seg in re.split(r"\s/\s|:", parts[1]):
            q = re.match(r"\s*([^—–]+?)\s*[—–-]\s*(.+)$", seg)
            if not q:
                continue
            ita, vec = " ".join(q.group(1).split()).strip(" ,."), first(q.group(2))
            if vec and DIA.fullmatch(vec) and re.fullmatch(r"[a-zà-ÿ’' ,]+", ita) and not vec.startswith("vd"):
                rows.append(("vec", vec, "it", ita, "", 0, head))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

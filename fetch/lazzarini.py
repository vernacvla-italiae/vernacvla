"""Headwords of Alfredo Lazzarini, Vocabolario scolastico friulano-italiano (1930), each Friulian headword with the
first Italian equivalent the entry gives ("Cudùmar: cetriolo", "Sglonfà: gonfiare"), from the OCR of the scan on
the Internet Archive (identifier PUV0549426).

    python fetch/lazzarini.py <data> [--download]

--download fetches the OCR text (_djvu.txt, one request) into raw/, gzipped. An entry is a line that starts with a
capitalized headword (one word, or two) and a colon; its first Italian equivalent is what comes before the first
comma, semicolon, full stop or parenthesis, kept only when it is one to four lowercase Italian words and is not a
cross-reference ("v. Mid"). Lines whose headword is cut by the scan (the OCR loses the left margin of some pages,
"ibî: esibire" for "Esibî") start lowercase and are skipped; so are the phrases ("Frase: ...") with their
abbreviated headword, which the OCR mangles too often. The book spells /c/ before a front vowel "ch"
("Chantonàl", standard "cjantonâl"). The headword is lowercased. clean=0, group = first letter of the headword.
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "PUV0549426"
D = data_dir() / "friulano" / "lazzarini"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))

LOW = "a-zàèéìòóùâêîôûç'’"
HEAD = re.compile(rf"^([A-ZÀ-Ý][{LOW}-]+(?: [{LOW}-]+)?)\s*:\s*(.+)$")
rows = []
for line in gzip.open(RAW, "rt", encoding="utf-8"):
    m = HEAD.match(" ".join(line.split()))
    if not m:
        continue
    word, gloss = m.group(1), m.group(2)
    if re.match(r"v\.\s", gloss):
        continue
    first = re.split(r"[,;.(]", gloss)[0].strip()
    if not gloss[len(first):].strip() and len(gloss) > 35:    # one long run with no delimiter: a cut line
        continue
    if first and len(first.split()) <= 4 and re.fullmatch(r"[a-zàèéìòù' ]+", first):
        word = word[0].lower() + word[1:]
        rows.append(("fur", word, "it", first, "", 0, word[0]))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

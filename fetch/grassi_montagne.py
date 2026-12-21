"""Headwords of Corrado Grassi, Dizionario del dialetto di Montagne di Trento (from an unpublished work of Wolfango
Giovanella; Trento, 2009), the Trentino dialect of Montagne in the Giudicarie, each headword with the Italian
equivalent its entry gives after the definition ("entivàr: vb. tr. — cogliere nel segno, azzeccarla", "entontìr:
vb. tr. — frastornare, intontire"), from the OCR of the scan of the Fondazione Bruno Kessler digital library on
the Internet Archive (identifier BIBLIOFBK-METS-991019532489706186, CC BY-NC-ND 4.0).

    python fetch/grassi_montagne.py <data> [--download]

--download fetches the OCR text (_djvu.txt, one request) into raw/, gzipped. An entry is a paragraph "headword:
part-of-speech — definition, equivalent, ...: examples"; the book usually gives first a definition and then the
Italian word ("terra impregnata d'acqua, fango, belletta"), so of the text between the dash and the first colon,
arrow ("—>" cross-reference), "@" (encyclopedic note), full stop or second dash of the first sense, the LAST
comma-separated item is kept, after dropping marks in parentheses, items that are notes ("detto di ...", "per
esempio ...", "dimin. di ...") and items that are clauses ("che ...", "chi ..."); it must have one to three
words. The OCR of this scan often reads "r" as "t" ("saziatsi", "intotno"), so every word of the Italian side
must also occur at least three times on the Italian side of the other sources in data/. The dialect examples, which the book translates without a separator the OCR keeps,
are not read. Of a headword with variants ("paciòch/paciòca") the first is kept. clean=0, group = first letter.
"""
import collections, gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "BIBLIOFBK-METS-991019532489706186"
DATA = data_dir()
D = DATA / "veneto" / "grassi-montagne"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))

POS = r"(?:I\.\s*)?(?:sm|sf|vb|agg|avv|part|prep|cong|pron|inter|escl|loc|num|art)\b"
ENTRY = re.compile(rf"^([a-zà-ÿ’'!]+)(?:/[^:]*)?:\s*{POS}[^—]*—\s*(.*)$")
SKIP = re.compile(r"(che|chi|detto|detta|per|dimin|accresc|spreg|vezz|pegg|anche|v\b|vedi|cfr|lett|di|in modo|con|"
                  r"riferito|usato|spec|sim|ecc|lo stesso|come)\b")

italian = collections.Counter()
for path in sorted(DATA.glob("*/*/pairs.tsv")):
    if path.parent == D:
        continue
    for line in open(path, encoding="utf-8"):
        p = line.split("\t")
        if len(p) > 3 and p[2] == "it":
            italian.update(w.lower() for w in re.findall(r"[^\W\d_]+", p[3]))

text = gzip.open(RAW, "rt", encoding="utf-8").read()
start = text.index("\nabicì: sm.")
body = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text[start:])
rows = []
for para in re.split(r"\n\s*\n", body):
    m = ENTRY.match(" ".join(para.split()))
    if not m:
        continue
    head, rest = m.group(1).strip("!’'"), m.group(2)
    rest = re.sub(r"\([^)]*\)", " ", re.split(r"\s2\.\s", rest)[0])        # first sense only, no marks
    rest = re.sub(r"\b1\.\s*", " ", rest)
    rest = re.sub(r"\b(dimin|accresc|spreg|vezz|pegg|pl|sg|esclam|ital|lett|locuz|indeterm|ecc)\.", r"\1", rest)
    rest = re.split(r":|—|@|\[|\.\s|\.$|;", rest)[0]
    items = [" ".join(i.split()) for i in rest.split(",")]
    items = [i for i in items if i and not SKIP.match(i)]
    if not items or not head:
        continue
    gloss = items[-1]
    gloss = gloss.strip(" ®*•.")
    if not 1 <= len(gloss.split()) <= 3 or not re.fullmatch(r"[a-zà-ÿ' ]+", gloss):
        continue
    if not all(italian[w] >= 3 for w in re.findall(r"[^\W\d_]+", gloss)):
        continue
    rows.append(("vec", head, "it", gloss, "", 0, head[0]))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

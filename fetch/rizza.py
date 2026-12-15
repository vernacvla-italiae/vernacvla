"""Examples, locutions and proverbs of the Vocabolario del dialetto di Pignola (PZ) of Sebastiano Rizza
(Comune di Pignola, 2007), from the OCR of the scan on the Internet Archive. Pignola speaks a Gallo-Italic
dialect of Basilicata, for which there is no code of its own: it goes under luc.

    python fetch/rizza.py <data> [--download]

Within an entry an example follows " - ", "Loc.:" or "Prov.:" and is written "Dialect ‘Italian’" (the
OCR reads the quotes as ‘ ’ “ ” or '), or "Dialect [lett. ‘Italian’]" for proverbs translated word for
word. Entries are the paragraphs of the OCR; group = headword. Examples of one word, with the Italian
longer than three times the dialect or the other way round, or with etymological brackets, are left out.
"""
import gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "lucano", "rizza")
ID = "s.rizza-voc.dial.pign"
RAW = os.path.join(D, "raw", "rizza.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

WORD = re.compile(r"[^\W\d_]+", re.U)
POS = r"(?:s\.\s*[mf£]|v\.|agg\.|avv\.|pron\.|prep\.|cong\.|inter\.|loc\.|num\.|art\.|var\.)"
HEAD = re.compile(r"^-?([^\W\d][\w'’()-]*(?:,? [^\W\d][\w'’]*){0,2}?)\s+(?:e der\. )?" + POS)
EX = re.compile(r"(?:(?<=\s)-{1,2}\s+|(?:Loc|Prov)\.:\s*)(?:(?:Loc|Prov)\.:\s*)?"
                r"((?:(?!\s-{1,2}\s)[^‘“\[\]*:])+?)\s*(?:\[lett\.\s*)?[‘“]((?:(?!\s-{1,2}\s)[^’”‘“\[\]])+?)"
                r"(?:[’”'](?=[\s.,;:!?\]\)-]|$))")


def entries():
    text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
    start = text.find("\nA \n", text.find("Abbreviazioni"))
    for par in re.split(r"\n\s*\n", text[start:]):
        par = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", par)     # words cut at the end of a line
        par = " ".join(par.split())
        if par:
            yield par


rows = []
for par in entries():
    m = HEAD.match(par)
    head = m.group(1) if m else ""
    for dia, it in EX.findall(" " + par):
        dia, it = re.sub(r"^(?:Loc|Prov)\.\s*(?:[a-z]+\.\s*)*", "", dia.strip(" .,;-–")), it.strip(" .,;-–")
        if not dia[:1].isupper() or re.search(r"\bCfr\b|\bLat\b|\bv\. |\d", dia) or re.search(r"[\d/_|]", it) \
                or re.search(r"[/_|@]", dia):
            continue
        if len(WORD.findall(dia)) < 2 or len(WORD.findall(it)) < 1:
            continue
        rows.append(("luc", dia, "it", it, "", 0, head))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

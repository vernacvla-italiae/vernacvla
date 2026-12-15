"""Headwords of Agostino Polito, Vocaboli e modi di dire del dialetto foriano (Forio d'Ischia, Carimma
editore), each with its first Italian gloss, from the OCR of the scan on the Internet Archive. The
dialect of Ischia goes under nap.

    python fetch/polito_forio.py <data> [--download]

An entry is "HEADWORD: gloss, more glosses. Examples and notes", the headword in capitals (the OCR reads
the apostrophe of a truncated infinitive, ACCATTA', as ?, ” or ’). The headword is lowercased, its
final apostrophe written as a grave accent (accattà), and paired with the gloss up to the first comma,
full stop or semicolon when that is one to four plain lowercase words; glosses that are explanations
("cioè ...", "si dice ...") or quotations are left out. The examples of the book mix Italian and the
dialect with no mark between them and are not used. group = initial letter. clean=0.
"""
import gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "polito-forio")
ID = "vocaboli-e-modi-di-dire-del-dialetto-foriano"
NAME = "VOCABOLI%20E%20MODI%20DI%20DIRE%20DEL%20DIALETTO%20FORIANOI%20-%20AGOSTINO%20POLITO_djvu.txt"
RAW = os.path.join(D, "raw", "polito_forio.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{NAME}", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

ENTRY = re.compile(r"^([A-ZÀ-Ý][A-ZÀ-Ý' ]{1,30}?)\s*(['’”\"?]{0,2})\s*:\s*(.*)$")
GRAVE = {"A": "à", "E": "è", "I": "ì", "O": "ò", "U": "ù"}
SKIP = ("cioè", "si ", "detto", "è ", "come", "quando", "di ", "il ", "la ", "lo ", "un ", "una ", "non ",
        "tipo", "termine", "parola", "voce", "modo", "espressione", "u ", "o ", "na ", "nu ")

text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
text = text[text.find("VOCABOLI DIALETTALI"):]
rows = []
for ln in text.split("\n"):
    m = ENTRY.match(ln.strip())
    if not m:
        continue
    head, mark, rest = m.group(1).strip(), m.group(2), m.group(3)
    if " - " in head or len(head) < 3 or not head.replace(" ", "").isalpha():
        continue
    head = head.lower()
    if mark and head[-1].upper() in GRAVE:
        head = head[:-1] + GRAVE[head[-1].upper()]
    gloss = re.split(r"[,.;:(]", rest)[0].strip()
    gloss = gloss[:1].lower() + gloss[1:]
    if not re.fullmatch(r"[a-zàèéìòóù' ]+", gloss) or not 1 <= len(gloss.split()) <= 4 \
            or gloss.startswith(SKIP) or gloss == head:
        continue
    rows.append(("nap", head, "it", gloss, "", 0, head[0]))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

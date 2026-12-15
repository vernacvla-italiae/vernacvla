"""Usage examples of the Vocabolario milanese-italiano of Francesco Angiolini (Torino, Paravia, 1897), from the OCR of
the University of Toronto scan on the Internet Archive.

    python fetch/angiolini.py <data> [--download]

After the headword and its Italian sense, an entry gives examples as "Milanese phrase = Italian phrase", separated
by ";" ("on poo de svago ógni tànt el fa ben = un po' di svago ogni tanto fa bene"), and numbered locutions as
"1) Milanese = Italian ; explanation". The Milanese phrase is the text between the last ";", ":", "." or ")" and the
"="; the Italian runs to the next ";", ":" or full stop. The headword lines themselves ("svago, s. m. = svago") are
left out. The OCR misreads Angiolini's ü (as ii), some accents and letters, so a pair is kept only if both sides are
plain words (no digits, no stray capitals or marks), the Milanese has no "ii" (a misread ü) and no word that occurs
only once in the book with an unlikely cluster, and the Italian has no Milanese word: clean=0, group = headword.
"""
import collections, gzip, re, sys, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "vocabolariomilan00angiuoft"
OUT = data_dir() / "lombardo" / "angiolini"
RAW = OUT / "raw" / "angiolini_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))

WORD = re.compile(r"[^\W\d_]+")
GRAM = re.compile(r"(?:^|[\s,*])(?:s|v|agg|avv|prep|cong|interiez|pron|part|rifl|att|neutr|intr|pl|m|f)\.(?:\s|$)")
LETTERS = re.compile(r"[a-zA-ZàèéìòóùÀÈÉÌÒÓÙ'’ ,!?]+")
ODD = re.compile(r"[ywkxq](?!u)|[^aeiouàèéìòóù\s']{4}|(.)\1\1", re.I)
MILANESE = re.compile(r"\b(?:el|minga|ona|on|sont|gh|g'|mi|ti|lù|lee|nün|nun|nò|sò|gh'è|l'è|pù|anmò|adèss|semper)\b",
                      re.I)

lines = [l.strip() for l in gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace").split("\n")]
start = next(i for i, l in enumerate(lines) if re.match(r"^a,\s", l) or re.match(r"^A\s*,\s*s\.\s*m", l))
text, head, paras = [], "", []
for l in lines[start:]:
    if not l:
        if text:
            paras.append(" ".join(text)); text = []
        continue
    if re.fullmatch(r"[\W\d]+|[A-ZÀ-Ü\s—-]{1,40}|.{1,3}", l):
        continue                                       # page numbers, running heads, stray marks
    text.append(l)
paras.append(" ".join(text))
rows = []
FREQ = collections.Counter()
joined = []
for p in paras:
    p = re.sub(r"(\w)[-¬]\s+(\w)", r"\1\2", p)        # words cut at the end of a line
    p = " ".join(p.split())
    joined.append(p)
    FREQ.update(w.lower() for w in WORD.findall(p))


ITALIAN = re.compile(r"\b(?:nelle|delle|della|dello|degli|sono|questo|quello|molto|essere|anche|usiamo|frasi)\b|"
                     r"\w(?:iamo|ione)\b", re.I)


def fix(s):
    """Systematic misreadings: "dna" for ona, a word-initial é for s, "eeh"/"ceh" for cch."""
    s = re.sub(r"\bdna\b", "ona", s)
    s = re.sub(r"(?<![\w'])é(?=[a-zàèìòóù])", "s", s)
    return re.sub(r"(?:ee|ce)h\b", "cch", s)


def misread(s):
    return any(FREQ[w.lower()] <= 1 and ODD.search(w) for w in WORD.findall(s) if len(w) >= 4)


for p in joined:
    m = re.match(r"([^\s,]+)\s*,?\s*\*?\s*(?:[a-zA-Z]{1,6}\.\s*)+=", p)
    if m:
        head = m[1].strip(",.*")
    for eq in re.finditer(r"\s=\s", p):
        left, right = p[:eq.start()], p[eq.end():]
        cut = max(left.rfind(c) for c in ";:.)")
        mil = fix(left[cut + 1:].strip())
        it = re.split(r"\s*[;:]\s*|\.(?:\s|$)|\s=\s", right)[0].strip(" ,.")
        if GRAM.search(" " + mil) or cut < 0 and p.startswith(mil):
            continue                                   # the headword with its grammar label
        if not LETTERS.fullmatch(mil) or not LETTERS.fullmatch(it):
            continue
        if re.search(r"\s[A-ZÀ-Ü]|[a-zà-ù][A-ZÀ-Ü]|,\S|\s'|\bii|ii\b|ii", mil) or re.search(r"[a-zà-ù][A-ZÀ-Ü]", it):
            continue
        nm, ni = len(WORD.findall(mil)), len(WORD.findall(it))
        if not (2 <= nm <= 25 and 2 <= ni <= 30) or mil.lower() == it.lower():
            continue
        if re.search(r"\s(?:di|a|da|in|con|per|il|lo|la|le|i|gli|e|o|del|della|delle|dei|degli|al|alla|alle|ai|agli|nel|nella|sul|sulla|un|una|che|ed|non)$", it):
            continue                                   # the Italian is cut by a page break
        if re.search(r"[àèìòù]\w|[àèéìòóù]{2}|[éó]", it) or re.search(r"[àèéìòóù]{2}|\w[àèìòù]\w*[àèìòù]", mil):
            continue                                   # accents that the OCR put in the wrong place
        if misread(mil) or misread(it) or MILANESE.search(it) or ITALIAN.search(mil) or \
                re.search(r"\bsim\b|\becc\b|Vedi", it):
            continue
        rows.append(("lmo", mil, "it", it, "", 0, head))
write(OUT, rows)

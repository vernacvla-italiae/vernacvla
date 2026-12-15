"""Phrases of the Vocabolario trentino-italiano of Vittore Ricci (Trento, 1904), from the OCR of the
scan on the Internet Archive.

    python fetch/ricci_trentino.py <data> [--download]

An entry opens a line with a lowercase headword and its Italian equivalents after a spaced hyphen
("esca - esca, anco fig. per allettamento."); its phrases follow, each starting with a capital and
written "Trentino phrase - Italian phrase." ("Metter l'e. - inescare (l'amo)."), where an initial
with a period stands for the headword on the Trentino side and for the first Italian equivalent on
the Italian side. The text between two spaced hyphens is the Italian of one phrase followed by the
Trentino of the next, split at the last sentence end before a capital; the Italian is also cut at
its first sentence end, and an Italian that ends on an article or a preposition (where the OCR
lost an italic word) is left out. Remarks in parentheses,
cross references (V.), grammatical labels and synonyms after a semicolon are dropped, and phrases
with an initial that does not match the headword are left out. Single words are not kept. The
OCR has errors, so the pairs are marked as not clean; group is the headword.
"""
import gzip, json, os, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

ID = "VocabolarioTrentino"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "veneto" / "ricci-trentino"
RAW = D / "raw" / (ID + ".txt.gz")

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    time.sleep(1)
    RAW.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))

L = "a-zàáèéìíòóùúç"
HEAD = re.compile(rf"^[•'♦\"*\s]*([{L}][{L}']+)(?:\s*,\s*[{L}][{L}']*)*\s*(?:\.\s|-\s)")
SEP = re.compile(r"\s+[-–—]\s+")
BOUND = re.compile(r"[.!?]\s+(?=[A-ZÀ-ÝÒ«])")
INIT = re.compile(r"(?<![\w'])([A-Za-zÀ-ÿ])\.(?=[\s,;:!?)]|$)")
LABEL = re.compile(r"\b(?:fig|scherz|volg|spreg|prov|anco|anche|iron|es|etc|ecc|sost|ag|avv|v)\.", re.I)
END = re.compile(r"\s(?:il|lo|la|le|gli|i|di|da|de|in|a|e|o|ad|per|con|su|un|una|del|della|al|alla|far|fare|dar|dare)$")
BAD = re.compile(r"[\d{}\[\]<>|■=*•♦\\/^~#%&@_]|\bV\.|\bcfr\b")


def text():
    t = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
    t = t.replace("’", "'").replace("¬", "-")
    t = re.sub(rf"([{L}])-\s*\n\s*([{L}])", r"\1\2", t)          # words cut at the end of a line
    lines = [" ".join(l.split()) for l in t.split("\n")]
    i = next(k for k, l in enumerate(lines) if l.startswith("a - prep."))
    return lines[i:]


def entries(lines):
    head, body = None, []
    for l in lines:
        m = HEAD.match(l)
        if m and not l[0].isupper():
            if head:
                yield head, " ".join(body)
            head, body = m.group(1), [l]
        elif head and l:
            body.append(l)
    if head:
        yield head, " ".join(body)


def expand(s, letter, word):
    """Replace the initial of the headword (or of its Italian) with the word; None if another
    initial is left."""
    def rep(m):
        if m.group(1).lower() != letter:
            raise ValueError
        return word.capitalize() if m.group(1).isupper() else word
    try:
        return INIT.sub(rep, s)
    except ValueError:
        return None


def clean(s):
    s = re.sub(r"\([^()]*\)|\{[^{}]*\}", " ", s)
    s = " ".join(s.split()).strip(" .,;:-")
    return s


rows = []
for head, body in entries(text()):
    parts = SEP.split(body)
    if len(parts) < 3:
        continue
    gloss = re.split(r"[,;.(]", BOUND.split(parts[1])[0])[0].strip()
    gw = gloss.split()[0].lower() if gloss.split() else ""
    for k in range(1, len(parts) - 1):
        b = list(BOUND.finditer(parts[k]))
        if not b:
            continue
        dial = parts[k][b[-1].end():]
        ital = parts[k + 1]
        nb = list(BOUND.finditer(ital))
        if k + 1 < len(parts) - 1 and not nb:
            continue
        if nb:
            ital = ital[:nb[0].start() + 1]
        ital = ital.split(";")[0]
        if re.search(r"\b(?:etc|ecc)\b", ital):
            continue
        dial = expand(" ".join(dial.split()), head[0], head)
        ital = expand(" ".join(ital.split()), gw[:1], gw) if gw else ital
        if not dial or not ital:
            continue
        dial, ital = clean(dial), clean(ital)
        if LABEL.search(dial) or BAD.search(dial) or BAD.search(ital) or "(" in dial + ital or ")" in dial + ital:
            continue
        if len(dial.split()) < 2 or re.search(r"(?<![\w'])[a-zA-Z](?![\w'])", dial) and not re.search(r"(?<![\w'])[aeoAEOèé](?![\w'])", dial):
            continue
        ital = LABEL.sub("", ital).strip(" ,.;:")
        if not ital or ital.lower() == dial.lower() or END.search(ital) or len(ital) < 4:
            continue
        rows.append(("vec", dial, "it", ital, "", 0, head))
write(D, rows)

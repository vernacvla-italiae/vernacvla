"""Words and phrases of the Nuovo dizionario usuale tascabile del dialetto bolognese colla corrispondente lingua
italiana of Mariano Aureli (Bologna, Chierici, 1851, public domain), from the OCR of the Google scan on the
Internet Archive.

    python fetch/aureli_bolognese.py [<data>] [--download]

The pocket dictionary writes each entry, and each phrase inside it, as "Bolognese - Italian, synonyms."
("Bruntlàr - Brontolare, borbottare.", "Lemma sourda - Lima stucca, ingordina.", "Èsser in lènea - Cordeggiare"),
the dash read by the OCR as "-", "•", "«" or "^". An entry starts on a line opening with a capitalised word
followed by a dash; inside an entry a phrase starts after a full stop. The pair kept is the Bolognese side with the
first Italian rendering (of a list of one- or two-word synonyms only the first); a phrase is kept only if it\ncontains the first 3 letters of its headword (otherwise it was cut by the margin or run into another entry). Cross references ("V. ..."),
sides cut by the left margin of the scan (lowercase start), Italian with a word unknown both to the book and to the
Italian side of the other sources, Bolognese words read only once in the book and absent from the Emilian side
of the other sources (most such words are misread), Bolognese words with misread letters (digits, stray capitals, "ii", "rn")
and Bolognese sides with a word of 4 letters or more ending in -o (Bolognese drops it: such a side is Italian)
are left out. The OCR has errors: clean=0, group = entry headword.
"""
import collections, gzip, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon

ID = "nuovodizionario00auregoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "aureli-bolognese"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))

WORD = re.compile(r"[^\W\d_]+")
SEP = r"(?:\s*[-•«^=]\s+|\s+[-•«^=]\s*|\s*\.-\s*)"
# a capitalised Bolognese side of up to 6 words, then the dash
SIDE = r"[A-ZÀ-ÝÈÉÒÓ][^\W\d_]*['’]?(?:\s+[^\W\d_]+['’]?){0,5}"
ENTRY = re.compile(rf"^[*•'\"\s]*({SIDE}){SEP}(\S.*)$")
PHRASE = re.compile(rf"^({SIDE}){SEP}(\S.*)$")
NOT_IT = re.compile(r"^(?:V|Y|Vedi|Vale|Si dice|Dicesi|Detto|T|Term|Fig|Flg|fig|Così|Lo stesso)\b")
TWO = set("a e o è i il lo la le di da in su un ai al ad ed ne ci si mi ti vi se ma tu me te no".split())
SHORT = r"il|lo|la|le|gli|i|di|da|in|su|un|una|uno|ai|al|del|della|per|con|a|e|o|che|non|ad|ed"


def clean_ocr(l):
    l = l.replace("’", "'").replace("*", "'")
    l = re.sub(r"\beh'", "ch'", l)
    l = re.sub(r"\bdia\b", "dla", l)                    # "dla" (della) read as "dia"
    l = re.sub(r"\s+([,;.])", r"\1", l)
    return " ".join(l.split())


def fold(s):
    return unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode()


def entries(text):
    """(headword, entry text) for each entry, its lines joined (words cut at the end of a line rejoined)."""
    cur = None
    for raw in text.splitlines():
        l = clean_ocr(raw)
        if not l or re.fullmatch(r"[\W\d]*|[A-ZÀ-Ý\W\d]{3,}|—?\s*\d+\s*—?", l):     # page numbers, running heads
            continue
        m = ENTRY.match(l)
        if m:
            if cur:
                yield cur
            cur = l
        elif cur is not None:
            cur = cur[:-1] + l if re.search(r"[^\W\d_]-$", cur) else cur + " " + l
    if cur:
        yield cur


def phrases(e):
    """(Bolognese, Italian text) for the entry and for each phrase inside it."""
    for seg in re.split(r"(?<=[.;!?])\s+(?=[A-ZÀ-Ý])|\s+[9|]\s+(?=[A-ZÀ-Ý])", e):
        m = PHRASE.match(seg)
        if m:
            yield m[1], m[2]


def dialect_lexicon(data, lang, exclude=()):
    """Word counts of the variety side of the other pairs.tsv of lang (the Bolognese spelled by the other
    dictionaries vouches for a headword that the book prints only once)."""
    exclude = {pathlib.Path(e).resolve() for e in exclude}
    c = collections.Counter()
    for f in pathlib.Path(data).glob("*/*/pairs.tsv"):
        if f.parent.resolve() in exclude:
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            for line in h:
                p = line.split("\t")
                if len(p) >= 4 and p[0] == lang:
                    c.update(w.lower() for w in WORD.findall(p[1]))
    return c


def first_rendering(it):
    it = re.split(r"\.(?!\w)|;|\(|:|\s[-•«^]\s", it + " ")[0]
    it = re.sub(r",?\s+(?:e\s+)?(?:fig|flg|met|metaf|T|ecc)\b.*$", "", it).strip(" ,.")
    parts = [p.strip() for p in it.split(",") if p.strip()]
    if not parts:
        return ""
    if len(parts) > 1 and all(len(WORD.findall(p)) <= 2 for p in parts):
        return parts[0]                                  # a list of synonyms
    return ", ".join(parts)


def main():
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    start = text.find("ARRICCHITO DI MOLTISSIME")
    text = text[start:] if start > 0 else text
    freq = collections.Counter(w.lower() for w in WORD.findall(text))
    lex = italian_lexicon(DATA, exclude=[D])
    eml = dialect_lexicon(DATA, "eml", exclude=[D])

    def bad_it(s):
        ws = [w.lower() for w in WORD.findall(s)]
        if not ws or re.search(r"[^\w\s',]|\d|_|[a-zà-ý][A-ZÀ-Ý]|\b[A-ZÀ-Ý]{2}|'(?:\s*[A-ZÀ-Ý]|$)|\bI\s[a-z]", s):
            return True
        if any(len(w) <= 2 and w not in TWO for w in ws):
            return True
        unk = sum(1 for w in ws if len(w) >= 3 and lex[w] < 3 and freq[w] < 3)
        return unk > (1 if len(ws) >= 5 else 0) or not any(lex[w] >= 3 for w in ws if len(w) >= 3)

    def bad_bo(s):
        if re.search(r"[^\w\s']|\d|_|[a-zà-ý][A-ZÀ-Ý]|\b[A-ZÀ-Ý]{2}|ii|rn|[yxwk]|^[^\W\d_]'|\s'", s):
            return True
        if any(len(w) >= 4 and w[-1] == "o" for w in WORD.findall(s.lower())):
            return True
        return any(freq[w.lower()] < 2 and eml[w.lower()] < 1 for w in WORD.findall(s) if len(w) >= 3)

    rows = []
    for e in entries(text):
        head = ENTRY.match(e)[1]
        for bo, it in phrases(e):
            bo = bo.strip(" ,.;:'")
            if re.search(r"\s[A-ZÀ-Ý]|\s(?:del|dla|dal|al|la|el|i|a|in|da|ed|e|d|ar|t)$", bo):
                continue                                 # a capital inside (misread), or a phrase cut short
            if bo != head and (len(fold(head)) < 3 or fold(head)[:3] not in fold(bo)):
                continue                                 # a phrase cut by the margin, or run into another entry
            if NOT_IT.match(it) or re.search(r"\bV\.\s", it[:6]):
                continue
            it = first_rendering(it)
            if not it[:1].isupper() or NOT_IT.match(it) or not bo[:1].isupper():
                continue
            if re.search(rf"\s(?:{SHORT})$", it, re.I) or len(WORD.findall(it)) > 15:
                continue
            if re.search(r"ai$", bo) and re.search(r"al[ei]$", it):
                continue                                 # "Naturai" for "Naturàl": the final l read as i
            if bad_bo(bo) or bad_it(it):
                continue
            rows.append(("eml", bo, "it", it, "", 0, head))
    D.mkdir(parents=True, exist_ok=True)
    write(D, rows)


if __name__ == "__main__":
    main()

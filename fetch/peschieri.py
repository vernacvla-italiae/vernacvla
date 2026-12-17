"""Phrases of the Dizionario parmigiano-italiano of Ilario Peschieri (Parma, Blanchon, 1836, "rifuso, corretto,
accresciuto", public domain), volume 1 (A-G), from the OCR of two Google scans of it on the Internet Archive.

    python fetch/peschieri.py [<data>] [--download]

A phrase of an entry is a paragraph opening with a long dash, written "— Parmesan phrase, Italian rendering s. m.
Comment." ("— Bagnar el ròst, Pillottare l'arrosto", "— Senza fall, Senza fallo"); the pair kept is the Parmesan
phrase up to the first comma (or full stop) with the Italian up to the part of speech, the first full stop,
semicolon, colon or bracket. Cross references ("V. ..."), phrases with no Italian equivalent ("...."), Parmesan sides
with words ending in -o and pairs with misread words are left out: a Parmesan word of 3 letters or more is taken as
misread when read fewer than 4 times in the two scans (two copies of the same edition, read separately by the OCR)
and in the Parmesan side of emiliano/malaspina and emiliano/pariset, an Italian word when read fewer than 3 times in
the scans and in the Italian side of the other sources of data/ (one allowed in an Italian side of 4 words or more).
Misreadings that recur are mended (see mend, which also drops the part of speech "avv." misread "aw", "avr",
"ra"), pairs whose Italian ends cut off or in a misread short word, or whose Parmesan has a misread word
(OCR_PARMESAN, HAND_DROP, checked by hand), are left out, and pairs with a "k" in the Parmesan, a letter tripled or a word of
consonants alone ("Df", "bd", but "pr") are left out. A phrase read in both scans is taken once. The OCR has errors, so the pairs are not clean;
group is the last headword the OCR recognised above the phrase, often a neighbouring one.
"""
import collections, gzip, re, sys, pathlib, time, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon

IDS = ["dizionarioparmi01unkngoog", "dizionarioparmi00pescgoog"]   # two copies of volume 1 (A-G)
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "peschieri"
RAW = [D / "raw" / f"{i}_djvu.txt.gz" for i in IDS]

if "--download" in sys.argv:
    RAW[0].parent.mkdir(parents=True, exist_ok=True)
    for i, path in zip(IDS, RAW):
        if path.exists():                             # resumable
            continue
        u = f"https://archive.org/download/{i}/{i}_djvu.txt"
        path.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))
        time.sleep(1)

WORD = re.compile(r"[^\W\d_]+")
JOIN = re.compile(r"(\w)[-¬]\s*\n\s*(\w)")            # words cut at the end of a line
DASH = re.compile(r"^\W{0,3}[—–]\W{0,3}\s*(?=[A-ZÀ-Ýa-zà-ý'’])")
HEAD = re.compile(r"^([A-ZÀ-Ý][^\s,.]{1,25})\s*,\s*[A-ZÀ-Ý]")  # "Guarnir , Guarnire v. a."
POS = re.compile(r"\s(?:s\.|v\.\s*[an]|v\.\s*n|agg\.|avv\.|add\.|prep\.|interj|cong\.|pron\.|part\.|m\.\s*avv)")
SHORT_END = {"su", "dì", "di", "qui", "giù", "sì", "no", "tu", "me", "te", "sé", "fa", "va", "ve", "ce", "ne"}
OCR_PARMESAN = {"trir", "coir", "uh", "erica", "crlst"}  # misread Parmesan words the counts let through
HAND_DROP = {"Cattiva cera", "Ei pu beli dla ea", "Per dir poc bon"}   # checked by hand: garbled or a gloss
NOT_IT = re.compile(r"(?:V|Y|Vale|Vedi|Si dice|Dicesi|Detto|Lo stesso|Cioè|Sorta|Specie|Modo|Così|Cosi|Figurat|Fig)\b")


def units(text):
    """(headword, phrase paragraph) for each paragraph opening with a long dash."""
    text = JOIN.sub(r"\1\2", text).replace("*", "'").replace("’", "'")
    head, cur = "", None
    for l in text.splitlines():
        l = " ".join(l.split())
        m = DASH.match(l)
        h = HEAD.match(l)
        if m or h or not l:
            if cur:
                yield head, cur
            cur = None
        if m:
            cur = l[m.end():]
        elif h:
            head = h[1]
        elif l and cur is not None:
            cur += " " + l


def key(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if c.isalpha())


def phrases(text):
    for head, u in units(text):
        if "...." in u or ". . ." in u:
            continue
        m = re.match(r"^([^,.;:()]{3,80}?)\s*[,.]\s+(.*)$", u)
        if not m:
            continue
        d, rest = m[1].strip(), m[2]
        it = re.split(r"(?<=[^A-Z])\.\s|;|\(|:", rest + " ")[0]
        p = POS.search(" " + it)
        if p:
            it = (" " + it)[:p.start()]
        it = re.split(r",?\s+(?:cioè|e più|e pih|e per|per metaf|figurat)\b", it)[0]
        it = re.sub(r"\s+y\s+", ", ", it.strip(" .,"))                 # "y" is a misread comma
        it = re.sub(r"(?:\s+(?:s|f|m|a|n|v|V|y|T|agg|avv|add|ecc)\b\.?)+\s*$", "", it).strip(" .,")
        d, it = mend(d, it)
        yield head, d, it


def mend(d, it):
    """Undo the misreadings the OCR makes over and over: Parmesan "dla" (della) read "dia", "ch'" read "eh'";
    Italian "il" read "U", "delle" read "dette", "dell'" read "delt"; and the tail of the entry left over
    (", a'" of the feminine, "dicesi")."""
    d = re.sub(r"\bdia\b", "dla", d)
    d = re.sub(r"\beh'", "ch'", d)
    it = re.sub(r"(?<=\s)U(?=\s)", "il", it)
    it = re.sub(r"\bdette (?=\w+[ie]\b)", "delle ", it)
    it = re.sub(r"\bdelt (?=[aeiou])", "dell'", it)
    it = re.sub(r"\s*(?:,\s*a'|\bdicesi)$", "", it).strip(" .,")
    it = re.sub(r"\s+(?:aw|avr|avv|ra)\.?$", "", it).strip(" .,")       # "avv." read "aw", "avr", "ra"
    return d, it


def good(d, it, lex):
    if not d[:1].isupper() or not it[:1].isupper() or NOT_IT.match(it):
        return False
    wd, wi = WORD.findall(d), WORD.findall(it)
    if not (2 <= len(wd) <= 15 and 1 <= len(wi) <= 20) or len(wi) == 1 and len(it) < 4:
        return False
    if any(len(w) >= 4 and w[-1] == "o" for w in (x.lower() for x in wd)):   # Parmesan drops final -o
        return False
    if "k" in d.lower() or re.search(r"(\w)\1\1", d + " " + it):      # "Andkr", "cantttccio": misread
        return False
    if any(re.fullmatch(r"(?i)[b-df-hj-np-tv-z]{1,3}", w) and w.lower() != "pr" for w in (d + " " + it).split()):
        return False                                  # a stray "Df rg", "bd": consonants alone (but "pr", per)
    if re.search(r"[^\w\s'!?,]|\d|_|\w[A-Z]|\b(?![AEIOUaeiouòàèé])\w\b(?!')", d + " " + it):
        return False
    if any(not re.fullmatch(r"(?i)(?:d|l|un|de|co|po|pie|e|a|da|ne|su|i|che|quell|dell|nell|all|sull|dall|coll|"
                            r"bell|quest|sant|tutt|nient)'", w) for w in re.findall(r"\S*'\S*", it)):
        return False                                  # an apostrophe the OCR put inside an Italian word
    if re.search(r"\s(?:in|di|a|da|con|per|il|la|lo|le|i|gli|un|una|e|o|del|della|che|non)$", it):
        return False                                  # cut off after a function word (", una gioja , un")
    last = WORD.findall(it)[-1].lower()
    if len(last) <= 2 and last not in SHORT_END or re.search(r"(?:^|\s)é(?:\s|$)", it):
        return False                                  # a misread tail ("Ce Sembianza di ma", "Ti re", "é è")
    if any(w.lower() in OCR_PARMESAN for w in WORD.findall(d)) or d in HAND_DROP:
        return False
    unk = sum(lex[w.lower()] < 3 for w in wi if len(w) >= 3)
    return unk <= (1 if len(wi) >= 4 else 0)


if __name__ == "__main__":
    texts = [gzip.decompress(p.read_bytes()).decode("utf-8", "replace") for p in RAW]
    lex = italian_lexicon(DATA, [D])
    dial = collections.Counter()
    for t in texts:                                   # the book's own words count on both sides
        words = [w.lower() for w in WORD.findall(JOIN.sub(r"\1\2", t))]
        lex.update(words)
        dial.update(words)
    for f in ("malaspina", "pariset"):                # and the Parmesan side of the other Parmesan dictionaries
        with open(DATA / "emiliano" / f / "pairs.tsv", encoding="utf-8") as h:
            for line in h:
                dial.update(w.lower() for w in WORD.findall(line.split("\t")[1]))
    rows = {}
    for t in texts:
        for head, d, it in phrases(t):
            if good(d, it, lex) and all(dial[w.lower()] >= 4 for w in WORD.findall(d) if len(w) >= 3):
                rows.setdefault(key(d), ("eml", d, "it", it, "", 0, head))
    write(D, rows.values())

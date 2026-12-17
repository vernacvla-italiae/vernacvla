"""Phrases of the Vocabolario mantovano-italiano of Francesco Cherubini (Milano, Bianchi, 1827, public domain), from
the OCR of the Google scan on the Internet Archive -> emiliano/cherubini-mantovano (lang eml, as Mantua is in
zuccagni_orlandini.py and wikiquote_proverbi.py; papanti.py puts it under lmo).

    python fetch/cherubini_mantovano.py [<data>] [--download]

The book has the layout of Cherubini's Milanese dictionary (fetch/cherubini.py): a phrase of an entry is a paragraph
of its own, "Mantuan phrase. Italian rendering. Comment." ("Tutt i tropp i è tropp. Ogni troppo è troppo", "Andar
al sparaver. Capitar male", "Chi tropp indusia magna l'arost fredd. Chi tardi arriva trova il diavol nel catino"),
read by _periodvocab.py. On top of it, Italian sides with a word ending in a consonant other than l, n, r or with an
apostrophe that is not an elision (both are OCR debris or a Mantuan word run into the Italian), Italian sides with
k, w, x, y, a question mark, a j before a consonant or a comma not followed by a space, Italian sides that end on an
article, a preposition or a conjunction, and Mantuan sides with a stray letter at the end are left out, and so are
the Italian sides with a word found in no other Italian side of data/ and the rows dropped by kept() (OCR
headwords, variant pairs, words split in two). The OCR has errors, so the pairs are not clean; group is the
headword above the phrase.
"""
import gzip, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon, pairs, WORD

ID = "vocabolariomant01chergoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "cherubini-mantovano"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"
FN = {"al", "la", "el", "in", "da", "d", "l", "a", "i", "e", "o", "s", "t", "m", "g", "ch", "gh", "an", "ag", "am",
      "at", "as", "ad", "ai", "fa", "va", "sa", "pò", "mi", "ti", "sì", "no", "lu", "le", "là", "lì", "qui", "so"}
IT2 = {"a", "e", "ed", "o", "od", "i", "il", "lo", "la", "le", "gli", "un", "di", "da", "in", "su", "ci", "si", "mi",
       "ti", "vi", "ne", "no", "ma", "se", "va", "fa", "dà", "è", "ha", "ho", "tu", "io", "re", "me", "te", "sé", "al",
       "ai", "ad", "né", "l", "d"}
# Mantuan sides checked by eye whose pair is misaligned, truncated or OCR-garbled although every test passes
DROP = {"Cantar la diana", "Menar le mani", "Far bocca dh ridar", "Uà passa", "Grass bodenfi", "Intesta com'è on mul",
        "Toss cagnina", "Andar a quart", "Balla rin da corda", "Za vati in", "A ss da refus", "Nostra a",
        "Pess persagh", "Sfrisar la peli", "Frach d' hot", "Aver dal possess", "Chi fa a so moeud scampa dies ann da più"}
ELISION = re.compile(r"(?i)l|d|un|dell|dall|nell|sull|all|coll|quest|quell|c|s|m|t|v|n|bell|sant|tutt|com|"
                     r"pover|mezz|po|de|e|ne|a|co|me|te|se|ve|fa|da|va|di|ch|anch|gl|ogn|buon|grand|nessun|qualch")

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))


def keep(d, it):
    ws = WORD.findall(it)
    if any(len(w) >= 3 and w[-1].lower() not in "aeiouàèéìòóùlnr" for w in ws):
        return False
    if it.rstrip()[-1:] in "'’" or re.search(r"[’']", it.replace(" ", "")) and not all(
            ELISION.fullmatch(m) for m in re.findall(r"(\w*)[’']", it)):
        return False
    if re.search(r"[ykwxYKWX?]|,\S|\b(?:tt|nn)|j[^aeiouàèìòù]", it):         # letters Italian does not have, OCR debris
        return False
    if re.search(r"\s(?:un|uno|una|le|gli|i|il|lo|la|come|al|ai|alle|agli|nel|nelle|sul|dal|col|del|delle|degli|"
                 r"alla|allo|della|dello|di|a|da|in|per|con|e|o|sulla|sullo|nella|nello|dalla|dallo|colla|dei|nei|"
                 r"sui|su|tra|fra|che|non)$", it):
        return False
    if re.search(r"(\w)\1\1|[^\w\s'’,!?-]", d + " " + it):
        return False
    last = d.split()[-1].lower().strip("'’")
    return not (len(last) <= 2 and last not in FN)


def letters(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode())


def kept(rows):
    """Second pass on (mantuan, italian, headword): drops the headwords that are OCR debris ("^^cianzàr", "t86",
    "BocGon"), the variants of a word given as the phrase ("Monga e Monaga", "Dar o Far la baja") and the single
    words the OCR split in two ("Scu della", "Già velia"): two tokens, the first of at most 3 letters ending in a
    vowel and found nowhere else in the table. It also drops the phrases that do not contain the first 3 letters of
    their headword ("Mettar in gajofa" under "Pollehbro", "Occ da falchett" under "Zij"): the real headword was lost
    to the OCR and the phrase was attached to a neighbouring entry, and these rows carry most of the damage. Then
    OCR debris: Italian words of 1-2 letters that Italian does not have ("u", "Ja") or ending in a double consonant
    ("inn"), and Mantuan sides with "dh", "eoa", a final "ccb", a comma inside a word or an apostrophe inside
    their first word other than s'c ("F'ar", "Pi'gar"); and the rows of DROP."""
    rows = list(rows)
    seen = {}
    for d, _, h in rows:
        for w in set(re.findall(r"\w+", (d + " " + h).lower())):
            seen[w] = seen.get(w, 0) + 1
    for d, i, h in rows:
        if re.search(r"[^\w\s'’]|[\d_]|\w[A-Z]", h) or re.search(r" o |^\S+ e \S+$| e [A-Z]", d):
            continue
        if d in DROP or letters(h)[:3] not in letters(d):
            continue
        if any(len(w) <= 2 and w.lower() not in IT2 for w in re.findall(r"\w+", i)) or re.search(r"(\w)\1\b", i):
            continue
        if re.search(r"dh|eoa|ccb\b|\w ?,\w|^(?![Ss]'c)\w{1,2}'\w", d):
            continue
        t = d.lower().split()
        if len(t) == 2 and len(t[0]) <= 3 and t[0][-1] in "aeiouàèéìòóù" and t[0] not in FN and seen.get(t[0]) == 1:
            continue
        yield re.sub(r"\bd'ia\b", "d'la", d), re.sub(r"\s+,", ",", i), h       # OCR "ia" for "la"


if __name__ == "__main__":
    text = re.sub(r"\s*\.{3,}\s*", ". ", gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace"))
    lex = italian_lexicon(DATA, [D])
    rows = (("eml", d, "it", i, "", 0, h) for d, i, h in kept(        # every Italian word attested elsewhere in data/
        (d, i, h) for d, i, h in pairs([text], 2, 3, lex) if keep(d, i)
        and all(lex[w.lower()] for w in WORD.findall(i) if len(w) >= 3)))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

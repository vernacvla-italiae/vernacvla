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
article, a preposition or a conjunction, and Mantuan sides with a stray letter at the end are left out. The OCR has
errors, so the pairs are not clean; group is the headword above the phrase.
"""
import gzip, re, sys, pathlib, urllib.request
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
                 r"alla|della|di|a|da|in|per|con|e|o)$", it):
        return False
    if re.search(r"(\w)\1\1|[^\w\s'’,!?-]", d + " " + it):
        return False
    last = d.split()[-1].lower().strip("'’")
    return not (len(last) <= 2 and last not in FN)


if __name__ == "__main__":
    text = re.sub(r"\s*\.{3,}\s*", ". ", gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace"))
    rows = (("eml", d, "it", i, "", 0, h) for d, i, h in pairs([text], 2, 3, italian_lexicon(DATA, [D]))
            if keep(d, i))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

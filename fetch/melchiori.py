"""Phrases of the Vocabolario bresciano-italiano of Giovan Battista Melchiori (Brescia, Franzoni, 1817, 2 volumes,
public domain), from the OCR of the University of Illinois scans on the Internet Archive.

    python fetch/melchiori.py [<data>] [--download]

A phrase of an entry is a paragraph opened by a section sign, "§ Brescian phrase. Italian rendering. Comment." ("§ Fa
cana. Dare in nulla"), and the OCR reads the sign as "§", "^", "5", "(J" and the like: those marks are taken away and
the paragraphs are read by _periodvocab.py, which keeps the phrase with the Italian up to the first full stop,
semicolon, colon or bracket. A Brescian word is taken as misread when read only once in the two volumes, an Italian
word when read fewer than 3 times there and in the Italian side of the other sources of data/. On top of that, pairs
whose Italian side has a word ending in a consonant other than l, n, r or an apostrophe that is not an elision, ends
on an article, or repeats a Brescian word with a final accent, and Brescian sides ending in a stray one- or
two-letter token are left out. The OCR has errors, so the pairs are not clean; group is the headword above the phrase.
"""
import gzip, re, sys, pathlib, time, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon, pairs, WORD

IDS = ["vocabolariobresc01melc", "vocabolariobresc02melc"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "lombardo" / "melchiori"
RAW = D / "raw"
FN = {"de", "el", "la", "a", "i", "se", "me", "te", "ve", "ga", "gh", "al", "ai", "fa", "va", "da", "ma", "no", "sa",
      "sö", "so", "sù", "en", "'n", "ol", "fò", "zo", "zò", "lü", "lu", "lé", "le", "pö", "pò", "mé", "té", "gna"}
ELISION = re.compile(r"(?i)l|d|un|dell|dall|nell|sull|all|coll|quest|quell|c|s|m|t|v|n|bell|sant|tutt|com|pover|"
                     r"mezz|po|de|e|ne|a|co|me|te|se|ve|fa|da|va|di|ch|anch|gl|ogn|buon|grand|nessun|qualch|pe|ca")
SIGN = re.compile(r"(?m)^\s*[§^$<*()J5SÌ;:,.'\"]{1,3}[.,]?\s+(?=[A-ZÀ-Ý])")

if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    for i in IDS:
        out = RAW / f"{i}_djvu.txt.gz"
        if not out.exists():
            u = f"https://archive.org/download/{i}/{i}_djvu.txt"
            out.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA),
                                                                 timeout=900).read()))
            time.sleep(1)


def keep(d, it):
    ws = WORD.findall(it)
    if any(len(w) >= 3 and w[-1].lower() not in "aeiouàèéìòóùlnr" for w in ws):
        return False
    if it.rstrip()[-1:] in "'’" or not all(ELISION.fullmatch(m) for m in re.findall(r"(\w*)[’']", it)):
        return False
    if any(len(w) >= 4 and w[-1] in "àèìòù" and w in d for w in ws):
        return False
    if re.search(r"\s(?:un|uno|una|le|gli|i|come|al|ai|nel|sul|dal|col)$", it) or re.search(r"(\w)\1\1|[^\w\s'’,!?-]", d):
        return False
    last = d.split()[-1].lower()
    return not (len(last) == 1 or len(last) == 2 and last not in FN)


if __name__ == "__main__":
    texts = [SIGN.sub("", gzip.decompress((RAW / f"{i}_djvu.txt.gz").read_bytes()).decode("utf-8", "replace"))
             for i in IDS]
    rows = (("lmo_east", d, "it", i, "", 0, h) for d, i, h in pairs(texts, 2, 3, italian_lexicon(DATA, [D]))
            if keep(d, i))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

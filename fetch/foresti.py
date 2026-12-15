"""Phrases of the Vocabolario piacentino-italiano of Lorenzo Foresti (Piacenza, Del Majno, 1836, public domain),
from the OCR of the Google scan on the Internet Archive.

    python fetch/foresti.py [<data>] [--download]

A phrase of an entry is a paragraph of its own, written "Piacentine phrase. Italian rendering. Comment." ("Andà a
spòs. Andar a nozze", "Matt da ligà. Pazzo da catene"); the pair kept is the phrase with the Italian up to the first
full stop, semicolon, colon or bracket. Headwords, cross references, explanations, Piacentine sides with words
ending in -o or -e and pairs with misread words are left out as described in _periodvocab.py: a Piacentine word is
taken as misread when read fewer than twice in the book (it is a single volume), an Italian word when read fewer
than 3 times in the book and in the Italian side of the other sources of data/. The OCR has errors, so the pairs
are not clean; group is the headword above the phrase.
"""
import gzip, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon, pairs

ID = "vocabolariopiac00foregoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "foresti"
OWN = [DATA / "emiliano" / "malaspina", D]          # folders read by _periodvocab
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))

if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    write(D, (("eml", d, "it", i, "", 0, h) for d, i, h in pairs([text], 2, 3, italian_lexicon(DATA, OWN))))

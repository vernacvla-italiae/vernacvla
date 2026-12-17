"""Phrases of the Vocabolario milanese-italiano of Francesco Cherubini (Milano, Imperial Regia Stamperia, 1839-1843,
4 volumes, and the supplement of 1856, public domain), from the OCR of the Google scans on the Internet Archive.

    python fetch/cherubini.py [<data>] [--download]

A phrase of an entry is a paragraph of its own, written "Milanese phrase. Italian rendering. Comment." ("Mal
consejaa. Mal consigliato", "Son borlaa-giò de la paura. Mi è cascato il cuore dalla paura"); the pair kept is the
phrase with the Italian up to the first full stop, semicolon, colon or bracket, read by _periodvocab.py (the dots
"...." Cherubini prints between a phrase and its rendering are read as a full stop first). A Milanese word is taken
as misread when read only once in the five volumes, an Italian word when read fewer than 3 times there and in the
Italian side of the other sources of data/. On top of _periodvocab.py, pairs whose Italian side has a word with a
Milanese double vowel ("Saltàa") or ending in a consonant other than l, n, r, and Milanese sides ending in a stray
one- or two-letter token, Italian sides with an apostrophe that is not an elision ("Non'iar") and Italian sides that
repeat a Milanese word with a final accent or end on an article or "come" are left out. The OCR has errors, so the
pairs are not clean; group is the headword above the phrase.
"""
import gzip, re, sys, pathlib, time, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon, pairs, WORD

# the volumes of the 1839-1856 edition: A-C, D-L, M-Q, R-Z, supplement
IDS = ["vocabolariomila03unkngoog", "vocabolariomila14chergoog", "vocabolariomila04unkngoog",
       "vocabolariomila02unkngoog", "vocabolariomila13chergoog"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "lombardo" / "cherubini"
RAW = D / "raw"
LMO_FN = {"de", "el", "la", "in", "on", "a", "i", "se", "me", "te", "ve", "ch", "gh", "al", "ai", "fa", "va", "da",
          "ma", "no", "sa", "dò", "sù", "pu", "l", "o", "e", "gh'", "si", "mi", "ti", "lù", "lee", "là", "chì", "ghe"}
ELISION = re.compile(r"(?i)l|d|un|dell|dall|nell|sull|all|coll|dell|quest|quell|c|s|m|t|v|n|bell|sant|tutt|com|"
                     r"pover|mezz|po|de|e|ne|a|co|me|te|se|ve|fa|da|va|di|ch|anch|gl|ogn|buon|grand|nessun|qualch")

if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    for i in IDS:
        out = RAW / f"{i}_djvu.txt.gz"
        if out.exists():
            continue
        u = f"https://archive.org/download/{i}/{i}_djvu.txt"
        out.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))
        time.sleep(1)


def keep(d, it):
    ws = WORD.findall(it)
    if any(re.search(r"([aeiouàèéìòóù])\1|[àèéìòóù][aeiou]", w.lower()) for w in ws):
        return False
    if any(len(w) >= 3 and w[-1].lower() not in "aeiouàèéìòóùlnr" for w in ws):
        return False
    if it.rstrip()[-1:] in "'’" or re.search(r"[’']", it.replace(" ", "")) and not all(
            ELISION.fullmatch(m) for m in re.findall(r"(\w*)[’']", it)):
        return False                         # an apostrophe the OCR made up ("Pan tondo' Pane", "Non'iar")
    if any(len(w) >= 4 and w[-1] in "àèìòù" and w in d for w in ws):
        return False                         # the Milanese word repeated on the Italian side
    if re.search(r"\s(?:un|uno|una|le|gli|i|come|al|ai|nel|sul|dal|col)$", it):
        return False
    if re.search(r"(\w)\1\1|[^\w\s'’,!?-]", d):
        return False
    last = d.split()[-1].lower()
    return not (len(last) == 1 or len(last) == 2 and last not in LMO_FN)


if __name__ == "__main__":
    texts = [re.sub(r"\s*\.{3,}\s*", ". ", gzip.decompress((RAW / f"{i}_djvu.txt.gz").read_bytes())
                    .decode("utf-8", "replace")) for i in IDS]
    rows = (("lmo", d, "it", i, "", 0, h) for d, i, h in pairs(texts, 2, 3, italian_lexicon(DATA, [D])) if keep(d, i))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

"""Phrases of the Vocabolario bolognese-italiano of Claudio Ermanno Ferrari (Bologna, 2nd ed., 1853, public
domain), from the OCR of the Google scan on the Internet Archive.

    python fetch/ferrari_bolognese.py [<data>] [--download]

An entry opens with the headword in capitals and gives its phrases inside the same paragraph, each Bolognese phrase
and its Italian rendering between long dashes ("LÙSTER, add. Lustro ... — Lùster cm'è un spècc'. — Polito, netto
come uno specchio. — ..."). The pair kept is a segment between dashes that starts with a capital and contains the
headword (its first letters) with the segment that follows it, cut at the first full stop, semicolon, colon or
bracket. Labels ("V.", "Metaf.", "Prov.") on the Italian side, Bolognese sides with words ending in -o or -e (an
Italian sentence: Bolognese drops these vowels) and pairs with misread words are left out: a Bolognese word of 3
letters or more read only once in the book, or more than one Italian word read fewer than 3 times in the book and
in the Italian side of the other sources of data/ (none in a rendering of 1 to 3 words). The OCR has errors, so the
pairs are not clean; group is the headword.
"""
import collections, gzip, re, sys, pathlib, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon

ID = "vocabolariobolo02ferrgoog"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "ferrari-bolognese"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))

WORD = re.compile(r"[^\W\d_]+")
LABEL = re.compile(r"(?:V|Vale|Vedi|Si dice|Dicesi|Detto|Lo stesso|Cioè|Per|Modo|Metaf|Fig|Prov)\b")


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if c.isalpha() and ord(c) < 128)


def candidates(text):
    for p in re.split(r"\n\s*\n", text):
        p = " ".join(p.split())
        m = re.match(r"^([A-ZÀ-Ý'][A-ZÀ-Ý'\s]{1,25}?)[,.]\s", p)          # the headword in capitals
        if not m:
            continue
        head = m[1].strip()
        stem = plain(head.split()[0])[:4]
        if len(stem) < 3:
            continue
        segs = [s.strip(" .,;") for s in re.split(r"\s*—\s*", p[m.end():])]
        i = 1
        while i < len(segs) - 1:
            b, it = segs[i], segs[i + 1]
            if b[:1].isupper() and it[:1].isupper() and \
                    (stem in plain(b) or any(plain(w).startswith(stem[:3]) for w in b.split())):
                yield b, re.split(r"\.\s|;|\(|:", it)[0].strip(" .,"), head
                i += 2
            else:
                i += 1


def pairs(text, lexicon):
    text = re.sub(r"(\w)[-¬]\s*\n\s*(\w)", r"\1\2", text)              # words cut at the end of a line
    freq = collections.Counter(w.lower() for w in WORD.findall(text))
    for b, it, head in candidates(text):
        nb, ni = len(WORD.findall(b)), len(WORD.findall(it))
        if not (2 <= nb <= 25 and 1 <= ni <= 30) or ni == 1 and len(it) < 4:
            continue
        if re.search(r"[^\w\s'’!?,]|\d|\w[A-Z]", b + " " + it) or LABEL.match(it):
            continue
        if any(len(w) >= 4 and w[-1] in "oe" for w in WORD.findall(b.lower())):
            continue
        if any(freq[w.lower()] < 2 for w in WORD.findall(b) if len(w) >= 3):
            continue
        ws = [w.lower() for w in WORD.findall(it) if len(w) >= 3]
        if sum(freq[w] < 3 and lexicon[w] < 3 for w in ws) > (1 if len(ws) >= 4 else 0):
            continue
        yield b, it, head


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    write(D, (("eml", b, "it", i, "", 0, h) for b, i, h in pairs(text, italian_lexicon(DATA, [D]))))

"""Angelo Paganini, Vocabolario domestico genovese-italiano con un'appendice zoologica (Genova, Gaetano Schenone,
1857): a nomenclature of the house, food, clothes, trades and animals, arranged by subject; each entry opens with
the Genoese word or locution in capitals, then a comma and the Italian ("BOGGÌO s. m., Lésso, la cosa lessata";
"ÉSE DE POCO SIBBO, Esser di poco pasto"). From the OCR of the Google Books scan on the Internet Archive.

    python fetch/paganini_domestico.py [<data>] [--download]

An entry is a line opening with two letters or more in capitals followed (after an optional part of speech) by a
comma, plus its continuation lines; the alphabetical index at the end is left out. The Genoese side is lowercased
and a vowel with an apostrophe at the end of a word is read as accented ("MUINA'" -> "muinà"); of two spellings in a
row ("CUXINATTO CUXINÉ", "SIASSE' SEASSE'", "LU' o LUVO") the first is kept. The Italian side is the first
rendering, up to the first comma, semicolon, full stop or bracket, with the stress marks of the book removed from
inside the words ("Bollòre" -> "Bollore"). The OCR of the italic Italian and of the capitals is poor, so a pair is
kept only when every Italian word of 3 letters or more is found 3 times in the Italian side of the other sources and
every Genoese word of 3 letters or more is found in the Ligurian side of the other sources or twice in the book.
clean=0, group = paganini-<line of the entry in the OCR>.
"""
import collections, csv, difflib, gzip, re, sys, unicodedata, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402
from _periodvocab import WORD, italian_lexicon  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "ligure" / "paganini-domestico"
RAW = OUT / "raw" / "paganini.txt.gz"
ID = "vocabolariodome00pagagoog"

CAP = "A-ZÀ-ÖØ-Ý"
HEAD = re.compile(rf"^([{CAP}][{CAP}'’ ]*[{CAP}'’])(?:\s+o\s+[{CAP}][{CAP}'’ ]*)?\s*"
                  rf"(?:\([^)]*\)\s*)?(?:(?:s\.\s*[mf]|agg|[mf]|[vV]\.\s*[an]|pl|avv)\.\s*)*,\s*(.+)$")
POS = re.compile(r"\b(?:s|m|f|v|agg|avv|pl)\.\s*(?:[mfan]\.)?")
BAD = re.compile(r"[\d^*«»<>{}\[\]|\\/@#$%&=~_;:!?\"]|[a-zà-ÿ][A-ZÀ-Ý]")
ACC = {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù"}


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))


def entries(text):
    lines = text.splitlines()
    end = next(i for i, l in enumerate(lines) if l.strip() == "INDICE ALFABETICO")
    start = next(i for i, l in enumerate(lines) if l.strip().startswith("CUCINA E DISPENSA") and i > 300)
    cur, at = None, 0
    for i in range(start, end):
        l = " ".join(lines[i].replace("’", "'").split())
        m = HEAD.match(l)
        if m and sum(c.isupper() for c in m.group(1)) >= 2:
            if cur:
                yield at, cur
            cur, at = (m.group(1), m.group(2)), i + 1
        elif cur and l and not re.fullmatch(r"\W*\d*\W*|\W*\w\W*", l) and l[:1].islower():
            cur = (cur[0], re.sub(r"(\w)[-¬]$", r"\1", cur[1]) + ("" if cur[1].endswith("-") else " ") + l)
        elif cur:
            yield at, cur
            cur = None
    if cur:
        yield at, cur


def genoese(caps):
    words = caps.split()
    if len(words) == 2 and difflib.SequenceMatcher(None, words[0], words[1]).ratio() >= 0.6:
        words = words[:1]                                   # two spellings of one word
    s = " ".join(words).lower()
    s = re.sub(r"([aeiou])'(?=\s|$)", lambda m: ACC[m.group(1)], s)
    return s[:1].upper() + s[1:]


def destress(w):
    """Drop the stress marks the book prints inside Italian words (a final accent stays)."""
    out = []
    for i, c in enumerate(w):
        d = unicodedata.normalize("NFD", c)
        out.append(d[0] if len(d) > 1 and i < len(w) - 1 else c)
    return "".join(out)


def italian(rest):
    rest = POS.sub(" ", rest)
    it = re.split(r",|;|:|\.|\(| - | e simili", rest)[0]
    it = " ".join(destress(w) for w in it.split())
    return it.strip(" .,'")


def lij_lexicon():
    c = collections.Counter()
    csv.field_size_limit(1 << 30)
    for f in DATA.glob("*/*/pairs.tsv"):
        if f.parent.resolve() == OUT.resolve():
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            next(h, None)
            for line in h:
                p = line.split("\t")
                if len(p) >= 4 and p[0] == "lij":
                    c.update(w.lower() for w in WORD.findall(p[1]))
    return c


def main():
    if "--download" in sys.argv:
        download()
    text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
    cands = [(at, genoese(caps), italian(rest)) for at, (caps, rest) in entries(text)]
    book = collections.Counter(w.lower() for _, g, _ in cands for w in WORD.findall(g))
    itlex, lijlex = italian_lexicon(DATA, exclude=[OUT]), lij_lexicon()
    rows = []
    for at, lij, it in cands:
        if not lij or not it or BAD.search(lij) or BAD.search(it) or not it[:1].isupper():
            continue
        if re.match(r"(?:V|Vedi|Lo stesso|Dicesi|Si dice|Così|Cosi|Detto)\b", it):
            continue
        if len(lij.split()) > 8 or len(it.split()) > 8:
            continue
        if any(itlex[destress(w).lower()] < 3 for w in WORD.findall(it) if len(w) >= 3):
            continue
        if any(lijlex[w.lower()] < 1 and book[w.lower()] < 2 for w in WORD.findall(lij) if len(w) >= 3):
            continue
        if lij.lower() == it.lower():
            continue
        rows.append(("lij", lij, "it", it, "", 0, f"paganini-{at}"))
    OUT.mkdir(parents=True, exist_ok=True)
    counts = write(OUT, rows)
    print(sum(counts.values()), "pairs ->", OUT / "pairs.tsv")


if __name__ == "__main__":
    main()

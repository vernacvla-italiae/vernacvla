"""Headwords of the Glossario monferrino of Giuseppe Ferraro (2nd edition, Torino, Loescher, 1889), each with its
Italian gloss, from the OCR of the scan on the Internet Archive.

    python fetch/ferraro_monferrino.py <data> [--download]

An entry is "Headword[, variant ...], Italian gloss, comparisons with other dialects and languages ..."
("Arciappèe, rappezzare, ciappa, la pezza, el tàcon a Ven."). The gloss is the first comma-separated segment after
the headword whose words are all Italian forms (word list of napolux/paroleitaliane); the segments before it are
variants of the headword, and only the first form is kept. Segments that name a language or a place (comparisons),
glosses of more than 6 words (definitions) and headwords spelled as their gloss are left out. Word-level glossary,
OCR errors on the Monferrino side left in: clean=0, group = headword.
"""
import gzip, os, re, sys, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "piemontese", "ferraro-monferrino")
RAW = os.path.join(D, "raw")
ID = "FerraroGlossarioMonferrino"
WORDS = "https://raw.githubusercontent.com/napolux/paroleitaliane/master/paroleitaliane/660000_parole_italiane.txt"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    for url, name in ((f"https://archive.org/download/{ID}/{ID}_djvu.txt", ID + "_djvu.txt.gz"),
                      (WORDS, "parole_italiane.txt.gz")):
        with gzip.open(os.path.join(RAW, name), "wb") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read())


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


ITA = {fold(w.strip()) for w in gzip.open(os.path.join(RAW, "parole_italiane.txt.gz"), "rt", encoding="utf-8")}
WORD = re.compile(r"[^\W\d_]+", re.U)
ENTRY = re.compile(r"^([A-ZÀ-Ý][a-zàáèéìíòóùú'ü]+(?: [a-zàèéìòù'ü]+){0,3}),\s")
COMPARE = re.compile(r"\b(?:fr|frane|prov|spagn|sp|lat|gr|ted|ingl|port|ant|bas|it|piem|monf|ven|sanscr|goti|sec|"
                     r"dial|dicono|dice|detto|detta|dette|vedi|anche|come|nel|nella|nelle|negli|presso|Ferrara|Parma|"
                     r"Genova|Liguria|Venezia|Vicenza|Bologna|Milano|Piemonte|Sicilia|Napoli|Sardegna|Sassari|Romagna|"
                     r"Mantova|Belluno|Friuli|Toscana|Pistoia|Messina|Meli|Diez|Ducange)\b", re.I)


def entries():
    L = [" ".join(l.split()) for l in gzip.open(os.path.join(RAW, ID + "_djvu.txt.gz"), "rt", encoding="utf-8")]
    s = next(i for i, l in enumerate(L) if l.startswith("A bastansa"))
    e = next(i for i, l in enumerate(L) if l.startswith("OPERE CITATE"))
    cur = None
    for l in L[s:e]:
        if not l or re.fullmatch(r"[\W\d]*|.{1,3}|.*Glossario monferrino.*", l):
            continue
        if ENTRY.match(l) and (cur is None or re.search(r"[.;!?)]\s*$", cur[-1])):
            if cur:
                yield cur
            cur = [l]
        elif cur:
            cur.append(l)
    if cur:
        yield cur


def rows():
    for en in entries():
        text = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", " ".join(en)).replace("’", "'")
        segs = [x.strip() for x in re.split(r",|;|\.\s|\s—\s|\s-\s", text)]
        head = re.split(r"\s+(?:e|o|ed|od|c)\s+", segs[0])[0]
        if re.search(r"ii|lr|[^aeiouàèéìòùü\s']{4}|^Gl[^aeiou]|^Gli", head):
            continue                                    # OCR: "ii" for "u", "lr" for "ir", "Gli" for "Cr"
        for k, seg in enumerate(segs[1:5], 1):
            words = WORD.findall(seg)
            if not words or re.search(r"[^\w\s']|\d", seg) or COMPARE.search(seg):
                break
            if all(fold(w) in ITA for w in words) and len(words) <= 6:
                if k > 1 and len(words) == 1 and fold(words[0]) not in ITA:
                    break
                if fold(seg) != fold(head) and not re.search(r"(?<!\S)[^\Waeioèé](?!\S)", seg):
                    yield "pms", head, "it", seg, "", 0, fold(head)
                break
            if len(words) > 2:                          # neither a variant nor a gloss
                break


if __name__ == "__main__":
    print(write(D, rows()), "->", os.path.join(D, "pairs.tsv"))

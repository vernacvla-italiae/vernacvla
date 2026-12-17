"""Gennaro Finamore, Dialetto e lingua. Avviamento allo studio dell'italiano nelle nostre scuole, parte prima
(Lanciano, Carabba, 1898): a school book that teaches Italian to the children of Lanciano (Chieti) from their
dialect. Its word lists and the examples of its phonology give each Tuscan word followed by the Lanciano form
("Bottega putéche — Bulino Burro butire", "Piatto piètte, Piazza pièzze"); from the OCR of the scan of the
Biblioteche di Torino on the Internet Archive.

    python fetch/finamore_dialetto_lingua.py [<data>] [--download]

Only the two lists of the preface (words that differ in form, and latinisms) and the chapter on phonology are read:
the glossary of regional Italian in the preface pairs Italian with Italian, and in the morphology the order is
dialect first and the examples are phrases, which the OCR does not let one split safely. An item (between dashes,
commas, semicolons or "||") is kept when it is one Italian word with a capital, found 3 times in the Italian side
of the other sources, followed by one dialect word that starts with a small letter or an apostrophe ("Uccèllo 'cèlle"); items with a
second Italian variant or two dialect variants ("Nuòvo Nòvo nòve", "Capo càopo cópe"), names, grammatical labels
("f.", "m.", "sing.") and characters of OCR debris are left out, and so is a dialect side without accents or
apostrophes that is a common Italian word (the "pair" is then a phrase of the text: "Al contrario"). Every dialect
word must be found, accents aside, in the OCR of Finamore's own Vocabolario dell'uso abruzzese
(abruzzese/finamore/raw), which drops most misreadings ("eucchiare" for "cucchiare"). The pronunciation accents Finamore puts on the Italian words ("Parròcchia", "Provvedére") are removed but
on a final vowel. Single words; clean=0, group = section (pref, fon).
"""
import collections, gzip, re, sys, unicodedata, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402
from _periodvocab import WORD, italian_lexicon  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "abruzzese" / "finamore-dialetto-lingua"
RAW = OUT / "raw" / "dialetto-lingua.txt.gz"
IA = "FinamoreDialettoLingua"
VOCAB = DATA / "abruzzese" / "finamore" / "raw"
LABELS = {"f", "m", "sing", "pl", "agg", "ni", "in", "ecc", "num", "pr", "pers", "proti", "assol", "s"}
BAD = re.compile(r"[\d^*«»<>{}\[\]|\\/@#$%&=~_!?\"]")


def fold(w):
    return "".join(c for c in unicodedata.normalize("NFD", w.lower()) if not unicodedata.combining(c))


def sections(text):
    lines = text.replace("’", "'").replace("‘", "'").splitlines()
    find = lambda pat, start=0: next(i for i in range(start, len(lines)) if re.search(pat, lines[i]))
    a = find(r"^Pcrcs\.|Per es\.|P\. es\.")
    b = find(r"Covone", a)
    c = find(r"^\s*FONOLOGIA")
    d = find(r"^\s*MORFOLOGIA", c)
    for name, part in (("pref", lines[a:b + 1]), ("fon", lines[c:d])):
        s = ""
        for l in part:
            l = l.strip()
            if not l or re.fullmatch(r"\W*\d*\W*", l):
                continue
            if re.search(r"\w[-¬]$", s):
                s = s[:-1] + l
            else:
                s = (s + " " + l).strip()
        yield name, s


def items(s):
    s = re.sub(r"^Pcrcs\.\s*", "", s)
    for it in re.split(r"\s*(?:—|–|\|\||;|:|,|\(|\)|\.\s|\s-\s)\s*", s):
        it = it.strip(" .")
        if it:
            yield it


def main():
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(f"https://archive.org/download/{IA}/{IA}_djvu.txt", headers=UA)
        RAW.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))
    text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
    book = collections.Counter(fold(w) for w in WORD.findall(text))
    vocab = collections.Counter()
    for f in VOCAB.glob("*.txt"):
        vocab.update(fold(w) for w in WORD.findall(f.read_text(encoding="utf-8", errors="replace")))
    itlex = collections.Counter()
    for w, n in italian_lexicon(DATA, exclude=[OUT]).items():
        itlex[fold(w)] += n
    rows = []
    for name, s in sections(text):
        for it in items(s):
            toks = it.split()
            if len(toks) != 2 or BAD.search(it):
                continue
            ita, dia = toks[0], toks[1:]
            if not re.fullmatch(r"[A-ZÀ-Ý][a-zà-ÿ]+", ita) or itlex[fold(ita)] < 3:
                continue
            if any(fold(t).strip("'.") in LABELS for t in dia):
                continue
            if not all(re.fullmatch(r"'?[a-zà-ÿ][a-zà-ÿ']*", t) for t in dia):
                continue
            words = [w for t in dia for w in WORD.findall(t)]
            if not words or any(vocab[fold(w)] < 1 for w in words if len(w) >= 3):
                continue
            d = " ".join(dia)
            if fold(d) == fold(ita) or ("'" not in d and d == fold(d) and itlex[d] >= 3):
                continue
            rows.append(("abr", d, "it", fold(ita[:-1]).capitalize() + ita[-1], "", 0, name))
    OUT.mkdir(parents=True, exist_ok=True)
    counts = write(OUT, rows)
    print(sum(counts.values()), "pairs ->", OUT / "pairs.tsv")


if __name__ == "__main__":
    main()

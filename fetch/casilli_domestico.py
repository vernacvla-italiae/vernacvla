"""Aniello Casilli, Nuovo vocabolario domestico in quattro lingue napoletana, italiana, francese e latina (Napoli,
Marchese; parte prima 1861, parte seconda 1863): a school nomenclature of the house, food and trades. Part one
gives each entry as "Neapolitan - Italian - French - Latin" ("Mesale - Tovaglia - Nappe - Mantile."), part two as
"Italian - Neapolitan" ("Albicocca - Crisuòmmolo."); from the OCR of the scans of the National Library of Naples
(Google Books) on the Internet Archive.

    python fetch/casilli_domestico.py [<data>] [--download]

An entry is a paragraph of the OCR text (blank lines between entries); a hyphen with a space on one side, a bullet
or a hyphen ending a line before a capital separates the fields, a hyphen ending a line before a small letter
joins a word. Of the Italian side only the first of the synonyms separated by commas is kept ("Granello, chicco"
-> "Granello"), cross references ("Vedi ...") are left out. The OCR confuses c and e, h and b, l and t: a pair is
kept only when every Italian word of 3 letters or more is found 3 times in the Italian side of the other sources
and every Neapolitan word is found in the Neapolitan side of the other sources or twice in the two books (so "Aeeno"
for "Aceno" is dropped), and so is a side that does not start with a capital (a fragment). Part two is printed in two columns on some pages, which the OCR reads across: there an
entry holds more than one separator and is dropped. clean=0, group = part and running number of the entry.
"""
import collections, csv, gzip, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402
from _periodvocab import WORD, italian_lexicon  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "napoletano" / "casilli-domestico"
RAW = OUT / "raw"
IDS = {"p1": "bub_gb_gvlmCrQXm68C", "p2": "bub_gb_IUwSe7CCjswC"}
SEP = re.compile(r"\s+[-•■]\s*|\s*[-•■]\s+")
BAD = re.compile(r"[\d^*«»<>{}\[\]|\\/@#$%&=~_;:!?]|[a-zà-ÿ][A-ZÀ-Ý]")


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for part, ia in IDS.items():
        fn = RAW / f"casilli-{part}.txt.gz"
        if not fn.exists():
            req = urllib.request.Request(f"https://archive.org/download/{ia}/{ia}_djvu.txt", headers=UA)
            fn.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))


def entries(text):
    text = text.replace("’", "'").replace("‘", "'")
    for par in re.split(r"\n\s*\n", text):
        lines = [l.strip() for l in par.splitlines() if l.strip()]
        if not lines or "Digitized" in par or "Digiiized" in par:
            continue
        s = lines[0]
        for l in lines[1:]:
            if re.search(r"\w-$", s) and l[:1].islower():
                s = s[:-1] + l                                 # word cut at the end of the line
            elif re.search(r"\w-$", s):
                s = s[:-1] + " - " + l                         # separator at the end of the line
            else:
                s = s + " " + l
        yield " ".join(s.split())


def nap_lexicon():
    c = collections.Counter()
    csv.field_size_limit(1 << 30)
    for f in DATA.glob("*/*/pairs.tsv"):
        if f.parent.resolve() == OUT.resolve():
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            next(h, None)
            for line in h:
                p = line.split("\t")
                if len(p) >= 4 and p[0] == "nap":
                    c.update(w.lower() for w in WORD.findall(p[1]))
    return c


def clean_it(s):
    s = re.split(r"\s*,\s*", s.strip(" .,"))[0]
    return s.strip(" .,")


def candidates():
    for part in IDS:
        text = gzip.open(RAW / f"casilli-{part}.txt.gz", "rt", encoding="utf-8", errors="replace").read()
        start = re.search(r"\n[ \t]*A[ \t]*\n", text).start()
        for i, e in enumerate(entries(text[start:])):
            f = [x.strip(" .,") for x in SEP.split(e)]
            if part == "p1":
                if len(f) < 3 or len(f) > 4:
                    continue
                nap, it = f[0], f[1]
            else:
                if len(f) != 2:
                    continue
                it, nap = f
            if re.match(r"(Vedi|V\.|Lo stesso)\b", it) or re.match(r"(Vedi|V\.)\b", nap):
                continue
            yield part, i, nap, clean_it(it)


def main():
    if "--download" in sys.argv:
        download()
    cands = list(candidates())
    itlex = italian_lexicon(DATA, exclude=[OUT])
    naplex = nap_lexicon()
    book = collections.Counter(w.lower() for _, _, n, _ in cands for w in WORD.findall(n))
    rows = []
    for part, i, nap, it in cands:
        if BAD.search(nap) or BAD.search(it) or not nap or not it:
            continue
        if len(nap.split()) > 8 or len(it.split()) > 10:
            continue
        if any(itlex[w.lower()] < 3 for w in WORD.findall(it) if len(w) >= 3):
            continue
        if any(naplex[w.lower()] < 1 and book[w.lower()] < 2 for w in WORD.findall(nap) if len(w) >= 3):
            continue
        if nap.lower() == it.lower() or not nap[:1].isupper() or not it[:1].isupper():
            continue
        rows.append(("nap", nap, "it", it, "", 0, f"{part}-{i}"))
    OUT.mkdir(parents=True, exist_ok=True)
    counts = write(OUT, rows)
    print(sum(counts.values()), "pairs ->", OUT / "pairs.tsv")


if __name__ == "__main__":
    main()

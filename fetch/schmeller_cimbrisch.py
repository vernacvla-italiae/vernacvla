"""Words and phrases of Schmeller's Cimbrian dictionary of the Sette and Tredici Comuni, with their
German and Italian glosses: Johann Andreas Schmeller's sogenanntes Cimbrisches Wörterbuch, ed. Joseph
Bergmann (Wien, 1855; Schmeller died in 1852), from the OCR of the Bayerische Staatsbibliothek scan
on the Internet Archive.

    python fetch/schmeller_cimbrisch.py <data> [--download]

The book has three word lists. In the Cimbrian-German-Italian dictionary (pp. 103-183) an entry is
"Fanna, f., Pfanne, padella da frigere (a. phanna, b. I, 310)", with sub-entries after ";" in the
same form ("vanghen, fangen, ..., prendere; ... legen in vankos, metter in arresto"). After the
parentheses (etymologies, references) and the grammar tags are removed, each ";"-segment is split at
the commas: the first item is Cimbrian, the next items are Cimbrian variants until the first item
whose words are all German or all Italian (by the word lists of FrequencyWords, see --download); the
Cimbrian form is paired with the first German and the first Italian gloss of the segment. Items that
are both, or neither, stop the segment. In the German-Cimbrian list (pp. 184-204, "Anhöhe, ecke,
pübel") the German headword is paired with each Cimbrian form, and in the Italian-Cimbrian list of
loanwords (pp. 205-212, "accoppare (venez. copar), koparn, umbringen") the Italian headword with the
first Cimbrian form. The OCR has errors and the glosses are single words or short phrases: clean=0,
group = the list (cim-de-it, de-cim, it-cim).
"""
import gzip, os, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "10922281bsb"
D = data_dir() / "cimbro" / "schmeller-cimbrisch"
RAW = D / "raw"
LISTS = {"de": "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/de/de_50k.txt",
         "it": "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/it/it_50k.txt"}


def fetch(url, path):
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()
    with gzip.open(path, "wb") as f:
        f.write(data)


if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    fetch(f"https://archive.org/download/{ID}/{ID}_djvu.txt", RAW / f"{ID}_djvu.txt.gz")
    for k, u in LISTS.items():
        fetch(u, RAW / f"{k}_50k.txt.gz")

LEX = {}
for k in LISTS:
    with gzip.open(RAW / f"{k}_50k.txt.gz", "rt", encoding="utf-8") as f:
        LEX[k] = {l.split()[0] for l in f if l.strip()}
# old spellings of the book that the subtitle lists lack
LEX["de"] |= {"theil", "zeugniss", "gefängniss", "thun", "thür", "thier", "thal", "noth", "roth",
              "muth", "gut", "seyn", "bey", "sey"}
WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
TAG = re.compile(r"^(?:m|f|n|pl|plur|dat|acc|gen|adj|adv|praep|präp|conj|interj|pron|part|dim|imp|"
                 r"impf|ptc|sg|sing|XIII|XIIL|XIll|XlII|VII|VIL|Bo|Bu|Bn|Ro|Rotz|Ce|Sl|v|vide|cf|ef|"
                 r"vgl|s|z|B|ital|it|venez|pad|vic|lomb|ted|lat|a|b|c|mhd|ahd)\.(?:\s|$)")


def lang(item):
    """'de', 'it', 'both' or None for an item, by its words."""
    ws = WORD.findall(item)
    if not ws or re.search(r"[a-zäöü][A-Z]|\d|[|\\/<>{}\[\]*■=]", item):
        return "bad"
    lo = [w.lower() for w in ws]
    de = all(w in LEX["de"] for w in lo)
    it = all(w in LEX["it"] for w in lo) and not re.search(r"[äöüß]", item) and ws[0][0].islower()
    if de and it:
        return "both"
    return "de" if de else "it" if it else None


def gloss_ok(ref):
    return all(len(w) > 1 for w in WORD.findall(ref)) and "." not in ref and not re.search(r"-$|^-", ref)


def cimbrian(item):
    ws = WORD.findall(item)
    return (ws and len(ws) <= 8 and not re.search(r"[a-zäöü][A-Z]|\d|[|\\/<>{}\[\]*■=:!?.»«„“\"&]|-\w{0,2}$|^\w{0,2}-", item)
            and all(len(w) > 1 or w.lower() in "aeiouz" for w in ws)
            and not re.search(r"(?:are|ire|ere|ore|zione|mente)$", item))     # Italian words


def fix(s):
    """OCR of the Cimbrian side: 'seh' for 'sch', curly apostrophes."""
    s = re.sub(r"[’‘`´]+'?|''", "'", s)
    return re.sub(r"seh", "sch", s)


def blocks(lines):
    """Blank-line separated blocks, page furniture removed, words cut at the end of a line rejoined."""
    out, cur = [], []
    for l in lines:
        l = l.strip()
        if re.fullmatch(r"[\W\d]*|[A-ZÄÖÜ]\.?|\W*\d+\W*(?:\[\d+\])?\W*|.{1,2}", l):
            if cur:
                out.append(cur)
                cur = []
            continue
        cur.append(l)
    if cur:
        out.append(cur)
    for b in out:
        s = ""
        for l in b:
            if s.endswith("-") and l[:1].islower():
                s = s[:-1] + l
            else:
                s = (s + " " + l).strip()
        yield s


def paren(s):
    while True:
        t = re.sub(r"\([^()]*\)", " ", s)
        if t == s:
            return re.sub(r"\([^()]*$|^[^()]*\)", " ", t)
        s = t


with gzip.open(RAW / f"{ID}_djvu.txt.gz", "rt", encoding="utf-8") as f:
    L = f.read().split("\n")
start = next(i for i, l in enumerate(L) if l.startswith("Abrello, m., aprile")) - 2
de_i = next(i for i, l in enumerate(L) if "Deutsch-eimbrisches Wörterverzeichniss" in l or
            "Deutsch-cimbrisches Wörterverzeichniss" in l)
it_i = next(i for i, l in enumerate(L) if l.startswith("Indice delle vo"))
rows = []

# Cimbrian - German - Italian
for b in blocks(L[start:de_i]):
    if b.startswith("Dialekte fehlendes"):
        continue
    for seg in paren(b).split(";"):
        items = [x.strip(" .,:") for x in seg.split(",")]
        items = [x for x in items if x and not TAG.match(x + " ") and not re.fullmatch(r"[IVXl]+\.?", x)]
        if len(items) < 2 or not cimbrian(items[0]) or lang(items[0]) in ("it", "both") or (
                lang(items[0]) == "de" and len(WORD.findall(items[0])) > 1):
            continue                    # an Italian or German phrase, not a Cimbrian one
        cims, k = [items[0]], 1
        while k < len(items) and lang(items[k]) is None and cimbrian(items[k]) and len(cims) < 3:
            cims.append(items[k])
            k += 1
        gl = {}
        for x in items[k:]:
            g = lang(x)
            if g in ("de", "it"):
                gl.setdefault(g, x)
            else:
                break
        # a phrase must have a phrase as its gloss, a word a short gloss
        for p, ref in gl.items():
            nw = len(WORD.findall(ref))
            for c in cims:
                nc = len(WORD.findall(c))
                if (nc >= 2) != (nw >= 2) and abs(nc - nw) > 1:
                    continue
                if c.lower() == ref.lower() or not gloss_ok(ref):
                    continue
                rows.append(("cim", fix(c), p, ref, "", 0, "cim-de-it"))

# German - Cimbrian
for b in blocks(L[de_i + 1:it_i]):
    items = [x.strip(" .,:") for x in paren(b).split(",")]
    items = [x for x in items if x]
    if len(items) < 2 or lang(items[0]) not in ("de", "both") or not gloss_ok(items[0]):
        continue
    for c in items[1:3]:
        if cimbrian(c) and lang(c) != "de" and len(WORD.findall(c)) <= 4:
            rows.append(("cim", fix(c), "de", items[0], "", 0, "de-cim"))

# Italian loanwords - Cimbrian
for b in blocks(L[it_i + 3:]):
    items = [x.strip(" .,:") for x in paren(b).split(",")]
    items = [x for x in items if x]
    if len(items) < 2 or lang(items[0]) not in ("it", "both"):
        continue
    if cimbrian(items[1]) and lang(items[1]) not in ("de", "it"):
        rows.append(("cim", fix(items[1]), "it", items[0].lower(), "", 0, "it-cim"))

rows = [(a, re.sub(r"(\w)- (\w)", r"\1-\2", t), p, re.sub(r"(\w)- (\w)", r"\1-\2", r), sp, c, g)
        for a, t, p, r, sp, c, g in rows]       # compounds broken at the end of a line
print(sum(write(D, rows).values()), "pairs ->", D / "pairs.tsv")

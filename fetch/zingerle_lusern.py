"""Words of the Lusernisches Wörterbuch of Ignaz Vinzenz Zingerle (Innsbruck, Wagner, 1869), the
Cimbrian of Lusérn with its German meaning, from the OCR of the Google Books scan on the Internet
Archive (the best of the three OCRs there).

    python fetch/zingerle_lusern.py <data> [--download]

An entry is "abant, ahat (C. abant) m. Abend." or "duppel, adj. (C. duppel) doppelt.": the Lusérn
forms, the comparison with Sette Comuni (C.), Bacher or Schmeller in parentheses, the grammar tags
and the German meaning, then possibly " — " and remarks. The parentheses and the tags are removed;
the forms before the tags are paired with the first comma-separated German item after them, kept
only if all its words are in the German FrequencyWords list (the same list as
schmeller_cimbrisch.py, fetched again into raw/) or are capitalized nouns of the book's spelling.
Entries with numbered senses, cross references ("A, v. an.") and the grammar sketch before the
dictionary are left out. Single words with OCR errors: clean=0.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "bub_gb_XIIRAAAAMAAJ"
D = data_dir() / "cimbro" / "zingerle-lusern"
RAW = D / "raw"
DE = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/de/de_50k.txt"


def fetch(url, path):
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()
    with gzip.open(path, "wb") as f:
        f.write(data)


if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    fetch(f"https://archive.org/download/{ID}/{ID}_djvu.txt", RAW / f"{ID}_djvu.txt.gz")
    fetch(DE, RAW / "de_50k.txt.gz")

with gzip.open(RAW / "de_50k.txt.gz", "rt", encoding="utf-8") as f:
    LEX = {l.split()[0] for l in f if l.strip()}
WORD = re.compile(r"[^\W\d_]+")
TAGS = (r"m|f|n|adj|adv|pl|plur|dem|präp|prap|pron|conj|interj|intr|tr|refl|part|ptc|praes|präs|"
        r"prät|imp|sg|sing|num|card|ord|dat|acc|comp|sup|subst|indecl|it|ital|wälsch|vgl|v")
TAG = re.compile(rf"(?<![\w'])(?:dem|pl|plur)\.\s+[^\s,.;]+,?\s*|(?<![\w'])(?:{TAGS})\.\s*,?\s*")


def paren(s):
    while True:
        t = re.sub(r"\([^()]*\)", " ", s)
        if t == s:
            return t
        s = t


STOP = set("der die das den dem des ein eine einer eines einen und oder zu in an auf von mit so wie "
           "er sie es ich du wir ihr man nicht sehr meist".split())


def german(g):
    ws = WORD.findall(g)
    if ws and all(w.lower() in STOP for w in ws):
        return False
    return (ws and len(ws) <= 4 and not re.search(r"[\d|\\/<>{}\[\]*■=:!?»«„“\"&()%]|[a-zäöü][A-Z]", g)
            and all(w.lower() in LEX for w in ws) and all(len(w) > 1 for w in ws))


def lusern(c):
    ws = WORD.findall(c)
    return (ws and len(ws) <= 3 and all(len(w) > 1 for w in ws)
            and not re.search(r"[\d|\\/<>{}\[\]*■=:!?.»«„“\"&()%]|[a-zäöü][A-Z]|-$|^-|iii|^[A-ZÄÖÜ]", c))   # Lusérn forms are printed lowercase


with gzip.open(RAW / f"{ID}_djvu.txt.gz", "rt", encoding="utf-8") as f:
    L = f.read().split("\n")
start = next(i for i, l in enumerate(L) if re.sub(r"\s", "", l).startswith("Wörterbuc"))
HEAD = re.compile(r"^[a-zäöüA-ZÄÖÜ'][\w'äöü-]*(?:,|\s+\(|\s+(?:m|f|n|adj|adv|v|präp|pron|conj)\.)")
entries, cur = [], ""
for l in L[start + 1:]:
    l = l.strip()
    if re.fullmatch(r"[\W\d]*|[A-ZÄÖÜ]\.?|.{1,2}|—?\s*\d+\s*—?", l):
        continue
    if HEAD.match(l) and (not cur or re.search(r"[.)]\s*$", cur)):
        entries.append(cur)
        cur = l
    elif cur.endswith("-") and l[:1].islower():
        cur = cur[:-1] + l
    else:
        cur = (cur + " " + l).strip()
entries.append(cur)

rows = []
for e in entries:
    e = re.sub(r"[’‘`´]", "'", e)
    if not e or re.search(r"(?<!\w)(?:1|I)\.\s", e) or re.search(r"^[^,]*,\s*v\.\s", e):
        continue
    e = paren(e.split(" — ")[0].split(" —")[0])
    m = TAG.search(e)
    if m:
        head, rest = e[:m.start()], TAG.sub(" ", e[m.start():])
    else:
        parts = e.split(",", 1)
        if len(parts) < 2:
            continue
        head, rest = parts
    forms = [x.strip(" ,;") for x in head.split(",") if x.strip(" ,;")]
    gloss = re.split(r"[,;.]", rest.strip(" ,;"))[0].strip()
    if not forms or not german(gloss):
        continue
    for c in forms[:3]:
        c = re.sub(r"(?<=[bcdfgkpstvwz])n(?=[bcdfgklmnpqrstvwz])", "u", c)   # OCR: "stnbe", "tnnkel"
        if lusern(c) and re.search(r"[aeiouäöüy]", c) and c.lower() != gloss.lower():
            rows.append(("cim", c, "de", gloss, "", 0, ""))
print(sum(write(D, rows).values()), "pairs ->", D / "pairs.tsv")

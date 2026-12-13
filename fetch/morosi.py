"""The Griko texts of Giuseppe Morosi, Studi sui dialetti greci della Terra d'Otranto (Lecce, 1870,
public domain), each with Morosi's Italian translation, from the OCR of the Google scan on the
Internet Archive.

    python fetch/morosi.py <data> [--download]

The texts (songs of Martano, Calimera, Castrignano, Corigliano, Zollino and Soleto, then tales,
proverbs and riddles) are in Latin letters; a page of Griko is followed by its Italian translation,
verse by verse. A Griko block is paired with the Italian block after it when they have the same
number of lines: the Italian lines are grouped as the Griko stanzas, and a stanza is cut where both
verses end a sentence. Numbered proverbs are paired with the Italian paragraphs after them when they
are as many. The tales, whose lines do not correspond, and the riddles, whose blocks the OCR mixes,
are left out. The OCR has errors: clean=0.
"""
import difflib, json, os, re, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "griko", "morosi")
ID = "studisuidialett00morogoog"
RAW = os.path.join(D, "raw", "morosi.txt")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{name}", RAW)

WORD = re.compile(r"[^\W\d_]+", re.U)
PLACES = ["Martano", "Calimera", "Castrignano", "Corigliano", "Zollino", "Soleto", "Sternatia"]
IT = {"il", "lo", "la", "le", "gli", "che", "di", "del", "della", "non", "per", "con", "io", "è",
      "ed", "si", "nel", "al", "alla", "mio", "mia", "tuo", "tua", "sei", "sono", "quando", "come",
      "ti", "mi", "vi", "ci", "da", "dei", "in", "un", "una", "ho", "hai", "ha", "era", "sempre",
      "tutti", "tutto", "quel", "quella", "questo", "questa", "ora", "cuore", "figlio", "amore"}
GRK = {"ce", "na", "to", "ta", "pu", "en", "ene", "evo", "mu", "su", "es", "pleo", "ole", "oli",
       "olo", "ehi", "ise", "ime", "sena", "mena", "afse", "motti", "cini", "panta", "tin", "tim",
       "tom", "ton", "tos", "tes", "us", "mas", "sas", "vò", "ja", "ipe", "eho", "apù", "pai"}
HEAD = re.compile(r"^\(.*\)$")                            # "(preambolo)", "(il treppiede)"
STOP = re.compile(r"[.!?;]\s*[—-]?\s*$")

lines = [l.strip() for l in open(RAW, encoding="utf-8", errors="replace")]
start = next(i for i, l in enumerate(lines) if l == "LA PASSIONE DI CRISTO")
end = next(i for i, l in enumerate(lines) if i > start and l.startswith("INDO"))   # the riddles


def roman(r):
    v = [{"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}[c] for c in r]
    return sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))


# blocks: runs of lines separated by two or more blank lines; inside a block a single blank line
# separates stanzas. Headings give the place and the number of the song; a place holds until a song
# numbered lower than its first one (the scan repeats there some pages of Martano).
blocks, place, num, cur, blank, back = [], "Martano", "", [[]], 0, None
for l in lines[start:end] + ["", "", "END"]:
    if not l:
        blank += 1
        continue
    if blank and cur[-1]:
        if blank >= 2:
            if sum(len(WORD.findall(x)) for x in sum(cur, [])) > 3:
                blocks.append((place, num, [s for s in cur if s]))
            cur = [[]]
        else:
            cur.append([])
    blank = 0
    up = [c.isupper() for c in l if c.isalpha()]
    if HEAD.match(l) or len(l) <= 3 or sum(up) >= 0.6 * len(up) or re.match(r"[A-Z]{4,}\b", l):
        for p in PLACES + ["Proverbi"]:
            if p != place and difflib.get_close_matches(p.upper(), l.upper().split(), cutoff=0.8):
                back, place, num = (place, None), p, ""
        m = re.fullmatch(r"([CLXVI]+)\.?", l)
        if m:
            num = m.group(1)
            if back and back[1] is None:
                back = (back[0], roman(num))
            elif back and 1 < roman(num) < back[1]:       # a lone I is often noise
                place, back = back[0], None
        continue
    cur[-1].append(l)


def lang(stanzas):
    words = [w.lower() for w in WORD.findall(" ".join(sum(stanzas, [])))]
    i = sum(w in IT for w in words)
    g = sum(w in GRK or bool(re.search(r"[àèéìòóù]\w", w)) for w in words)   # stress marks
    return "it" if i > 1.5 * g and i >= 0.08 * len(words) else "grk" if g > 1.5 * i else None


def verse(stanzas):
    """Verses start with a capital; prose lines often do not, and words are cut at their end."""
    ls = sum(stanzas, [])
    caps = sum(bool(re.match(r"\W*[A-ZÀ-Ú]", l)) for l in ls)
    return caps >= 0.7 * len(ls) and sum(bool(re.search(r"\w-$", l)) for l in ls) < 2


def clean(ls):
    t = " ".join(ls)
    t = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", t)
    t = " ".join(t.replace("—", " ").split()).strip(" -.,;:")
    return re.sub(r"\s+([,;:!?.])", r"\1", t)


def units(grk, it):
    """Group the Italian lines as the Griko stanzas, then cut where both verses end a sentence."""
    k = 0
    for st in grk:
        tr, k = it[k:k + len(st)], k + len(st)
        a = 0
        for i in range(len(st)):
            if i == len(st) - 1 or (STOP.search(st[i]) and STOP.search(tr[i])):
                yield st[a:i + 1], tr[a:i + 1]
                a = i + 1


def proverbs(grk, it):
    """Numbered Griko proverbs and the Italian paragraphs after them, when they are as many."""
    items = []
    for st in grk:
        for l in st:
            if re.match(r"\d+\.\s", l):
                items.append([re.sub(r"^\d+\.\s*", "", l)])
            elif items:
                items[-1].append(l)
    return zip(items, it) if len(items) == len(it) else []


def matches(blocks, tags):
    """A run of Griko blocks and the run of Italian blocks after it (a page of songs and its facing
    page): paired one by one when they are as many, else the two runs as a whole."""
    k = 0
    while k < len(blocks):
        g = k
        while g < len(blocks) and tags[g] == "grk":
            g += 1
        i = g
        while i < len(blocks) and tags[i] == "it":
            i += 1
        if g == k or i == g:
            k = max(k + 1, g)
            continue
        if g - k == i - g:
            yield from ((blocks[j], blocks[j + g - k]) for j in range(k, g))
        else:
            yield ((blocks[k][0], blocks[k][1], sum((b[2] for b in blocks[k:g]), [])),
                   (blocks[g][0], blocks[g][1], sum((b[2] for b in blocks[g:i]), [])))
        k = i


def dup(g, seen):
    """Some pages are scanned twice: the OCR of the copy differs in a few letters."""
    k = re.sub(r"[^a-z]", "", g.lower())
    near = seen.setdefault(k[:10], [])
    if any(difflib.SequenceMatcher(None, k, o).ratio() > 0.85 for o in near):
        return True
    near.append(k)
    return False


rows, seen = [], {}
for (place, _, grk), (_, num, it) in matches(blocks, [lang(b[2]) for b in blocks]):
    if any(re.match(r"\d+\.\s", l) for l in sum(grk, [])):
        pairs = proverbs(grk, it)
    elif verse(grk) and verse(it) and len(sum(grk, [])) == len(sum(it, [])):
        pairs = units(grk, sum(it, []))
    else:
        continue
    for g, i in pairs:
        g, i = clean(g), clean(i)
        ng, ni = len(WORD.findall(g)), len(WORD.findall(i))
        if not (2 <= ng <= 60 and 2 <= ni <= 70) or not (0.5 <= ni / ng <= 2.5):
            continue
        if sum(c.isdigit() or c in "■|{}[]<>^\\*" for c in g + i) > 0:
            continue
        if not dup(g, seen):
            group = "proverbs" if place == "Proverbi" else f"{place} {num}".strip()
            rows.append(["grk", g, "it", i, "", "0", group])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

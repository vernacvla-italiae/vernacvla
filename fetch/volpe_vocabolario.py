"""Pietro Paolo Volpe, Vocabolario napoletano-italiano tascabile (Napoli, Saracino, 1869): each headword with its
first Italian equivalent ("Aco - Ago") and the locutions of the entries with their rendering ("Feletto de puorco,
Costereccio di porco"), from the OCR of two scans on the Internet Archive (Biblioteche di Torino and Google).

    python fetch/volpe_vocabolario.py <data> [--download]

An entry is "Headword, variant - Italian - synonym = locution, rendering - locution, rendering." (the long dash
after the headword, the "=" before the locutions). Lines cut by a hyphen are joined, page headers dropped, and an
entry runs from the text after the previous full stop to the long dash. The headwords are in bold and the OCR
misreads many of them, so a headword pair is kept only when the headword occurs twice in the Neapolitan side of
the other nap sources; a locution is kept when each of its words (3 letters or more, accents ignored) occurs in
the other nap sources or twice in this book, and each word of the rendering 3 times in the Italian side of the
other sources. Of renderings that are a list of one- or two-word synonyms the first is kept; cross references
("V. ...") are skipped. The Torino scan is read first; the Google scan adds the locutions whose Neapolitan side
is not already there. clean=0, group = headword.
"""
import collections, csv, glob, gzip, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "volpe-vocabolario")
IDS = ("VolpeVocabolarioNapoletanoItaliano", "vocabolarionapo01volpgoog")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def raw(i):
    return os.path.join(D, "raw", f"{i}.txt.gz")


if "--download" in sys.argv:
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for i in IDS:
        if not os.path.exists(raw(i)):
            req = urllib.request.Request(f"https://archive.org/download/{i}/{i}_djvu.txt", headers=UA)
            gzip.open(raw(i), "wb").write(urllib.request.urlopen(req, timeout=120).read())
            time.sleep(1)

HEADER = re.compile(r"^\s*(?:[—-]\s*[\dIVXLlO]{1,4}\s*[—-].*|[A-Z]{2,4}\s*(?:[—-]\s*\d+\s*[—-]\s*[A-Z]{2,4})?)\s*$")


def entries(text):
    """(headword, body) of the dictionary part of one OCR text."""
    start = re.search(r"\n\s*A\s*\n|\nAbba", text)
    lines = [ln for ln in text[start.start() if start else 0:].split("\n") if not HEADER.match(ln)]
    t = "\n".join(lines)
    t = re.sub(r"([a-zà-ÿ])[¬-]\s*\n\s*(?=[a-zà-ÿ])", r"\1", t)   # words cut at the end of a line
    t = re.sub(r"\s+", " ", t.replace("¬", ""))
    out, marks = [], [m for m in re.finditer(r"\s—\s", t)]
    prev_end = 0
    for k, m in enumerate(marks):
        seg = t[prev_end:m.start()]
        cut = max(seg.rfind(". "), seg.rfind(".. "))
        head = seg[cut + 2:] if cut >= 0 else seg
        body_end = marks[k + 1].start() if k + 1 < len(marks) else len(t)
        nxt = t[m.end():body_end]
        dot = nxt.rfind(". ")
        body = nxt[:dot + 1] if dot >= 0 else nxt
        out.append((head.strip(), body.strip()))
        prev_end = m.end() + (dot + 1 if dot >= 0 else len(nxt))
    return out


DATA = os.path.dirname(os.path.dirname(D))
ITLEX = italian_lexicon(DATA, exclude=[D])
NAPLEX = collections.Counter()
csv.field_size_limit(1 << 30)
for f in glob.glob(os.path.join(DATA, "*", "*", "pairs.tsv")):
    if os.path.abspath(os.path.dirname(f)) == os.path.abspath(D):
        continue
    with open(f, encoding="utf-8", errors="replace") as h:
        for line in h:
            p = line.split("\t")
            if len(p) >= 4 and p[0] == "nap":
                NAPLEX.update(w.lower() for w in WORD.findall(p[1]))


def na(w):
    return w.lower().translate(str.maketrans("àáâèéêìíîòóôùúû", "aaaeeeiiiooouuu"))


def recount(c):
    out = collections.Counter()
    for w, n in c.items():
        out[na(w)] += n
    return out


ITNA, NAPNA = recount(ITLEX), recount(NAPLEX)
NAPFW = re.compile(r"^(?:De|Lo|Li|Na|Nu|No)\b|\b(?:de|nu|na|cchiù|nce|mme|nne|isso|chisto|chillo)\b")
ELIDED = {"l", "d", "un", "dell", "all", "dall", "nell", "sull", "coll", "quest", "quell", "c", "m", "t", "s", "v",
          "n", "gl", "ch", "buon", "sant", "bell", "tutt"}


class ELISION:  # every apostrophe of an Italian side ends one of the usual elided words
    @staticmethod
    def fullmatch(s):
        return all(w.lower() in ELIDED for w in re.findall(r"(\w+)'", s))
CLEAN = re.compile(r"[A-ZÀ-Ýa-zà-ÿ'’ ]+")


def known_it(s):
    ws = WORD.findall(s)
    if not ws or ws[-1].lower() in {"di", "a", "da", "in", "con", "per", "il", "la", "lo", "un", "una", "del"} \
            or any(len(w) == 1 and w.lower() not in "aeoièl" for w in ws) or re.match(r"\w{1,2}'\w{1,3}$", s):
        return False
    return all(ITNA[na(w)] >= (3 if len(w) >= 3 else 50) for w in WORD.findall(s))


def rendering(s):
    s = re.split(r"[;:(\[]|\s\(", s)[0].strip(" .,")
    parts = [p.strip() for p in s.split(",")]
    if len(parts) > 1 and all(len(p.split()) <= 2 for p in parts):
        s = parts[0]
    return s


def tidy(s):
    s = re.sub(r"\s+([,.'’])", r"\1", s).replace("’", "'")
    s = re.sub(r"'\s+", "'", s)
    return re.sub(r"\s+", " ", s).strip(" .,-")


def rows_of(text, book):
    ents = entries(text)
    own = collections.Counter(na(w) for h, b in ents for w in WORD.findall(h + " " + b))

    def known_nap(s, n_other=1, n_own=2):
        return all(NAPNA[na(w)] >= (5 if len(w) >= 5 else 30 if len(w) >= 3 else 200) for w in WORD.findall(s))

    for head, body in ents:
        head = tidy(head.split(",")[0])
        if not head[:1].isupper() or re.search(r"[A-ZÀ-Ý]", head[1:]) or not CLEAN.fullmatch(head) or not 2 <= len(head) <= 30 or len(head.split()) > 4:
            continue
        if re.match(r"[VY]\.\s", body):
            continue
        gl, _, loc = body.partition("=")
        first = tidy(re.split(r"\s-\s|-(?=[A-ZÀ-Ý])|[,.;(]", gl)[0])
        if CLEAN.fullmatch(first) and first[:1].isupper() and not re.search(r"[A-ZÀ-Ý]", first[1:]) \
                and not NAPFW.search(first) and ELISION.fullmatch(first) and len(first) >= 4 and len(first.split()) <= 4 and first.lower() != head.lower() \
                and known_it(first) and all(NAPNA[na(w)] >= 2 for w in WORD.findall(head)):
            yield ("nap", head, "it", first, "", 0, head.lower()), None
        # locutions: after "=", and pieces of the gloss part that start with the headword
        pieces = re.split(r"\s-\s", loc) if loc else []
        pieces += [p for p in re.split(r"\s-\s", gl)[1:]
                   if "," in p and na(p.split()[0])[:4] == na(head.split()[0])[:4]]
        for p in pieces:
            if "," not in p:
                continue
            d, it = p.split(",", 1)
            d, it = tidy(d), tidy(rendering(it))
            if not CLEAN.fullmatch(d) or not CLEAN.fullmatch(it) or d.lower() == it.lower():
                continue
            if re.search(r"[A-ZÀ-Ý]", d[1:] + it[1:]) or NAPFW.search(it) or not ELISION.fullmatch(it):
                continue
            if re.fullmatch(r"(?:Fare|Far|Avere|Essere|Esser|Dare|Andare|Mettere|Stare)?\s?[a-zà-ÿ]+(?:are|ere|ire|arsi|ersi|irsi)\b.*", it, re.I):
                d = re.sub(r"^(\w+)ò\b", r"\1à", d)  # infinitives in -à read as -ò
            if not 2 <= len(d.split()) <= 10 or not 1 <= len(it.split()) <= 12:
                continue
            if not known_nap(d) or not known_it(it):
                continue
            yield ("nap", d[0].upper() + d[1:], "it", it[0].upper() + it[1:], "", 0, head.lower()), na(d)


def key(row):
    return na(re.sub(r"\W+", " ", row[1])).strip()


# Headword pairs: the bold headwords are often misread into other real words, so one is kept only when the
# two scans (two OCR runs) give the same headword and gloss. Locutions: those of the Torino scan, then those of
# the Google scan whose Neapolitan side is not already there.
books = [list(rows_of(gzip.open(raw(i), "rt", encoding="utf-8", errors="replace").read(), k))
         for k, i in enumerate(IDS)]
heads = [{(key(r), r[3].lower()) for r, k in b if k is None} for b in books]
rows, seen = [], set()
for k, b in enumerate(books):
    for r, loc in b:
        if loc is None:
            if k == 0 and (key(r), r[3].lower()) in heads[1]:
                rows.append(r)
        elif loc not in seen:
            seen.add(loc)
            rows.append(r)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

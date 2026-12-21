"""Headwords and phrases of the Dizionario tascabile veneziano-italiano of Ermolao Paoletti (Venezia,
1851; 2nd ed. 1874), from the OCR of the two Google scans on the Internet Archive.

    python fetch/paoletti.py <data> [--download]

An entry is "Headword Italian, synonyms." (the headword in small capitals, "Brunidor Brunitoio,"),
followed by its phrases after a dash, the Italian opening with a capital ("— un vaso in sin a la
boca Abboccare o rabboccare un fiasco"). The dash stands for the headword when no word of the phrase
starts like it ("— de zente Codazzo" under Coa is "Coa de zente"), and is then put back; phrases
without a dash ("Darse una impenia Darsi una satolla") are read the same way. The Italian is the
first equivalent, cut at the first comma, semicolon, period, parenthesis or " o "; explanations
("dicesi", "vale") and cross-references ("V. Sisila") are dropped. Both scans have many misreadings,
the small capitals of the headwords above all ("iMPtc&R"), and the entries of the 1851 scan run into
each other, so a pair is read from the 1874 scan and kept only if (i) the 1851 scan gives the same
Venetian with an Italian opening alike, (ii) each Venetian word is read 3 times in the other Venetian
sources of data/, and (iii) each Italian word 3 times in the Italian side of the other sources (one
unknown word allowed in an Italian side of 4 words or more); a headword is kept only with a one-word
first equivalent. Single words (headword, first equivalent) are written in lower case, phrases with
a capital. Some pairs read a homograph (the Italian of another sense) or a phrase attached to the
wrong entry: clean=0, group = kind:headword.
"""
import collections, gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _periodvocab import italian_lexicon

IDS = ["dizionariotasca01paolgoog", "dizionariotasca00paolgoog"]          # 1874, 1851
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "veneto" / "paoletti"

if "--download" in sys.argv:
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for i in IDS:
        files = json.loads(get(f"https://archive.org/metadata/{i}/files"))["result"]
        name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
        time.sleep(1)
        (D / "raw" / (i + ".txt.gz")).write_bytes(gzip.compress(get(f"https://archive.org/download/{i}/{name}")))
        time.sleep(1)

WORD = re.compile(r"[^\W\d_]+", re.U)
ABBR = re.compile(r"\((?:[^()]*)\)|\b(?:agg|avv|add|adj|agdj|sost|sm|sf|t|mar|fig|met|prov|loc|ver|vb|v|n|p|pass|"
                  r"att|neut|rif|interj|int|prep|cong|dim|accr|pegg|fam|volg|ant|scherz|gerg)\s*\.", re.I)
EXPLAIN = re.compile(r"(?i)\b(?:dicesi|diccsi|dicasi|vale|cioè|cioe|detto|quello|quella|quelli|quelle|usasi|si dice|"
                     r"chiamasi|specie|sorta|termine|voce|plur|sing|pronome|nome)\b")
FRAG_END = re.compile(r"\s(?:il|lo|la|le|gli|i|di|da|in|a|e|o|ad|per|con|su|un|una|del|della|al|alla|che|ed|od)$")
DASH = re.compile(r"^\s*[—–\-*]+\s*>?\s*")


def read(i):
    t = gzip.open(D / "raw" / (i + ".txt.gz"), "rt", encoding="utf-8", errors="replace").read()
    t = t.replace("’", "'").replace("¬", "-")
    t = re.sub(r"(\w)[-^]\s*\n\s*(\w)", r"\1\2", t)                   # hyphenated line ends
    return t


def entries(text):
    """An entry starts at a line opening with a dash or with a word that has a capital among its
    first three letters (the small capitals are read as "iMPizziROLi" too)."""
    buf = ""
    for line in text.split("\n"):
        line = " ".join(line.split())
        if not line or re.fullmatch(r"[\W\d]*|\w{1,3}|[A-Z][a-z]?\s+[A-Z][a-z]?", line):
            continue                                              # page numbers, running heads ("Im Im")
        if DASH.match(line) or re.match(r"\W?[^\W\d_]{0,2}[A-ZÀ-Ý]", line):
            if buf:
                yield buf
            buf = line
        else:
            buf += " " + line
    if buf:
        yield buf


def headword(tok):
    h = tok.replace("4", "a").replace("&", "a").replace("$", "s")
    return h.lower() if re.fullmatch(r"[^\W\d_]+'?", h) else None


def items(text):
    """(kind, headword, Venetian, Italian) of every entry."""
    head = None
    for e in entries(text):
        e = ABBR.sub(" ", e)
        dash = bool(DASH.match(e))
        e = DASH.sub("", e)
        if re.search(r"\bV\s*[.,]", e[:60]):
            if not dash:
                head = None
            continue                                              # cross-reference
        toks = e.split()
        cut = next((i for i, t in enumerate(toks) if i > 0 and re.match(r"[A-ZÀ-Ý][a-zà-ý']", t)), None)
        if not dash and cut is not None and cut == 1:
            head = headword(toks[0].strip(",.;"))
        if cut is None:
            continue
        ven = " ".join(toks[:cut]).strip(" ,.;:")
        it = " ".join(toks[cut:])
        it = re.split(r"[,;.:(!?»%^]|\s(?:o|od)\s", it)[0].strip()
        if not it or EXPLAIN.search(it):
            continue
        if not dash and cut == 1:
            if head:
                yield "lemma", head, head, it
            continue
        if not head:
            continue
        if dash and not any(w.startswith(head[:4]) for w in WORD.findall(ven.lower())):
            ven = head + " " + ven
        yield "frase", head, ven, it


texts = [read(i) for i in IDS]
VEC = collections.Counter()
for f in D.parent.glob("*/pairs.tsv"):
    if f.parent.resolve() != D.resolve():
        with open(f, encoding="utf-8", errors="replace") as h:
            for line in h:
                p = line.split("\t")
                if len(p) > 2 and p[0] == "vec":
                    VEC.update(w.lower() for w in WORD.findall(p[1]))
IT = italian_lexicon(D.parent.parent, exclude=[D])


def known(ven, it):
    vw = WORD.findall(ven.lower())
    iw = WORD.findall(it.lower())
    unk = sum(IT[w] < 3 for w in iw)
    return all(VEC[w] >= 3 for w in vw) and unk <= (1 if len(iw) >= 4 else 0)


rows, seen = [], set()
found = [collections.Counter(), collections.Counter()]
for n, t in enumerate(texts):
    for kind, head, ven, it in items(t):
        found[n][(ven.lower(), WORD.findall(it.lower())[0][:4] if WORD.findall(it) else "")] += 1
for t in texts[:1]:
    for kind, head, ven, it in items(t):
        if found[1][(ven.lower(), WORD.findall(it.lower())[0][:4] if WORD.findall(it) else "")] == 0:
            continue                       # not read in the 1851 scan with an Italian opening alike
        if any(re.search(r"[^\w\s'’]|\d|\w[A-ZÀ-Ý]|\s[A-ZÀ-Ý]", x) for x in (ven, it)) or FRAG_END.search(" " + it.lower()) \
                or re.match(r"(?i)(?:della|dello|degli|delle|del|di|e|o)\b", it):
            continue
        nv, ni = len(WORD.findall(ven)), len(WORD.findall(it))
        if re.search(r"\w{3,}' \w|\w'$", it):
            continue                                              # a word broken at a line end ("Acconcia' mente")
        if kind == "lemma":
            if ni > 1 or len(it) < 3 or IT[it.lower()] < 5:
                continue
            ven, it = ven.lower(), it.lower()
        else:
            if not (2 <= nv <= 15 and 1 <= ni <= 15) or re.search(r"\b\w\b(?<![aeiouàèéìòóù])", ven.lower() + " " + it.lower()):
                continue
            ven, it = ven[0].upper() + ven[1:], it[0].upper() + it[1:]
        key = (ven.lower(), it.lower())
        if key in seen or ven.lower() == it.lower() or not known(ven, it):
            continue
        seen.add(key)
        rows.append(("vec", ven, "it", it, "", 0, f"{kind}:{head}"))

n = sum(write(D, rows).values())
print(n, "pairs ->", D / "pairs.tsv")

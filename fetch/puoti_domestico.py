"""Headwords and locutions of Basilio Puoti, Vocabolario domestico napoletano e toscano compilato nello studio di
Basilio Puoti, 2nd ed. (Napoli, 1850), each Neapolitan word or locution with its Tuscan equivalent ("Suorvo",
"Sorbo"; "Scarfaletto", "Scaldaletto"; "Pigliare in bocca, o mmocca", "Pigliare il boccone"), from the OCR of the
Google scan (Biblioteca Nazionale di Napoli copy) on the Internet Archive.

    python fetch/puoti_domestico.py <data> [--download]

An entry is "HEADWORD [e VARIANT], part of speech. Definition. Tuscan equivalents. Quotations." and a sub-entry
"§. n. Locution, vale Definition. Tuscan equivalents. Quotations."; in print the definition is in italics and the
equivalents in roman, which the OCR does not keep, so the equivalents are taken as the sentence after the
definition when it is a list of short items (at most 4 words each) whose words are known to the Italian side of the
other sources, and the sentence is not the abbreviation of a quoted author (an abbreviation followed by a number or
by another abbreviation). The headword is recased ("SUORVO" -> "Suorvo"); entries and locutions whose Neapolitan
form equals the Tuscan, locutions written nearly as in Tuscan ("Alzare la voce", "Alzar la voce"; the book
often gives the Italianised form), locutions with a word unknown to the other sources, cross-references ("v. STARE") and locutions offering an Italian alternative (", o ...")
are left out. OCR errors are left in, clean=0, group = headword.
"""
import collections, difflib, gzip, os, re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _periodvocab import WORD, italian_lexicon

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "puoti-domestico")
ID = "bub_gb_EEPBibz2HiEC"
RAW = os.path.join(D, "raw", ID + "_djvu.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{ID}_djvu.txt", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=300).read())

HEAD = re.compile(r"^([A-ZÀ-Ý'’]{3,}(?:\s+e\s+[A-ZÀ-Ý'’]{3,})?)\s*[,.]\s*(.*)$")
SUB = re.compile(r"^[$§5J.S]\s*[-.]?\s*[0-9iIoOlt]{0,3}\s*[.,]\s*(?=[A-ZÀ-Ý])")   # "§. 12.", "$.io.", "5. 1."
POS = re.compile(r"^(?:(?:sost|sust|susT|s|add|ado|agg|aeg|verb|vehb|vbrb|att|neut|pass|rifl|rifi|avv|prep|cong|"
                 r"accr|dim|pegg|masch|femm|m|f|plur|pi|e|interj|partic|part|pron|n|plvr|mascb|fbmm|masgh)"
                 r"\s*[.,]\s*|[a-z»]{1,5}[.,]\s+)+", re.I)
RUNHEAD = re.compile(r"^\W*(?:\d+\W*)?[A-Z]{1,3}\W*(?:\d+\W*)?$|^\W*\d*\W*$|^Digitized by")
SHORT = set("a e o i u de di da la lo li le ca co cu pe pi nu na no 'n in il al ad se si me te ce ne mi ti vi "
            "ha ho è nn ll".split())
ALT = re.compile(r",\s*o\s+(?:\w+\s+){0,1}\w+")


def units(lines):
    """(headword, kind, text) for entries and sub-entries, lines joined and hyphenation removed."""
    head, cur = None, None
    for l in lines:
        l = " ".join(l.split())
        if not l or RUNHEAD.match(l):
            continue
        m = HEAD.match(l)
        if m and not l.startswith(("V.", "N.")):
            if cur:
                yield cur
            head = m[1]
            cur = [head, "head", m[2]]
            continue
        if head and SUB.match(l):
            if cur:
                yield cur
            cur = [head, "sub", SUB.sub("", l)]
            continue
        if cur:
            cur[2] = cur[2][:-1] + l if re.search(r"\w-$", cur[2]) else cur[2] + " " + l
    if cur:
        yield cur


SENT = re.compile(r"(?<=[^\sA-Z]\w)\.\s+(?=[A-ZÀ-Ý])")


def abbreviations(units):
    """Quoted-author abbreviations: a capitalised token with a full stop followed by a number or by another one."""
    c = collections.Counter()
    for _, _, t in units:
        for m in re.finditer(r"\b([A-ZÀ-Ý][a-zA-Zà-ÿ]{0,9})\.\s+(?=\d|[A-ZÀ-Ý][a-zA-Zà-ÿ]{0,8}\.\s)", t):
            c[m[1]] += 1
    return {w for w, n in c.items() if n >= 3}


def tuscan(sents, abbr, lex):
    """The Tuscan equivalents: the sentence after the definition, if it is a list of short known items."""
    if len(sents) < 2:
        return None
    t = sents[1].strip(" ,;.")
    first = re.match(r"[^\W\d_]+", t)
    if not first or first[0] in abbr or len(t) > 80:
        return None
    if len(sents) > 2 and re.match(r"\d", sents[2]):          # "Suono. Bocc. G. 2." split oddly
        return None
    items = [i.strip() for i in re.split(r"[,;]", t) if i.strip()]
    if not items or any(len(i.split()) > 4 for i in items):
        return None
    ws = WORD.findall(t)
    if not ws or re.search(r"[^\w'’ ,]|\d|_", t) or any(lex[w.lower()] < 3 for w in ws if len(w) >= 3) \
            or any(len(w) < 3 and w.lower() not in SHORT for w in ws):
        return None
    return t


def recase(h):
    h = h.split(" e ")[0].replace("’", "'")
    return h[:1] + h[1:].lower()


def plain(s):
    return re.sub(r"[^a-z]", "", s.lower().translate(str.maketrans("àáèéìíòóùú", "aaeeiioouu")))


def nap_lexicon(data, exclude):
    """Word counts of the Neapolitan side of the other napoletano sources (the capitals of the headwords are
    badly read, "Bymbvce" for "Bambace", so a headword is kept only if another source has it)."""
    c = collections.Counter()
    for f in Path(data).glob("napoletano/*/pairs.tsv"):
        if f.parent.resolve() == Path(exclude).resolve():
            continue
        for line in open(f, encoding="utf-8", errors="replace"):
            p = line.split("\t")
            if len(p) > 2 and p[0] == "nap":
                c.update(plain(w) for w in WORD.findall(p[1]))
    return c


def known(text, nap, lex):
    """Every word of 3 letters or more read elsewhere, in Neapolitan or in Italian."""
    ws = [w for w in WORD.findall(text) if len(w) >= 3]
    return all(nap[plain(w)] >= 2 or lex[w.lower()] >= 3 for w in ws) and re.search(r"\w{3,}$", text)


def rows(text, lex, napl):
    lines = text.split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("ABBAGLIAMENTO"))
    U = list(units(lines[start:]))
    abbr = abbreviations(U)
    for head, kind, t in U:
        if re.search(r"\b[vV]\.\s*[A-ZÀ-Ý]{3,}", t[:60]):    # cross-reference
            continue
        if kind == "head":
            body = POS.sub("", t)
            sents = SENT.split(body)
            nap = recase(head)
            it = tuscan(sents, abbr, lex)
            if it and not re.search(r"[^A-Za-zÀ-ÿ']", nap) and plain(nap) != plain(it.split(",")[0]) \
                    and napl[plain(nap)] >= 2:
                yield ("nap", nap, "it", it.rstrip(" ."), "", 0, nap)
        else:
            m = re.match(r"^(.{3,60}?)\s*,?\s+(?:vale|dicesi|si dice|diciamo)\b\s*(.*)$", t)
            if not m:
                continue
            loc, rest = m[1].strip(" ,;"), m[2]
            if ALT.search(loc) or re.search(r"[^\w'’ ]|\d|_", loc) or not known(loc, napl, lex) \
                    or re.search(r"\b(?:neut|att|pass|rifl|verb|sost|add|pur|anche|ancora|figurat\w*|detto)\b", loc) \
                    or any(len(w) <= 2 and w.lower() not in SHORT for w in WORD.findall(loc)):
                continue
            sents = SENT.split(rest)
            it = tuscan(sents, abbr, lex)
            if it and difflib.SequenceMatcher(None, plain(loc), plain(it.split(",")[0])).ratio() < 0.8:
                yield ("nap", loc.replace("’", "'"), "it", it.rstrip(" ."), "", 0, recase(head))


if __name__ == "__main__":
    DATA = os.path.dirname(os.path.dirname(D))
    LEX = italian_lexicon(DATA, exclude=[D])
    write(D, rows(gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read(), LEX, nap_lexicon(DATA, D)))

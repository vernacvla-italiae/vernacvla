"""Sicilian proverbs with the Tuscan proverb of the same sense, and the proverbs of the other dialects of Italy
that Pitrè prints beside them, from Giuseppe Pitrè, Proverbi siciliani raccolti e confrontati con quelli degli altri
dialetti d'Italia (Palermo, Pedone Lauriel, 1880, 4 volumes; Biblioteca delle tradizioni popolari siciliane VIII-XI;
Pitrè 1841-1916, public domain), from the OCR of the University of Michigan scans on the Internet Archive.

    python fetch/pitre_proverbi_equivalenti.py [<data>] [--download]

An entry is a Sicilian proverb, with its variants joined by "— o" / "— e" and sometimes an Italian note, followed
by the proverbs of the same sense of other dialects, each ending with the abbreviation of its dialect (the "Tavola
delle abbreviazioni" of volume I: Tosc., Nap., Sard., Cors., Lecc., Abr., Ven., Gen., Mil., Piem., Friul. ...):

    Cui dormi nun pigghia pisci — o — Lu marinaru chi dormi nu nni pigghia pisci.
    Chi dormi, nun pisca. Nap.
    Chi dorme, non piglia pesci — e Volpe che dorme, vive sempre magra — e ... Tosc.

The Tuscan proverb is the Italian equivalent: the first of its variants is taken. The Sicilian proverb is the last
proverb of the untagged run before the tagged lines, its first variant, unless that is an Italian note (more words
known only to the Italian of data/ than only to the Sicilian), in which case the one before; if that is not a clean
proverb, the entry gives no Sicilian row (its other dialects are kept). Each proverb of our
varieties in the entry gets the same Tuscan equivalent; Pitrè's remarks (a colon, "vedi", "cap.", "proverbio",
a lowercase start) are not taken as proverbs, and of a Tuscan line that quotes after a colon only the quote is kept; entries without a Tuscan proverb are left out. The OCR
misreads the abbreviations ("Tose", "Ahr", "Lece", "Bei'g", "Gtn"): they are matched to the table by edit
distance. A Tuscan proverb is kept only if three words in four are words of the Italian of data/, and its words
misread by the OCR are corrected as in duringsfeld_equivalenti.py ("mcraviglia" -> "meraviglia"). Writes idioms.tsv (lang, saying, literal_it, equivalent_it, meaning, source) into
data/siciliano/pitre-proverbi-equivalenti; source = volume and printed page.
"""
import collections, csv, difflib, gzip, pathlib, re, sys, time, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from duringsfeld_equivalenti import italian_lexicon, spell  # noqa: E402

DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
OUT = DATA / "siciliano" / "pitre-proverbi-equivalenti"
RAW = OUT / "raw"
IDS = [f"afm3499.{v:04d}.001.umich.edu" for v in (8, 9, 10, 11)]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

# the dialect abbreviations of the table, with our code (None: Tuscan, the Italian side; "": not ours)
TAGS = {"Tosc": None, "Abr": "abr", "Berg": "lmo_east", "Bol": "eml", "Bresc": "lmo_east", "Cal": "cal",
        "Cal-Reg": "cal", "Com": "lmo", "Cors": "cos", "Ferr": "eml", "Friul": "fur", "Gen": "lij", "Istr": "vec",
        "Lecc": "sal", "Lig": "lij", "Lomb": "lmo", "March": "cit", "Mil": "lmo", "Mirand": "eml", "Nap": "nap",
        "Pad": "vec", "Parm": "eml", "Piac": "eml", "Piem": "pms", "Pugl": "apu", "Regg": "eml", "Rom": "eml",
        "Roman": "cit", "Sard": "srd", "Trent": "vec", "Triest": "vec", "Umb": "cit", "Ven": "vec", "Venez": "vec",
        "Ver": "vec", "Vic": "vec", "Lat": ""}
NAMES = list(TAGS)
TAIL = re.compile(r"(?<=[.!?»)])\s+([A-Z2W][\w'^\-]{1,7})[.,*^:;]?\s*[a-z]?\s*$")


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for i in IDS:
        f = RAW / f"{i}_djvu.txt.gz"
        if not f.exists():
            time.sleep(1)
            u = f"https://archive.org/download/{i}/{i}_djvu.txt"
            f.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()))


def tag_of(tok):
    t = tok.strip(".,*^:;'")
    t = {"Tose": "Tosc", "2hsc": "Tosc", "Ahr": "Abr", "Lece": "Lecc", "Gtn": "Gen", "Uom": "Rom", "Bom": "Rom",
         "Boman": "Roman", "Frkil": "Friul", "Pieni": "Piem", "Lomh": "Lomb", "Wlarch": "March"}.get(t, t)
    if t in TAGS:
        return t
    m = difflib.get_close_matches(t, NAMES, n=1, cutoff=0.75)
    return m[0] if m and len(t) >= 3 else None


HEADER = re.compile(r"PROVERBI\s+SICILIANI|P[iI]TR[ÈE]|^[^a-z]*\d+\s*$|^\s*\d+\s+[A-Z ,.]+$|^[A-Z ,.'’]+\s+\d+\s*$")


def items(text, vol):
    """(page, text, tag) of each item: lines joined until one ends with a dialect abbreviation; an untagged run is
    returned as one item with tag None. A line where an item ends in the middle ("... da morte. Gen. La sogu ...")
    is split after the abbreviation."""
    page, cur = 0, []
    for raw in text.split("\n"):
        raw = " ".join(raw.split())
        m = re.match(r"^(\d{1,3})\s+[A-Z]|.*\s(\d{1,3})$", raw)
        if HEADER.search(raw):
            if m:
                page = int(m[1] or m[2])
            continue
        if not raw:
            continue
        parts, last = [], 0
        for x in re.finditer(r"(?<=[.!?»),])\s+([A-Z][\w'^\-]{1,7})[.,]\s+(?=[A-Z'«])", raw):
            if tag_of(x[1]) and (raw[x.start() - 1] != "," or x[1].strip(".,") in TAGS):
                parts.append(raw[last:x.end()].strip())
                last = x.end()
        parts.append(raw[last:].strip())
        for line in filter(None, parts):
            cur.append(line)
            t = TAIL.search(line)
            tag = tag_of(t[1]) if t else None
            if tag:
                body = " ".join(cur)
                body = body[:body.rfind(t[1])].strip()
                yield page, body, tag
                cur = []
            elif re.search(r"[.!?»]$", line) and not re.search(r"—\s*[eo]?$", line):
                yield page, " ".join(cur), None
                cur = []


def words(s):
    return [w.lower() for w in re.findall(r"[^\W\d_]+", s)]


def lexicons():
    csv.field_size_limit(1 << 30)
    it, scn = collections.Counter(), collections.Counter()
    for f in list((DATA / "siciliano").glob("*/pairs.tsv"))[:40]:
        if f.parent == OUT:
            continue
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["lang"].startswith("scn"):
                scn.update(words(r["text"]))
                if r["pivot"] == "it":
                    it.update(words(r["ref"]))
    return {w for w, n in it.items() if n >= 2}, {w for w, n in scn.items() if n >= 2}


def first_variant(s):
    s = re.sub(r"\s*\((?:o|e)\s*[—~-][^)]*\)", "", s)           # inline variants "(o — gana)"
    s = re.sub(r"\s*\{[^}]*\)|\s*\{[^}]*\}|\s*\([A-Z][a-z]+\)", "", s)   # places "{Catania)"
    s = re.split(r"\s+[—–~-]+\s*[*•]?\s*[-—]?\s*[eo]?\s*(?:[—–-]\s*)?(?=[A-Z'«(■]|\s*$)|\s+[—–-]+\s*[eo]\s*$", s)[0]
    s = re.sub(r"\s*\((?:o|e)?\s*$", "", s)                    # an inline variant cut at the end of a line
    s = re.sub(r"(\w)- (\w)", r"\1\2", s).lstrip("■•*· ")
    return " ".join(s.split()).strip(" —-~,;")


def is_note(s, it, scn):
    w = words(s)
    return sum(x in it and x not in scn for x in w) > sum(x in scn and x not in it for x in w)


def good(s):
    w = words(s)
    return 2 <= len(w) <= 40 and not re.search(r"[\d^{}\[\]|<>/\\]|^Vedi\b|^V\.\s", s)


def saying(s):
    """a proverb, not one of Pitrè's remarks: starts with a capital, no colon, no reference to a chapter"""
    return good(s) and re.match(r"[A-ZÀ-Ý'«‘]", s) and ":" not in s and not re.search(
        r"\b(?:prov|cap|cfr|vedi|Vedi|Cioè|cioè|dice|dicono|proverbio)\b", s)


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    it_lex, scn_lex = lexicons()
    big = italian_lexicon()

    def italian(x):
        w = words(x)
        return sum(y in big for y in w) >= 0.75 * len(w)
    rows, seen = [], set()
    for v, i in enumerate(IDS, 1):
        text = gzip.decompress((RAW / f"{i}_djvu.txt.gz").read_bytes()).decode("utf-8", "replace")
        run, group = [], []
        def flush():
            tusc = [spell(first_variant(b.rsplit(": ", 1)[-1]), big) for p, b, t in group if t == "Tosc"]
            tusc = [x for x in tusc if saying(x) and italian(x)]
            if not tusc or not run:
                return
            eq = tusc[0]
            units = [first_variant(b) for p, b in run]
            while len(units) > 1 and is_note(units[-1], it_lex, scn_lex):
                units.pop()                             # an Italian note after the proverb
            units = units[-1:] if units and saying(units[-1]) and not is_note(units[-1], it_lex, scn_lex) else []
            page = (run[-1][0] if run else group[0][0])
            out = [("scn", units[-1], page)] if units else []
            out += [(TAGS[t], first_variant(b), p) for p, b, t in group if TAGS.get(t)]
            for lang, say, p in out:
                if saying(say) and (lang, say) not in seen and say.lower() != eq.lower():
                    seen.add((lang, say))
                    rows.append((lang, say, "", eq, "", f"vol. {v} p. {p}"))
        for page, body, tag in items(text, v):
            if tag is None:
                if group:
                    flush()
                    run, group = [], []
                run.append((page, body))
                run = run[-3:]
            else:
                group.append((page, body, tag))
        flush()
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "idioms.tsv", "w", encoding="utf-8") as f:
        f.write("lang\tsaying\tliteral_it\tequivalent_it\tmeaning\tsource\n")
        for r in rows:
            f.write("\t".join(" ".join(str(x).split()) for x in r) + "\n")
    c = collections.Counter(r[0] for r in rows)
    print(dict(sorted(c.items())), len(rows), "rows", file=sys.stderr)

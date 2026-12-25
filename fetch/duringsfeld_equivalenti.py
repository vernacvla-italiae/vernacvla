"""Dialect proverbs with the Italian proverb of the same sense, from I. and O. von Reinsberg-Düringsfeld,
Sprichwörter der germanischen und romanischen Sprachen vergleichend zusammengestellt (Leipzig, Fries, 1872-1875,
2 volumes, public domain), from the OCR of the Toronto scans already kept in comuni/duringsfeld-proverbi/raw.

    python fetch/duringsfeld_equivalenti.py [<data>]

Each numbered entry of the book gathers, under one German proverb, the proverbs of the same sense in the Germanic and
Romance languages; in the Italian group the Italian proverbs come first, untagged, and the dialect proverbs follow,
each with the dialect's abbreviation in brackets ("Se ari male, peggio mieterai. Wenn du schlecht ackerst, ...
Chi mal ara, pèg taia. (l. m.) Wer schlecht ackert, ..."). The book thus gives, by construction, the Italian
equivalent of every dialect proverb of an entry that has an Italian one. For each dialect proverb of our varieties
the converter takes the proverb (the last sentence before the tag, as duringsfeld_proverbi.py does), its literal
German translation (the first sentence after the tag) and, as its Italian equivalent, the nearest untagged Italian
proverb before it in the same entry (else the first one after it), provided that at most MAXF tags of other
languages stand between the two (more mean that the OCR lost the header of an entry between them); an untagged
sentence counts as Italian when it is followed by a German sentence and every word of it is a word of the Italian
side of data/ (allowing one unknown word in five), which keeps out the Latin, French, Spanish and Portuguese
proverbs. Where the entry has no Italian proverb, a Tuscan one (t., flr., luc.) is taken instead and marked in
the column `equiv_src`. Entries without either are left out. Entry headers are the numbers that follow the last
one; a header whose number the OCR damaged ("51tJ.", "823-") fills a gap of the sequence. The common misreadings
are fixed (è read as h or k, l' as r, "II" for "Il"), and in the Italian a word unknown to the Italian of data/ is
replaced by the most frequent known word that differs from it by one OCR letter confusion ("gamha" -> "gamba"). Writes idioms.tsv (lang, saying, literal_it, equivalent_it, meaning, source, literal_de, equiv_src)
into data/comuni/duringsfeld-equivalenti; the OCR errors of the source remain, see the README.
"""
import collections, csv, gzip, pathlib, re, sys

DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
RAW = DATA / "comuni" / "duringsfeld-proverbi" / "raw"
OUT = DATA / "comuni" / "duringsfeld-equivalenti"
IDS = ["sprichwrterder01druoft", "sprichwrterder02dr"]

# the abbreviations of the book (Sprachentafel), as the OCR reads them ("1." for "l.", "Hg." for "lig.", "Id." for
# "ld."), mapped to our codes; Gallurese (sa. S.) and the Engadine Ladin (ld. O.-E., U.-E.) are not ours
LANG = [(r"v(?:\.\s*(?:trst|tr\.st|trt|trat|ver|vic))?", "vec"), (r"[1lI][.,]\s*m", "lmo"), (r"[1lI][.,]\s*(?:b|brs)", "lmo_east"),
        (r"(?:lig|Hg)(?:\.\s*(?:ni|it))?(?:\.\s*ge[nu])?", "lij"), (r"p[il][ec][mn]i?", "pms"), (r"frl", "fur"),
        (r"(?:em|eni|cm|ein)\.\s*[BPR]|ro[mn]i?|roin", "eml"), (r"(?:Id|ld|1d)\.\s*(?:bd|grd)|grd", "lld"), (r"npl", "nap"),
        (r"s(?:\.\s*C)?", "scn"), (r"sa(?:\.\s*(?:L|M|Log|L\.,\s*M))?", "srd"), (r"ap\.\s*B|ap", "apu"),
        (r"ap\.\s*L", "sal"), (r"cal", "cal"), (r"crs(?:\.\s*[ms])?", "cos"), (r"Ro|u", "cit")]
TUSCAN = r"t|flr|lu[ce]"
ITALIAN_GROUP = re.compile(r"(?:mi|ni|si|it|sa|lig|Hg|v|vi|s|ap|em|eni|cm|1|l|I|crs|Ro|u|ro[mni]+|t|flr|lu[ce]|p[il][ec][mn]i?|frl|npl|cal)[.,]")
ANY_TAG = re.compile(r"\((?:(?:mi|ni|si|it)\.\s*)?([^()\s][^()]{0,14}\.[^()]{0,8}?)\)")     # a tag has a dot
MARGIN = re.compile(r"\s(?:mi|ml|ni|nl|si|it|lt|fz|sf|nf|sw|lm|sp|pt|wl|cw|ld|dn|nd|e|ndl|engl|al|dt|da|is|nw|"
                    r"md|pd|od|ad|en|sc)\.(?=\s)")
GERMAN = set("der die das und ist nicht ein eine einen dem den des sich wer man mit auf zu im wie als hat kann wird "
             "nur ihn sie er es noch auch von aus vom zum zur sein seine wenn dass daß nach nichts alle kein keine ohne "
             "bei ich du wir ihr was wo so am um aber oder".split())
MAXF = 1          # more tags of other languages than this between two proverbs: they are in different entries
ACCENT = str.maketrans("äöüÄÖÜ", "àòùÀÒÙ")


def lang_of(tag):
    tag = " ".join(tag.split()).rstrip(".")
    for pat, code in LANG:
        if re.fullmatch(pat, tag):
            return code
    if re.fullmatch(TUSCAN, tag):
        return "tusc"
    return None


def words(s):
    return [w.lower() for w in re.findall(r"[^\W\d_]+", s)]


def italian_lexicon():
    """the words of the Italian side of a few large and proverb-rich sources of data/"""
    csv.field_size_limit(1 << 30)
    lex = collections.Counter()
    srcs = [DATA / "friulano" / "finetranslations" / "pairs.tsv", DATA / "piemontese" / "gentile" / "pairs.tsv"] + \
        sorted((DATA / "comuni").glob("wikiquote-*/pairs.tsv"))
    for f in srcs:
        if f.exists():
            for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
                if r["pivot"] == "it":
                    lex.update(words(r["ref"]))
    return collections.Counter({w: n for w, n in lex.items() if n >= 2})




OCR_SWAPS = {"c": "e", "e": "c", "n": "u", "u": "n", "h": "b", "b": "h", "l": "i", "i": "l", "t": "f", "f": "t",
             "r": "n", "a": "e", "o": "c"}


def spell(s, lex):
    """an Italian word that the OCR misread ("gamha", "povcra", "sctte") is replaced by the most frequent word of
    the lexicon that differs from it by one of the letter confusions of the OCR (c/e, n/u, h/b, l/i, t/f, r/n, a/e,
    o/c); short words, words of the lexicon and words with no such neighbour are left as they are"""
    def one(m):
        w = m[0]
        lw = w.lower()
        if len(lw) < 4 or lw in lex:
            return w
        cands = {lw[:i] + OCR_SWAPS[c] + lw[i + 1:] for i, c in enumerate(lw) if c in OCR_SWAPS}
        best = max((c for c in cands if c in lex), key=lambda c: lex[c], default=None)
        if not best:
            return w
        return best.capitalize() if w[:1].isupper() else best
    return re.sub(r"[^\W\d_]+", one, s)


def fix(s):
    s = re.sub(r"(\w)-\s+([a-zäöüß])", r"\1\2", s)
    s = re.sub(r"\bII\b", "Il", s)
    s = re.sub(r"^AI\b", "Al", s)
    s = re.sub(r"(?<=\s)[hk](?=\s)|(?<=\s)[hk](?=[.,])", "è", " " + s + " ")   # the grave e read as h or k
    s = re.sub(r"(?<=\s)r (?=[aeiouàèéìòù])", "l'", s)                              # l' read as r
    return " ".join(s.split()).strip(" ,;")


def entries(text):
    """(number, text) of each numbered entry: a header is a line "N. German proverb" whose number follows the last
    one by at most 12 (the OCR misreads some numbers), not a cross-reference ("8. Absent u. s. w."); the index at the
    end of volume 2 ("775. Bd. I.") closes the last entry"""
    lines = text.split("\n")
    heads, last = [], 0
    for k, l in enumerate(lines):
        m = re.match(r"^\s*(\d{1,4})\.\s+[A-ZÄÖÜ]", l)
        if not m or re.search(r"u\.\s*s\.\s*w", l):
            continue
        if re.match(r"^\s*\d+\.\s+[BE]d\.", l):
            heads.append((k, 0))
            break
        n = int(m[1])
        if last < n <= last + 12:
            heads.append((k, n))
            last = n
    # a header whose number the OCR damaged ("51tJ. Unkraut vergeht nicht.", "823- Jeder hat ...") fills a gap
    fill = []
    for (a, n), (b, m) in zip(heads, heads[1:]):
        if m and m > n + 1:
            for k in range(a + 1, b):
                l = lines[k]
                if (not lines[k - 1].strip() and re.match(r"^\s*\d[\dtJlIOoS]{0,3}\s*[.\-–,]\s+[A-ZÄÖÜ]", l)
                        and not re.match(r"^\s*\d+\.\s", l) and german(l)):
                    fill.append((k, n + 1))
    heads = sorted(heads + fill)
    for (a, n), (b, _) in zip(heads, heads[1:] + [(len(lines), 0)]):
        if n:
            t = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", "\n".join(lines[a:b]))
            t = re.sub(r"\[[^\]\n]{0,60}", "[", t)
            yield n, " ".join(t.split())


SENT_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-ÝÈ'’«])")


def german(s):
    return sum(w in GERMAN for w in words(s)) >= 1


def italian(s, lex):
    w = words(s)
    if not 3 <= len(w) <= 30 or german(s) or re.search(r"[\d^/|\\{}<>*_=]|[a-zàèéìòù][A-Z]", s):
        return False
    unknown = sum(x not in lex for x in w)
    return unknown <= len(w) // 5


def scan(text, vol, lex):
    for n, e in entries(text):
        e = MARGIN.sub(" ", e)
        e = re.sub(r"\b[S8][.,]\s[^.!?()]{0,50}?\b[uv][.,]\s*[sa][.,]\s*[wvi]\w?[.,]?", " ", e)   # "S. Chi tempo u. s. w."
        tags = [(m.start(), m.end(), lang_of(m[1])) for m in ANY_TAG.finditer(e)]
        # the tags of the other languages: more than MAXF between the Italian proverb and the dialect one mean that
        # the OCR lost the header of an entry between them
        foreign = [a for a, b, c in tags if c is None and not re.match(ITALIAN_GROUP, e[a + 1:b])]
        # Italian proverbs: untagged sentences followed by a German sentence
        clean = ANY_TAG.sub(" § ", e)                   # mark every tag, so a tagged proverb is never untagged
        ital, pos = [], 0
        sents = [(m.start(), m.end()) for m in re.finditer(r"[^.!?§]+[.!?]", clean)]
        for (a, b), (c, d) in zip(sents, sents[1:]):
            s, nxt = clean[a:b].strip(), clean[c:d]
            if "§" in clean[b:c]:
                continue
            if italian(s, lex) and german(nxt) and s[:1].isupper():
                ital.append((a, spell(fix(s.translate(ACCENT)), lex)))
        tusc = []
        out = []
        for a, b, code in tags:
            if code is None:
                continue
            before = e[max(0, a - 300):a].strip()
            before = ANY_TAG.split(before)[-1]
            d = SENT_END.split(before)[-1].strip()
            g = re.match(r"\s*(.+?[.!?])(?=\s+[A-ZÀ-Ý\d(]|\s*$)", e[b:b + 400])
            if not g or re.search(r"\bu\.\s*s\b", d) or "[" in d or not d:
                continue
            g = fix(g[1])
            if g.startswith("S.") or "u. s. w" in g:
                g = ""
            d = fix(d if code == "eml" else d.translate(ACCENT))
            wd = words(d)
            if not 1 <= len(wd) <= 30 or german(d) or re.search(r"[\d^/|\\{}<>*_=«»&■]|[a-zàèéìòù][A-Z]|\bs\.\s*to\b", d):
                continue
            if code == "tusc":
                tusc.append((a, spell(d, lex)))
            else:
                out.append((a, code, d, g))
        def near(pool, a):
            """the nearest proverb of the pool before position a with no foreign tag between, else the first after"""
            prev = [(p, x) for p, x in pool if p < a and sum(p < f < a for f in foreign) <= MAXF]
            if prev:
                return prev[-1][1]
            nxt = [(p, x) for p, x in pool if p > a and sum(a < f < p for f in foreign) <= MAXF]
            return nxt[0][1] if nxt else ""

        for a, code, d, g in out:
            eq, src = near(ital, a), "it"
            if not eq:
                eq, src = near(tusc, a), "t"
            if not eq or eq.rstrip(".!? ") == d.rstrip(".!? "):
                continue
            yield code, d, "", eq, "", f"{vol} no. {n}", g, src


if __name__ == "__main__":
    lex = italian_lexicon()
    rows, seen = [], set()
    for k, i in enumerate(IDS, 1):
        text = gzip.decompress((RAW / f"{i}_djvu.txt.gz").read_bytes()).decode("utf-8", "replace")
        for r in scan(text, f"vol{k}", lex):
            if (r[0], r[1]) not in seen:
                seen.add((r[0], r[1]))
                rows.append(r)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "idioms.tsv", "w", encoding="utf-8") as f:
        f.write("lang\tsaying\tliteral_it\tequivalent_it\tmeaning\tsource\tliteral_de\tequiv_src\n")
        for r in rows:
            f.write("\t".join(" ".join(str(x).split()) for x in r) + "\n")
    c = collections.Counter((r[0], r[7]) for r in rows)
    for k in sorted(c):
        print(*k, c[k], file=sys.stderr)
    print(len(rows), "rows", file=sys.stderr)

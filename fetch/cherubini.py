"""Phrases of the Vocabolario milanese-italiano of Francesco Cherubini (Milano, Imperial Regia Stamperia, 1839-1843,
4 volumes, and the supplement of 1856, public domain), from the OCR of the Google scans on the Internet Archive.

    python fetch/cherubini.py [<data>] [--download]

A phrase of an entry is a paragraph of its own, written "Milanese phrase. Italian rendering. Comment." ("Mal consejaa.
Mal consigliato", "Son borlaa-giò de la paura. Mi è cascato il cuore dalla paura"); the pair kept is the phrase with
the Italian up to the first full stop, semicolon, colon or bracket, read by _periodvocab.py (the dots "...." Cherubini
prints between a phrase and its rendering are read as a full stop first). A Milanese word is taken as misread when read
only once in the five volumes, an Italian word when read fewer than 3 times there and in the Italian side of the other
sources of data/. On top of _periodvocab.py, pairs whose Italian side has a word with a Milanese double vowel
("Saltàa") or ending in a consonant other than l, n, r, and Milanese sides ending in a stray one- or two-letter token,
Italian sides with an apostrophe that is not an elision ("Non'iar") and Italian sides that repeat a Milanese word with
a final accent or end on an article or "come" are left out. Then (fix and clean): Y is read V on the Milanese side
("Yess" -> "Vess", "Vcss" -> "Vess"), an initial F is read V on the Italian side when the V-form is 5 times as frequent
in the lexicon ("Festire" -> "Vestire", "Fiso" -> "Viso"), and pairs are left out whose Italian has a "?" (Cherubini's
own doubts), whose Milanese has Italian words ("non", "il", "della", infinitives in -are/-ere/-ire), whose Milanese has
a word of 1-3 letters read fewer than 3 times on the Milanese side of all pairs, or whose Italian has one read fewer
than 20 times in the lexicon (fragments of misread words: "Spasi mlb", "Cacio gm") or a longer one read fewer than 10
times there ("Bociare"); "eoo", "eoa" are read "coo", "coa", and a rare Italian word is read with one letter changed
(V/D, a/o, l/t, c/e, n/u, h/b, i/l) when that gives a word 50 times as frequent ("Vare" -> "Dare", "bacca" -> "bocca")
or one cognate with a Milanese word of the phrase. Since misreadings still slipped through, a pair is kept only when
every Milanese word is read at least 5 times on the dialect side of the other Lombard sources of data/ and is not a
known confusion ("ci", "nan", "lutt", "eh", a final "b": "Avegb"), the Milanese is not a list of variants ("Gòra o
Góla"), the Italian is not an explanation ("Si suol dire", "Dicesi", "allorché"), does not end on a comma, a
preposition or a word of 1-2 letters (cut short: "Vino co"), has no stray short word ("Terra et ombra") and repeats
no word ("di sodo Sul sodo"), and the Italian has a word cognate with a Milanese
content word, two when the Milanese has three content words or more; a one-word rendering is kept for one Milanese
content word, a two-word one for at most two, both cognate ("Legna morta in pee" -> "Legna morte" is left out).
The OCR has errors, so the pairs are not clean; group is the headword above the phrase when the phrase has it, else
the volume ("vol. 3").
"""
import collections, csv, difflib, gzip, re, sys, pathlib, time, unicodedata, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _periodvocab import italian_lexicon, pairs, WORD, JOIN

# the volumes of the 1839-1856 edition: A-C, D-L, M-Q, R-Z, supplement
IDS = ["vocabolariomila03unkngoog", "vocabolariomila14chergoog", "vocabolariomila04unkngoog",
       "vocabolariomila02unkngoog", "vocabolariomila13chergoog"]
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "lombardo" / "cherubini"
RAW = D / "raw"
LMO_FN = {"de", "el", "la", "in", "on", "a", "i", "se", "me", "te", "ve", "ch", "gh", "al", "ai", "fa", "va", "da",
          "ma", "no", "sa", "dò", "sù", "pu", "l", "o", "e", "gh'", "si", "mi", "ti", "lù", "lee", "là", "chì", "ghe"}
ELISION = re.compile(r"(?i)l|d|un|dell|dall|nell|sull|all|coll|dell|quest|quell|c|s|m|t|v|n|bell|sant|tutt|com|"
                     r"pover|mezz|po|de|e|ne|a|co|me|te|se|ve|fa|da|va|di|ch|anch|gl|ogn|buon|grand|nessun|qualch")

IT_ONLY = {"il", "gli", "lo", "della", "delle", "dello", "degli", "dei", "non", "alla", "alle", "allo", "nella",
           "nelle", "sulla", "questo", "questi", "questa", "sono", "essere", "fare"}

# OCR confusions that read as Milanese words: "ci" for "el", "nan" for "nun", "lutt" for "tutt", "eh" for "ch",
# a final "b" for "h" ("Avegb")
LMO_OCR = re.compile(r"(?i)\b(?:ci|nan|lutt|eh)\b|[^\W\d_]b\b")
# short words of the Italian side that are OCR fragments, Latin or Milanese ("Terra et ombra", "Male die il prete")
IT_OCR = {"et", "die", "gg", "u", "be", "de", "var", "dan"}
# explanations instead of a rendering ("Si suol dire allorché...", "Dicesi di...", "Vale...")
EXPLAIN = re.compile(r"(?i)^(?:si\s+usa|si\s+dice|dicesi|dicono|vale|quando)|\ballorch[éè]\b|\bsi\s+suol\b")
# Milanese words that render as an Italian word of another shape (copula and light verbs are not content words)
LIGHT = {"vess", "ess", "avegh", "avè", "ave", "fa", "dà", "andà", "sta", "tegnì", "tegni", "mett", "pientà",
         "on", "ona", "vun", "dò", "tri", "chi", "che", "cont", "per", "senza", "sott", "sora", "minga", "no", "pù"}


def plain(w):
    """Lower case without accents, Milanese spellings brought close to Italian (oeu -> uo, ee -> e, double letters)."""
    w = "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn")
    w = w.replace("oeu", "uo").replace("eu", "uo")
    return re.sub(r"(.)\1", r"\1", w)


def cognate(a, b):
    a, b = plain(a), plain(b)
    return len(a) >= 3 and len(b) >= 3 and (a[:3] == b[:3] or a[:2] == b[:2] and
                                            difflib.SequenceMatcher(None, a, b).ratio() >= 0.6)


def lmo_lexicon():
    """Word counts of the dialect side of the other Lombard pairs of data/ (lang lmo*)."""
    c = collections.Counter()
    csv.field_size_limit(1 << 30)
    for f in DATA.glob("*/*/pairs.tsv"):
        if f.parent.resolve() == D.resolve():
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            for line in h:
                p = line.split("\t")
                if len(p) >= 4 and p[0].startswith("lmo"):
                    c.update(w.lower() for w in WORD.findall(p[1]))
    return c


if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    for i in IDS:
        out = RAW / f"{i}_djvu.txt.gz"
        if out.exists():
            continue
        u = f"https://archive.org/download/{i}/{i}_djvu.txt"
        out.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=900).read()))
        time.sleep(1)


def keep(d, it):
    ws = WORD.findall(it)
    if any(re.search(r"([aeiouàèéìòóù])\1|[àèéìòóù][aeiou]", w.lower()) for w in ws):
        return False
    if any(len(w) >= 3 and w[-1].lower() not in "aeiouàèéìòóùlnr" for w in ws):
        return False
    if it.rstrip()[-1:] in "'’" or re.search(r"[’']", it.replace(" ", "")) and not all(
            ELISION.fullmatch(m) for m in re.findall(r"(\w*)[’']", it)):
        return False                         # an apostrophe the OCR made up ("Pan tondo' Pane", "Non'iar")
    if any(len(w) >= 4 and w[-1] in "àèìòù" and w in d for w in ws):
        return False                         # the Milanese word repeated on the Italian side
    if re.search(r"\s(?:un|uno|una|le|gli|i|come|al|ai|nel|sul|dal|col)$", it):
        return False
    if re.search(r"(\w)\1\1|[^\w\s'’,!?-]", d):
        return False
    last = d.split()[-1].lower()
    return not (len(last) == 1 or len(last) == 2 and last not in LMO_FN)


# letters the OCR reads one for the other on the Italian side
CONFUSED = [("V", "D"), ("D", "V"), ("F", "V"), ("f", "v"), ("a", "o"), ("o", "a"), ("l", "t"), ("t", "l"), ("c", "e"),
            ("e", "c"), ("n", "u"), ("u", "n"), ("b", "h"), ("h", "b"), ("i", "l"), ("l", "i")]


def fix(d, it, lex):
    d = d.replace("Y", "V").replace("y", "v")                          # Yess -> Vess, diayol -> diavol
    d = re.sub(r"\b([Vv])[ct](?=ss\b|r[dt]|eu)", r"\1e", d)        # Vcss, Vtss -> Vess, vcrd -> verd
    d = re.sub(r"\b([Ee])o([oa])\b", lambda m: ("C" if m[1] == "E" else "c") + "o" + m[2], d)   # eoo -> coo
    def v(m):
        w = m[0]
        u = ("V" if w[0] == "F" else "v") + w[1:]
        return u if lex[u.lower()] >= 3 and lex[u.lower()] >= 5 * lex[w.lower()] else w
    it = re.sub(r"\b[Ff][^\W\d_]+", v, it)                         # Festire -> Vestire
    dw = WORD.findall(d)
    def ocr(m):                          # Vare -> Dare, bacca -> bocca, Slare -> Stare, Feste -> Veste (Milanese Vesta)
        w, lw = m[0], m[0].lower()
        alts = {w[:i] + b + w[i + 1:] for i, c in enumerate(w) for a, b in CONFUSED if c == a}
        alts = [u for u in alts if lex[u.lower()] >= 3]
        near = [u for u in alts if any(cognate(x, u) for x in dw) and not any(cognate(x, w) for x in dw)
                and lex[u.lower()] >= lex[lw]]
        best = max(near or alts, key=lambda u: lex[u.lower()], default=w)
        if near or lex[best.lower()] >= 50 and lex[best.lower()] >= 50 * max(lex[lw], 1):
            return best
        return w
    return d, re.sub(r"[^\W\d_]+", ocr, it)


def clean(rows, lex, lmo, texts):
    short = collections.Counter(w.lower() for d, _, _, _ in rows for w in WORD.findall(d) if len(w) <= 3)
    for d, it, h, raw in rows:
        dw, iw = [w.lower() for w in WORD.findall(d)], [w.lower() for w in WORD.findall(it)]
        if "?" in it or any(w in IT_ONLY for w in dw) or re.search(r"(?:are|ere|ire|arsi|ersi|irsi)\b", d):
            continue
        if any(len(w) <= 3 and short[w] < 3 for w in dw) or any(len(w) <= 3 and lex[w] < 20 for w in iw):
            continue
        if any(len(w) > 3 and lex[w] < 10 for w in iw) or len(iw[-1]) <= 2 or IT_OCR & set(iw) or re.search(
                r"\b(?:al|alla|allo|della|dello|del|nella|nel|sulla|sul|colla|col|dalla|dal|per)$", it):
            continue                         # rare Italian words ("Bociare") and renderings cut short ("Vino co")
        # every Milanese word read in the other Lombard sources, and none an OCR confusion ("ci", "nan", "Avegb")
        if any(lmo[w] < 5 for w in dw) or LMO_OCR.search(d) or re.search(r"\w\s+[eo]\s+[A-Z]", d):
            continue                         # (and no lists of variants, "Gòra o Góla", "Candn e Canonitt")
        if EXPLAIN.search(it) or it.rstrip()[-1:] == "," or any(
                n > 1 for w, n in collections.Counter(w for w in iw if len(w) >= 4).items()):
            continue                         # explanations, cut-off and repeated renderings ("di sodo Sul sodo")
        content = [w for w in dw if len(w) >= 3 and w not in LIGHT]
        hits = [w for w in content if any(cognate(w, x) for x in iw)]
        if not hits or len(content) >= 3 and len(hits) == 1 or len(iw) == 1 and len(content) >= 2 or \
                len(iw) == 2 and (len(content) >= 3 or len(content) == 2 and len(hits) == 1):
            continue                         # no Milanese word in the Italian, or one word of a phrase only
        yield d, it, group(h, d, raw, texts)


def group(h, d, raw, texts):
    """The headword when the phrase has it (the OCR also reads headwords of other entries, or garbage), else the
    volume of the phrase."""
    if len(WORD.findall(h)) == 1 and difflib.get_close_matches(plain(h), [plain(x) for x in WORD.findall(d)], 1, 0.9):
        return h
    return next((f"vol. {i + 1}" for i, t in enumerate(texts) if raw in t), "")


if __name__ == "__main__":
    texts = [re.sub(r"\s*\.{3,}\s*", ". ", gzip.decompress((RAW / f"{i}_djvu.txt.gz").read_bytes())
                    .decode("utf-8", "replace")) for i in IDS]
    lex, lmo = italian_lexicon(DATA, [D]), lmo_lexicon()
    joined = [" ".join(JOIN.sub(r"\1\2", t).replace("*", "'").split()) for t in texts]
    found = [fix(d, i, lex) + (h, d) for d, i, h in pairs(texts, 2, 3, lex) if keep(d, i)]
    rows = (("lmo", d, "it", i, "", 0, h) for d, i, h in clean(found, lex, lmo, joined))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

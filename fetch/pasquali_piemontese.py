"""Words and phrases of the Nuovo dizionario piemontese-italiano of Giovanni Pasquali (Torino, 1869-70), each with the
Italian printed after it, from the OCRs of the two Google scans on the Internet Archive.

    python fetch/pasquali_piemontese.py <data> [--download]

An entry is "Headword[, variants], Italian[, Italian]; Piedmontese phrase, Italian phrase, Author; ..."
("Abandonè, abandonà, abandonesse, abbandonare, abbandonato, abbandonarsi"; "fijeui abandonà, figliuoli
abbandonati"; "avei abondansa d'roba, aver abbondanza di roba"). Quotations in guillemets, parentheses, labels
("fig.", "t. mar.") and author abbreviations are removed; each clause (between ";" or full stops) is cut at the
commas, and a segment is Italian when all its words are Italian forms (napolux/paroleitaliane), Piedmontese
otherwise (the first segment of an entry is always the headword). A run of k Piedmontese segments followed by a run
of Italian ones gives k pairs when the runs are as long, one pair (the last Piedmontese with the first Italian)
when either run has a single segment, and nothing otherwise. The two scans have independent OCRs (the 1870 copy
stops at V): a Piedmontese side is kept only when every word of it is also read somewhere in the other copy, which
drops most OCR misreadings (W to Z, read only in the 1869 copy, are left out). clean=0, group = headword.
"""
import difflib, gzip, os, re, sys, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "piemontese", "pasquali-dizionario")
RAW = os.path.join(D, "raw")
IDS = ("nuovodizionario02pasqgoog", "nuovodizionario01pasqgoog")
WORDS = "https://raw.githubusercontent.com/napolux/paroleitaliane/master/paroleitaliane/660000_parole_italiane.txt"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(RAW, exist_ok=True)
    for url, name in [(f"https://archive.org/download/{i}/{i}_djvu.txt", i + "_djvu.txt.gz") for i in IDS] + \
                     [(WORDS, "parole_italiane.txt.gz")]:
        with gzip.open(os.path.join(RAW, name), "wb") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read())


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


WORD = re.compile(r"[^\W\d_]+", re.U)
ENTRY = re.compile(r"^([A-ZÀ-Ý][a-zàáèéìíòóùú'ëü]+)\s*[,^]")
LABEL = re.compile(r"\b(?:fig|flg|fìg|fi|antiq|disus|sinc|siuc|volg|poet|scherz|iron|dimin|pl|sing|pr|propr|assol|sost|agg|avv|t\. \w+|m\. av|ec|sim|e sim|opp|id|dim|accr|pegg|vezz|"
                   r"lat|fr|franc|ted|ingl|spagn|gr|ant|dell'uso)\.", re.I)
STOP = re.compile(r"(?:^|\s)(?:V\.|Vedi|onde|donde|come|cioè|detto|dicesi|dicono|si dice|ma |per |più |meno |"
                  r"anche |in senso|in tutti|nel senso|voce |da cui|forse|quasi)", re.I)


def text(name):
    L = [" ".join(l.split()) for l in gzip.open(os.path.join(RAW, name + "_djvu.txt.gz"), "rt", encoding="utf-8")]
    s = next(i for i, l in enumerate(L) if re.match(r"\S?\S?b[àa]\s*\(d[ai] abate", l))
    return L[s:]


def entries(L):
    """(lines of one entry); an entry opens with a capitalised word and a comma after a line ending a sentence."""
    cur, prev = [], "."
    for l in L:
        if not l or re.fullmatch(r"[\W\d]*|.{1,3}|[A-Z]{1,2}\s*[—-].*|.*[—-]\s*[A-Z]{1,2}", l):
            continue
        if ENTRY.match(l) and re.search(r"[.)]\s*$", prev):
            if cur:
                yield cur
            cur = []
        cur.append(l)
        prev = l
    if cur:
        yield cur


def clean_entry(lines):
    t = " ".join(lines)
    t = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", t).replace("’", "'").replace("^", ",")
    t = re.sub(r"\s+y\s+|(?<=[a-zàèéìòù])y(?=\s)", ", ", t)     # the comma read as y
    t = re.sub(r"«[^»]*»|•[^•]*•|\([^)]*\)|\{[^}]*\}|\[[^\]]*\]", " ", t)
    t = LABEL.sub(" ", t)
    t = re.sub(r"\b[A-Z][a-z]{1,6}\.(?:\s*[A-Z][a-z]{1,6}\.)*", ";", t)   # author abbreviations: Bart., Pand., Id.
    return " ".join(t.split())


TOKEN = re.compile(r"([^\W\d_]+)('?)(?=\s*(\S?))", re.U)
ELIS = {"l", "d", "dell", "all", "nell", "dall", "sull", "coll", "un", "quest", "quell", "s", "c", "m", "t", "v",
        "n", "bell", "sant", "gl", "tutt", "nessun", "buon", "grand", "mezz", "ch", "com", "dov", "senz", "ond"}
VOW = "aeiouàáèéìíòóùúAEIOUÈÉ"


def italian(w, ita):
    lw = w.lower()
    if re.search(r"[aei]r$", lw) and lw + "e" in ita[0]:
        return True                                     # truncated Italian infinitive: patir, saper, pigliar
    return lw in ita[0] or (lw == fold(lw) and lw in ita[1])


def marked(w, nxt, apo):
    """A Piedmontese spelling: elision before a consonant (d'roba), a final consonant, eu, ë, a stressed final."""
    lw = w.lower()
    if apo:
        return bool(nxt) and nxt not in VOW and nxt.isalpha()
    return lw[-1] not in "aeiouàèéìòù" or "eu" in lw or "ë" in lw or (len(lw) > 2 and lw[-1] in "àèìòù")


def kind(seg, ita, first):
    toks = TOKEN.findall(seg)
    if not toks or len(toks) > 10 or re.search(r"[^\w\s'’]|\d|\w[A-Z]", seg) or STOP.search(" " + seg) or \
            (not first and seg[0].isupper()):
        return "O"
    if first:                                           # the headword, unless it is an Italian word
        return "P" if len(toks) == 1 and not italian(toks[0][0], ita) else "O"
    ital = [(apo and w.lower() in ELIS and nxt in VOW) or (not apo and italian(w, ita)) for w, apo, nxt in toks]
    if all(ital):
        return "I"
    if any(not it and marked(w, nxt, apo) for it, (w, apo, nxt) in zip(ital, toks)):
        return "P"
    return "O"


def grams(s):
    s = " " + fold(s) + " "
    return {s[i:i + 3] for i in range(len(s) - 2)}


def cognate(p, q):
    return difflib.SequenceMatcher(None, fold(p), fold(q)).ratio() >= 0.5


def similar(p, q):
    """Phrases: the Piedmontese and the Italian share letter trigrams (cognates), and the first is not a fragment."""
    if re.match(r"(?:e|o|ed|od|ma|che)\s", p, re.I):
        return False
    a, b = grams(p), grams(q)
    return 2 * len(a & b) / (len(a) + len(b)) >= 0.3


def pairs(L, ita):
    for en in entries(L):
        t = clean_entry(en)
        head = WORD.findall(t)[0] if WORD.findall(t) else ""
        for ci, clause in enumerate(re.split(r";|\.\s|:", t)):
            segs = [s.strip(" .") for s in clause.split(",")]
            segs = [s for s in segs if s]
            ks = [kind(s, ita, ci == 0 and j == 0) for j, s in enumerate(segs)]
            i = 0
            while i < len(segs):
                if ks[i] != "P":
                    i += 1
                    continue
                j = i
                while j < len(segs) and ks[j] == "P":
                    j += 1
                m = j
                while m < len(segs) and ks[m] == "I":
                    m += 1
                P, I = segs[i:j], segs[j:m]
                if I and len(P) == len(I):
                    cand = list(zip(P, I))
                elif I and (len(P) == 1 or len(I) == 1):
                    cand = [(P[-1], I[0])]
                else:
                    cand = []
                for p, q in cand:
                    if len(p.split()) == 1 and len(q.split()) <= 3 and (p == head or cognate(p, q)) or \
                            len(p.split()) > 1 and similar(p, q):
                        yield p, q, head
                i = m if m > j else j
                break_after = ks[m] if m < len(ks) else ""
                if break_after == "O":
                    break


def rows():
    words = [w.strip().lower() for w in gzip.open(os.path.join(RAW, "parole_italiane.txt.gz"), "rt", encoding="utf-8")]
    ita = (set(words), {fold(w) for w in words})
    texts = {i: text(i) for i in IDS}
    vocab = {i: {fold(w) for l in texts[i] for w in WORD.findall(l)} for i in IDS}
    out = {}
    for i in IDS:
        other = vocab[IDS[1 - IDS.index(i)]]
        for p, q, head in pairs(texts[i], ita):
            if not all(fold(w) in other for w in WORD.findall(p)):
                continue
            if re.search(r"(?<!\S)[^\Waeiouàèéìòù](?!\S)", p + " " + q):  # stray one-letter consonants
                continue
            if p == head and p[0] == "F" and q[0] == "v":       # the italic V read as F: Fisiera, visiera
                p = "V" + p[1:]
            if p[0].isupper() and len(p.split()) > 1 and p != head:
                p = p[0].lower() + p[1:]
            out.setdefault((fold(p), fold(q)), ("pms", p, "it", q, "", 0, fold(head)))
    return list(out.values())


if __name__ == "__main__":
    print(write(D, rows()), "->", os.path.join(D, "pairs.tsv"))

"""Headwords, locutions and phrases of the Vocabolario piemontese-italiano of Michele Ponza (Pinerolo,
Lobetti-Bodoni, 1860 edition, "Vocabolario piemonteno-italiano"), from the OCR of two Google scans of
the same edition on the Internet Archive.

    python fetch/ponza.py <data> [--download]

An entry is a paragraph "Headword, pos. italian, italian; ..." ("Abandon, sm. abbandono, ...") or a
locution without part of speech ("A baila, a nutrice, a balia"); the senses after the first are
opened by "||" and are mostly phrases "piedmontese phrase, [fig.] italian, italian" ("de la storta,
fig. fingere, simulare, ..."). The Piedmontese is the part before the first comma and the Italian
the first comma-separated item after it (labels such as "fig.", "met.", "man. pr." removed).
Since the OCR misreads letters on both sides, a pair is kept only when the two scans give exactly
the same pair, which removes nearly all misreadings; phrases and locutions go to pairs.tsv, single
headwords with their first equivalent to lexicon.tsv (not read by the pipeline).
"""
import gzip, json, os, re, sys, unicodedata, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "piemontese", "ponza")
IDS = ("vocabolariopiem02ponzgoog", "vocabolariopiem06ponzgoog")


def raw(i):
    return os.path.join(D, "raw", IDS[i] + ".txt.gz")


if "--download" in sys.argv:
    import time
    os.makedirs(os.path.join(D, "raw"), exist_ok=True)
    for i, ident in enumerate(IDS):
        req = urllib.request.Request(f"https://archive.org/metadata/{ident}/files", headers={"User-Agent": UA})
        name = next(f["name"] for f in json.load(urllib.request.urlopen(req))["result"]
                    if f["name"].endswith("_djvu.txt"))
        time.sleep(1)
        req = urllib.request.Request(f"https://archive.org/download/{ident}/{name}", headers={"User-Agent": UA})
        with gzip.open(raw(i), "wb") as f:
            f.write(urllib.request.urlopen(req).read())
        time.sleep(1)

POS = r"(?:sm|sf|s|v|n|agg|avv|av|part|prep|cong|int|inter|pron|art|man\.\s*pr|m\.\s*avv|plur|pl)"
HEAD = re.compile(r"^([A-ZÀ-Ý][^\s,;]*(?: [^\s,;]+){0,5})\s*[,;]\s*(.*)$")
SEP = re.compile(r"\s(?:\|\||\|!|!\||\|\)|\{\||\[\||\|\]|1\||\|1|Il|\\\\|\|)\s*")
LABEL = re.compile(r"^(?:(?:fig|met|man\s*\.?\s*pr|prov|scherz|iron|t\.\s*de'\s*\w+|term\.\s*\w+|"
                   r"poet|ant|volg|agg|avv|mod|comp|dim|accr|pegg|superl|sm|sf|s|v|n|part|plur|pl|e)"
                   r"\s*\.\s*,?\s*)+")
# Italian words end in a vowel, but for these and for elided forms ("dell'", "un'")
ITA_CONS = set("per con non il in un del al nel dal col sul pel gran ben mal fin buon tal qual"
               " bel quel cor ciel or mar sol".split())
BAD = re.compile(r"[^a-zàèéìíòóùúçëïüâêîôû' -]")
ITA_FW = set("il lo gli la le un uno una di del della dello dei degli delle al alla allo ai agli "
             "alle dal dalla nel nella col con per che da in non si ci ne essere avere fare".split())


def norm(s):
    s = unicodedata.normalize("NFC", s).replace("’", "'").replace("‘", "'")
    s = re.sub(r"\s*'\s*", "'", s)
    return " ".join(s.split()).strip(" ,.;:")


def paragraphs(path):
    lines = [" ".join(l.split()) for l in gzip.open(path, "rt", encoding="utf-8", errors="replace")]
    start = next(i for i, l in enumerate(lines) if l.startswith("Abadia,"))
    para = []
    for l in lines[start:]:
        if l.startswith("PINEROLO"):
            break
        if not l:
            if para:
                yield para
            para = []
            continue
        # running heads (one capitalised word), page numbers, stray marks
        if re.fullmatch(r"\(?\s*\d+\s*\)?|\W{1,4}|[A-Z][A-Za-z]{3,}", l) and not para:
            continue
        para.append(l)
    if para:
        yield para


def join(para):
    text = ""
    for l in para:
        if text.endswith("-"):
            text = text[:-1] + l
        else:
            text = (text + " " + l).strip()
    return text


def first_item(s):
    s = re.sub(r"\([^)]*\)", " ", s)
    s = LABEL.sub("", s.strip())
    s = re.split(r"[;:.()]", s)[0]
    return norm(s.split(",")[0])


def pairs(path):
    out = []
    for para in paragraphs(path):
        text = join(para)
        m = HEAD.match(text)
        if not m:
            continue
        head, rest = m.group(1), m.group(2)
        senses = SEP.split(" " + rest)
        first = senses[0]
        lex = not re.match(r"\s*(?:man\s*\.?\s*pr|m\.\s*avv)\s*\.", first) and re.match(rf"\s*{POS}\s*\.", first)
        it = first_item(first)
        if it and not (lex and " " in head):        # a headword with a part of speech is one word:
            out.append(("lex" if lex else "phr", head.lower(), it))   # a space there is the OCR's
        for s in senses[1:]:
            if "," not in s:
                continue
            pms, ita = s.split(",", 1)
            pms, ita = norm(pms), first_item(ita)
            pms = re.sub(r"(?i)^il ", "", re.sub(r"\bd'I\b", "d'l", pms))   # "||" read "Il"; "d'l" read "d'I"
            if pms and ita:
                out.append(("phr", pms, ita))
    return out


def good(kind, pms, ita):
    for s in (pms, ita):
        if BAD.search(s.lower()) or len(s) < 2:
            return False
    pw, iw = pms.split(), ita.split()
    minf = 2 if kind == "phr" else 1
    if any(FREQ[0].get(w, 0) < minf or FREQ[1].get(w, 0) < minf for w in WORD.findall((pms + " " + ita).lower())):
        return False                                     # a phrase word read once in a scan is a misreading
    if re.search(r"(?<!\w)[A-Z](?!\w)", pms) or re.match(r"o ", ita):
        return False                                     # a letter read alone, or "o (variant)"
    if re.match(r"e (?:simili|sim)\b", ita) or re.search(r"\w[èë]\b|ë", ita):
        return False                                     # "e simili", or a Piedmontese "-è" infinitive
    if kind == "lex" and re.match(r"(?:di|da|del|della|dei|che|e) ", ita):
        return False                                     # a description, not an equivalent
    for w in re.split(r"[ ']", ita.lower()):
        if w and w[-1] not in "aeiouàèéìòóù" and w not in ITA_CONS:
            return False                                 # not Italian: a proverb cut at its comma
    if kind == "phr":
        if not 2 <= len(pw) <= 9 or len(iw) > 14:
            return False
        if len(iw) == 1 and len(pw) >= 3 and not re.search(r"(?:are|ere|ire|rsi)$", ita):
            return False                                 # a gloss of one word of a longer phrase
    return pms.lower() != ita.lower()


WORD = re.compile(r"[^\W\d_]+")
FREQ = []
for i in range(2):
    f = {}
    for w in WORD.findall(gzip.open(raw(i), "rt", encoding="utf-8", errors="replace").read().lower()):
        f[w] = f.get(w, 0) + 1
    FREQ.append(f)
a, b = pairs(raw(0)), pairs(raw(1))
key = lambda t: (t[0], t[1].lower(), t[2].lower())  # noqa: E731
both = {key(t) for t in b}
phr, lex, seen = [], [], set()
for kind, pms, ita in a:
    k = key((kind, pms, ita))
    if k not in both or k in seen or not good(kind, pms, ita):
        continue
    seen.add(k)
    row = ("pms", pms, "it", ita, "", 0, "ponza-1860")
    (lex if kind == "lex" else phr).append(row)

write(D, phr)
os.replace(os.path.join(D, "pairs.tsv"), os.path.join(D, "pairs.tmp"))
write(D, lex)
os.replace(os.path.join(D, "pairs.tsv"), os.path.join(D, "lexicon.tsv"))
os.replace(os.path.join(D, "pairs.tmp"), os.path.join(D, "pairs.tsv"))
print(len(a), len(b), len(phr), len(lex), file=sys.stderr)

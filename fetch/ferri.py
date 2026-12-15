"""Phrases of the Vocabolario ferrarese-italiano of Luigi Ferri (Ferrara, 1889, public domain), from
the OCR of the Google scan on the Internet Archive.

    python fetch/ferri.py <data> [--download]

The phrases of an entry are sub-entries on a new line opened by a long dash, written "— Ferrarese
phrase - [label or explanation -] Italian equivalent" ("— Truvàr al co dia sgavèta - Trovare il
bandolo della matassa"), where the hyphens are often read by the OCR as "•" or "■"; the pair kept is
the Ferrarese phrase with the last part, the Italian one, up to the first ";" or "(" (of a list of
single-word synonyms only the first). Headwords, past participles ("pp"), single words, senses of
the headword written in Italian ("— Per dim - ..."), cross references and pairs with words the OCR
misread (read only once in the book and with unlikely letters, or with stray capitals) are left out.
The OCR has errors, so the pairs are marked as not clean; group is the headword of the entry.
"""
import collections, gzip, json, os, re, sys, time, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "emiliano", "ferri")
ID = "vocabolarioferr00ferrgoog"
RAW = os.path.join(D, "raw", "ferri.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def get(url):
    time.sleep(1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA)).read()


if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    with open(RAW, "wb") as f:
        f.write(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))

WORD = re.compile(r"[^\W\d_]+", re.U)
SEP = re.compile(r"\s+[-•■'·.]\s+|\s+-(?=[A-ZÀ-Ý])|(?<=\w)-\s+(?=[A-ZÀ-Ý])")      # " - ", as OCR'd
DASH = re.compile(r"^[*•.\s]*(?:—|~|-—|--)\s*")
HEAD = re.compile(r"^([^\W\d_]\S*)\s+[-•■]\s+(?:s[mf]|v[an]|agg|avv|m\.|pp|sost)")
LABEL = re.compile(r"^(?:prov|ppov|pr|fig|in senso fig|per metaf|metaf|t|term|scherz|iron|dim|accr|"
                   r"pegg|s[mf]|v[anr]|agg|avv|pp|pl|m\.? avv|e)\b\.?\s*$", re.I)
GLOSS = re.compile(r"(?i)p[pr]ov|in senso|per |detto|dicesi|si dice|fig|metaf")
POSTAIL = re.compile(r"(?:,?\s+(?:s[mf]|v[anr]|agg|avv|pl|e|ed|o)\b\.?[,;]?)+\s*$")
SHORT = r"il|lo|la|di|da|in|su|re|un|ai|al|del|per|con|non|po|me|te|se|ne|ci|mi|ti"
# a sense of the headword written in Italian, not a Ferrarese phrase
ITA_IN_FER = re.compile(r"^(?:Per|Detto|Dett|In senso|Dicesi|Si dice|Con|Lo stesso|Vale|Cioè|Quello|"
                        r"Quella|Colui|Chi)\b")
ODD = re.compile(r"[ywxk]|ii|[^aeiouàèéìòóùáíúj']{4}", re.I)
TAGS = re.compile(r"(?i)\b(?:pp|agg|dim|s[mf]|v[anr]|p[pr]ov|firov|fig|semplicemente)\b|\?")

text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
# a word read only once in the whole book, with unlikely letters, is mostly an OCR misreading
FREQ = collections.Counter(w.lower() for w in WORD.findall(re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)))


def misread(s, italian=False):
    if italian and re.search(r"j[^aeiouàèéìòóù]|\b(?!(?:[ldcsn]|un|dell|del|all|nell|sull|dall|quest|quell|com|sant)')"
                             r"[^\W\d_]+'", s, re.I):
        return True                                   # "Sejvidoràme", "Par' lucchiàre"
    if re.search(r"(?<!\S)(?![aeiouàèéìòóùj]\b)[^\W\d_](?!\S)|[a-zà-ý][A-ZÀ-Ý]|\b[A-ZÀ-Ý]{2}[a-zà-ý]"
                 r"|\s[A-ZÀ-Ý]", s):                  # stray letters and capitals
        return True
    return any(FREQ[w.lower()] <= 1 and (ODD.search(w) or italian and w[-1] not in "aeiouàèéìòóù")
               for w in WORD.findall(s) if len(w) >= 4)


def units(lines):
    """(headword, sub-entry) for each sub-entry opened by a long dash, joined over its lines."""
    cur, head = None, ""
    for l in lines:
        l = " ".join(l.split())
        if not l or not re.search(r"[^\W\d_]{2}", l) or re.fullmatch(r"\W*\d+\W*|\W*[^\W\d_]{1,4}\W*", l):
            continue                                  # page numbers and running heads
        if DASH.match(l) or HEAD.match(l) or re.match(r"^[«€<]\s", l):
            if cur:
                yield head, cur
            cur = l if DASH.match(l) else None
            if HEAD.match(l):
                head = HEAD.match(l).group(1)
        elif cur is not None:
            cur = cur[:-1] + l if re.search(r"\w-$", cur) else cur + " " + l
    if cur:
        yield head, cur


def pairs(text):
    for head, u in units(text.splitlines()[600:]):    # after the front matter
        u = DASH.sub("", u)
        u = re.sub(r"(?<=[^\W\d_])\*|(?<=\b[lLdD])\*", "'", u)      # the apostrophe read as "*"
        u = re.sub(r"\b1['*](?=\s?[^\W\d_])", "l'", u)               # and "l'" as "1'"
        u = re.sub(r"\beh'", "ch'", u)
        u = re.sub(r"[\^«»*]+(?=\s|$)", "", u)
        segs = [s.strip(" .,;:") for s in SEP.split(u)]
        fer, rest = segs[0], [s for s in segs[1:] if s]
        if not rest or any(re.fullmatch(r"(?i)pp|//|/>p|'pp|dim|pl|sm|sf|va|vn", s) for s in rest):
            continue
        it = rest[-1]
        if LABEL.match(it) or not it[:1].isupper():
            continue
        if any(not (GLOSS.match(s) or s[:1].islower()) for s in rest[:-1]):
            continue                                  # two Italian parts: unclear which one
        it = re.split(r";|\(| - |:", it)[0]
        it = re.sub(r"\s+(?:va|vn|sm|sf)[yj]\s+", ", ", it)          # "va," with the comma read as "y"
        it = re.sub(r"\s+(?:va[yj]?|vn|vr|sm|sf|agg|avv|snt|e vr|e va)\b\.?(?=,|$)", "", it)
        it = re.sub(rf"\s+(?!(?:{SHORT})$)[^\W\d_]{{1,3}}\W*$", "", it)   # a garbled label at the end
        it = re.sub(r"(?<=mente)\s+[^\W\d_]{2,4}\W*$", "", it)          # "Fatalmente aifv" (avv.)
        it = POSTAIL.sub("", it).strip(" .,;:")
        parts = [p.strip() for p in it.split(",")]
        if len(parts) > 1 and all(len(WORD.findall(p)) <= 2 for p in parts):
            it = parts[0]                             # a list of synonyms
        fer = re.sub(r"\s*\b(?:ecc|fcc|ec)\b\.?", "", fer).strip(" .,;:")
        if not re.search(r"(?i)\b(?:vedi|v\.)\s", fer + " " + it):
            yield head, fer, it


seen, rows = set(), []
for head, fer, it in pairs(text):
    nf, ni = len(WORD.findall(fer)), len(WORD.findall(it))
    if not (2 <= nf <= 30 and 1 <= ni <= 35) or fer.lower() == it.lower() or not fer[:1].isupper():
        continue
    if re.search(r"[^\w\s'’!,]|\d|_", fer + it) or not 1 / 3 <= len(fer) / len(it) <= 3:
        continue
    if re.search(rf"\s(?:ad|a|e|o|{SHORT})$", it) or TAGS.search(fer + " " + it):
        continue
    # Ferrarese drops the final -o and -e: such words are Italian
    if ITA_IN_FER.match(fer) or any(len(w) >= 4 and w[-1] in "oe" for w in WORD.findall(fer.lower())):
        continue
    if misread(it, True) or misread(fer) or (fer, it) in seen:
        continue
    seen.add((fer, it))
    rows.append(["eml", fer, "it", it, "", "0", head])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

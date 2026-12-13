"""Phrases of the Vocabolario milanese-italiano of Giuseppe Banfi (Milano, Brigola, 1870, 3rd edition,
public domain), from the OCR of the University of Toronto scan on the Internet Archive.

    python fetch/banfi.py <data> [--download]

In each entry the phrases follow a long dash, "— Milanese phrase, Italian phrase[: explanation]",
where the comma after the Milanese phrase (set in italics) is often read by the OCR as "_,", ",.",
"..", "^" or "j" ("— Mangiass l'anema, fig. Rodersi il cuore"), and the Italian phrase ends at the
first ".", ":" or ";". Phrases that start lowercase (the headword is left implied), cross references
("V.", "Lo stesso che"), Italian senses of the headword and pairs with words the OCR misread (read only once in the
book, or with unlikely letters) are left out. The OCR has errors, so the pairs are marked as not
clean.
"""
import collections, json, os, re, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "lombardo", "banfi")
ID = "vocabolariomilan00banfuoft"
RAW = os.path.join(D, "raw", "banfi.txt")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{name}", RAW)

WORD = re.compile(r"[^\W\d_]+", re.U)
# the comma closing the Milanese phrase, as the OCR reads it
SEP = re.compile(r"\s*(?:,\s*[.,]?|_\s*[.,]?|\^|\.\.|(?<=\s)\.|\.(?=\s*(?i:fig|met|prov)\.)|j(?=\s))\s*(?=[A-ZÀ-Ü])")
LABEL = re.compile(r"^(?:(?:fig|met|prov|scherz|iron|fam|t|term|agr|ant|cont|famil|furb|gerg|sost|avv)\.\s*)+", re.I)

lines = [l.strip() for l in open(RAW, encoding="utf-8", errors="replace")]
# page furniture: running heads (three capitals), page numbers, signatures ("Banfi, Voc."), stray marks
lines = [l for l in lines if l and not re.fullmatch(r"[A-Z]{2,4}|\d+|\W+|Banf.{0,12}", l)]
text = " ".join(lines)
text = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", text)   # words cut at the end of a line
text = " ".join(text.split())
# a word read only once in the whole book is mostly an OCR misreading (the Milanese words recur)
FREQ = collections.Counter(w.lower() for w in WORD.findall(text))
ODD = re.compile(r"[ywxk]|ii|ì\w|[^aeiouàèéìòóù]{4}", re.I)


def misread(s, strict):
    return any(FREQ[w.lower()] <= 1 and (strict or ODD.search(w)) for w in WORD.findall(s) if len(w) >= 4)


ITALIAN = re.compile(r"\w(?:are|ere|ire)\b|\w{3}o\b|\b(?:il|lo|della|dello|uno|una|gli|un)\b", re.I)
rows, seen = [], set()
for seg in re.split(r"\s—\s?", text)[1:]:
    seg = seg.strip()
    if not seg[:1].isupper() or re.match(r"(?:V\.|Lo stesso|Anche|Detto|Dicesi|Si dice|Per |Parti)", seg):
        continue
    m = SEP.search(seg)
    if not m:
        continue
    mil, rest = seg[:m.start()].strip(), seg[m.end():]
    rest = LABEL.sub("", rest)
    if not rest[:1].isupper() or re.match(r"(?:V\.|Lo stesso|Lo dic|Vale|Detto|Dicesi|Si dice|Si usa|Per |Così|Quando|Modo|Maniera|Locuz|Espress)", rest):
        continue
    rest = rest.lstrip('"\' ')
    it = re.split(r"\.\s|:|;|\(|\s—|,\s*(?=[A-Z])", rest)[0].strip(" .,:;")
    if not it or re.search(r"[,.:;()\[\]{}]", mil):
        continue
    nm, ni = len(WORD.findall(mil)), len(WORD.findall(it))
    if not (2 <= nm <= 25 and 1 <= ni <= 14) or mil.lower() == it.lower():
        continue
    if re.search(r"[\d■|<>^_«»*\\/]", mil + it) or re.search(r"[a-zà-ù][A-ZÀ-Ü]", mil + " " + it):
        continue
    if re.search(r"\s[A-ZÀ-Ü]", mil) or re.search(r",\S|\.\S|Banf|[A-ZÀ-Ü]{2}|-\s|[^\w\s'’,.!?-]", mil + " " + it):
        continue                                   # an Italian word, or noise of the OCR
    if re.search(r"\s(?:di|a|da|in|con|per|il|lo|la|e|o|del|della|un|una|che)$", it):
        continue                                   # the Italian phrase is cut by a page break
    if ITALIAN.search(mil) or not re.search(r"\w{4}", it) or re.search(r"\s\w$|'[A-Z]", mil + " " + it):
        continue                                   # Italian words on the Milanese side, a stub
    if misread(mil, True) or misread(it, False) or it.endswith("ecc"):
        continue
    if any(ODD.search(w.replace("j", "")) for w in WORD.findall(mil)):
        continue
    if (mil, it) not in seen:
        seen.add((mil, it))
        rows.append(["lmo", mil, "it", it, "", "0", ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

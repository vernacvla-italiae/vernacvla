"""Phrases of the Vocabolario friulano of Jacopo Pirona (Venezia, Antonelli, 1871, public domain), from the
OCR of the Google scan on the Internet Archive.

    python fetch/pirona.py <data> [--download]

Inside an entry the phrases follow the headword and its senses, each written "Friulian phrase = Italian
equivalent : explanation." ("Sboreà 'l fug = Sbraciare il fuoco : allargare le brage."); the OCR reads
the "=" mostly as "z". The pair kept is the Friulian phrase with the Italian equivalent before the colon.
Headwords (with their part of speech), sub-senses that leave the headword implied ("|| di len = ..."),
cross references and lists of single-word synonyms are left out, and so are the botanical, zoological,
geographical and Italian-Friulian vocabularies at the end of the book. The phrases are in bold type and
the OCR misreads many of them, so a Friulian phrase is kept only if all its words but one also occur on
the Friulian side of other entries, and not if it is made mostly of words of the Italian side. The OCR
errors that remain mark the pairs as not clean.
"""
import collections, json, os, re, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "friulano", "pirona")
ID = "pironavocabolariofriulano"
RAW = os.path.join(D, "raw", "pirona.txt")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{name}", RAW)

WORD = re.compile(r"[^\W\d_]+", re.U)
LETTERS = re.compile(r"[A-Za-zÀ-ÿ' ,!?]+")
SEP = re.compile(r" (?:z|=|z:|=:|::) ")
CUT = re.compile(r", dicesi| ?: | ?; |\. | X | x | V\. |\(|\)|(?<=[!?]) |$")
TAGS = re.compile(r"(?:\s+(?:f[iì]g|met|prov|scherz|iron|ant|volg)\.?)+$")
POS = re.compile(r"\b(?:v|n|m|f|avv|add|agg|prep|cong|inter|pron|part)$")
ITALIAN = {"il", "della", "dello", "delle", "degli", "nel", "nella", "per", "non", "una", "uno", "gli",
           "con", "dicesi", "voce", "modo", "che", "si", "dar", "far", "dare", "fare", "piccolo",
           "piccola", "lo", "alcuni", "x"}
FIX = str.maketrans({"»": "s", "*": "s", "«": "s"})   # the OCR reads the bold s as these


def section(lines, start, end):
    i = next(n for n, l in enumerate(lines) if re.match(start, l))
    j = next(n for n, l in enumerate(lines) if n > i and re.match(end, l))
    return lines[i + 1:j]


lines = [" ".join(l.split()) for l in open(RAW, encoding="utf-8", errors="replace")]
body = (section(lines, r"AGGIUNTE AL VOCABOLARIO FRIULANO", r"Aggiunte al Vocabolario Botanico")
        + section(lines, r"ERRATA$", r"VOCABOLARIO BOTANICO FRIULANO"))
# page furniture: scanner notes, running heads ("FU — 177 — FU"), page numbers, column letters
body = [l for l in body if l and not re.match(r"Digitized|Google|[A-Z]{1,3} — \d+ — [A-Z]{1,3}$|[—\-\s\d]+$|[A-Z]$", l)]
text = " ".join(body)
text = re.sub(r"(\w)[¬-] (\w)", r"\1\2", text)      # words cut at the end of a line
text = text.replace("’", "'").replace(" ,", ",")
text = " ".join(text.split())

# words of the Friulian side of every entry and phrase, to tell a word read right from one the OCR garbled
fwords, iwords = collections.Counter(), collections.Counter()
cands, last = [], 0
for m in SEP.finditer(text):
    left = text[last:m.start()]
    last = m.end()
    b = max(left.rfind(". "), left.rfind(" X "), left.rfind(" x "), left.rfind("; "), left.rfind(":"),
            left.rfind(")"), left.rfind("! "), left.rfind("? "))
    fwords.update(w.lower() for w in WORD.findall(left[b + 1:].translate(FIX)))
    iwords.update(w.lower() for w in WORD.findall(text[m.end():m.end() + 60]))
    # after "||" (read X) the headword is implied: "|| di len" stands for "Bruche di len"
    cands.append((left[b + 1:], m.end(), left[b:b + 2] in (" X", " x")))

rows, seen = [], set()
for fur, end, implied in cands:
    fur = fur.strip(" .:;X")
    if implied or "(" in fur or POS.search(fur):
        continue                                     # a sub-sense, or a headword with its part of speech
    fur = TAGS.sub("", fur.translate(FIX)).strip(" ,")
    it = CUT.search(text, end)
    it = text[end:it.start()].strip(" .,;:")
    if not fur[:1].isupper() or "," in fur or not LETTERS.fullmatch(fur) or not LETTERS.fullmatch(it):
        continue                                     # a comma in the phrase is mostly Italian text before it
    if POS.search(it) or SEP.search(it) or not it[:1].isupper() or re.search(r"\?\w", fur):
        continue
    if re.match(r"Dicesi|Si dice|Detto|Vale|Modo|Voce", it):
        continue                                     # an explanation, not an equivalent
    parts = [p.strip() for p in it.split(",")]
    if len(parts) > 1 and all(p[:1].isupper() for p in parts):   # synonyms: keep the first phrase
        it = next((p for p in parts if len(WORD.findall(p)) >= 2), "")
    nf, ni = len(WORD.findall(fur)), len(WORD.findall(it))
    if not (2 <= nf <= 20 and 1 <= ni <= 25) or fur.lower() == it.lower():
        continue
    words = [w.lower() for w in WORD.findall(fur)]
    if (any(w in ITALIAN or len(w) == 1 and w not in "aeioàèìò" for w in words)
            or sum(fwords[w] < 2 for w in words) > (nf >= 3)):
        continue                                     # Italian text, or words garbled by the OCR
    if 2 * sum(iwords[w] > 3 * fwords[w] + 3 for w in words) >= nf:
        continue                                     # mostly words seen on the Italian side
    if (fur, it) not in seen:
        seen.add((fur, it))
        rows.append(["fur", fur, "it", it, "", "0", ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

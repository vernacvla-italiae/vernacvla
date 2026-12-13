"""Phrases of the Dizionario genovese-italiano of Giovanni Casaccia (Genova, 1876, 2nd edition, public
domain), from the OCR of the University of Toronto scan on the Internet Archive.

    python fetch/casaccia.py <data> [--download]

The phrases of an entry are sub-entries on a new line opened by a paragraph sign (which the OCR reads
as "§", "S", "%", "$", ...), written "§ Genoese phrase; Italian phrase: definition."
("§ Fd l'impromisso; Far gli sponsali"), and the pair kept is the Genoese phrase with the first
Italian rendering after the semicolon. Headwords (set in a bold face that the OCR garbles), senses
of the headword ("— per ...", "¶ ..."), cross references ("V. ...") and definitions are left out.
The OCR has errors, so the pairs are marked as not clean.
"""
import json, os, re, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ligure", "casaccia")
ID = "dizionariogenove00casauoft"
RAW = os.path.join(D, "raw", "casaccia.txt")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{name}", RAW)

WORD = re.compile(r"[^\W\d_]+", re.U)
SEC = re.compile(r"(?:§|S|\$|%|g|\^|«|f|V)\s+(?=[A-ZÀ-Ý])")     # the paragraph sign, as OCR'd
POS = re.compile(r"\b(?:s|v|n|add|avv|m|p|prep|cong|inter|pron|part|plur)\.\s")
ITA = re.compile(r"\w{3,}(?:are|ere|ire|arsi|ersi|irsi)\b")  # Italian infinitives: a sense, not a phrase
BAD = re.compile(r"\bV\.|—|\bT\.\s|\(|\)|\bper\b|\bvale\b|\bdicesi\b|\bdice\b|\bsi\b dice|\bfig")

# units: a sub-entry runs from its paragraph sign to the next line that starts a new one
units, cur = [], None
for l in open(RAW, encoding="utf-8", errors="replace"):
    l = " ".join(l.split())
    if not l or re.fullmatch(r"[A-Z]{2,4}|\W*\d*\W*|\w", l) or l.startswith(("Casaooia", "Casaccia")):
        if not l and cur is not None and re.search(r"[.:!?]\W*$", cur):   # else a page break
            units.append(cur)
            cur = None
        continue
    m = SEC.match(l)
    if m:
        if cur is not None:
            units.append(cur)
        cur = l[m.end():]
    elif cur is not None and not re.match(r"\W{0,2}\s*—|[nwHM\"»]\s|I\)\s|[A-Z]\w+\.?\s+(?:s|v|add|avv)\.", l):
        cur += "\n" + l.lstrip(".,'` ")
    else:
        if cur is not None:
            units.append(cur)
        cur = None
if cur is not None:
    units.append(cur)

rows, seen = [], set()
for u in units:
    u = re.sub(r"nn-\s+(?=a\b)", "nn-", u)              # Genoese ùnn-a, persònn-a
    u = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", u)           # words cut at the end of a line
    u = " ".join(u.split())
    u = re.sub(r"(?<= )0(?= )", "o", u)                 # the conjunction o read as a zero
    if ";" not in u:
        continue
    lij, rest = u.split(";", 1)
    lij = re.sub(r",? ecc$", "", lij.strip(" .,:"))
    if ":" in lij or "." in lij or POS.search(lij + " ") or BAD.search(lij) or ITA.search(lij):
        continue
    it = re.split(r":|;|!| [VX]\.|\. |\(| — | T\. |(?:,| e) [vy]a[il1]e\b|(?:,| e) vagliono\b"
                  r"|, (?:si suol|cioè|oltre|opposto|contrario|detto|suol|presso|parlando\w*|ovv\w*|p[ae]l quale"
                  r"|o semplicem|o sim|lo stesso che|f[iì]g\w*)\b"
                  r"|,? d[iìí1l][ce]{2}s[il1]\b|,? d[iìí1l]c[o0]n[o0s]\w*|,? in [tl]erm", rest)[0]
    alts = re.split(r",\s*(?=[A-ZÀ-Ý])", it) if "," not in lij else [it]
    if len(alts) > 1 and " " not in alts[0].strip() and " o " in alts[1]:
        continue                                      # "Porsi, Mettersi o Esporsi al cimento"
    it = re.sub(r"\s+\W*\w?\W*$", "", alts[0].strip()).strip(" .,:»'")   # synonyms: keep the first
    it = re.sub(r",? ecc$", "", it)
    if not it[:1].isupper() or it.endswith("-") or BAD.search(it) or POS.search(it + " "):
        continue
    nl, ni = len(WORD.findall(lij)), len(WORD.findall(it))
    if not (2 <= nl <= 20 and 1 <= ni <= 25) or (nl >= 5 and ni == 1) or lij.lower() == it.lower():
        continue
    if sum(c.isdigit() or c in "■|{}[]<>^*«»\"%$&#@~" for c in lij + it) > 0:
        continue
    # the OCR reads a final "à" (infinitives, "Portà") as "d"; Genoese words do not end in "d"
    lij = re.sub(r"(?<=[^\W\d_])d\b", "à", lij)
    if (lij, it) not in seen:
        seen.add((lij, it))
        rows.append(["lij", lij, "it", it, "", "0", ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

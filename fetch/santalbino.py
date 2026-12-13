"""Phrases of the Gran dizionario piemontese-italiano of Vittorio di Sant'Albino (Torino, 1859, public
domain), from the OCR of the scan on the Internet Archive.

    python fetch/santalbino.py <data> [--download]

The phrases of an entry are sub-entries opened by "»" and written "Piedmontese phrase. Italian
equivalent, synonyms. Explanation." ("» Fé bela figura. Far bella figura, far bella mostra"); the pair
kept is the phrase with the first clause of its equivalent. Many sub-entries are Italian senses of the
headword ("» Arroccare (T. del giuoco ...)"), so a phrase must contain a word that never occurs in the
Italian text of the dictionary. Sub-entries opened by "—", which repeat a word left implicit, cross
references and headwords are left out. The OCR has errors, so the pairs are marked as not clean.
"""
import json, os, re, sys, urllib.request
from collections import Counter

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "piemontese", "santalbino")
ID = "grandizionariopi00sant"
RAW = os.path.join(D, "raw", "santalbino.txt")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{name}", RAW)

WORD = re.compile(r"[^\W\d_]+", re.U)
lines = [" ".join(l.split()) for l in open(RAW, encoding="utf-8", errors="replace")]
# page furniture: running heads (three capitals), page numbers, blank lines
lines = [l for l in lines if l and not re.fullmatch(r"[A-Z]{2,4}|[\d\W]+", l)]

# entries: a line opened by "»", "—" or a capital starts a new block, the others continue it
blocks = []
for l in lines:
    if l[0] in "»—" or l[0].isupper() or not blocks:
        blocks.append(l)
    else:
        blocks[-1] += " " + l
blocks = [re.sub(r"(\w)[¬-] (\w)", r"\1\2", b) for b in blocks]   # words cut at the end of a line

# Italian vocabulary: every word of the dictionary but the first sentence of each block, which is
# Piedmontese
italian, piedm = Counter(), Counter()
for b in blocks:
    head, rest = b.split(". ", 1) if ". " in b else (b, "")
    piedm.update(w.lower() for w in WORD.findall(head))
    rest = re.sub(r"\bV\. [^.;]*", "", rest)                    # cross references are Piedmontese
    italian.update(w.lower() for w in WORD.findall(rest))

LABEL = r"(?:avv|aw|add|fig|met|prov|proverb|prov[ei]rb\w*|simil|per simil|m\. b|scherz|iron|s\. ?[mf]|v\. ?[an])\."
rows, seen = [], set()
for b in blocks:
    if not b.startswith("»"):
        continue
    b = b.lstrip("» _,.'").strip()
    m = re.match(r"([^.;:()\[\]{}»—]+?)[.!?] (.+)", b)
    if not m:
        continue
    pms, rest = m.group(1).strip(" ,"), m.group(2)
    pms = re.sub(r",? (?:avv|aw|add|fig|prov|ecc)$", "", pms).strip(" _")
    rest = re.sub(rf"^(?:{LABEL}\s*)+", "", rest, flags=re.I)
    if re.match(r"[VY] ?\.|Vedi|N\.|Dicesi|Detto|Vale|Lo stesso|Si dice|Parlandosi|Per |In |A Firenze|Dicono|—", rest):
        continue
    it = re.split(r"\. |;|:|\(| ?[!?] (?=[A-Z])| — |\. ?$|,? cioè| (?=Dicesi|Vale|Cioè)", rest)[0].strip(" .,)")
    it = re.sub(r",? (?:o sim|ecc)$", "", it)
    if it.endswith("-"):
        continue
    if "," in it and "," not in pms:
        clauses = [c.strip() for c in it.split(",")]
        if len(WORD.findall(clauses[0])) == 1 and any(len(WORD.findall(c)) > 1 for c in clauses[1:]) \
                or re.match(r"(?:né|o|e|ed|che|ma|non)\b", clauses[1]):
            continue                                # "Avere, sapere o tener di muffa": no clean cut
        it = clauses[0]
    if re.search(r"\b(?:metaf|fig|prov|simil)\b", it) or re.search(r"\b(?:[^\W\d]|ed|od|di|al|il|la|le|del|da|in|che|per|con)$", it):
        continue                                    # the equivalent is cut in the middle
    if not it[:1].isupper() or not pms[:1].isupper():
        continue
    wp, wi = WORD.findall(pms), WORD.findall(it)
    if not (2 <= len(wp) <= 25 and 1 <= len(wi) <= 2 * len(wp) + 4) or pms.lower() == it.lower():
        continue
    if any(re.search(r"..[aei]re$", w) for w in wp) or \
            not any(italian[w.lower()] == 0 and piedm[w.lower()] > 1 for w in wp):
        continue                                    # an Italian sense of the headword, not a phrase
    if sum(c.isdigit() or c in "■|{}[]<>^*\"" for c in pms + it) > 0:
        continue
    if (pms, it) not in seen:
        seen.add((pms, it))
        rows.append(["pms", pms, "it", it, "", "0", ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

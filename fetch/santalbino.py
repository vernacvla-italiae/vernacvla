"""Phrases of the Gran dizionario piemontese-italiano of Vittorio di Sant'Albino (Torino, 1859, public
domain), from the OCR of the scan on the Internet Archive.

    python fetch/santalbino.py <data> [--download]

The phrases of an entry are sub-entries opened by "»" and written "Piedmontese phrase. Italian
equivalent, synonyms. Explanation." ("» Fé bela figura. Far bella figura, far bella mostra"); the pair
kept is the phrase with the first clause of its equivalent. Many sub-entries are Italian senses of the
headword ("» Arroccare (T. del giuoco ...)"), so a phrase must contain a word that never occurs in the
Italian text of the dictionary. Sub-entries opened by "—", which repeat a word left implicit, cross
references and headwords are left out, and so are labels instead of equivalents ("Maniera proverb."),
phrases carrying two or more words of the Italian prose, pairs whose sides differ in length more
than 4 times and pairs with a word read only once in the book (for the Italian, also fewer than 3
times in the other sources of data/), which is most often misread. A few frequent misreadings of
the Piedmontese are mended ("ii" for "'l", "dia" for "dla", "eheich" for "cheich", "ò" for the "è"
of infinitives and participles), and phrases with stray marks or letters ("Fumé $ tabach", "Slè M
aprenssion") are left out, as are Italian sides of 1 to 3 words with less than a third of the words
of the phrase, which are glosses of one of its words. The OCR still has errors, so the pairs are
marked as not clean.
"""
import json, os, re, sys, urllib.request
from collections import Counter

from _periodvocab import italian_lexicon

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

OCR = [(r"(?<!\w)ii(?!\w)", "'l"), (r"\bdia\b", "dla"), (r"\btuli\b", "tuti"), (r"\bconi\b", "com"),
       (r"\beheich", "cheich"),
       (r"\b(?!(?:pò|prò|ciò|fò)\b)(\w*[a-z])ò\b", r"\1è")]         # infinitives and participles in -è
# phrases whose Italian is loose or belongs to another phrase (found by reading a sample)
MISALIGNED = {"Paghe 'l miorament fait", "Aveje sugission d'gnun", "Chersse le maje"}
GARBLED = re.compile(r"[$£§%&*~°]|\bdf\b|\w,\w|(?<=.)\b[B-Z] [a-z]|'[A-Z] |\bf\b")  # OCR marks, letters adrift
ABBR = re.compile(r"^(?:Maniera|Modo|Sorta|Specie)\b|interj|\b(?:proverb|prov|fig|ec|ecc|fam|pop|sim|simili|met|avv)\.?$")
lexicon = italian_lexicon(os.path.dirname(os.path.dirname(D)), [D])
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
    for a, b in OCR:                                # frequent misreadings of the Piedmontese
        pms = re.sub(a, b, pms)
    wp = WORD.findall(pms)
    if max(len(wp), len(wi)) > 4 * min(len(wp), len(wi)) or ABBR.search(it) or re.search(r"\w[A-Z]| V|\beh'|\bdii\b", pms) \
            or re.search(r"[!?]\s*\w|~|\.\w", it):
        continue
    if sum(len(w) >= 3 and italian[w.lower()] >= max(20, 4 * piedm[w.lower()]) for w in wp) >= 2:
        continue                                    # the phrase carries Italian prose of the dictionary
    if any(len(w) >= 3 and italian[w.lower()] + piedm[w.lower()] < 2 for w in wp) or \
            any(len(w) >= 4 and italian[w.lower()] < 2 and lexicon[w.lower()] < 3 for w in wi):
        continue                                    # a word read once in the book: most often misread
    if GARBLED.search(pms) or re.search(r"[$£§%&*~°—]|Idiotismo", it) or 3 * len(wi) < len(wp) and len(wi) < 4 or pms in MISALIGNED:
        continue                                    # OCR damage, or a gloss of one word of the phrase
    if (pms, it) not in seen:
        seen.add((pms, it))
        rows.append(["pms", pms, "it", it, "", "0", ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

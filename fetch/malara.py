"""Phrases and proverbs of the Vocabolario dialettale calabro-reggino-italiano of Giovanni Malara
(Reggio Calabria, D. Calabrò, 1909), from the OCR of the University of Toronto scan on the Internet
Archive.

    python fetch/malara.py <data> [--download]

The senses of an entry are separated by "||" (which the OCR reads as "|j", "[|", "jj", "\\", ...).
A phrase is a sense written "Calabrian phrase, Italian phrase", where a long dash stands for the
headword ("— i cunti, appurare i conti"), and a proverb follows "Prov." ("Prov. Cu prattica cu
zoppu a capu i l'annu zoppìa, chi pratica lo zoppo, impara a zoppicare"). Both sides are lowercase,
so the boundary is the first comma after which the words are Italian rather than Calabrian, told
apart by their endings (Calabrian words end in -a, -i, -u) and by function words; senses whose
boundary is unclear are left out, and so are Italian sides with a stray letter (OCR) and Italian
sides of one word for a phrase of two or more words, which gloss a sense ("Càsu friscu, fresco"),
unless both are verbs ("Nèsciri i denti, dentare"). The OCR has errors, so the pairs are marked as
not clean.
"""
import json, os, re, sys, unicodedata, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "calabrese", "malara")
ID = "vocabolariodiale00mala"
RAW = os.path.join(D, "raw", "malara.txt")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{name}", RAW)

WORD = re.compile(r"[^\W\d_]+", re.U)
HEAD = re.compile(r"([’']?\s?[A-ZÀ-Ý][^\s,.]*)\s*(?:[,.]\s*(?:[A-ZÀ-Ý][^\s,]*\s*,\s*)?(?:\([^)]*\)\s*)?"
                  r"[a-zA-Z8#/]{1,5}\.|\s(?:s|ag|tr|intr|avv|V|pron|rifl)\.)")
SEP = re.compile(r"(?<!\S)(?:[\[\]()|!\\]*\|[\[\]()|!\\jil]*|j[|!\]j]|[\[i]j|i!|\\\\?|\[\]|\]\]|j)(?=\s|p\.|$)"
                 r"|(?<=[.\s])(?=Prov\.)")
TAG = re.compile(r"^(?:(?:Prov|m|avv|fig|rifl|intr|tr|ag|s|f|vi|pron|prep|art|iron|scherz|prop|"
                 r"pl|plur|dim|accr|pegg|cong|inter|esclam)\.\s*[,:]?\s*|e (?=ag\.))+")
# Calabrian and Italian cues: function words, and the endings (Calabrian has no unaccented -o, -e)
WEAK = set("i chi si mi ti comu non pi".split())   # also Italian, or nearly
CAL = set("u i nu du cu ndi nci mi ti si ccà ddà dà à ô â eu iddu idda iddi chi ntô ntâ pi comu unu "
          "jeu nommu mancu non sugnu esti dassa voli fari".split())
ITA = set("il lo gli del della dei degli delle al allo alla ai agli alle dal dalla nel nella col con "
          "per che di da un uno una come questo quello egli ella essere sono io si ci ne".split())
ITA_ONLY = ITA - CAL


def score(part):
    """Calabrian and Italian evidence of a comma-separated part: (calabrian - italian, calabrian,
    italian, plainly calabrian words, italian content words)."""
    c = i = strong = content = 0
    for w in WORD.findall(part.lower()):
        if w in ITA_ONLY or (len(w) > 2 and w[-1] in "oe") or (len(w) > 1 and w[-1] in "lnr"
                                                                and w not in ("non", "nun")):
            i += 1
            content += len(w) > 3 and w[-1] in "oe" and w not in ITA
        elif w in CAL or (len(w) > 1 and w[-1] == "u"):
            c += 1
            strong += w not in WEAK
    return c - i, c, i, strong, content


def calabrian(part, first, prov):
    s, c, i, strong, _ = score(part)
    if first:                                        # a proverb opens in Calabrian
        return s > 0 and (i == 0 or prov)
    return s > 0 and i == 0 and strong > 0           # else "chi pratica" would pass


def fix_ocr(s):
    s = re.sub(r"(?<!\S)d(?!\S)", "à", s)          # the OCR reads "à" (to the, of the) as "d"
    return re.sub(r"(?<!\S)6(?!\S)", "ô", s)       # and "ô" as "6"


def entries():
    lines, started = [], False
    for l in open(RAW, encoding="utf-8", errors="replace"):
        l = " ".join(l.split())
        if not started:
            started = l.startswith("À, art.")
        if started:
            lines.append(l)
    head, body, blank = None, [], True
    for l in lines:
        # page furniture: running heads, page numbers, stray marks
        if not l or re.fullmatch(r"[A-Z]{2,4}|[a-z]{3}|[-—–\s\d]*\d[-—–\s\d]*|\W{1,3}|\w", l):
            blank = True
            continue
        m = HEAD.match(l)
        if m and (blank or not body or re.search(r"[.!?)]\W*$", body[-1])):
            if head:
                yield head, body
            head, body = m.group(1), [l[m.end(1):]]
        elif head:
            body.append(l)
        blank = False
    if head:
        yield head, body


rows, seen = [], set()
for head, body in entries():
    text = " ".join(body)
    text = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", text)      # words cut at the end of a line
    text = text.replace("’", "'").replace(" ,", ",").replace(" ;", ";").replace(" :", ":")
    hw = unicodedata.normalize("NFC", head.lower()).replace("’", "'").replace("' ", "'")
    for seg in SEP.split(text)[1:]:
        seg = seg.strip(" .,;")
        prov = seg.startswith("Prov.")
        seg = TAG.sub("", seg).strip()
        dash = seg.startswith("—")
        if dash:
            seg = hw + " " + seg.lstrip("— ")
        elif not prov and "," in seg and ":" in seg.split(",")[0]:
            seg = seg.split(":")[-1] if seg.count(":") == 1 else ""   # "garbo: donna da zo, ..."
        seg = fix_ocr(seg)
        if "," not in seg or re.search(r"[V]\.|\(|\)|=|\d|\bp\.\s?p\.|[■|{}\[\]<>^*«»\"%$&#@~\\]", seg):
            continue
        parts = [p.strip() for p in re.split(r";|\. ", seg)[0].split(",")]
        k = 0
        while k < len(parts) and calabrian(parts[k], k == 0, prov):
            k += 1
        if k == 0 or k >= len(parts) or k > 3:
            continue
        s, c, i, strong, content = score(parts[k])
        if s >= 0 or strong or not (i >= 2 or content):  # the next part must be plainly Italian
            continue
        if prov and any(score(p)[3] for p in parts[k + 1:]):
            continue                                     # Calabrian words after the boundary
        cal = ", ".join(parts[:k])
        if not (dash or prov or score(cal)[3]):
            continue                                     # no plainly Calabrian word
        it = ", ".join(parts[k:] if prov else parts[k:2 * k]).strip(" .,:!?")
        cal = re.sub(r"(?<=\w)ii\b", "u", cal).strip(" .,:")   # a final "u" read as "ii" (zittii)
        it = re.split(r",? (?:cioè|ossia|o sia|ovvero|detto|e dicesi|dicesi|vale|proprio|specialmente"
                      r"|parlando)\b|:| — ", it)[0].strip(" .,!?")       # explanations of the phrase
        if re.search(r"[^\w\s',!?]|(?<!\S)[^\W\daeiouàôâ](?!\S)", cal) or re.search(r"[^\w\s',!?]", it):
            continue
        if not cal.lstrip("'")[:1].isalpha() or not it[:1].isalpha():
            continue
        nc, ni = len(WORD.findall(cal)), len(WORD.findall(it))
        if not (2 <= nc <= 30 and 1 + prov <= ni <= 35) or cal.lower() == it.lower():
            continue
        if not prov and (re.match(r"(?i)(?:dà|du|dii|di) ", cal)            # the head noun is missing
                         or re.match(r"(?i)(?:di|da|del|dal)\w*\b", it) and ni < nc):  # or its Italian
            continue
        if re.search(r"(?<!\S)[^\W\daeiouèàòé](?!\S)|\w[A-Z]", it):
            continue                                     # OCR: a stray letter or a capital inside a word
        if ni == 1 and sum(len(w) >= 3 for w in WORD.findall(cal)) >= 2 and not (
                re.search(r"[aeiìè]ri$", WORD.findall(cal)[0]) and re.search(r"[aei]re$", it)):
            continue                                     # one Italian word for a phrase: the gloss of a sense
        cal, it = cal[0].upper() + cal[1:], it[0].upper() + it[1:]
        if (cal, it) not in seen:
            seen.add((cal, it))
            rows.append(["cal", cal, "it", it, "", "0", ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

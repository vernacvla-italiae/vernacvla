"""Locutions of the Saggio di vocabolario umbro-italiano e viceversa of Ciro Trabalza (Foligno, Campitelli,
1905, public domain), from the OCR of the scan of the Biblioteche di Torino on the Internet Archive.

    python fetch/trabalza_vocabolario.py <data> [--download]

The locutions of an entry follow a bar, "| Umbrian phrase, Italian phrase, ...", and a dash stands for the
headword ("| dà la — a uno, fomentarlo" under corda); in the Italian-Umbrian part the order is reversed. The
pair kept is the phrase with the clause after it, when that clause reads as Italian (not a variant marked by
a town or by dialect forms, not a description "di chi ..."); the dash is replaced by the headword, but only
before any blank line of the entry, past which the OCR may have put another column. Locutions whose other side
has a dash ("the same as the dialect") are left out, as are single words on either side. Most locutions of the
book give the Italian as a dash, so the pairs are few. The OCR has errors, so the pairs are marked as not clean.
"""
import json, os, re, sys, unicodedata, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "trabalza-vocabolario")
ID = "trabalza-saggio-di-vocabolario-umbro-italiano"
RAW = os.path.join(D, "raw", "trabalza.txt")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{name}", RAW)

HEAD = re.compile(r"([a-zàèéìòù][\w’']*)(?=,|\s+v\.|\s+[A-Z][a-z]?\b|\s+\()")
WORD = re.compile(r"[^\W\d_]+", re.U)
DASH = re.compile(r"—|(?<!\w)-(?!\w)")
TOWN = re.compile(r"\s(?:A|Al|B|Ba|Bg|C|D|F|Fe|G|GT|L|M|Mr|N|Na|No|O|P|Pc|Pd|Pe|Pi|Po|Pz|Pv|R|S|Sa|Sp|SP"
                  r"|T|Ta|Td|U|Ar|Ps|Sn|Py)\.?$")
# dialect forms that standard Italian does not have: on the Italian side they mark a variant
UMB = re.compile(r"\b(?:de|der|dei|dell[ae]|cor|co'|ar|ner|sur|pe'|pe|nu|’n|'n|’na|'na|je|ja|jo|li|ju|lu|mo"
                 r"|quer|comme|esse'|esse’|avé|fà|dà|stà|annà|ji|gni|j)\b|\bj\w|\w[àì]\b|\w+(?<!ch)é\b"
                 r"|\w(?:asse|isse|acce|ecce)\b|’$|'$|\w'\s|\w’\s|\bu\b|\w+u\b", re.I)
FUNC = (r"(?:a|ad|al|alla|di|d'|d’|de|da|in|con|col|come|o|e|ed|il|la|lo|le|i|gli|un|una|un'|’l|'l|per|su"
        r"|del|della|dei|nel|nella)\b")
# more dialect forms, to tell a phrase from an Italian gloss
MARK = re.compile(r"\b(?:se|me|te|ce|ve|esse|omo|bono|quanno|ancò|mejo)\b|\w[òèàìù]\w|\wj", re.I)
ABBR = re.compile(r"\b(?:v|V|prov|fig|iron|ass|rifl|dim|pl|agg|opp|escl|sott|voc|fanc|scherz|spreg|ant|lett"
                  r"|cfr|es)\.")


def key(w):
    return unicodedata.normalize("NFD", w).encode("ascii", "ignore").decode()[:2]


def entries(lines):
    """(headword, text) of each entry. A candidate is a line starting with a lowercase word followed by a
    comma, a town or a cross reference; of the candidates, the longest run in alphabetical order (on the
    first two letters) opens the entries, the rest are continuation lines. Blank lines become "¶"."""
    cand = [i for i, l in enumerate(lines) if HEAD.match(l)]
    keys = [key(HEAD.match(lines[i]).group(1)) for i in cand]
    best, prev = [1] * len(cand), [-1] * len(cand)        # longest non-decreasing subsequence, O(n^2)
    for j in range(len(cand)):
        for i in range(max(0, j - 300), j):
            if keys[i] <= keys[j] and best[i] + 1 > best[j]:
                best[j], prev[j] = best[i] + 1, i
    j, keep = max(range(len(cand)), key=best.__getitem__), []
    while j >= 0:
        keep.append(cand[j])
        j = prev[j]
    keep = sorted(keep)
    for a, b in zip(keep, keep[1:] + [len(lines)]):
        yield HEAD.match(lines[a]).group(1), " ".join(l or "¶" for l in lines[a:b]).strip(" ¶")


def inflect(head, before):
    """The headword in the plural after a plural article ("magnà le —" under biscia)."""
    art = re.search(r"(?:^|\s)(\w+)\s*$", before)
    if art and art.group(1).lower() in ("le", "e") and head.endswith("a"):
        return re.sub(r"(?<=[cg])ia$|a$", "e", head)
    if art and art.group(1).lower() in ("i", "li", "gli") and head.endswith(("o", "e")):
        return head[:-1] + "i"
    return head


def clean(s):
    return " ".join(s.split()).strip(" .,:;!?“”\"„,")


def pairs(head, text, dial_first):
    """(Umbrian, Italian) of the locutions of an entry; src is in the language of the headword."""
    text = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", text)    # words cut at the end of a line
    text = re.sub(r"“[^”„]*(?:,,|”|„)", " ", text)       # examples in quotes
    text = re.sub(r"\([^()]*\)", " ", text)              # notes in parentheses
    segs = text.split("|")
    for k in range(1, len(segs)):
        # past a blank line the text may come from another column, so the dash is not trusted
        far = "¶" in "|".join(segs[:k + 1])
        seg = segs[k].replace("¶", " ").strip()
        if not seg or ABBR.search(seg.split(",")[0]) or re.match(r"[A-Z]|(?:di|per)\s", seg):
            continue                                     # a sense of the headword, not a locution
        parts = [p.strip() for p in re.split(r",(?=\s)", seg)]
        src, rest = parts[0], parts[1:]
        if not rest or re.search(r"[.:;]", src) or TOWN.search(src):
            continue
        # the first clause must be the Italian: after a dialect variant the list is not reliable
        tgt = re.split(r"[.:;]", rest[0])[0].strip()
        if TOWN.search(" " + tgt) or dial_first and UMB.search(tgt) or "“" in seg:
            continue
        if not tgt or DASH.search(tgt) or ABBR.search(tgt + ".") or tgt.endswith("-"):
            continue
        # a short clause opened by a function word completes the phrase ("a brocche, a bigonzi")
        if len(WORD.findall(tgt)) <= 3 and re.match(FUNC, tgt, re.I):
            continue
        if dial_first and re.match(r"(?:di|come|detto|per|chi|quando|che)\s", tgt):
            continue                                     # a description, not an equivalent
        if far and DASH.search(src):
            continue
        src = clean(DASH.sub(lambda m: inflect(head, src[:m.start()]), src))
        umb, it = (src, clean(tgt)) if dial_first else (clean(tgt), src)
        nu, ni = len(WORD.findall(umb)), len(WORD.findall(it))
        if not (2 <= nu <= 25 and 2 <= ni <= 25) or umb.lower() == it.lower():
            continue
        if re.match(r"(?:a|al|la|l['’]|lo|il|di|da|in|un|una)\b", umb, re.I) or re.search(r",\S", umb) \
                or re.search(r"(?<![\w'’])[^\Waeoiè](?!\w)|[’'‘]n\w{1,3}\b", umb):
            continue                                     # the phrase is cut, or OCR glued two
        if UMB.search(it) or re.fullmatch(FUNC + r"|non", it.split()[-1], re.I) or "?" in umb:
            continue                                     # a dialect variant, or a clause cut short
        if not (UMB.search(umb) or MARK.search(umb)):
            continue                                     # nothing marks the phrase as dialect
        if sum(c.isdigit() or c in "■|{}[]<>^*«»%$&#@~©®=\"+" for c in umb + it) > 0:
            continue
        if re.search(r"\w[A-Z]|\b[A-Z]", umb[1:] + " " + it[1:]):
            continue                                     # OCR noise: capitals inside the phrase
        yield umb, it


lines = [" ".join(l.split()) for l in open(RAW, encoding="utf-8", errors="replace")]
lines = lines[next(i for i, l in enumerate(lines) if l.startswith("abberocchià")):]
mid = next(i for i, l in enumerate(lines) if re.search(r"ITALIANA\s*-\s*DIALETTALE", l))
# page furniture (running heads in capitals, page numbers, OCR noise) becomes a blank line
furn = lambda l: not l or re.search(r"[A-ZÀ-Ù]{3,}.*-.*[A-ZÀ-Ù]{3,}", l) \
    or re.fullmatch(r"[\W\d]*|[^a-zà-ù]{1,6}|\w{1,2}\W*", l)

rows, seen = [], set()
for part, dial_first in ((lines[:mid], True), (lines[mid + 1:], False)):
    part = ["" if furn(l) else l for l in part]
    for head, text in entries(part):
        for umb, it in pairs(head, text, dial_first):
            if (umb, it) not in seen:
                seen.add((umb, it))
                rows.append(["cit", umb, "it", it, "", "0", ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

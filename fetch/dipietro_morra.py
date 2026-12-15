"""Headwords and examples of the Nuovo vocabolario e grammatica del dialetto di Morra De Sanctis of
Gerardo Di Pietro (2019), from the OCR of the scan the author put on the Internet Archive. Morra De
Sanctis (Avellino) speaks an Irpinian dialect, which goes under nap.

    python fetch/dipietro_morra.py <data> [--download]

An entry is "Headword /IPA/ Italian gloss [part. pass. ...] | example, Italian; example, Italian."
(the OCR reads the bar as "I"), where a slash in the headword separates the root from the ending
("Allustr/àne"). Each headword gives one pair with the first Italian gloss (cut at the first comma,
bracket, dash or full stop), group = headword. The examples after the bar, and the proverbs after
"prov." or "detto:", are split at ";" and each one at the comma after which the words are Italian
rather than Morrese, told apart by function words and endings (Morrese nouns and verbs end in -u, -i,
-a, -e, Italian ones often in -o); examples without a clear boundary are left out. The conjugation
tables of the grammar give "iu tèngu =io tengo" pairs. Running heads, page numbers and the two-column
layout break some entries, so clean=0.
"""
import gzip, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "dipietro-morra")
ID = "nuovovocabolarioegrammatica"
NAME = "Nuovo%20Vocabolario%20e%20grammatica_djvu.txt"
RAW = os.path.join(D, "raw", "dipietro_morra.txt.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    req = urllib.request.Request(f"https://archive.org/download/{ID}/{NAME}", headers=UA)
    gzip.open(RAW, "wb").write(urllib.request.urlopen(req, timeout=120).read())

WORD = re.compile(r"[^\W\d_]+", re.U)
HEAD = re.compile(r"^([A-ZÀ-Ý][^\s/]*(?:/[^\s/]+)?(?:\s*[-–—]\s*[^\s/;]+)*;?(?:\s+f\.\s*[-–—][^/]*?)?)"
                  r"\s*(?:/\.?[^/]{0,12}?[-–—][^/]*?)?\s*/([^/]{1,40})/\s*(.*)$")
RUNNING = re.compile(r"ABCDEFG|QUALCHE CENNO|^\d+$|^[^\w]*$")
MOR = set("lu ru re nu na de iu nui vui lore iddru éddra eddra stu sta ssu ssa quiddru quéddra ngè nge "
          "nun sì me te se ce ne ca pe cu dind dind' addò mo chiù pocu sèmbe sempe probbiu tène hai è".split())
ITA = set("il lo gli i del della dello dei degli delle al allo alla ai agli alle dal dalla nel nella "
          "col con per di da un uno una questo questa quello quella quel non mi ti si ci ne io tu egli "
          "lui lei noi voi essi è ho ha sono siamo più che".split())
COMMON = {"la", "a", "e", "è", "che", "si", "mi", "ti", "ci", "ne", "me", "te", "se", "tu"}


def lean(part):
    """Morrese minus Italian evidence of a stretch of words."""
    m = i = 0
    for w in WORD.findall(part.lower()):
        if w in COMMON:
            continue
        if w in ITA or (len(w) > 2 and w.endswith("o") and w not in MOR):
            i += 1
        elif w in MOR or (len(w) > 2 and w.endswith("u") and w not in ("più", "giù", "su", "tu")):
            m += 1
    return m - i


def split_example(ex):
    """(dialect, italian) at the comma or ?/! with the clearest Morrese-then-Italian change, or None."""
    best = None
    for m in re.finditer(r"\s*[,?!]+\s*", ex):
        left, right = ex[:m.start()].strip(), ex[m.end():].strip()
        if len(WORD.findall(left)) < 2 or len(WORD.findall(right)) < 2:
            continue
        lm, ri = lean(left), lean(right)
        if lm >= 1 and ri <= -1:
            score = lm - ri
            if best is None or score > best[0]:
                best = (score, left + ex[m.start():m.end()].strip(" ,"), right)
    if best is None:
        return None
    return best[1].strip(" ,"), best[2]


def clean_side(s):
    s = re.sub(r"\{[^}]*\}?|\[[^\]]*\]?", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .,;:-–—•'\"")
    return re.sub(r"\s[I|]$", "", s).strip(" .,;:")


def italian_only(it):
    """The Italian of an example, without what follows it: a new sentence of the author's notes, or a
    further "example, Italian" glued with a comma."""
    it = re.split(r"[.!?]\s+(?=[A-ZÀ-Ý])", it)[0]
    parts = it.split(",")
    keep = [parts[0]]
    for p in parts[1:]:
        if lean(p) >= 1:
            break
        keep.append(p)
    return clean_side(",".join(keep))


def lines():
    text = gzip.open(RAW, "rt", encoding="utf-8", errors="replace").read()
    out, skip = [], 0
    for ln in text.split("\n"):
        s = ln.strip()
        if not s:
            continue
        if re.fullmatch(r"\d+", s):            # page number, then the two running heads
            skip = 2
            continue
        if skip and len(s.split()) == 1 and not s.endswith((".", ",", "-", "¬")):
            skip -= 1
            continue
        skip = 0
        if RUNNING.search(s):
            continue
        out.append(s)
    return out


def entries(ls):
    cur = None
    for s in ls:
        if HEAD.match(s) and (cur is None or not cur.endswith(("-", "¬"))):
            if cur:
                yield cur
            cur = s
        elif cur is not None:
            cur = cur[:-1] + s if cur.endswith(("-", "¬")) else cur + " " + s
    if cur:
        yield cur


def headword(h):
    h = h.split(";")[0].strip()
    root = re.split(r"\s*[-–—]\s*", h)[0]
    return root.replace("/", "").strip(" ,.")


ls = lines()
gram = max(i for i, s in enumerate(ls) if s.startswith("Zùrr")) + 1
rows = []
for e in entries(ls[:gram]):
    m = HEAD.match(e)
    head, rest = headword(m.group(1)), m.group(3)
    if not re.fullmatch(r"[^\W\d_][\w'’ ]*", head) or len(head) < 2:
        continue
    gloss = re.split(r"\s+[I|]\s|[\[\{(.;:,]|\s[-–—]\s|\s\d|\s(?:frasi|prov|detto|anche|ind)\b", rest)[0]
    gloss = clean_side(gloss)
    if gloss and len(gloss.split()) <= 4 and re.fullmatch(r"[a-zàèéìòóù' ]+", gloss) and gloss != head.lower() \
            and gloss.split()[0] not in ("letteralmente", "anche", "vedi", "detto", "plur", "sincopato"):
        rows.append(("nap", head, "it", gloss, "", 0, head))
    exs = []
    for part in re.split(r"\s[I|]\s", rest)[1:]:
        exs += re.split(r";", part)
    for part in re.findall(r"(?:prov\.|detto:)\s*([^;]*?)(?=\s[-–—]\s|;|$)", rest):
        exs.append(part)
    for ex in exs:
        ex = re.sub(r"\s\d+\s+[A-ZÀ-Ý]\S*.*$", "", ex)     # a page number and the next headword
        ex = re.sub(r"\s(?:frasi|prov\.|detto:)\s.*$", "", ex)
        ex = re.sub(r"\s[A-ZÀ-Ý][^\s/]*\s*/[^/]{1,40}/.*$", "", ex)   # an entry glued to this one
        ex = clean_side(ex)
        if "/" in ex or re.search(r"[@#£©®^\\]", ex):
            continue
        sp = split_example(ex)
        if sp:
            dia, it = clean_side(sp[0]), italian_only(sp[1])
            if re.search(r"[()^\\<>=]", dia + it) or re.search(r"\b[A-Z]{2,}", it):
                continue
            if len(WORD.findall(dia)) >= 2 and len(WORD.findall(it)) >= 2:
                rows.append(("nap", dia, "it", it, "", 0, head))
for s in ls[gram:]:
    for dia, it in re.findall(r"((?:iu|ju|iju|tu|iddru/éddra|iddru|nui|vui|lore)\s+[^=()]+?)\s*=\s*([^=()]+?)"
                              r"(?=\s+(?:iu|tu|iddru|nui|vui|lore)\b|$)", s, re.I):
        it = clean_side(it.split(",")[0])
        if len(WORD.findall(it)) >= 2:
            rows.append(("nap", clean_side(dia), "it", it, "", 0, "grammatica"))
    for dia, it in re.findall(r"((?:[Ii]u|tu|iddru|nui|vui|lore)\s[^()]{3,60}?)\s*\(([^()]{3,60})\)", s):
        rows.append(("nap", clean_side(dia.split(",")[-1]), "it", clean_side(it.split(",")[0]), "", 0, "grammatica"))
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

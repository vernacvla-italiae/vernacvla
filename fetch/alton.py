"""Proverbs, tales and anecdotes of Giovanni Alton, Proverbi, tradizioni e anneddoti delle valli
ladine orientali con versione italiana (Innsbruck, Wagner, 1881, public domain), from the OCR of the
University of Toronto scan on the Internet Archive.

    python fetch/alton.py <data> [--download]

The book prints the Ladin text in the left column and Alton's version in the right one. Section I
holds the proverbs of Val Badia and Marebbe ("ladini", lld), then those of Gherdëina (lld_gherd) and
of Fassa (lld_fassan); sections II and III the tales and anecdotes, under headings "Idioma ladino",
"livinallonghese" (Fodom, lld_misc), "di Gardena", "fassano". The columns are told apart by the words'
positions in the hOCR (the split falls in the middle of the gutter, half way between the margins of
the page). A proverb is paired with the version beside it: an item starts where a line at the margin
of its column opens with a capital, and two items are paired where both columns start one at the
same height. The version is often French, Latin, German or English instead of Italian ("Le paresseux
est frère du mendiant"): only the Italian ones are kept, and of "X; opp. Y" the Italian alternative.
A tale is paired with the version that starts beside it, and the two are aligned by sentence
(Gale-Church, low-cost beads only). Footnotes, page heads and the glosses in parentheses are left
out. --download fetches the hOCR and keeps the words with their boxes (raw/alton_words.tsv.gz). The
OCR has errors: clean=0; group = printed page.
"""
import collections, gzip, html, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _align import gale_church, sentences  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "ladino", "alton")
ID = "proverbitradizio00altouoft"
RAW = os.path.join(D, "raw", "alton_words.tsv.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    url = f"https://archive.org/download/{ID}/{ID}_hocr.html"
    t = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read().decode("utf-8")
    WB = re.compile(r'<span class="ocrx_word"[^>]*title="bbox (\d+) (\d+) (\d+) (\d+)[^"]*"[^>]*>(.*?)</span>', re.S)
    out = []
    for pm in re.finditer(r'<div class="ocr_page" id="page_(\d+)"(.*?)(?=<div class="ocr_page"|\Z)', t, re.S):
        for k, lm in enumerate(re.split(r'<span class="ocr_line"', pm.group(2))[1:]):
            for a, b, c, d, w in WB.findall(lm):
                w = html.unescape(re.sub(r"<[^>]*>", "", w)).strip()
                if w:
                    out.append(f"{int(pm.group(1))}\t{k}\t{a}\t{b}\t{c}\t{d}\t{w}")
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")

FIRST, PROV_END, OFFSET = 25, 58, 3          # leaves of the proverbs; printed page = leaf - 3
WORD = re.compile(r"[^\W\d_]+", re.U)
NOTE = re.compile(r"^\W{0,2}[\w*^«»'\"■•°]{0,2}\)")  # footnote marks: "*)", "2)", "«)", "^)"
PAGENO = re.compile(r"^[\W\d\s]*\d[\W\d\s]*$|^[—~-].*[—~-]$")
IDIOM = [(r"[Gg]arden", "lld_gherd"), (r"[FP]ass", "lld_fassan"), (r"[Ll]ivinal", "lld_misc"),
         (r"[Ll]adin", "lld")]
# French, Latin, English and German versions against Italian: their function words, and words that
# end in a consonant (Italian ones mostly end in a vowel, but for a short list of truncated forms)
FOREIGN = set("les des du au aux une est sont pas point on faut fait avec pour toujours jamais chacun chat "
              "chez dans leur leurs rien bien mieux mais vous nous ils elle elles ses mes tes cette ces "
              "que quand comme fois deux trois tout tous peu trop être avoir était plus sans sur sous "
              "et ut ad ex cum sed nec quod quae sunt ultra ac est the is and of to it too when not "
              "der die das und ist nicht ein eine mit von zu wer sich tener mucha audiatur altera pars sutor "
              "crepidam lupus venter plenus studet libenter invitis canibus venandum taedet eadem "
              "referre".split())
TRUNC = set("il con per non in un del al nel col dal sul pel nol ben mal gran buon han son fan van tal "
            "qual quel bel cor ver or ognun fin nessun alcun ciascun cuor man can pan sol vien tien "
            "dir far dar star aver esser andar mangiar veder voler mostrar cader dolor amor signor "
            "ch d l s n m t v c r".split())


def words():
    pages = collections.defaultdict(lambda: collections.defaultdict(list))
    for l in gzip.open(RAW, "rt", encoding="utf-8"):
        p, k, a, b, c, d, w = l.rstrip("\n").split("\t")
        pages[int(p)][int(k)].append((int(a), int(b), int(c), int(d), w))
    return pages


def page_lines(lines):
    """Split the OCR lines of a page into the two columns: [(y, side, x0, text)], side "L", "R" or "H"
    (a heading across the page); footnotes and the page head are dropped."""
    ext = [(min(w[0] for w in ws), max(w[2] for w in ws)) for ws in lines.values()]
    x0 = collections.Counter(a // 10 for a, b in ext if a < 800)
    x1 = collections.Counter(b // 10 for a, b in ext if b > 2000)
    if not x0 or not x1:
        return []
    L, E = x0.most_common(1)[0][0] * 10, x1.most_common(1)[0][0] * 10 + 10
    S = (L + E) // 2 + 20                     # middle of the gutter, a little to the right
    out = []
    for ws in sorted(lines.values(), key=lambda ws: min(w[1] for w in ws)):
        ws = sorted(ws)
        y = min(w[1] for w in ws)
        text = " ".join(w[4] for w in ws)
        a, b = ws[0][0], ws[-1][2]
        if PAGENO.match(text) and y < 400:
            continue
        if NOTE.match(text) and a > L + 80 and y > 600:
            break                             # footnotes to the end of the page
        if a > L + 150 and b < E - 150 and a < S < b:
            out.append((y, "H", a, text))
            continue
        left = [w for w in ws if w[0] < S]
        right = [w for w in ws if w[0] >= S]
        for side, part in (("L", left), ("R", right)):
            if part:
                out.append((min(w[1] for w in part), side, part[0][0] - (L if side == "L" else S + 25),
                            " ".join(w[4] for w in part)))
    return out


def join(ls):
    t = ""
    for l in ls:
        l = l.strip()
        if t.endswith(("-", "¬")) and l[:1].isalpha():
            t = t[:-1] + l
        else:
            t = (t + " " + l).strip()
    t = re.sub(r"\b[AÀ]lton,\s*Ann\w*\.?", "", t)                     # signature line under the sheet
    t = re.sub(r"\s*(?:[\d*^«»'\"■•°]|[a-z]\b)\)", "", t)         # footnote calls: "prat- tìghè 1)"
    t = re.sub(r"(?<=\w)[\^*](?=\W|$)", "", t)                      # calls read as "^", "*"
    return " ".join(t.split())


def italian(t):
    ws = [w.lower() for w in WORD.findall(t)]
    if not ws or any(w in FOREIGN for w in ws) or re.search(r"\b(?:qu'|l'on|c'est|n'est|j'|s'il)|[çœêûîâ]"
                                                            r"|\w(?:ble|eau|eux|ou|ous|oux)\b", t):
        return False
    cons = sum(w[-1] not in "aeiouàèéìòóùlnrm" and w not in TRUNC for w in ws)
    return cons <= len(ws) // 6 and not re.search(r"\(|\)", t)


def gloss(t):
    """Drops a gloss in parentheses at the end of a version, also when the OCR lost the closing one
    ("Il molino si chiude (fam."); None if a parenthesis is left open in the middle."""
    t = re.sub(r"\s*\([^()]*\)", "", t)
    m = re.search(r"\s*\(\s*(\S+)\W*$", t)
    if m:
        t = t[:m.start()]
    return None if re.search(r"[()]", t) else t.strip()


ABBR = re.compile(r"\b((?:S|Ss|D|Dr|Sig|Don|ted|it|lat|cfr|ecc)\.)\s+")
STOP = re.compile(r"(?<=[.!?])\s+(?=\W{0,2}[A-ZÀ-ÚÈ])")


def tidy(t, ladin):
    t = re.sub(r"\((?:[^()]*)\)", "", t) if not ladin else t       # glosses in the version
    if ladin:
        t = t.replace("§", "š")                                     # the OCR reads š as §
    t = re.sub(r"„|“|”|,,|\"|«|»", " ", t)                          # quotation marks, often unpaired
    t = re.sub(r"\s+([,.;:!?])", r"\1", " ".join(t.split()))
    t = re.sub(r"^[^\w']+|\s+[A-Z]$", "", t)                       # stray marks at the ends
    return t.strip(" ,;:-—")


rows = []
COST = 2.5                                    # highest Gale-Church cost of a sentence bead kept


def add(code, lld, it, page):
    lld, it = tidy(lld, True), tidy(it, False)
    if re.search(r"\bdial\.|\bcfr\.|Glos\b|=|\bopp\b|\d|[■•^*{}\[\]<>|\\@#%$&]", lld + " " + it):
        return
    nl, ni = len(WORD.findall(lld)), len(WORD.findall(it))
    if not (2 <= nl <= 60 and 2 <= ni <= 70) or not 0.4 <= ni / nl <= 2.5 or lld.lower() == it.lower():
        return
    rows.append([code, lld, "it", it, "", "0", str(page - OFFSET)])


def proverbs(items, code):
    """items: [(y, side, x, text, page)] of one idiom; pairs the items that start side by side."""
    starts = {"L": [], "R": []}
    for i, (y, side, x, text, page) in enumerate(items):
        if side in "LR" and x < 40 and re.match(r"\W{0,2}[A-ZÀ-ÚÈ]", text):
            starts[side].append((page, y, i))
    common = []
    for p, y, i in starts["L"]:
        for q, z, j in starts["R"]:
            if p == q and abs(y - z) < 35:
                common.append((min(i, j), p))
    common.sort()
    for (a, p), (b, _) in zip(common, common[1:] + [(len(items), None)]):
        seg = items[a:b]
        if any(s[1] == "H" for s in seg):
            seg = seg[:[s[1] for s in seg].index("H")]
        lld = join(s[3] for s in seg if s[1] == "L")
        ver = gloss(join(s[3] for s in seg if s[1] == "R"))
        if ver is None:
            continue
        alts = [x for x in re.split(r";?\s*\b(?:opp|oppure)\b\.?\s*:?", ver) if x.strip()]
        if len(alts) > 1:
            if re.search(r"[^\W\d_]-$", alts[0].strip()):
                continue                                     # alternatives cut in the middle
            ver = next((x for x in alts if italian(x)), "")
        # two proverbs or more in one segment: paired one by one when they are as many on both sides
        a_, b_ = STOP.split(lld), STOP.split(ver)
        if len(a_) == len(b_):
            for x, y in zip(a_, b_):
                if italian(y):
                    add(code, x, y, p)
        elif len(a_) + len(b_) <= 3 and italian(ver):
            add(code, lld, ver, p)


def names(t):
    """Capitalised words inside the sentences (names of people and places)."""
    return re.findall(r"[^\W\d_][,;:]? ([A-ZÀ-ÚÈ][^\W\d_]+)", t)


def tales(items, code):
    """Tales: a title centred in its column on both sides opens a tale; the two texts are aligned
    by sentence."""
    heads = {"L": [], "R": []}
    for i, (y, side, x, text, page) in enumerate(items):
        if side in "LR" and 90 < x < 500 and len(WORD.findall(text)) <= 7 and not text.endswith("-") \
                and text[:1].isupper():
            heads[side].append((page, y, i))
    common = sorted({min(i, j) for p, y, i in heads["L"] for q, z, j in heads["R"]
                     if p == q and abs(y - z) < 150})
    for a, b in zip(common, common[1:] + [len(items)]):
        seg = items[a:b]
        lt = [s for s in seg if s[1] == "L"]
        rt = [s for s in seg if s[1] == "R"]
        if len(lt) < 3 or len(rt) < 3:
            continue
        lld = sentences(ABBR.sub(r"\1~", join(s[3] for s in lt[1:])))   # the title is left out
        ita = sentences(ABBR.sub(r"\1~", join(s[3] for s in rt[1:])))
        first = seg[0][4]
        for xa, xb, cost in gale_church(lld, ita):
            if xa and xb and cost <= COST and len(xa) + len(xb) <= 3:
                lt_, it_ = " ".join(xa).replace("~", " "), " ".join(xb).replace("~", " ")
                if bool(names(lt_)) != bool(names(it_)):
                    continue                          # a name on one side only: the beads have shifted
                if italian(it_):
                    add(code, lt_, it_, first)


pages = words()
stream, code = [], "lld"
for p in sorted(pages):
    if p < FIRST:
        continue
    for y, side, x, text in page_lines(pages[p]):
        if side == "H":
            for pat, c in IDIOM:
                if re.search(pat, text) and re.search(r"[Ii]dioma|[Pp]roverbi", text):
                    code = c
                    break
        stream.append((code, p, y, side, x, text))

for prov in (True, False):
    part = [s for s in stream if (s[1] < PROV_END) == prov]
    for code in ("lld", "lld_gherd", "lld_fassan", "lld_misc"):
        # keep the runs of one idiom in order; a run ends at the next idiom heading
        items = [(y, side, x, text, p) for c, p, y, side, x, text in part if c == code]
        (proverbs if prov else tales)(items, code)

seen, out = set(), []
for r in rows:
    if (r[0], r[1], r[3]) not in seen:
        seen.add((r[0], r[1], r[3]))
        out.append(r)
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in out:
        f.write("\t".join(r) + "\n")
print(len(out), "pairs ->", os.path.join(D, "pairs.tsv"),
      dict(collections.Counter(r[0] for r in out)))

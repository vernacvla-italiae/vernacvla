"""Dialect poems of Campania, Abruzzo, Molise and Basilicata with the poet's Italian version, from the
posts of Poeti del Parco (poetidelparco.it, the site of the journal Periferie and of the Centro di
documentazione della poesia dialettale "Vincenzo Scarpellino", Rome), read through the WordPress API.

    python fetch/poetidelparco.py <data> [--download]

The variety of a post is the one region of ours its text names (napoletano, irpino, cilentano, "dialetto
campano"..., nap; abruzzese, teramano, frentano..., abr; molisano, mol; lucano, materano..., luc); posts that also
name another region (prize lists, anthologies) are left out. Two layouts give pairs: (i) the poem
line by line and then its version in one paragraph, "TITLE – line / line // line" (the format of the
Cofine books), and (ii) a block of verse lines followed by a block of the same length (+-1) in
Italian. In both, the dialect lines and the Italian ones are aligned in order by dynamic programming
on letter trigrams (the two sides are cognate), and only one-to-one links whose similarity passes a
threshold are kept, so that a title or a stanza mark taken for a verse does not shift the pairs.
Posts of the series on the towns of Lazio, and posts whose dialect side has many words ending in a
consonant (a northern poet quoted in passing), are left out.
group = post slug. clean=0 (literary verse, the version is sometimes free).
"""
import gzip, html, json, os, re, sys, time, unicodedata, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "poetidelparco")
RAW = os.path.join(D, "raw", "posts.json.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://poetidelparco.it/wp-json/wp/v2/posts?per_page=100&page={}&_fields=id,date,link,title,content"

REG = {"nap": r"napoletan|napulitan|irpin|cilentan|dialetto campano|in campano|casertan|beneventan|salernitan|"
              r"sannit|avellinese|ischitan|procidan|caivan",
       "abr": r"abruzzes|abruzzo|teraman|chietin|aquilan|pescares|frentan|vastes|lancianes|ortones",
       "mol": r"molisan|\bmolise\b|campobassan|isernin|agnones|termolese",
       "luc": r"\blucan[oaie]|basilicat|potentin|materan|pollino"}
OTHER = (r"pugliese|barese|foggian|garganic|salentin|calabres|sicilian|sardo|romanesc|romano\b|veneto|"
         r"venezian|friulan|milanes|lombard|piemontes|ligure|genoves|emilian|romagnol|marchigian|umbr[oa]\b|"
         r"toscan|laziale|ciociar|tarantin|siracusan|palermitan|bergamasc|trentin|triestin|bolognes|"
         r"parmigian|modenes|reggian|anconetan|"
         r"\[(?:MARCHE|LAZIO|PUGLIA|SICILIA|CALABRIA|VENETO|LOMBARDIA|PIEMONTE|LIGURIA|TOSCANA|UMBRIA|"
         r"SARDEGNA|FRIULI|TRENTINO|EMILIA)")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    keep, page = [], 1
    while True:
        req = urllib.request.Request(API.format(page), headers=UA)
        try:
            batch = json.load(urllib.request.urlopen(req, timeout=120))
        except urllib.error.HTTPError as e:       # past the last page
            if e.code == 400:
                break
            raise
        if not batch:
            break
        mine = "|".join(REG.values())
        keep += [p for p in batch if re.search(mine, p["content"]["rendered"] + p["title"]["rendered"], re.I)]
        page += 1
        time.sleep(1.2)
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        json.dump(keep, f, ensure_ascii=False)

WORD = re.compile(r"[^\W\d_]+", re.U)
ITA = set("il lo gli di del della dello dei degli delle al allo alla ai agli alle dal dalla nel nella "
          "che per con un uno una non io questo questa quello quella sono più mio tuo suo come".split())
TITLED = re.compile(r"^(?:\(?[Tt]rad(?:uzione)?[.:]?\)?\s*)?[A-ZÀ-Ý’'«\"“][A-ZÀ-Ý’'\s,.!?«»\"“”-]{2,80}?"
                    r"\s*[–—-]\s+(.+)$")
MAX_VERSE = 70


def lines_of(h):
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"</p>|</div>|</h\d>|</li>|</blockquote>", "\n\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", "", h)).replace("\xa0", " ")
    return [" ".join(l.split()) for l in t.split("\n")]


def grams(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = " " + re.sub(r"[^a-z ]", "", s) + " "
    return {s[k:k + 3] for k in range(len(s) - 2)}


def sim(a, b):
    ga, gb = grams(a), grams(b)
    return 2 * len(ga & gb) / (len(ga) + len(gb) or 1)


def align(xs, ys, pen=0.2):
    n, m = len(xs), len(ys)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    for a in range(n + 1):
        for b in range(m + 1):
            if a == b == 0:
                continue
            best = (-1e9, None)
            if a and b:
                best = max(best, (S[a - 1][b - 1] + sim(xs[a - 1], ys[b - 1]) - pen, "d"))
            if a:
                best = max(best, (S[a - 1][b], "a"))
            if b:
                best = max(best, (S[a][b - 1], "b"))
            S[a][b], B[a][b] = best
    out, a, b = [], n, m
    while a or b:
        t = B[a][b]
        if t == "d":
            out.append((xs[a - 1], ys[b - 1]))
            a, b = a - 1, b - 1
        elif t == "a":
            a -= 1
        else:
            b -= 1
    return out[::-1]


def italian_ratio(ls):
    ws = [w for l in ls for w in WORD.findall(l.lower())]
    return sum(w in ITA for w in ws) / (len(ws) or 1)


def verse(l):
    return 0 < len(l) <= MAX_VERSE and not re.fullmatch(r"[\W\d]*", l)


def blocks(L):
    """Runs of verse lines separated by blank lines or prose."""
    cur = []
    for l in L:
        if verse(l) and not TITLED.match(l):
            cur.append(l)
        else:
            if cur:
                yield cur
            cur = []
    if cur:
        yield cur


def good(d, i):
    nd, ni = len(WORD.findall(d)), len(WORD.findall(i))
    return sim(d, i) >= 0.3 and d.lower() != i.lower() and abs(nd - ni) <= 3 and 0.6 <= len(d) / len(i) <= 1.6


posts = json.load(gzip.open(RAW, "rt", encoding="utf-8"))
rows = []
for p in posts:
    L = lines_of(p["content"]["rendered"])
    T = "\n".join(L) + p["title"]["rendered"]
    regs = [k for k, v in REG.items() if re.search(v, T, re.I)]
    if len(regs) != 1 or re.search(OTHER, T, re.I):
        continue
    lang, slug = regs[0], p["link"].rstrip("/").rsplit("/", 1)[-1]
    if re.match(r"\d+-", slug):                    # the series on the dialects of the towns of Lazio
        continue
    pairs, k = [], 0
    while k < len(L):                               # (i) "TITLE – line / line // line"
        if not re.search(r"\s/{1,2}\s|\s/{1,2}$", L[k]):
            k += 1
            continue
        start, para = k, []
        while k < len(L) and (not L[k] or re.search(r"\s/{1,2}\s|\s/{1,2}$", L[k])):
            para.append(L[k])                       # the version, wrapped on several lines
            k += 1
        para = " ".join(x for x in para if x)
        m = TITLED.match(para)
        para = m.group(1) if m else para
        segs = [s.strip() for s in re.split(r"\s*/{1,2}\s*", para) if s.strip()]
        before = [x for x in L[max(0, start - len(segs) - 25):start] if verse(x)]
        pairs += align(before[-(len(segs) + 10):], segs)
    bl = list(blocks(L))                            # (ii) a block and its version
    for a, b in zip(bl, bl[1:]):
        if abs(len(a) - len(b)) <= 1 and len(a) >= 2 and italian_ratio(b) > italian_ratio(a):
            links = align(a, b)
            if len(links) >= 0.7 * min(len(a), len(b)):
                pairs += links
    pairs = [(d.strip(" ,;"), i.strip(" ,;")) for d, i in pairs]
    pairs = [(d, i) for d, i in pairs if good(d, i)]
    ws = [w for d, _ in pairs for w in WORD.findall(d.lower())]
    if sum(w[-1] not in "aeiouàèéìòóù" for w in ws) > 0.2 * len(ws):
        continue                                    # a northern variety quoted in the post (Friulian...)
    rows += [(lang, d, "it", i, "", 0, slug) for d, i in pairs]
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

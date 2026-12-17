"""Dialect poems of Apulia, Salento and Calabria with the poet's Italian version, from the posts of
Poeti del Parco (poetidelparco.it), read through the WordPress API: the posts that poetidelparco.py
leaves out because they name a region outside Campania, Abruzzo, Molise and Basilicata.

    python fetch/poetidelparco_sud.py <data> [--download]

The variety of a post is the one variety of ours its text names (salentino, leccese, brindisino...,
sal; altamurano, alt; barese, foggiano, garganico, tarantino and the other Apulian towns, apu;
calabrese, cosentino, reggino..., cal); posts that name two of them, or another region (prize lists,
anthologies), are left out. Pairs are found and filtered as in poetidelparco.py: the version given as
one paragraph "TITLE - line / line // line", or as a block of lines after the poem, aligned in order
on letter trigrams, keeping only confident one-to-one links.
group = post slug. clean=0 (literary verse, the version is sometimes free).
"""
import gzip, html, json, os, re, sys, time, unicodedata, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "poetidelparco-sud")
RAW = os.path.join(D, "raw", "posts.json.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://poetidelparco.it/wp-json/wp/v2/posts?per_page=100&page={}&_fields=id,date,link,title,content"

REG = {"sal": r"salentin|leccese|\blecce\b|brindisin|gallipolin|nerites|galatines|casaranes|magliese",
       "alt": r"altamuran",
       "apu": r"pugliese|\bpuglia\b|barese|foggian|garganic|tarantin|bitontin|molfettes|andriese|barlettan|"
              r"tranese|biscegliese|cerignolan|lucerin|sanseveres|manfredonian|martinese|monopolitan|"
              r"coratin|terlizzes|grumese|gioiese|castellanes|conversan|putignanes|ruvese|canosin|dauni",
       "cal": r"calabres|calabria|cosentin|\breggin[oa]\b|catanzares|crotones|vibones|lametin|rossanes|"
              r"castrovillar|\bsila\b|aspromont"}
OTHER = (r"napoletan|napulitan|irpin|cilentan|campan|abruzzes|abruzzo|teraman|molisan|\blucan[oaie]|"
         r"basilicat|potentin|materan|sicilian|sardo|romanesc|romano\b|veneto|venezian|friulan|milanes|"
         r"lombard|piemontes|ligure|genoves|emilian|romagnol|marchigian|umbr[oa]\b|toscan|laziale|"
         r"ciociar|siracusan|palermitan|bergamasc|trentin|triestin|bolognes|parmigian|modenes|"
         r"anconetan|griko|grico\b|grecanic|arb[eë]resh|albanes|"
         r"\[(?:MARCHE|LAZIO|CAMPANIA|ABRUZZO|MOLISE|BASILICATA|SICILIA|VENETO|LOMBARDIA|PIEMONTE|"
         r"LIGURIA|TOSCANA|UMBRIA|SARDEGNA|FRIULI|TRENTINO|EMILIA)")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    keep, page = [], 1
    mine = "|".join(REG.values())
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
    if "alt" in regs:                               # Altamura is in Apulia: "pugliese" does not make it two
        regs = [r for r in regs if r != "apu"]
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
            para.append(L[k])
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
    if sum(w[-1] not in "aeiouàèéìòóùə" for w in ws) > 0.2 * len(ws):
        continue                                    # a northern variety quoted in the post
    rows += [(lang, d, "it", i, "", 0, slug) for d, i in pairs]
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

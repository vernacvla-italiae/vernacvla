"""Dialect poems of Emilia-Romagna, Lazio (Rome included), Tuscany, the Marche and Umbria and of Corsica with
the poet's Italian version, from the posts of Poeti del Parco (poetidelparco.it, the site of the journal Periferie
and of the Centro di documentazione della poesia dialettale "Vincenzo Scarpellino", Rome), read through the
WordPress API -> comuni/poetidelparco-centro.

    python fetch/poetidelparco_centro.py <data> [--download]

As poetidelparco_isole.py, whose code this converter repeats: the variety of a post is the one code of ours its text
names (emiliano, romagnolo, bolognese, parmigiano, ..., pesarese, eml; romanesco, laziale, ciociaro, the dialects of
Tuscany, of the Marche south of Pesaro and of Umbria, cit; corso, cos); posts that name two codes or a region or
dialect of another area, and the posts of SKIP (read by eye), are left out. Unlike the other converters of the site,
the posts of the series on the dialects of the towns of Lazio (slugs starting with a number) are kept, and the
filter on words ending in a consonant is applied only to cit and cos (Emilian and Romagnol drop final vowels). Pairs
are the version given as one paragraph "TITLE - line / line // line", or as a block of lines after the poem, aligned
in order on letter trigrams, keeping only confident one-to-one links. group = post slug. clean=0 (literary verse,
the version is sometimes free). --download keeps, gzipped in raw/, the posts that name one of these varieties (one
API page of 100 posts every 1.2 seconds).
"""
import gzip, html, json, os, re, sys, time, unicodedata, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "poetidelparco-centro")
RAW = os.path.join(D, "raw", "posts.json.gz")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://poetidelparco.it/wp-json/wp/v2/posts?per_page=100&page={}&_fields=id,date,link,title,content"

REG = {"eml": r"emilian|romagnol|bolognes|parmigian|modenes|reggian[oa]\b|ferrares|piacentin|ravennat|riminese|"
              r"forlives|cesenat|faentin|imoles|pesares|urbinat|\bfanes[ei]\b",
       "cit": r"romanesc|dialetto romano|in romano\b|lazial|ciociar|sabin[oa]\b|viterbes|reatin|della tuscia|"
              r"castelli romani|toscan|fiorentin|livornes|pisan[oa]\b|senes[ei]\b|aretin|lucches|grossetan|"
              r"marchigian|anconetan|anconitan|ascolan|macerates|fermano|jesin|umbr[oa]\b|perugin|ternan|"
              r"folignat|spoletin|eugubin|orvietan",
       "cos": r"lingua corsa|\bcorsica\b|poet[ai] cors[oi]|poesi[ae] cors[ae]"}
OTHER = (r"napoletan|napulitan|irpin|cilentan|campan|abruzzes|abruzzo|teraman|molisan|\blucan[oaie]|"
         r"basilicat|potentin|materan|veneto|venezian|friulan|milanes|lombard|piemontes|ligure|genoves|"
         r"bergamasc|trentin|triestin|pugliese|\bpuglia\b|barese|salentin|leccese|tarantin|calabres|"
         r"calabria|cosentin|sicilian|palermitan|catanes|\bsard[oa]\b|logudores|campidanes|griko|"
         r"arb[eë]resh|\[(?:CAMPANIA|ABRUZZO|MOLISE|BASILICATA|PUGLIA|CALABRIA|SICILIA|SARDEGNA|VENETO|"
         r"LOMBARDIA|PIEMONTE|LIGURIA|FRIULI|TRENTINO)")

# posts that name one of our varieties in passing but quote poets of other areas (read by eye): Apulian of the
# Gargano (Luciani, Tusiani), Abruzzese, Venetian of Grado, Ligurian, Calabrian or Sicilian, and a list of contents
SKIP = {"alighe", "vicini-o-nostru-xati", "vuci", "per-i-novanta-anni-di-joseph-tusiani", "la-cruedda", "tre-file",
        "san-giovanni-rotondo-incontro-con-il-poeta-vincenzo-luciani", "poeti-per-ischitella-21-vincenzo-luciani",
        "straloche-traslochi", "vanzature-avanzi-versione-in-e-book", "amore-pe-rejale", "morolo-provincia-di-frosinone",
        "abse-di-anna-maria-farabbi"}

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
    if len(regs) != 1 or re.search(OTHER, T, re.I):
        continue
    lang, slug = regs[0], p["link"].rstrip("/").rsplit("/", 1)[-1]
    if slug in SKIP:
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
    if lang != "eml" and sum(w[-1] not in "aeiouàèéìòóùə" for w in ws) > 0.2 * len(ws):
        continue                                    # a northern variety quoted in the post
    rows += [(lang, d, "it", i, "", 0, slug) for d, i in pairs]
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

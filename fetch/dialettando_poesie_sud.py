"""Poems and short tales in the dialects of Apulia and Calabria sent by the users of Dialettando.com,
each with the Italian translation given by the sender ("Traduzione in italiano"), from the pages of the
desktop site as kept by the Wayback Machine (the site answers 404 since the autumn of 2026).

    python fetch/dialettando_poesie_sud.py <data> [--download]

--download (resumable: every page is cached gzipped in raw/ and not fetched again) reads the CDX index
of the lists regioni/pages/hitlist.lasso?regione=Puglia|Calabria&sito_sezione=Poesie|Racconti, fetches
each list capture (one per list page and year), collects the ids of the items, and fetches each item
page regioni/pages/detail.lasso?id=N; one request every 4.5 seconds.

Each item page gives the region, a description, the dialect text and, after "Traduzione in italiano",
the translation, then "... inviata da" (the sender, dropped). The two sides are paired line by line
when they have as many non-empty lines, otherwise aligned in order on letter trigrams keeping only
confident one-to-one links (as in poetidelparco.py). Puglia gives apu, or sal when the description or
the title names a town or province of the Salento or when at least 12% of the words of 3+ letters end in
-u (0.14-0.41 in the Salentine items, under 0.1 in the others), or alt for Altamura; Calabria gives cal. Items with
no translation are left out, and so is item 77 (see SKIP). The pages are decoded as cp1252, and footnotes
(after a "-----" line or opening with "(1)") and their calls are dropped. Spelling and translations are the senders': clean=0; group = item id.
"""
import gzip, hashlib, html, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "dialettando-poesie-sud")
RAW = os.path.join(D, "raw")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
CDX = ("https://web.archive.org/cdx/search/cdx?url=dialettando.com/regioni/pages/hitlist.lasso&matchType=prefix"
       "&fl=timestamp,original&filter=statuscode:200&filter=original:.*(Puglia|Calabria).*&limit=10000")
DETAIL = "http://www.dialettando.com/regioni/pages/detail.lasso?id={}"
SALENTO = (r"salent|lecce|leccese|brindis|gallipol|otranto|nard[òo]|galatina|galatone|maglie|casarano|"
           r"tricase|ugento|copertino|manduria|grottaglie|francavilla|ostuni|mesagne|ceglie|squinzano|"
           r"trepuzzi|surbo|nardò|parabita|taviano|racale|leuca|veglie|campi salentina|novoli|carmiano|"
           r"\bsava\b|\boria\b|latiano|san vito dei normanni|cellino")
LAST = [0.0]


def get(url):
    wait = LAST[0] + 4.5 - time.time()
    if wait > 0:
        time.sleep(wait)
    LAST[0] = time.time()
    for attempt in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 403):
                return b""
            time.sleep(30)
        except Exception:
            time.sleep(30)
    return None


def cached(name, url):
    p = os.path.join(RAW, name)
    if os.path.exists(p):
        return gzip.open(p, "rb").read()
    data = get(url)
    if data is None:                                 # network trouble: leave it for the next run
        return b""
    with gzip.open(p, "wb") as f:
        f.write(data)
    return data


if "--download" in sys.argv:
    os.makedirs(os.path.join(RAW, "lists"), exist_ok=True)
    os.makedirs(os.path.join(RAW, "items"), exist_ok=True)
    cdx = cached("hitlist.cdx.gz", CDX).decode("utf-8", "replace").split("\n")
    lists = {}
    for line in cdx:
        if " " not in line:
            continue
        ts, orig = line.split(" ", 1)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(html.unescape(orig).replace("&amp;", "&")).query)
        sez = (q.get("sito_sezione") or [""])[0].lower()
        if sez not in ("poesie", "racconti"):
            continue
        key = ((q.get("regione") or [""])[0], sez, (q.get("saltarec") or ["0"])[0], ts[:4])
        lists.setdefault(key, (ts, orig))
    ids = set()
    for key, (ts, orig) in sorted(lists.items()):
        name = "lists/" + hashlib.md5((ts + orig).encode()).hexdigest()[:16] + ".html.gz"
        page = cached(name, "https://web.archive.org/web/{}id_/{}".format(ts, orig)).decode("latin-1")
        ids |= set(re.findall(r"detail\.lasso\?id=(\d+)", page))
    print(len(lists), "list captures,", len(ids), "items", file=sys.stderr)
    for n, i in enumerate(sorted(ids, key=int)):
        cached("items/{}.html.gz".format(i), "https://web.archive.org/web/2020id_/" + DETAIL.format(i))
        if n % 50 == 0:
            print(n, "items", file=sys.stderr)

WORD = re.compile(r"[^\W\d_]+", re.U)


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


def good(d, i):
    nd, ni = len(WORD.findall(d)), len(WORD.findall(i))
    return sim(d, i) >= 0.3 and d.lower() != i.lower() and abs(nd - ni) <= 3 and 0.6 <= len(d) / len(i) <= 1.6


def text_lines(raw):
    t = raw.decode("utf-8") if b"charset=utf-8" in raw[:3000].lower() else raw.decode("latin-1")
    t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->", "", t)
    t = re.sub(r"<br\s*/?>|</p>|</tr>|</td>|</div>|</h\d>", "\n", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    # the pages are cp1252 under a latin-1 label: U+0080-U+009F are its quotes, apostrophes and dashes
    t = re.sub("[\x80-\x9f]", lambda m: bytes([ord(m.group())]).decode("cp1252", "ignore"), t)
    return [" ".join(l.split()) for l in t.split("\n")]


def ufinal(lines):
    """Share of the words of 3+ letters ending in -u: about 0.3 in Salentine, under 0.1 north of it."""
    ws = [w for l in lines for w in re.findall(r"[^\W\d_]{3,}", l.lower())]
    return sum(w[-1] in "uù" for w in ws) / (len(ws) or 1)


def notes(lines):
    """Non-empty lines up to the "-----" that opens the footnotes, without note lines and note calls."""
    out = []
    for l in lines:
        if re.match(r"^-{5,}$", l):
            break
        if re.match(r"^\(\d{1,2}\)", l):
            continue
        l = re.sub(r"\s*\(\d{1,2}\)", "", l).strip()
        if l:
            out.append(l)
    return out


SKIP = {"77"}      # the Prodigal Son of Montalto Uffugo: one paragraph off against the CEI Italian

rows = []
items = os.path.join(RAW, "items")
for f in sorted(os.listdir(items) if os.path.isdir(items) else [], key=lambda x: int(x.split(".")[0])):
    L = text_lines(gzip.open(os.path.join(items, f), "rb").read())
    try:
        r = next(k for k, l in enumerate(L) if l.startswith("Dialetto:"))
        t = next(k for k in range(r, len(L)) if L[k].lower().startswith("traduzione in italiano"))
        e = next(k for k in range(t, len(L)) if re.search(r"inviat[oa] da", L[k], re.I))
    except StopIteration:
        continue
    region = L[r].split(":", 1)[1].strip()
    if region not in ("Puglia", "Calabria"):
        continue
    head = " ".join(L[max(0, r - 4):r])                # title and description
    if f.split(".")[0] in SKIP:
        continue
    dia, ita = notes(L[r + 1:t]), notes(L[t + 1:e])
    if len(dia) > 1 and len(ita) > 1 and sim(dia[0], ita[0]) < 0.5 and len(dia[0]) < 60:
        dia, ita = dia[1:], ita[1:]                   # the title repeated over each side
    if region == "Calabria":
        lang = "cal"
    elif re.search(r"altamur", head, re.I):
        lang = "alt"
    elif re.search(SALENTO, head, re.I) or ufinal(dia) >= 0.12:
        lang = "sal"
    else:
        lang = "apu"
    if len(dia) == len(ita):
        pairs = [(x, y) for x, y in zip(dia, ita) if 0.4 <= len(x) / max(len(y), 1) <= 2.5]
    else:
        pairs = [(x, y) for x, y in align(dia, ita) if good(x, y)]
    rows += [(lang, x, "it", y, "", 0, f.split(".")[0]) for x, y in pairs]
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

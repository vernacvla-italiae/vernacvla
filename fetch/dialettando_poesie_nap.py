"""Poems and short tales in the dialects of Campania, Abruzzo, Molise and Basilicata sent by the users of Dialettando.com, each with the Italian translation given by the sender ("Traduzione in italiano"),
from the pages of the desktop site as kept by the Wayback Machine (the site answers 404 since the autumn of
2026). Same pages and same reading as dialettando_poesie_centro.py, for these four regions.

    python fetch/dialettando_poesie_nap.py <data> [--download]

--download (resumable: every page is cached gzipped in raw/ and not fetched again) reads the CDX index
of the lists regioni/pages/hitlist.lasso?regione=...&sito_sezione=Poesie|Racconti, fetches one capture
per list page and year, collects the ids of the items, and fetches each item page
regioni/pages/detail.lasso?id=N; one request every 4.5 seconds.

The pages are read as cp1252 (their latin-1 header hides the curly apostrophes and quotes, which become ' and ").
The sender's note on the dialect that opens the text ("Dialetto di Reggio Emilia") is cut, and in
acrostics a consonant initial printed apart is joined back to its word ("G rande" -> "Grande"; a vowel
initial is left apart, as it can be a word). Items whose text
is one long paragraph are aligned by clause chunks (_align.align_chunks); the others are paired line by
line when the two sides have as many non-empty lines, otherwise aligned in order on letter trigrams
keeping only confident one-to-one links. Campania gives nap, Abruzzo abr, Molise mol and Basilicata
luc. Items with no translation, and those of DROP (other languages or misaligned), are left out. Spelling and translations are the senders': clean=0;
group = item id.
"""
import gzip, hashlib, html, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write
from _align import align_chunks

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "dialettando-poesie-nap-abr-mol-luc")
RAW = os.path.join(D, "raw")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
CDX = ("https://web.archive.org/cdx/search/cdx?url=dialettando.com/regioni/pages/hitlist.lasso&matchType=prefix"
       "&fl=timestamp,original&filter=statuscode:200&filter=original:.*(Campania|Abruzzo|Molise|Basilicata).*&limit=10000")
DETAIL = "http://www.dialettando.com/regioni/pages/detail.lasso?id={}"
DESC = re.compile(r"^(dialetto|vernacolo|lingua|parlata)\b[^.:]{0,80}[.:]\s*(__)?", re.I)
ITDESC = re.compile(r"^(italiano|traduzione)\b[^.:]{0,40}:\s*(__)?", re.I)
ACRO = re.compile(r"^([B-DF-HJ-NP-TV-Z]) (\w)")  # consonants only: "A", "E", "I", "O", "U" are words
REGIONS = {"Campania": "nap", "Abruzzo": "abr", "Molise": "mol", "Basilicata": "luc"}
LAST = [0.0]
# Items left out: 7642 Ubu roi in Neapolitan with the French original as translation; 14901 (filed under Abruzzo)
# and 10114 (under Campania) are in a Calabrian or Sicilian dialect; 9817 has the sides swapped and shifted;
# 10615, 10620 and 10621 are Italian prose with Neapolitan quotations; 7963 is Italian on both sides; in 9280
# the Italian adds a title line and moves a verse, and in 9511 every stanza is paired with the next one.
DROP = {"7642", "14901", "10114", "9817", "10615", "10620", "10621", "7963", "9280", "9511"}
SHIFTED = {"6706": range(1, 5)}     # pairs (by position in the item) aligned to the wrong sentence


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
    cdx = cached("hitlist-nap.cdx.gz", CDX).decode("utf-8", "replace").split("\n")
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


def c1(m):
    try:
        return m.group().encode("latin-1").decode("cp1252")
    except UnicodeDecodeError:                        # 0x81, 0x8d, 0x8f, 0x90, 0x9d: not in cp1252
        return ""


def text_lines(raw):
    t = raw.decode("utf-8") if b"charset=utf-8" in raw[:3000].lower() else raw.decode("latin-1")
    t = re.sub("[\x80-\x9f]", c1, t)                 # the pages are cp1252: \x92 is the apostrophe, not a C1 control
    t = t.translate({0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"'})
    t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->", "", t)
    t = re.sub(r"<br\s*/?>|</p>|</tr>|</td>|</div>|</h\d>", "\n", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    return [" ".join(l.split()) for l in t.split("\n")]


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
    if region not in REGIONS:
        continue
    head = " ".join(L[max(0, r - 4):r])                # title and description
    dia = [l for l in L[r + 1:t] if l]
    ita = [l for l in L[t + 1:e] if l]
    if len(dia) > 1 and len(ita) > 1 and sim(dia[0], ita[0]) < 0.5 and len(dia[0]) < 60:
        dia, ita = dia[1:], ita[1:]                   # the title repeated over each side
    head += " " + " ".join(dia)[:200]                 # the sender's note on the dialect opens the text
    if dia:
        dia[0] = DESC.sub("", dia[0])
    if ita:
        ita[0] = ITDESC.sub("", ita[0])
    lang = REGIONS[region]
    for side in (dia, ita):                           # acrostics print the initial apart: "G rande pene"
        if sum(bool(ACRO.match(l)) for l in side) >= max(4, len(side) / 2):
            side[:] = [ACRO.sub(r"\1\2", l) for l in side]
    if max(map(len, dia + ita or [""])) > 200:     # a whole poem or tale in one paragraph
        pairs = [(x, y) for x, y in align_chunks(" ".join(dia), " ".join(ita)) if len(x) <= 400 and len(y) <= 400]
    elif len(dia) == len(ita):
        pairs = [(x, y) for x, y in zip(dia, ita) if 0.4 <= len(x) / max(len(y), 1) <= 2.5]
    else:
        pairs = [(x, y) for x, y in align(dia, ita) if good(x, y)]
    item = f.split(".")[0]
    pairs = [(re.sub(r'^la "e" senza l.accento .*?siciliano\. |\s*\(\d{1,2}/\d{1,2}/\d{4}\)$', "", x), y)
             for x, y in pairs]                       # item 25: a note on pronunciation; 12708: a date in the title
    if item in DROP:
        continue
    rows += [(lang, x, "it", y, "", 0, item) for k, (x, y) in enumerate(pairs)
             if not (x.rstrip().endswith(":") and len(x) < 40)    # "Lingua corsa :" / "Italiano :"
             and k not in SHIFTED.get(item, ())]
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

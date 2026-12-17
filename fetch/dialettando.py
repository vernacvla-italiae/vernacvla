"""Proverbs of Dialettando.com sent by its users, each with an Italian translation, from the copies of the
regional lists (regioni/pages/proverbi_dialetto.lasso, 10 proverbs a page) kept by the Wayback Machine:
the site has answered 404 since the autumn of 2026.

    python fetch/dialettando.py <data> [--download] [--list]

A proverb is "<font class=proverbi_hitlist_titolo>dialect</font> <font ..._titolo_2>Italian. Comment.
- Inviato da Name Town (PR) e-mail</font> <font ..._autore>Region</font>". The pair kept is the
dialect with as many sentences of the Italian as the dialect has, after "Letteralmente:" and the like;
the sender's name and e-mail are dropped, the town and province, when they can be read, become the group.
The region gives the code, the province refines it (Bergamo and Brescia eastern Lombard, Lecce and Brindisi
Salentino, Altamura altamurano, Trieste Venetian); Trentino-Alto Adige has no code and is left out.
--download queries the CDX index once (raw/cdx.txt.gz) and fetches the latest capture of every page into
raw/pages, one request started every 4.5 seconds (the limit of the Wayback Machine); pages already there are not fetched again.
--list prints the pages per region and the pairs per code.
"""
import collections, concurrent.futures, gzip, html, os, re, sys, threading, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "dialettando")
RAW = os.path.join(D, "raw")
P = os.path.join(RAW, "pages")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
CDX = ("http://web.archive.org/cdx/search/cdx?url=dialettando.com&matchType=domain"
       "&filter=original:.*proverbi_dialetto.*&filter=statuscode:200&fl=original,timestamp")

REGION = {"Abruzzo": "abr", "Basilicata": "luc", "Calabria": "cal", "Campania": "nap", "Canton Ticino": "lmo",
          "Corsica": "cos", "Emilia Romagna": "eml", "Friuli Venezia Giulia": "fur", "Lazio": "cit",
          "Liguria": "lij", "Lombardia": "lmo", "Marche": "cit", "Molise": "mol", "Piemonte": "pms",
          "Puglia": "apu", "Sardegna": "srd", "Sicilia": "scn", "Toscana": "cit", "Umbria": "cit",
          "Valle d'Aosta": "frp", "Veneto": "vec"}       # Trentino Alto Adige: no code
PROVINCE = {("Lombardia", "BG"): "lmo_east", ("Lombardia", "BS"): "lmo_east", ("Puglia", "LE"): "sal",
            ("Puglia", "BR"): "sal", ("Friuli Venezia Giulia", "TS"): "vec"}
TOWN = {"bergamo": "lmo_east", "brescia": "lmo_east", "lecce": "sal", "brindisi": "sal", "altamura": "alt",
        "trieste": "vec"}


def get(url):
    for attempt in range(6):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()
            if b"Temporarily Offline" not in data[:3000]:
                return data
        except (urllib.error.URLError, OSError) as e:
            if getattr(e, "code", None) == 404:
                return None
        time.sleep(60 * (attempt + 1))
    sys.exit("too many errors from the Wayback Machine, run again later")


def key(url):
    """(region, first record) of a list page, None if the url is not a regional list."""
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url.replace("&amp;", "&")).query)
    r = (q.get("regione") or [""])[0]
    if r == "Valle d":
        r = "Valle d'Aosta"
    s = (q.get("saltarec") or ["0"])[0]
    return (r, int(s)) if r in REGION and s.isdigit() else None


def download():
    os.makedirs(P, exist_ok=True)
    cdx = os.path.join(RAW, "cdx.txt.gz")
    if not os.path.exists(cdx):
        gzip.open(cdx, "wb").write(get(CDX))
    best = {}
    for l in gzip.open(cdx, "rt", encoding="utf-8"):
        url, ts = l.split()
        k = key(url.replace("%C2%AEione=", "&regione="))
        if k and (k not in best or ts > best[k][1]):
            best[k] = (url, ts)
    todo = [k for k in sorted(best) if not os.path.exists(page(k))]
    # the Wayback Machine takes seconds per page and refuses connections above about 15 requests a minute:
    # three requests run at once, one started every 4.5 seconds
    lock, last = threading.Lock(), [0.0]

    def one(k):
        with lock:
            time.sleep(max(0.0, last[0] + 4.5 - time.time()))
            last[0] = time.time()
        url, ts = best[k]
        data = get(f"http://web.archive.org/web/{ts}id_/{url}")
        gzip.open(page(k) + ".part", "wb").write(data or b"")
        os.replace(page(k) + ".part", page(k))
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for n, _ in enumerate(ex.map(one, todo)):
            if n % 100 == 0:
                print(n, "/", len(todo), file=sys.stderr, flush=True)


def page(k):
    return os.path.join(P, f"{k[0].replace(' ', '_').replace(chr(39), '')}_{k[1]:05d}.html.gz")


if "--download" in sys.argv:
    download()

ITEM = re.compile(r'class="proverbi_hitlist_titolo">(.*?)</font>.*?class="proverbi_hitlist_titolo_2">(.*?)</font>'
                  r'.*?class="articoli_hitlist_autore">(.*?)</font>', re.S)
SENT = re.compile(r"(?<=[.!?])\s+(?=[\"«'(]?[A-ZÀ-Ú])")
WORD = re.compile(r"[^\W\d_]+", re.U)
LEAD = re.compile(r"^(?:(?:letteralmente|lett\.?|ad litteram|in italiano|traduzione|trad\.?|significato"
                  r"|italiano|ita\.?)\s*:?\s*)+", re.I)


def plain(s):
    s = html.unescape(re.sub(r"<[^>]*>", " ", s))
    s = re.sub(r"[\x91\x92‘’`´]", "'", s).replace("�", "'")
    return " ".join(s.split())


def sender(it):
    """(Italian without the sender, town, province)."""
    m = re.search(r"\s*[-–]?\s*\(?Inviat[oa] da:?\s*(.*)$", it, re.I | re.S)
    if not m:
        return it, "", ""
    who = re.sub(r"\S+@\S+", "", m.group(1)).strip()
    pr = re.search(r"\(([A-Z]{2})\)", who)
    town = ""
    if pr:
        before = who[:pr.start()].split()
        town = before[-1] if before else ""
        if len(before) >= 2 and before[-2][:1].isupper() and before[-2].lower() in ("san", "santa", "santo", "castel",
                                                                                     "monte", "porto", "torre"):
            town = before[-2] + " " + town
    else:   # "Name Surname - Town", "Name Surname (Area)", "Name Surname da Town"
        t = (re.search(r"\s[-–]\s*([A-Z][\w' ]{2,30}?)\s*$", who) or re.search(r"\(([A-Z][\w' ]{2,30})\)\s*$", who)
             or re.search(r"\b(?:da|di)\s+([A-Z][a-zà-ù]+(?:\s+[A-Z][a-zà-ù]+)?)\s*$", who))
        town = t.group(1) if t else ""
    return it[:m.start()].strip(), town, pr.group(1) if pr else ""


def italian(dia, it):
    """As many sentences of the Italian as the dialect has, after a lead like "Letteralmente:"."""
    it = LEAD.sub("", it).strip()
    it = re.split(r"\s*(?:\(?significato|\(?senso|morale|spiegazione|commento|nota)\s*:", it, flags=re.I)[0]
    n = len(SENT.split(dia))
    return " ".join(SENT.split(it)[:n]).strip()


PAREN = re.compile(r"(?:^|(?<=\s))\([^()]*\)|\([^()]*\s[^()]*\)"
                   r"|\([A-ZÀ-Ú][^()]*\)(?=[\s.!?]*$)")      # a note, not a letter "dr(o)mi"
TAIL = re.compile(r"[\s,;:.]*[-–]?\s*\b(?:cio[eè]'?|ossia|ovvero|vale a dire|con riferimento|riferito|nel senso|id est)\b.*$"
                  r"|\s*[;:]\s*(?:si dice|si diceva|significa|vuol dire)\b.*$|\s*\([^)]*$", re.I)
EXPLAIN = re.compile(r"^(?:e'|è|é)\s+(?:un|una|uno|il|la|detto|riferito)\b|^(?:si dice|significa|vuol dire|riferito"
                     r"|detto|si usa|modo di dire|indica|allude|come dire|nel senso|in senso|si riferisce|proverbio)\b",
                     re.I)
FRENCH = {"est", "une", "il", "les", "pour", "dans", "avec", "sans", "sur", "nous", "toujours", "pluie", "faut", "jamais",
          "quand", "des", "soir", "rien", "sec", "beau", "aura", "chaque", "celle", "dont", "santé", "avril", "chaleur",
          "heure", "repas", "fromage", "épargné", "pleut"}   # none of them is Francoprovençal
GERMAN = {"der", "wer", "ist", "hat", "und", "nie", "noch", "am", "zu", "morgen", "abend"}


def tidy(s):
    s = PAREN.sub("", s)
    s = re.sub(r"\s+([,.;:!?])", r"\1", " ".join(s.split()))
    return s.strip(" -–:;,(")


def bad(code, dia, it):
    """A ref that explains rather than translates, or a dialect side that is French or German."""
    if EXPLAIN.search(it) or it.startswith(("...", "…")) or len(it.split()) > 2 * len(dia.split()) + 4:
        return True
    if it.startswith("Quando") and not re.match(r"[qckv]u?w?[aà]n|co\b|co'", dia.lower()):
        return True
    if code == "frp":
        w = re.findall(r"(?<!['’])\b[^\W\d_]+", dia.lower())
        if any(x in FRENCH or x in GERMAN for x in w):
            return True
    return False


def pairs():
    for name in sorted(os.listdir(P)):
        page = gzip.open(os.path.join(P, name)).read().decode("utf-8", "replace")
        if "�" in page:     # pages in Windows-1252: its curly quotes are the apostrophes of the dialect
            page = gzip.open(os.path.join(P, name)).read().decode("cp1252", "replace")
        for a, b, r in ITEM.findall(page):
            region = plain(r)
            if region not in REGION:
                continue
            dia = plain(a)
            it, town, pr = sender(plain(b))
            code = TOWN.get(town.lower()) or PROVINCE.get((region, pr)) or REGION[region]
            it = italian(dia, it)
            dia, it = tidy(dia), tidy(TAIL.sub("", re.sub(r"\s*\([^()]*\)\s*", " ", it)))
            if not dia or not it or bad(code, dia, it):
                continue
            if not dia or not it or len(WORD.findall(dia)) < 2 or dia.lower() == it.lower():
                continue
            if re.search(r"https?:|www\.", dia + it):
                continue
            group = f"{town} ({pr})" if town and pr else town or region
            yield code, dia, "it", it, "", 0, group


rows = list(pairs())
os.makedirs(D, exist_ok=True)
counts = write(D, rows)
if "--list" in sys.argv:
    c = collections.Counter(n.rsplit("_", 1)[0] for n in os.listdir(P))
    for r, n in sorted(c.items()):
        print(r, n)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

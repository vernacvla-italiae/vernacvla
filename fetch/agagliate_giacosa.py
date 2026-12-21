"""Three tales of Giuseppe Giacosa, Novelle e paesi valdostani (Torino, Casanova, 1886), in the Piedmontese of René
Agagliate on pms.wikisource ("Jacques Balma" = "Una strana guida", "La concorensa" = "La concorrenza", "Stòria 'd
Wilhelm Rhedy" = "Storia di Guglielmo Rhedy"), aligned with Giacosa's Italian (Project Gutenberg #36165). Each tale is
aligned paragraph by paragraph and then sentence by sentence (Gale and Church, fetch/_align.py); a bead is kept only if
its length cost is low, the two sides share enough character trigrams and the names of the tales (Wilhelm/Guglielmo,
Therese/Teresa, Giach/Giac, ...) occur alike on both sides.

    python fetch/agagliate_giacosa.py <data> [--download]

--download stores the rendered HTML of the three pages (one request a second) and the Gutenberg text in raw/,
gzipped. clean=0, group = giacosa-<tale>.
"""
import functools, gzip, html, json, re, sys, time, pathlib, unicodedata, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "piemontese" / "agagliate-giacosa"
GUTENBERG = "https://www.gutenberg.org/cache/epub/36165/pg36165.txt"
# tale -> (pms.wikisource page, heading of the Italian tale in the Gutenberg text)
TALES = {"balma": ("Giuseppe Giacosa/Jacques Balma", "UNA STRANA GUIDA"),
         "concorensa": ("Giuseppe Giacosa/La concorensa", "LA CONCORRENZA"),
         "rhedy": ("Giuseppe Giacosa/Stòria ’d Wilhelm Rhedy", "STORIA DI GUGLIELMO RHEDY")}
MIN_DICE, MAX_COST = 0.25, 6.0
# Piedmontese name -> Italian; a bead where one side has the name and the other does not is dropped
NAMES = {"wilhelm": "guglielmo", "therese": "teresa", "giach": "giac", "gin": "gin", "rhedy": "rhedy",
         "lysback": "lysbak", "gris": "gris", "balma": "balma", "òsto": "oste"}

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for t, (page, _) in TALES.items():
        f = D / "raw" / f"pms-{t}.html.gz"
        if not f.exists():
            q = urllib.parse.urlencode({"action": "parse", "page": page, "prop": "text", "format": "json", "formatversion": 2})
            req = urllib.request.Request("https://pms.wikisource.org/w/api.php?" + q, headers=UA)
            f.write_bytes(gzip.compress(json.loads(urllib.request.urlopen(req, timeout=120).read())["parse"]["text"].encode()))
            time.sleep(1.1)
    f = D / "raw" / "it-gutenberg36165.txt.gz"
    if not f.exists():
        f.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(GUTENBERG, headers=UA), timeout=120).read()))


def pms_paragraphs(t):
    s = gzip.decompress((D / "raw" / f"pms-{t}.html.gz").read_bytes()).decode()
    s = re.sub(r"<style.*?</style>|<table.*?</table>|<sup[^>]*class=\"reference\".*?</sup>|<ol class=\"references\".*?</ol>",
               "", s, flags=re.S)
    out = []
    for p in re.findall(r"<p[^>]*>(.*?)</p>", s, flags=re.S):
        x = " ".join(html.unescape(re.sub(r"<[^>]+>", "", p)).replace("\xa0", " ").split())
        if x and x != "Artorn":
            out.append(x)
    return out


def it_paragraphs(heading):
    s = gzip.decompress((D / "raw" / "it-gutenberg36165.txt.gz").read_bytes()).decode().replace("\r", "")
    s = s[re.search(r"\n +" + heading + r"\n", s).end():]
    s = s[:re.search(r"\n {10,}[A-ZÈ' ]{5,}\n", s).start()]               # next tale
    out = []
    for p in re.split(r"\n\s*\n", s):
        x = " ".join(p.replace("_", "").split()).replace("--", "—")
        if x and not re.fullmatch(r"[\W\d]*", x):
            out.append(x)
    return out


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def names_agree(x, y):
    a, b = set(re.findall(r"\w+", x.lower())), set(re.findall(r"\w+", y.lower()))
    return all((p in a) == (i in b) for p, i in NAMES.items())


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


rows = []
for t, (_, heading) in TALES.items():
    for x, y in align_text(pms_paragraphs(t), it_paragraphs(heading), max_cost=MAX_COST):
        if dice(x, y) >= MIN_DICE and names_agree(x, y) and 0.5 <= len(x) / len(y) <= 2:
            rows.append(("pms", x.strip(" —-"), "it", y.strip(" —-"), "", 0, f"giacosa-{t}"))
write(D, rows)

"""The bilingual site of the Associazione Espaci Occitan (Dronero, Val Maira), whose pages exist in Italian and in
Alpine Occitan (classical spelling); the two versions of a page are paired by their place in the site menu, which
is the same in both languages, then aligned paragraph by paragraph and sentence by sentence (Gale and Church). A pair
is kept only if the lengths agree and the two sides share enough word skeletons (first two consonants of each word),
since Occitan and Italian are close; lists of places and dates are mostly lost this way. oci_alp, clean=0,
group = page.

    python fetch/espaci_occitan.py <data> [--download]
"""
import gzip, html, json, re, sys, time, unicodedata, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
SITE = "https://www.espaci-occitan.org"
OUT = data_dir() / "comuni" / "espaci-occitan"
RAW = OUT / "raw" / "pages.json.gz"


def get(path):
    time.sleep(1.2)
    return urllib.request.urlopen(urllib.request.Request(SITE + path, headers=UA), timeout=60).read().decode("utf-8")


def menu(page):
    nav = page[page.find("<nav"):page.find("</nav>")]
    out = []
    for h in re.findall(r'href="(/[^"]*/)"', nav):
        if h not in out and h not in ("/", "/oc/"):
            out.append(h)
    return out


def download():
    it, oc = menu(get("/")), menu(get("/oc/"))
    if len(it) != len(oc):
        sys.exit(f"the two menus differ ({len(it)} and {len(oc)} pages): check the pairing")
    pages = [{"it": a, "oc": b, "it_html": get(a), "oc_html": get(b)} for a, b in zip(it, oc)]
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def paragraphs(page):
    page = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<nav.*?</nav>|<footer.*?</footer>", "", page)
    out = []
    for p in re.findall(r"(?s)<(?:p|h[1-6]|li)[^>]*>(.*?)</(?:p|h[1-6]|li)>", page):
        p = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", p)).replace("’", "'").split())
        if len(p) > 20 and not re.search(r"cookie|©|Tel\.|@|https?://", p, re.I):
            out.append(p)
    return out


def skeleton(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
    s = s.replace("lh", "l").replace("nh", "n").replace("ch", "c").replace("j", "g")
    out = set()
    for w in re.findall(r"[^\W\d_]{3,}", s):
        k = re.sub(r"[aeiouhy]", "", w)[:2]
        if len(k) == 2:
            out.add(k)
    return out


def sim(a, b):
    sa, sb = skeleton(a), skeleton(b)
    return len(sa & sb) / max(1, min(len(sa), len(sb))), min(len(sa), len(sb))


if "--download" in sys.argv:
    download()

rows = []
for p in json.loads(gzip.decompress(RAW.read_bytes())):
    pa, pb = paragraphs(p["oc_html"]), paragraphs(p["it_html"])
    if not pa or not pb:
        continue
    common = set(pa) & set(pb)                         # menus and boxes left in both versions
    pa, pb = [x for x in pa if x not in common], [x for x in pb if x not in common]
    group = p["it"].strip("/").split("/")[-1]
    for ga, gb, _ in gale_church(pa, pb):
        if not ga or not gb:
            continue
        sa = [s for x in ga for s in sentences(x)]
        sb = [s for x in gb for s in sentences(x)]
        for xa, xb, cost in gale_church(sa, sb):
            if not xa or not xb or cost > 6:
                continue
            a, b = " ".join(xa), " ".join(xb)
            s, n = sim(a, b)
            if n < 3 or s < 0.4 or not 0.7 <= len(b) / len(a) <= 1.45 or a == b:
                continue
            if "Espaci Occitan Associazione" in a or re.search(r"\| (?:fach|scritto) da", a + b):
                continue                                   # page titles, titles of articles left in Occitan
            words = a.split()
            if sum(w[:1].isupper() for w in words) > 0.6 * len(words):
                continue                                   # lists of place names
            rows.append(("oci_alp", a, "it", b, "", 0, group))
write(OUT, rows)

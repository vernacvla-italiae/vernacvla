"""Three recent Ligurian translations on lij.wikisource: F. Marion Crawford's tales "The Upper Berth" (1886; "A coccetta
de d'ato", 4 chapters) and "Man Overboard!" (1903; "Ommo in mâ!") in the Genoese of Rico Granæa, aligned with the
English (en.wikisource and Project Gutenberg #24584), and Leopardi's "L'infinito" in the Ligurian of La Spezia by
Pier Giorgio Cavallini ("L'enfenì"), aligned line by line with the Italian (it.wikisource). The tales are aligned
paragraph by paragraph and then sentence by sentence (Gale and Church, fetch/_align.py); a bead is kept only if its
length cost is low, both sides are questions or neither is, and the names of the tales occur alike on both sides.

    python fetch/crawford_leopardi_lij.py <data> [--download]

--download stores the rendered HTML of each page (one request a second) in raw/, gzipped. clean=0, group =
crawford-upper-berth, crawford-man-overboard, cavallini-infinito.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "ligure" / "crawford-leopardi"
# raw file -> (wiki, page) or URL
PAGES = {**{f"berth-lij-{c}": ("lij", f"A coccetta de d’ato 2026/{c}") for c in range(1, 5)},
         "berth-en": ("en", "The Upper Berth"),
         "overboard-lij": ("lij", "Ommo in mâ 2026"),
         "overboard-en": "https://www.gutenberg.org/cache/epub/24584/pg24584-images.html",
         "infinito-lij": ("lij", "L'enfenì"),
         "infinito-it": ("it", "Canti (Leopardi - Donati)/XII. L'infinito")}
MAX_COST = 3.0
CLOSE = " \u201d\u00bb\"'\u2019)."
# English name -> Genoese; a bead where one side has the name and the other does not is dropped
NAMES = {"brisbane": "brisbane", "robert": "robert", "kamtschatka": "kamtschatka", "jim": "jim", "jack": "jack",
         "ann": "ann", "captain": "cap"}


def fetch(src):
    if isinstance(src, str):
        return urllib.request.urlopen(urllib.request.Request(src, headers=UA), timeout=120).read().decode()
    q = urllib.parse.urlencode({"action": "parse", "page": src[1], "prop": "text", "format": "json", "formatversion": 2})
    req = urllib.request.Request(f"https://{src[0]}.wikisource.org/w/api.php?" + q, headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())["parse"]["text"]


if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for name, src in PAGES.items():
        f = D / "raw" / f"{name}.html.gz"
        if not f.exists():
            f.write_bytes(gzip.compress(fetch(src).encode()))
            time.sleep(1.1)


def read(name):
    return gzip.decompress((D / "raw" / f"{name}.html.gz").read_bytes()).decode()


def paragraphs(s):
    s = re.sub(r"<style.*?</style>|<table.*?</table>|<sup[^>]*class=\"reference\".*?</sup>|<ol class=\"references\".*?</ol>"
               r"|<span class=\"pagenum.*?</span>", "", s, flags=re.S)
    out = []
    for p in re.findall(r"<p[^>]*>(.*?)</p>", s, flags=re.S):
        t = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " ", p))).replace("\xa0", " ")
        t = " ".join(t.split())
        if re.match(r"Not+[ae] do traduttô", t):
            break                                          # the translator's notes close the chapter
        if not t or re.fullmatch(r"(?i)(cap(itolo)?|chapter)?\.?\s*[IVXL\d]+\.?|[\W\d]*", t):
            continue
        if out and t[0].islower() and not re.search(r"[.!?:;»”\"]$", out[-1]):
            out[-1] += " " + t                             # paragraph cut by a page break
        else:
            out.append(t)
    return out


def agree(x, y):
    if x.rstrip(CLOSE).endswith("?") != y.rstrip(CLOSE).endswith("?"):
        return False
    a, b = x.lower(), y.lower()
    return all((en in b) == (lij in a) for en, lij in NAMES.items())


def lines(s):
    s = re.sub(r"<style.*?</style>|<span class=\"(?:pagenum|numero|ws-noexport)[^\"]*\".*?</span>", "", s, flags=re.S)
    m = re.search(r"<div class=\"poem\">(.*?)</div>", s, flags=re.S)
    body = m.group(1) if m else s
    out = []
    for l in re.split(r"<br\s*/?>|\n", body):
        t = " ".join(html.unescape(re.sub(r"<[^>]+>", "", l)).replace("\xa0", " ").split())
        t = re.sub(r"^\d+\s+|\s+\d+$", "", t)
        if t and re.search(r"[a-zà-ù]", t):
            out.append(t)
    return out


rows = []
en = paragraphs(read("berth-en"))
en = en[next(i for i, p in enumerate(en) if p.startswith("Somebody asked for the cigars")):]   # skip the header notes
works = {"crawford-upper-berth": (sum((paragraphs(read(f"berth-lij-{c}")) for c in range(1, 5)), []), en),
         "crawford-man-overboard": (paragraphs(read("overboard-lij")), None)}
s = read("overboard-en")
s = s[s.index("<body"):]
s = s[s.index("Yes—I have heard"):s.index("THE NOVELS OF")]          # the publisher's list follows
works["crawford-man-overboard"] = (works["crawford-man-overboard"][0], paragraphs("<p>" + s))
for g, (a, b) in works.items():
    b = [p for p in b if not p.startswith(("The Upper Berth by", "MAN OVERBOARD"))]
    for x, y in align_text(a, b, max_cost=MAX_COST):
        if agree(x, y) and 0.5 <= len(x) / len(y) <= 2:
            rows.append(("lij", x.strip(" —-"), "en", y.strip(" —-"), "", 0, g))
a, b = lines(read("infinito-lij")), lines(read("infinito-it"))
a = a[a.index(next(l for l in a if l.startswith("Ho senpre"))):][:15]
b = b[b.index(next(l for l in b if l.startswith("Sempre caro"))):][:15]
if len(a) == len(b) == 15:
    for k in range(0, 15, 3):                              # three lines at a time; the poem is one sentence-chain
        rows.append(("lij", " ".join(a[k:k + 3]), "it", " ".join(b[k:k + 3]), "", 0, "cavallini-infinito"))
else:
    print("L'infinito: line counts", len(a), len(b), file=sys.stderr)
write(D, rows)

"""Three short Ligurian translations on lij.wikisource not taken by the other converters:

- canto I of the Inferno in Genoese by Claudio Malcapi ("A Divinn-a Commedia", Tassinari), aligned by tercet with
  Dante (it.wikisource, "Divina Commedia/Inferno/Canto I"), the closing line joined to the last tercet; used only if
  both sides have the 136 lines of the canto;
- the Passion of Mark (Mark 14:1-16:8) in the Ligurian of the Spezia area by Pier Giorgio Cavallini ("A passion do
  Signoe dal'Avangeo segondo Marco"), continuous prose without verse numbers;
- the Prodigal Son (Luke 15:11-32) in Genoese that Giuseppe Olivieri put before his Dizionario genovese-italiano
  (1851), continuous prose.

The two Gospel passages are aligned (Gale and Church, fetch/_align.py) with the verses of the same passage in the
Italian Riveduta 1927 (ebible.org, ita1927): Cavallini sentence by sentence, Olivieri, whose long periods go on in
lowercase after colons, clause by clause merged into chunks that end a sentence on both sides; a bead is kept only if
its length cost is low and the two sides share enough character trigrams (Ligurian and Italian are close, so a wrong
bead shares few). clean=0, group = malcapi-inferno-1, cavallini-marco, olivieri-luca.

    python fetch/lij_wikisource_varie.py <data> [--download]
"""
import functools, gzip, html, io, json, re, sys, time, pathlib, unicodedata, urllib.parse, urllib.request, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_chunks, gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "ligure" / "wikisource-varie"
RAW = D / "raw"
PAGES = {"malcapi": ("lij", "A Divinn-a Commedia"), "dante": ("it", "Divina Commedia/Inferno/Canto I"),
         "cavallini": ("lij", "A passion do Signoe dal'Avangeo segondo Marco"),
         "olivieri": ("lij", "A parabula du figgiu prodigu")}
# passage: (book, first chapter, first verse, last chapter, last verse)
PASSAGES = {"cavallini": ("MAR", 14, 1, 16, 8), "olivieri": ("LUK", 15, 11, 15, 32)}
MIN_DICE = 0.2


def get(wiki, title):
    q = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json", "formatversion": 2})
    time.sleep(1.1)
    req = urllib.request.Request(f"https://{wiki}.wikisource.org/w/api.php?" + q, headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())["parse"]["text"]


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for k, (wiki, title) in PAGES.items():
        (RAW / f"{k}.html.gz").write_bytes(gzip.compress(get(wiki, title).encode()))
    time.sleep(1)
    req = urllib.request.Request("https://ebible.org/Scriptures/ita1927_vpl.zip", headers=UA)
    z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(req, timeout=300).read()))
    name = next(n for n in z.namelist() if n.endswith("_vpl.txt"))
    keep = [l for l in z.read(name).decode("utf-8").splitlines() if l.startswith(("MAR 14:", "MAR 15:", "MAR 16:", "LUK 15:"))]
    (RAW / "ita1927_passages.txt").write_text("\n".join(keep) + "\n", encoding="utf-8")


def text_lines(k):
    s = gzip.decompress((RAW / f"{k}.html.gz").read_bytes()).decode()
    s = re.sub(r"<!--.*?-->|<style.*?</style>|<span[^>]*numeropagina.*?</span>|<span[^>]*pagenum.*?</span>|<sup.*?</sup>|<figure.*?</figure>"
               r"|<div[^>]*(?:quality|intestazione|headertemplate|ws-noexport)[^>]*>.*?</div>", "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>|</(p|div|dd|li|center)>", "\n", s)
    out = []
    for l in s.split("\n"):
        l = html.unescape(re.sub(r"<[^>]+>", "", l)).replace("\xa0", " ")
        l = " ".join(re.sub(r"\[p\.\s*[\dxvi]+\s*modifica\]|\[sic\]", "", l).split())
        if l:
            out.append(l)
    return out


def dante():
    L = text_lines("dante")
    start = next(i for i, l in enumerate(L) if l.startswith("Nel mezzo del cammin"))
    end = L.index("Altri progetti") if "Altri progetti" in L else len(L)
    return [re.sub(r"\s+\d+$", "", l) for l in L[start:end]]


def malcapi():
    L = text_lines("malcapi")
    start = next(i for i, l in enumerate(L) if l.startswith("A-o mëzo do cammin"))
    return [l for l in L[start:] if re.search(r"[^\W\d]", l) and not re.match(r"(?i)canto|↑|categor", l)][:136]


def prose(k):
    """The Ligurian passage as one string: the lines after the title, with words cut at line ends rejoined."""
    L = text_lines(k)
    if k == "olivieri":
        L = L[next(i for i, l in enumerate(L) if "Parabula du Figgiu" in l) + 1:]
    else:
        L = L[next(i for i, l in enumerate(L) if l == "A passion do Signoe") + 1:]
    L = [l for l in L if not re.match(r"↑|Categor|Estræto da|Questo testo", l)]
    t = " ".join(L)
    t = re.sub(r"\[p\.[^\]]*\]", " ", t)
    t = re.sub(r"\[([^\]]{1,3})\]", r"\1", t)          # apostrophes Olivieri left out, restored in brackets
    t = re.sub(r"(?<=\s)\](?=\w)", "", t)
    return " ".join(t.split())


def verses(k):
    book, c1, v1, c2, v2 = PASSAGES[k]
    out = []
    for l in (RAW / "ita1927_passages.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"(\w+) (\d+):(\d+) (.*)", l)
        if m and m[1] == book and (c1, v1) <= (int(m[2]), int(m[3])) <= (c2, v2):
            out.append(m[4].strip())
    return out


@functools.lru_cache(maxsize=None)
def tri(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = " ".join(re.sub(r"[^a-z ]", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).split())
    return {t[i:i + 3] for i in range(len(t) - 2)}


def dice(x, y):
    a, b = tri(x), tri(y)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


if "--download" in sys.argv:
    download()
rows = []
g, d = malcapi(), dante()
if len(g) == len(d) == 136:
    for i in range(0, 135, 3):
        j = i + 4 if i + 4 == 136 else i + 3
        rows.append(("lij", " ".join(g[i:j]), "it", " ".join(d[i:j]), "", 0, "malcapi-inferno-1"))
else:
    print(f"Malcapi: lij {len(g)} it {len(d)} lines, expected 136: skipped", file=sys.stderr)
for x, y in align_chunks(prose("olivieri"), " ".join(verses("olivieri")), max_len=250):
    if dice(x, y) >= MIN_DICE:          # Olivieri writes long periods with lowercase after ":", so clauses, not sentences
        rows.append(("lij", x, "it", y, "", 0, "olivieri-luca"))
for k in ["cavallini"]:
    sa = sentences(prose(k))
    sb = [s for v in verses(k) for s in sentences(v)]
    for xa, xb, cost in gale_church(sa, sb):
        if xa and xb and cost < 5:
            x, y = " ".join(xa), " ".join(xb)
            if dice(x, y) >= MIN_DICE and 0.5 <= len(x) / len(y) <= 2:
                rows.append(("lij", x, "it", y, "", 0, "cavallini-marco"))
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

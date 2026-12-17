"""Piedmontese verse translations of Italian classics on pms.wikisource, aligned with the Italian originals of
it.wikisource: the Divina Commedia of Luigi Riccardo Piovano (Inferno I-V, Purgatorio I, Paradiso I), poems of
Leopardi, Pascoli and Carducci translated by Rino Serra, and Leopardi's "La sera del dì di festa" translated by
Rino Costa. Originals public domain; translations and transcriptions CC BY-SA 4.0 (pms.wikisource, it.wikisource).

    python fetch/classici_pms_wikisource.py <data> [--download]

Both sides are cut into stanzas (tercets for Dante) and lines; the stanzas are aligned in order by a dynamic
programme on shared letter trigrams that may skip a stanza on either side (Piovano leaves out a few tercets,
marked with dots), and an aligned stanza pair is kept only when the stanzas before and after it are aligned with each other too
(the errors of these free translations cluster where one side skips a stanza); it is kept whole when both
have as many lines, otherwise cut into line chunks aligned the same way. Lines of dots, speaker names (Leopardi's dialogue) and the author's signature are
dropped. clean=0, group = pms page title. --download fetches the pms wikitext and the rendered Italian pages
into raw/pages.json.gz.
"""
import gzip, html, json, re, sys, time, unicodedata, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "piemontese" / "classici-wikisource"
RAW = D / "raw" / "pages.json.gz"
DC = "Luigi Riccardo Piovano/La Divin-a Comedia/"
WORKS = {  # pms.wikisource page: it.wikisource page
    DC + "Inferno/Canto01": "Divina Commedia/Inferno/Canto I",
    DC + "Inferno/Canto02": "Divina Commedia/Inferno/Canto II",
    DC + "Inferno/Canto03": "Divina Commedia/Inferno/Canto III",
    DC + "Inferno/Canto04": "Divina Commedia/Inferno/Canto IV",
    DC + "Inferno/Canto05": "Divina Commedia/Inferno/Canto V",
    DC + "Purgatorio/Canto01": "Divina Commedia/Purgatorio/Canto I",
    DC + "Paradiso/Canto01": "Divina Commedia/Paradiso/Canto I",
    "Rino Serra/L'anfinì": "Canti (Leopardi - Donati)/XII. L'infinito",
    "Rino Serra/Ël Saba dël vilagi": "Canti (Leopardi - Donati)/XXV. Il sabato del villaggio",
    "Rino Serra/Frament": "Canti (Leopardi - Donati)/XXXVII",
    "Rino Costa/La sèira dël dì 'd festa": "Canti (Leopardi - Donati)/XIII. La sera del dì di festa",
    "Rino Serra/Des d'Agost": "Myricae/Elegie/X Agosto",
    "Rino Serra/La cavala giajolà": "Canti di Castelvecchio/Canti di Castelvecchio/La cavalla storna",
    "Rino Serra/La mìa sèiea": "Canti di Castelvecchio/Canti di Castelvecchio/La mia sera",
    "Rino Serra/L'aquilon": "Primi poemetti/L'aquilone",
    "Rino Serra/San Martin": "Rime nuove/Libro III/San Martino",
    "Rino Serra/Pior vej": "Rime nuove/Libro III/Pianto antico",
    "Rino Serra/Piemont": "Rime e ritmi/Piemonte",
}


def api(site, **q):
    time.sleep(1)
    url = f"https://{site}.wikisource.org/w/api.php?" + urllib.parse.urlencode({**q, "format": "json", "formatversion": 2})
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120))


def download():
    got = {"pms": {}, "it": {}}
    for pms, it in WORKS.items():
        p = api("pms", action="query", prop="revisions", rvprop="content", rvslots="main", titles=pms)["query"]["pages"][0]
        got["pms"][pms] = p["revisions"][0]["slots"]["main"]["content"]
        got["it"][it] = api("it", action="parse", page=it, prop="text", redirects=1)["parse"]["text"]
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(got, ensure_ascii=False).encode("utf-8")))


SKIP = re.compile(r"^(?:[.\s…]+|[A-ZÀ-Ý' ]{3,}|G\.\s?\w+\.?|Giosue Carducci.*|\*.*|\d+)$")


def stanzas_pms(wt):
    m = re.search(r"(?s)<poem>(.*?)</poem>", wt)
    body = m.group(1) if m else ""
    body = re.sub(r"'{2,}", "", re.sub(r"<[^>]+>|\{\{[^}]*\}\}", "", body))
    out = []
    for st in re.split(r"\n\s*\n", body):
        ls = [" ".join(l.split()) for l in st.split("\n")]
        ls = [l for l in ls if l and not SKIP.match(l)]
        if ls:
            out.append(ls)
    return out


def stanzas_it(h):
    h = re.sub(r"(?s)<span[^>]*(?:numeropagina|pagenum|ws-pagenum|numeroriga)[^>]*>.*?</span>", "", h)
    h = re.sub(r"(?s)<sup.*?</sup>|<style.*?</style>|<div class=\"mw-references-wrap.*", "", h)
    blocks = re.findall(r"(?s)<div class=\"poem\">(.*?)</div>", h) or [h]
    out = []
    for b in blocks:
        b = re.sub(r"<br\s*/?>[ \t]*\n?", "\n", b)
        b = re.sub(r"</p>", "\n\n", b)
        t = html.unescape(re.sub(r"<[^>]+>", "", b)).replace("\xa0", " ")
        for st in re.split(r"\n\s*\n", t):
            ls = [re.sub(r"\s*\d+$", "", " ".join(l.split())) for l in st.split("\n")]
            ls = [l for l in ls if l and not SKIP.match(l)]
            if ls:
                out.append(ls)
    return out


def grams(s):
    s = " " + re.sub(r"[^a-z ]", "", unicodedata.normalize("NFD", s.lower())) + " "
    return {s[k:k + 3] for k in range(len(s) - 2)}


def sim(a, b):
    ga, gb = grams(a), grams(b)
    return 2 * len(ga & gb) / (len(ga) + len(gb) or 1)


def align(xs, ys, key=lambda x: x, pen=0.25):
    """Monotone alignment of two lists maximising the sum of (similarity - pen) over linked items."""
    n, m = len(xs), len(ys)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    for a in range(n + 1):
        for b in range(m + 1):
            if a == b == 0:
                continue
            best = (-1e9, None)
            if a and b:
                best = max(best, (S[a - 1][b - 1] + sim(key(xs[a - 1]), key(ys[b - 1])) - pen, "d"))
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


def steady(links, xs, ys):
    """Keep a stanza link only when the links before and after it are its next neighbours on both sides: the
    errors of a free translation cluster where one side skips a stanza."""
    ix = [(next(k for k, x in enumerate(xs) if x is a), next(k for k, y in enumerate(ys) if y is b)) for a, b in links]
    keep = []
    for k, (i, j) in enumerate(ix):
        before = k == 0 and i == j == 0 or k > 0 and ix[k - 1] == (i - 1, j - 1)
        after = k == len(ix) - 1 and i == len(xs) - 1 and j == len(ys) - 1 or k < len(ix) - 1 and ix[k + 1] == (i + 1, j + 1)
        if before and after:
            keep.append(links[k])
    return keep


def chunks(pairs, size=4):
    """Join consecutive linked lines into chunks of at most `size` lines that end at a punctuation mark."""
    xa, xb = [], []
    for a, b in pairs:
        xa.append(a)
        xb.append(b)
        if len(xa) >= size or re.search(r"[.!?;:]['»”\"]?$", a) and re.search(r"[.!?;:]['»”\"]?$", b):
            yield " ".join(xa), " ".join(xb)
            xa, xb = [], []
    if xa:
        yield " ".join(xa), " ".join(xb)


def main():
    if "--download" in sys.argv:
        download()
    raw = json.loads(gzip.decompress(RAW.read_bytes()))
    rows = []
    for pms, it in WORKS.items():
        sp, si = stanzas_pms(raw["pms"][pms]), stanzas_it(raw["it"][it])
        if len(sp) <= 2 or len(si) <= 2:                   # poems printed as one block: align lines
            sp, si = [[l for s in sp for l in s]], [[l for s in si for l in s]]
            links = [(sp[0], si[0])]
        else:
            links = steady(align(sp, si, key=" ".join, pen=0.2), sp, si)
        for a, b in links:
            if len(a) == len(b) and len(a) <= 4:
                rows.append(("pms", " ".join(a), "it", " ".join(b), "", 0, pms))
                continue
            lp = [(x, y) for x, y in align(a, b, pen=0.25) if sim(x, y) >= 0.25]
            rows += [("pms", x, "it", y, "", 0, pms) for x, y in chunks(lp)]
    write(D, rows)


if __name__ == "__main__":
    main()

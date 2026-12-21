"""Part 1 of "Ël Camin dij Pelerin" ("La Stra dël Pelerin"), the Piedmontese translation of John Bunyan's The
Pilgrim's Progress by Paolo Castellina (Pàul Castlin-a, 2023) on pms.wikisource, 27 chapters, aligned with Bunyan's
English (Project Gutenberg #131, Part One). The English has no chapters, so the whole part is aligned sentence by
sentence in one pass (Gale and Church, fetch/_align.py, in a band around the diagonal); a bead is kept only if its
length cost is low (very low where the paired paragraphs do not have as many sentences), both sides are questions or neither is, and the names of the allegory (Christian/Cristian, Evangelist/Evangelista, Faithful, Hopeful,
...) occur alike on both sides. The Bible verses the translator adds in footnotes and Bunyan's bracketed references
are dropped; the verse Apology and the Conclusion are left out.

    python fetch/castellina_pelerin.py <data> [--download]

--download stores the rendered HTML of each chapter (one request a second) and the Gutenberg HTML in raw/, gzipped.
clean=0, group = pelerin-<chapter of the Piedmontese>.
"""
import gzip, html, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import BEADS, LOOSE, _cost, gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "piemontese" / "castellina-pelerin"
BASE = "Document dla fej cristian-a/La Stra dël Pelerin/"
CHAPTERS = [" 1 La përzon", "2 La necessità dë scapess-ne", " 3 Ël Mojiss dël Dëscorament",
            "Evangelista a treuva Cristian sota ‘l Mont Sinai e a lo varda sever",
            "Cristian a la cros e ij tre Splendrient"] + [f"Capìtol {i}" for i in range(6, 28)]
GUTENBERG = "https://www.gutenberg.org/cache/epub/131/pg131-images.html"
CLOSE = " \u201d\u00bb\"'\u2019)."
MAX_COST, LOW_COST, PAR_COST, BAND = 3.0, 1.5, 6.0, 300
# English name -> Piedmontese stem; a bead where one side has the name and the other does not is dropped
NAMES = {"christian": "cristian", "evangelist": "evangelista", "faithful": "fedel", "hopeful": "speran",
         "apollyon": "apol", "interpreter": "interpret", "pliable": "", "obstinate": "", "despair": ""}

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for k, c in enumerate(CHAPTERS, 1):
        f = D / "raw" / f"pms-{k:02d}.html.gz"
        if f.exists():
            continue
        q = urllib.parse.urlencode({"action": "parse", "page": BASE + c, "prop": "text", "format": "json", "formatversion": 2})
        req = urllib.request.Request("https://pms.wikisource.org/w/api.php?" + q, headers=UA)
        f.write_bytes(gzip.compress(json.loads(urllib.request.urlopen(req, timeout=120).read())["parse"]["text"].encode()))
        time.sleep(1.1)
    f = D / "raw" / "en-gutenberg131.html.gz"
    if not f.exists():
        f.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(GUTENBERG, headers=UA), timeout=120).read()))


def paragraphs(s):
    s = re.sub(r"<style.*?</style>|<table.*?</table>|<sup[^>]*class=\"reference\".*?</sup>|<ol class=\"references\".*?</ol>",
               "", s, flags=re.S)
    out = []
    for p in re.findall(r"<p[^>]*>(.*?)</p>", s, flags=re.S):
        t = html.unescape(re.sub(r"<br\s*/?>", " ", p))
        t = re.sub(r"<[^>]+>", "", t).replace("\xa0", " ")
        t = re.sub(r"\{\d+\}|\[[^\]]*\d+:\d+[^\]]*\]", " ", t)       # Gutenberg page marks and Bible references
        t = " ".join(t.split())
        if t and t not in ("Artorn", "Prima pàgina"):
            out.append(t)
    return out


def english():
    s = gzip.decompress((D / "raw" / "en-gutenberg131.html.gz").read_bytes()).decode()
    s = s[s.index("As I walked through the wilderness"):]
    s = s[:s.index("{404} The Conclusion")]
    return paragraphs("<p>" + s)


def piedmontese():
    out = []
    for k in range(1, len(CHAPTERS) + 1):
        ps = paragraphs(gzip.decompress((D / "raw" / f"pms-{k:02d}.html.gz").read_bytes()).decode())
        if k == len(CHAPTERS):                                 # the Conclusion in verse follows the dream
            ps = ps[:next((i + 1 for i, p in enumerate(ps) if "seugn" in p and "dësvij" in p), len(ps))]
        out += [(k, p) for p in ps]
    return out


def banded(a, b, beads):
    """Gale and Church over a and b, cells only within BAND of the diagonal."""
    la, lb = [len(x) for x in a], [len(x) for x in b]
    c = sum(lb) / sum(la)
    n, m = len(a), len(b)
    D_, B_ = {(0, 0): 0.0}, {}
    for i in range(n + 1):
        mid = i * m / n
        for j in range(max(0, int(mid - BAND)), min(m, int(mid + BAND)) + 1):
            if i == j == 0:
                continue
            best = None
            for (di, dj) in beads:
                p = D_.get((i - di, j - dj))
                if p is not None:
                    v = p + _cost(sum(la[i - di:i]), sum(lb[j - dj:j]), c, (di, dj), beads)
                    if best is None or v < best[0]:
                        best = (v, (di, dj))
            if best:
                D_[i, j], B_[i, j] = best
    out, i, j = [], n, m
    while i or j:
        di, dj = B_[i, j]
        out.append((i - di, i, j - dj, j, D_[i, j] - D_[i - di, j - dj]))
        i, j = i - di, j - dj
    return out[::-1]


def names_agree(x, y):
    if x.rstrip(CLOSE).endswith("?") != y.rstrip(CLOSE).endswith("?"):
        return False                                       # a question against a statement
    x, y = x.lower(), y.lower()
    return all((en in y) == (pm in x) for en, pm in NAMES.items() if pm)


pms, en = piedmontese(), english()
rows = []
for i0, i1, j0, j1, pcost in banded([x for _, x in pms], en, LOOSE):
    if i1 == i0 or j1 == j0 or pcost > PAR_COST:
        continue
    sa = [s for _, p in pms[i0:i1] for s in sentences(p)]
    sb = [s for p in en[j0:j1] for s in sentences(p)]
    for xa, xb, cost in gale_church(sa, sb):
        if not xa or not xb or cost > (MAX_COST if len(sa) == len(sb) else LOW_COST):
            continue
        x, y = " ".join(xa), " ".join(xb)
        if names_agree(x, y) and 0.5 <= len(x) / len(y) <= 2:
            rows.append(("pms", x.strip(" —-"), "en", y.strip(" —-"), "", 0, f"pelerin-{pms[i0][0]}"))
write(D, rows)

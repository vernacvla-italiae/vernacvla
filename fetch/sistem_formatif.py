"""Parallel parts of L ladin tl sistem formatif / Das Ladinische im Bildungssystem / Il ladino nel sistema formativo,
ed. Theodor Rifesser and Paul Videsott (Bozen-Bolzano University Press, 2011, Scripta Ladina Brixinensia 1; CC BY-SA
4.0), from the OCR of the OAPEN copy on the Internet Archive.

    python fetch/sistem_formatif.py <data> [--download]

Most of the book is in one language per article; two parts are parallel and are taken:
(i) the presentation of the series (Paul Videsott, Val Badia Ladin, lld) and the foreword (Rifesser and Videsott,
Gherdëina, lld_gherd), each printed in Ladin, German and Italian one after the other and closed by the authors'
signature; the Ladin is aligned with the Italian (pivot it) and with the German (pivot de) sentence by sentence by
length (Gale and Church), and only low-cost beads are kept;
(ii) the numbered examples of the presentation of "Sprachen im Vergleich" (Heidi Siller-Runggaldier), each given in
German (D), Gherdëina (G), Val Badia (B) and Italian (I); G and B are paired with I and with D sentence by sentence,
and a block whose four parts do not have the same number of sentences is left out.
The OCR has a few misread letters ("Itilàdit" for "I ti l à dit"): clean=0, group = part.
"""
import gzip, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

ID = "oapen-20.500.12657-31074"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
D = data_dir() / "ladino" / "sistem-formatif"
RAW = D / "raw" / "639793_djvu.txt.gz"
MAX_COST = 5.0

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read()
    files = json.loads(get(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    time.sleep(1)
    RAW.write_bytes(gzip.compress(get(f"https://archive.org/download/{ID}/{name}")))

L = [s.strip() for s in gzip.decompress(RAW.read_bytes()).decode("utf-8").splitlines() if s.strip()]


def join(lines):
    t = ""
    for s in lines:
        t = t[:-1] + s if re.search(r"\w-$", t) else (t + " " + s).strip()
    return re.sub(r"(?<=\s)[|1](?=\s[a-zà-ÿ])", "l", t)        # "1 ladin", "| prof." -> "l"


rows = []

# (i) presentation and foreword: the six blocks before the third signature "Theodor Rifesser, Paul Videsott"
SIG = re.compile(r"^(?:Paul Videsott|Theodor Rifesser, Paul Videsott)$")
start = next(i for i, s in enumerate(L) if s.startswith("Paul Videsott") and i > 50) + 1  # after the table of contents
sigs = [i for i in range(start, len(L)) if SIG.match(L[i])][:6]
HEAD = re.compile(r"^(?:Prejentazion dla seria|Vorstellung der Reihe|Presentazione della collana|Paroles d.ntfora|"
                  r"Vorwort|Prefazione|\d+)$")
blocks, prev = [], None
for k, i in enumerate(sigs):
    lo = L.index("Prejentazion dla seria") if k == 0 else prev + 1
    blocks.append(join(s for s in L[lo:i] if not HEAD.match(s)))
    prev = i
for (lld, de, it), lang, group in ((blocks[0:3], "lld", "presentazion"), (blocks[3:6], "lld_gherd", "paroles-dantfora")):
    for piv, other in (("it", it), ("de", de)):
        for xs, ys, cost in gale_church(sentences(lld), sentences(other)):
            if xs and ys and cost <= MAX_COST:
                rows.append((lang, " ".join(xs), piv, " ".join(ys), "", 0, group))

# (ii) the D / G / B / I examples: "(n) D ..." opens a block, each label its part; the Italian part ends at the first
# line that ends a sentence (German prose follows)
SKIP = re.compile(r"^(?:\d+|Heidi Siller-Runggaldier|Prejentazion dl segondo volum.*)$")
blocks, cur, lab = [], None, None
for s in L:
    m = re.match(r"^\((\d+)\) D!? (.*)", s)
    if m:
        cur, lab = {"n": m.group(1), "D": [m.group(2)]}, "D"
        blocks.append(cur)
        continue
    if cur is None or lab is None or SKIP.match(s):
        continue
    m = re.match(r"^([GBI]) (.*)", s)
    if m and m.group(1) not in cur:
        lab = m.group(1)
        cur[lab] = [m.group(2)]
    else:
        cur[lab].append(s)
    if lab == "I" and re.search(r"[.?!]$", cur["I"][-1]):
        lab = None
for blk in blocks:
    if not all(k in blk for k in "DGBI"):
        continue
    sent = {k: sentences(join(blk[k])) for k in "DGBI"}
    if len({len(v) for v in sent.values()}) != 1:      # a part lost a sentence or wraps into prose: left out
        continue
    for g, lang in (("G", "lld_gherd"), ("B", "lld")):
        for piv, lp in (("it", "I"), ("de", "D")):
            for x, y in zip(sent[g], sent[lp]):
                rows.append((lang, x, piv, y, "", 0, f"sprachen-im-vergleich-{blk['n']}"))
write(D, rows)

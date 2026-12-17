"""The bilingual dictionary of the Apertium language pair Ladin (Val Badia) - Italian of Samuel Frontull
(github.com/schtailmuel/apertium-lld-ita, 2022, GPL-3.0): about 38,800 entries, lemmas and multiword units.

    python fetch/apertium_lld_ita.py <data> [--download]

--download fetches apertium-lld-ita.lld-ita.dix (one request) into raw/, gzipped. Each <e> gives the Ladin side
<l> and the Italian side <r>, with <b/> read as a space and the tags <s n="..."/> dropped; the first tag of the
Ladin side gives the group (poli, poliit and wordgram are the multiword units, n/adj/vblex/adv... the lemmas, so
a verb is in the infinitive and a noun in the singular). Acronyms, brands, proper names of persons (np without
the tag top, np_glossar, cog, ant) and the dates (data, 458 entries of the form "ai 3 de messé" / "il 3 luglio")
are left out; entries whose two sides are the same are dropped by the writer. clean=0.
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://raw.githubusercontent.com/schtailmuel/apertium-lld-ita/master/apertium-lld-ita.lld-ita.dix"
D = data_dir() / "ladino" / "apertium-lld-ita"
RAW = D / "raw" / "apertium-lld-ita.lld-ita.dix.gz"
SKIP = {"acronyms", "brands", "np_glossar", "cog", "ant", "data"}

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    time.sleep(1)
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=300).read()))

E = re.compile(r"<e\b[^>]*>\s*<p>\s*<l>(.*?)</l>\s*<r>(.*?)</r>\s*</p>\s*</e>", re.S)
TAG = re.compile(r'<s n="([^"]+)"\s*/>')


def side(x):
    tags = TAG.findall(x)
    x = TAG.sub("", x).replace("<b/>", " ")
    x = re.sub(r"<[^>]+>", "", x)
    return " ".join(html.unescape(x).split()), tags


rows = []
for l, r in E.findall(gzip.open(RAW, "rt", encoding="utf-8").read()):
    (t, tl), (u, _) = side(l), side(r)
    if not tl or SKIP & set(tl) or tl[0] == "np" and "top" not in tl or t == "lemaladin":   # a placeholder entry
        continue
    rows.append(("lld", t, "it", u, "", 0, tl[0]))
D.mkdir(parents=True, exist_ok=True)
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", D / "pairs.tsv")

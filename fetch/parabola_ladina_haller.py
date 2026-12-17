"""Haller's six Ladin versions of the Prodigal Son (Luke 15:11-32, 1832) in their original spelling, and the Fodom
version of Marghi Deberto (1841), as transcribed on wikisource.org (the multilingual Wikisource), aligned with the
Italian Diodati 1885 and the English KJV (ebible.org ita1885, eng-kjv, read from veneto/bonaparte-matteo/raw).

    python fetch/parabola_ladina_haller.py <data> [--download]

ladino/parabola-ladina takes the same Haller versions from it.wikisource in a modernised spelling, split into
sentences and aligned by shared trigrams, which keeps few of them; here the pages of wikisource.org in the spelling
of 1832 ("grafia originale") are used, where each line is one verse or, at times, two or three verses run together.
Lines are aligned with the 22 verses by length (Gale and Church, beads 1-1, 1-2, 2-1 and 2-2; a line holding three
verses is left out), and a bead is kept only if its cost is at most MAX_COST. The Fodom version
of Deberto is free prose in a few paragraphs, and aligned sentence by sentence about half of its beads were shifted
by a verse, so it is downloaded but left out (SKIP). The KJV paragraph mark and stray BOMs are removed.
clean=0, group = version.
"""
import gzip, json, re, sys, time, zipfile, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {  # wikisource.org page: (lang, group)
    "Parabola del Figliol Prodigo BAD": ("lld", "haller-badiot-1832"),
    "Parabola del Figliol Prodigo MAR": ("lld", "haller-mareo-1832"),
    "Parabola del Figliol Prodigo GRD": ("lld_gherd", "haller-gherdeina-1832"),
    "Parabola del Figliol Prodigo BRA": ("lld_fassan", "haller-brach-1832"),
    "Parabola del Figliol Prodigo CAZ": ("lld_fassan", "haller-cazet-1832"),
    "Parabola del Figliol Prodigo FOD": ("lld_misc", "deberto-fodom-1841"),
}
d = data_dir()
D = d / "ladino" / "parabola-ladina-haller"
BIB = d / "veneto" / "bonaparte-matteo" / "raw"
MAX_COST = 6.0
SKIP = {"deberto-fodom-1841"}                       # free prose, misaligned by a verse in about half its beads

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(PAGES):
        q = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                    "titles": t, "format": "json", "formatversion": 2})
        req = urllib.request.Request("https://wikisource.org/w/api.php?" + q, headers=UA)
        page = json.loads(urllib.request.urlopen(req, timeout=120).read())["query"]["pages"][0]
        (D / "raw" / f"{i}.wiki.gz").write_bytes(gzip.compress(page["revisions"][0]["slots"]["main"]["content"].encode()))
        time.sleep(1)


def luke(v):
    out = []
    for line in zipfile.ZipFile(BIB / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"LUK 15:(\d+) (.*)", line)
        if m and 11 <= int(m[1]) <= 32:
            out.append(m[2].replace("[", "").replace("]", "").lstrip("¶ ").strip())
    return out


def lines(wiki):
    t = re.sub(r"\{\{header.*?\}\}", "", wiki, flags=re.S)
    t = re.sub(r"\[\[Category:[^\]]*\]\]|<[^>]+>|'''?", "", t)
    out = []
    for s in t.split("\n"):
        s = " ".join(s.replace("\ufeff", "").split()).strip(" :")
        if len(s) < 15 or re.match(r"(?i)(la )?parabola|ladini", s):
            continue
        out.append(s)
    return out


it, en = luke("ita1885"), luke("eng-kjv")
BEADS = {(1, 1): 0.89, (1, 0): 0.005, (0, 1): 0.005, (2, 1): 0.0445, (1, 2): 0.0445, (2, 2): 0.011}
rows = []
for i, (title, (lang, group)) in enumerate(PAGES.items()):
    if group in SKIP:
        continue
    ls = lines(gzip.decompress((D / "raw" / f"{i}.wiki.gz").read_bytes()).decode())
    if len(ls) < 12:                                  # prose in paragraphs: sentences
        ls = [s for p in ls for s in sentences(p)]
    for xs, js, cost in gale_church(ls, it, BEADS):
        if not xs or not js or cost > MAX_COST:
            continue
        idx = [it.index(j) for j in js]
        rows.append((lang, " ".join(xs), "it", " ".join(js), "", 0, group))
        rows.append((lang, " ".join(xs), "en", " ".join(en[k] for k in idx), "", 0, group))
write(D, rows)

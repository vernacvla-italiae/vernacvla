"""Tommaso Grossi, La fuggitiva (Milanese, 1816) with the author's own Italian version (1817), from the
edition of 1844 transcribed on it.wikisource (Indice:GrossiLaFuggitiva.pdf, CC BY-SA 3.0).

    python fetch/grossi_fuggitiva.py <data> [--download]

Both versions are in ottava rima and Grossi translated octave by octave, but the Italian has two
octaves more (61 against 59): the 38th ("Sorgea la luce poi nunzia d'affanno") and the 53rd ("Le
vesti e i crin mi straccio"), checked by reading, are left unpaired, and every other octave is paired
with the octave of the same place. The pairing is used only if the counts are still 59 and 61.
--download fetches the wikitext of the pages (one API request) into raw/pages.json.gz.
"""
import gzip, json, os, re, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write  # noqa: E402

UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "lombardo", "grossi-fuggitiva")
RAW = os.path.join(D, "raw", "pages.json.gz")
MIL, ITA = range(11, 33), range(33, 59)          # djvu pages of the two versions

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    titles = "|".join(f"Pagina:GrossiLaFuggitiva.pdf/{i}" for i in range(11, 59))
    url = ("https://it.wikisource.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main"
           "&format=json&formatversion=2&titles=" + urllib.parse.quote(titles))
    data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()
    with gzip.open(RAW, "wb") as f:
        f.write(data)

pages = {int(p["title"].rsplit("/", 1)[1]): p["revisions"][0]["slots"]["main"]["content"]
         for p in json.load(gzip.open(RAW))["query"]["pages"] if "revisions" in p}


def octaves(rng):
    text = "\n".join(pages.get(i, "") for i in rng)
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S)
    text = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^>]*/>", "", text, flags=re.S)
    lines = []
    for block in re.findall(r"<poem>(.*?)</poem>", text, flags=re.S):
        block = re.sub(r"\{\{larger\|'''(\w)'''\}\}", r"\1", block)
        block = re.sub(r"\{\{[^{}]*\}\}|'''|''", "", block)
        lines += [l.strip() for l in block.split("\n") if l.strip()]
    lines = [l.replace("’", "'") for l in lines]
    return [" ".join(lines[i:i + 8]) for i in range(0, len(lines), 8)], len(lines)


mil, nm = octaves(MIL)
ita, ni = octaves(ITA)
print(len(mil), nm, len(ita), ni, file=sys.stderr)
rows = []
if (len(mil), len(ita)) == (59, 61) and nm % 8 == 0 and ni % 8 == 0:
    off = lambda k: 0 if k < 37 else 1 if k <= 50 else 2  # noqa: E731
    rows = [("lmo", m, "it", ita[k + off(k)], "", 0, f"fuggitiva-{k + 1:03d}") for k, m in enumerate(mil)]
write(D, rows)
print(len(rows), "pairs", file=sys.stderr)

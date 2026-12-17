"""The Prodigal Son (Luke 15:11-32) "narrata in plebeo veneto-visentin" in Giovanni Da Schio, Saggio del dialetto
vicentino (Padova, Sicca, 1855), from the transcription on vec.wikisource (pages 11-12 of the scan), aligned verse
by verse with the Italian Diodati 1885 and the English KJV (ebible.org ita1885, eng-kjv, read from
veneto/bonaparte-matteo/raw).

    python fetch/daschio_prodigo.py <data> [--download]

The verses are numbered 11-32 in the book. The Vicentino is a free retelling ("Presto da lì a lì el sa magnà
tutto"), so no pair is clean; the corrections of the errata ({{Ec|wrong|right|...}}) are applied.
"""
import gzip, re, sys, time, zipfile, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
d = data_dir()
D = d / "veneto" / "daschio-figliol-prodigo"
BIB = d / "veneto" / "bonaparte-matteo" / "raw"
PAGES = (11, 12)

if "--download" in sys.argv:
    (D / "raw").mkdir(parents=True, exist_ok=True)
    for p in PAGES:
        t = urllib.parse.quote(f"Pagina:Saggio_del_dialetto_vicentino.djvu/{p}")
        req = urllib.request.Request(f"https://vec.wikisource.org/w/index.php?title={t}&action=raw", headers=UA)
        (D / "raw" / f"page{p}.wiki.gz").write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=60).read()))
        time.sleep(1)


def luke(v):
    out = {}
    for line in zipfile.ZipFile(BIB / f"{v}_vpl.zip").read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
        m = re.match(r"LUK 15:(\d+) (.*)", line)
        if m and 11 <= int(m[1]) <= 32:
            out[int(m[1])] = m[2].replace("[", "").replace("]", "").strip()
    return out


text = "\n".join(gzip.decompress((D / "raw" / f"page{p}.wiki.gz").read_bytes()).decode() for p in PAGES)
text = re.sub(r"<noinclude>.*?</noinclude>", " ", text, flags=re.S)
text = re.sub(r"\{\{(?:[Ee]rrata|Ec)\|[^|{}]*\|([^|{}]*)(?:\|[^{}]*)?\}\}", r"\1", text)
text = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|'''?|[«»]", " ", text)
verses = {int(n): " ".join(v.split()) for n, v in re.findall(r"(?:^|\s)(\d\d)\.\s+(.*?)(?=\s\d\d\.\s|\Z)", text, re.S)}
it, en = luke("ita1885"), luke("eng-kjv")
rows = []
for n in range(11, 33):
    if n in verses:
        rows.append(("vec", verses[n], "it", it[n], "", 0, "da-schio-1855"))
        rows.append(("vec", verses[n], "en", en[n], "", 0, "da-schio-1855"))
write(D, rows)

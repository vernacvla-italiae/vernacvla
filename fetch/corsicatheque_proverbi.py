"""Corsican proverbs with their French translation from the six pages "35 proverbes corses (1)" to "(6)" of
Corsicathèque (www.corsicatheque.com, Langue corse / Proverbes corses), where each proverb is printed in quotes and
followed on the next line by its French rendering ("A donna faci l'omu" / "C'est la femme qui fait l'homme").
The page HTML is kept gzipped in raw/. lang cos, pivot fr, clean=0 (the renderings are free at times), group = page.

    python fetch/corsicatheque_proverbi.py <data> [--download]
"""
import gzip, html, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.corsicatheque.com/Langue-corse/Proverbes-corses/35-proverbes-corses-{}"
OUT = data_dir() / "corso" / "corsicatheque-proverbi"
RAW = OUT / "raw"
PAGES = range(1, 7)


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for n in PAGES:
        f = RAW / f"page{n}.html.gz"
        if not f.exists():
            time.sleep(1.1)
            f.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(URL.format(n), headers=UA),
                                                               timeout=120).read()))


def lines(page):
    s = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", page)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ").replace("’", "'")
    return [" ".join(l.split()) for l in s.split("\n") if l.strip()]


def rows():
    for n in PAGES:
        ls = lines(gzip.decompress((RAW / f"page{n}.html.gz").read_bytes()).decode("utf-8", "replace"))
        for a, b in zip(ls, ls[1:]):
            m = re.fullmatch(r"[\"“«]\s*(.+?)\s*[\"”»]\s*\.?", a)
            if m and not re.match(r"[\"“«]", b) and len(b) < 300:
                yield "cos", m[1].strip(" ."), "fr", b.strip(), "", 0, f"page{n}"


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    print(write(OUT, rows()))

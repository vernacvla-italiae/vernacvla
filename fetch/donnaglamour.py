"""Proverbs of Campania, Basilicata, Molise and Abruzzo in the articles of the magazine Donnaglamour.it
("Proverbi molisani in dialetto con traduzione in italiano" and the others), each list item written as
"dialect. (Italian)".

    python fetch/donnaglamour.py <data> [--download]

Only list items of the article body ending in a parenthesis are taken; the translation is what is inside it,
and a trailing explanation after a comma ("..., per indicare chi ...") is kept, so clean=0; group = article.
--download fetches the pages (one request a second) into raw/ (gzipped).
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {"proverbi-napoletani-campani": "nap", "scioglilingua-napoletani": "nap", "proverbi-basilicata": "luc",
         "proverbi-molisani": "mol", "proverbi-abruzzesi": "abr"}

CYR = str.maketrans("аеорсх", "aeopcx")  # Cyrillic look-alikes in the pages


def pairs(page):
    body = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "", page)
    for li in re.findall(r"(?s)<li[^>]*>(.*?)</li>", body):
        s = " ".join(html.unescape(re.sub(r"<[^>]+>", "", li)).split()).translate(CYR)
        m = re.match(r"^(.+?)\s*\(([^()]+)\)\.?$", s)
        if m and len(m.group(1)) > 3:
            yield m.group(1).strip(" .:"), m.group(2).strip(" .")


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "donnaglamour"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for p in PAGES:
            if not (raw / f"{p}.html.gz").exists():
                url = f"https://www.donnaglamour.it/{p}/lifestyle/"
                (raw / f"{p}.html.gz").write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()))
                time.sleep(1)
    rows = []
    for p, lang in PAGES.items():
        for d, it in pairs(gzip.decompress((raw / f"{p}.html.gz").read_bytes()).decode("utf-8")):
            rows.append((lang, d, "it", it, "", 0, p))
    write(out, rows)

"""PescaraPost, "Dizionario abruzzese-italiano-inglese" (2020-2021): a column of the Pescara online paper that
lists, letter by letter, everyday Italian words with their English and their Pescarese form
("<strong>Anguria</strong>: <em>watermelon</em> – Citrone"). Each dialect form is paired with the Italian
and with the English word.

    python fetch/pescarapost_dizionario.py <data> [--download]

Alternative dialect forms after a comma ("Rustelle, Rust...") are kept together as one text when the second
is complete, else only the first is kept. clean=0, group = letter.
--download fetches the category pages and the letter pages (one request a second) and keeps the entry
paragraphs in raw/ (gzipped).
"""
import gzip, html, json, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
CAT = "https://www.pescarapost.it/categoria/rubriche/dizionario-abruzzese-italiano-inglese/"
LINK = re.compile(r'href="(https://www\.pescarapost\.it/rubriche/dizionario-abruzzese-italiano-inglese/'
                  r'dizionario-abruzzese-inglese-italiano-lettera-([a-z])/\d+/)"')
ITEM = re.compile(r"<p><strong>(.+?)</strong>\s*:\s*<em>(.+?)</em>\s*(?:&#8211;|–|-)\s*(.+?)</p>")


def get(url):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")


def download(raw):
    links = {}
    for pg in ("", "page/2/", "page/3/"):
        try:
            links.update({l: u for u, l in LINK.findall(get(CAT + pg))})
        except Exception:
            break
    pages = {l: "\n".join(re.findall(r"<p><strong>.*?</p>", get(u))) for l, u in sorted(links.items())}
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("’", "'").split()).strip(" .;")


if __name__ == "__main__":
    data = data_dir()
    out = data / "abruzzese" / "pescarapost-dizionario"
    raw = out / "raw" / "pages.json.gz"
    if "--download" in sys.argv:
        download(raw)
    rows = []
    for letter, page in sorted(json.loads(gzip.decompress(raw.read_bytes())).items()):
        page = re.sub(r"(?s)<div id=\"ri_adv.*?</div></div>", "", page)
        for it, en, dial in ITEM.findall(page):
            it, en, dial = plain(it), plain(en), plain(dial)
            if not dial or re.search(r"\d|AdSense", dial):
                continue
            rows += [("abr", dial, "it", it, "", 0, letter), ("abr", dial, "en", en, "", 0, letter)]
    write(out, rows)

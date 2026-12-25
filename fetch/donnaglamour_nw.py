"""Proverbs of Piedmont, Liguria, Lombardy and the Aosta Valley in the articles of the magazine Donnaglamour.it
("Proverbi piemontesi in dialetto con traduzione in italiano" and the others), each list item written as
"dialect. (Italian)"; the reader of the items is the one of fetch/donnaglamour.py.

    python fetch/donnaglamour_nw.py <data> [--download]

Piedmontese items are pms, Ligurian lij, Lombard lmo and Valdôtain frp. The Valdôtain article also gives French
and German weather proverbs of the valley as if they were patois: those items are listed in FOREIGN and dropped.
As in donnaglamour_centro.py, an item of pms, lij or lmo is kept only if a fifth of the 3-letter word stems of the
shorter side recur on the other (too strict for Francoprovençal, whose items are all kept), and explanations ("Per
dire che ...") are dropped; clean=0; group = article. --download fetches the pages (one request a second) into
raw/ (gzipped).
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from donnaglamour import UA, pairs, shared

PAGES = {"proverbi-piemontesi": "pms", "proverbi-liguri": "lij", "proverbi-lombardia": "lmo",
         "proverbi-valdostani": "frp"}

# items of the Valdôtain article that are French or German, not patois
FOREIGN = ("Un sou épargné", "La vigne sur", "Si février", "Der Heilige", "Mars aride", "De Saint Paul",
           "Chaleur de Mai", "Sainte Catherine", "S’il pleut", "Beau temps", "Qui prend garde", "Fromage, poire",
           "Oeuf d’une", "Rouges muages", "Si la marmotte", "Grenouille qui", "Sobre à la", "Jamais rivière",
           "Qui n’a suffisance", "Morgen root", "Il y a toujours")


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "donnaglamour-nw"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for p in PAGES:
            if not (raw / f"{p}.html.gz").exists():
                url = f"https://www.donnaglamour.it/{p}/lifestyle/"
                (raw / f"{p}.html.gz").write_bytes(gzip.compress(urllib.request.urlopen(
                    urllib.request.Request(url, headers=UA), timeout=60).read()))
                time.sleep(1)
    rows = []
    for p, lang in PAGES.items():
        for d, it in pairs(gzip.decompress((raw / f"{p}.html.gz").read_bytes()).decode("utf-8")):
            if d.startswith(FOREIGN) or re.match(r"(?:Per (?:dire|indicare)|Si sta)\b", it):
                continue
            if lang != "frp" and shared(d, it) < 0.2:
                continue
            rows.append((lang, d, "it", it, "", 0, p))
    write(out, rows)

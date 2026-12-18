"""Proverbs of Emilia, Romagna, Lazio, the Marche, Umbria and Tuscany in the articles of the magazine Donnaglamour.it
("Proverbi laziali in dialetto con traduzione in italiano" and the others), each list item written as
"dialect. (Italian)"; the reader of the items is the one of fetch/donnaglamour.py.

    python fetch/donnaglamour_centro.py <data> [--download]

Emilian and Romagnol items are eml, the others cit. Many translations give only the sense of the proverb or of the
idiom ("Senza lilleri e 'un si lallera" / "Senza soldi si fa poco"), so an item is kept only if a fifth of the
3-letter word stems of the shorter side recur on the other; the items checked by hand that still give only the sense
(DROP) and the explanations ("Per dire che ...") are dropped; clean=0; group = article. --download fetches the pages
(one request a second) into raw/ (gzipped).
"""
import gzip, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from donnaglamour import UA, pairs, shared

PAGES = {"proverbi-emiliani": "eml", "proverbi-romagnoli": "eml", "proverbi-laziali": "cit",
         "proverbi-marchigiani": "cit", "proverbi-umbri": "cit", "proverbi-toscani": "cit"}

# checked by hand: the translation gives only the sense of the proverb, not its words
DROP = ("Al busèder ed memoria", "Salùt e in bulatta", "Chi fa limòsna in furia", "A ogniòn al", "Pardunànd un lèder",
        "L’incazadùra dal", "I gòbbi i èn", "Chi zàirca quall", "T’è una testa com", "A chiacarà nun", "Mare mòssu",
        "Le vasse pe’", "Anghe la prèscia", "Chi va co lu cioppu", "Chi ha soldi nun ha", "Pazienza, vita mia",
        "Senza lilleri", "Oggi il tempo fa culaia", "Essere alle porte", "Avé’ più corna", "Finché bocca prede",
        "El Signore manna", "La trippa satolla", "Se sa do se nasce", "Ta lassa sta’", "C’entra perché ce cape",
        "Chi ‘nce nasce", "Casa che ha buon vicino", "Alle giovani i bocconi", "Pane di Prato",
        "L’amicizia si dee", "Tanto chi rubba")


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "donnaglamour-centro"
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
            if shared(d, it) < 0.2 or d.startswith(DROP) or re.match(r"(?:Per (?:dire|indicare)|Si sta)\b", it):
                continue
            rows.append((lang, d, "it", it, "", 0, p))
    write(out, rows)

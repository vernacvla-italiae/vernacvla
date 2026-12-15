"""Sayings, riddles, tongue twisters, prayers and street cries of Sicily and Sardinia on it.wikiquote (pages
"Modi di dire <demonym>", "Indovinelli siciliani", "Scioglilingua siciliani", "Preghiere ...", "Voci e gridi
di venditori ..."; CC BY-SA 4.0), each with the Italian translation given by the page. The "Proverbi
<demonym>" pages are in wikiquote_proverbi.py, the other regions in wikiquote_detti_*.py.

    python fetch/wikiquote_detti_isole.py <data> [--download]

Items are read as in wikiquote_detti_puglia_calabria.py. --download fetches the wikitext of every page (one
request a second) into raw/ (gzipped).
"""
import gzip, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikiquote_detti_sud import get
from wikiquote_detti_puglia_calabria import pairs

PAGES = {  # page: code (the place in the comment)
    "Modi di dire siciliani": "scn", "Modi di dire messinesi": "scn",
    "Modi di dire aliminusani": "scn",  # Aliminusa (Palermo)
    "Indovinelli siciliani": "scn", "Scioglilingua siciliani": "scn", "Preghiere siciliane": "scn",
    "Voci e gridi di venditori siciliani": "scn",
    "Modi di dire sardi": "srd", "Preghiere sarde": "srd", "Voci e gridi di venditori sardi": "srd",
}

if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "wikiquote-detti-isole"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for p in PAGES:
            if not (raw / f"{p}.txt.gz").exists():
                t = urllib.parse.quote(p.replace(" ", "_"))
                (raw / f"{p}.txt.gz").write_bytes(gzip.compress(get(f"https://it.wikiquote.org/w/index.php?title={t}&action=raw")))
                time.sleep(1)
    rows = []
    for p, lang in PAGES.items():
        for d, it in pairs(gzip.decompress((raw / f"{p}.txt.gz").read_bytes()).decode("utf-8")):
            rows.append((lang, d, "it", it, "", 0, p))
    write(out, rows)

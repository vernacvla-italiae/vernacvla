"""Sayings, tongue twisters, nursery rhymes and street cries of Piedmont, Liguria and Lombardy (Ticino included) on
it.wikiquote (pages "Modi di dire <demonym>", "Scioglilingua genovesi", "Filastrocche valborberine", "Voci e gridi di
venditori genovesi"; CC BY-SA 4.0), each with the Italian translation given by the page.
The other "Proverbi <demonym>" pages are in wikiquote_proverbi.py; the items are read as in wikiquote_detti_centro.py,
so the sayings explained in plain text instead of translated in italics (most of "Modi di dire genovesi") give nothing.

    python fetch/wikiquote_detti_nord.py <data> [--download]
"""
import gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikiquote_detti_sud import get
from wikiquote_detti_centro import pairs

PAGES = {  # page: code
    "Modi di dire piemontesi": "pms",
    "Modi di dire genovesi": "lij", "Scioglilingua genovesi": "lij", "Voci e gridi di venditori genovesi": "lij",
    "Filastrocche valborberine": "lij",  # Val Borbera, Ligurian of the Oltregiogo
    "Modi di dire lombardi": "lmo", "Modi di dire milanesi": "lmo", "Modi di dire ticinesi": "lmo",
    "Modi di dire bergamaschi": "lmo_east", "Modi di dire bresciani": "lmo_east", "Modi di dire camuni": "lmo_east",
}

if __name__ == "__main__":
    out = data_dir() / "comuni" / "wikiquote-detti-nord"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for p in PAGES:
            if not (raw / f"{p}.txt.gz").exists():
                t = urllib.parse.quote(p.replace(" ", "_"))
                (raw / f"{p}.txt.gz").write_bytes(gzip.compress(get(f"https://it.wikiquote.org/w/index.php?title={t}&action=raw")))
                time.sleep(1)
    rows = []
    for p, code in PAGES.items():
        for d, it in pairs(gzip.decompress((raw / f"{p}.txt.gz").read_bytes()).decode("utf-8")):
            d = re.sub(r"\s*\(p\. \d+\)$", "", d)
            rows.append((code, d, "it", it, "", 0, p))
    write(out, rows)

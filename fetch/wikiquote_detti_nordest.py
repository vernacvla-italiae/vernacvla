"""Proverbs, sayings, tongue twisters and street cries of the north-east on it.wikiquote that the other wikiquote
converters do not read ("Proverbi trentini", "Modi di dire friulani", "Scioglilingua veneti", "Voci e gridi di
venditori veneti"; CC BY-SA 4.0), each with the Italian translation given by the page. Items are read as in
wikiquote_detti_centro.py; a <ref> inside a bold saying is replaced by a space first, so that the words around it
stay apart, and the other refs (some span two lines) are dropped. "Modi di dire altoatesini" has only an
explanation and gives nothing.

    python fetch/wikiquote_detti_nordest.py <data> [--download]
"""
import gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikiquote_detti_sud import get
from wikiquote_detti_centro import pairs

PAGES = {  # page: code
    "Proverbi trentini": "vec", "Modi di dire friulani": "fur", "Scioglilingua veneti": "vec",
    "Voci e gridi di venditori veneti": "vec",  # Venice (Caravaglios 1931)
}

if __name__ == "__main__":
    out = data_dir() / "comuni" / "wikiquote-detti-nordest"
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
        text = gzip.decompress((raw / f"{p}.txt.gz").read_bytes()).decode("utf-8")
        text = re.sub(r"(?s)<ref[^>/]*>.*?</ref>(?=\w)", " ", text)
        text = re.sub(r"(?s)<ref[^>/]*>.*?</ref>", "", text)  # refs that span lines
        for d, it in pairs(text):
            d = re.sub(r"\s*\(p\. \d+\)$", "", d).lstrip("—– ").strip()
            rows.append((code, d, "it", it, "", 0, p))
    write(out, rows)

"""Proverbs and sayings of Piedmont, Liguria and Lombardy left on the talk pages of it.wikiquote (CC BY-SA 4.0):
the items without a source that the editors moved from "Proverbi piemontesi", "Proverbi genovesi", "Proverbi
milanesi", "Proverbi bergamaschi" and the matching "Modi di dire" pages to their "Discussione:" page, each with
the Italian translation given there. The pages themselves are in wikiquote_proverbi.py and the wikiquote-detti
converters, which do not read the talk pages. The functions are those of wikiquote_discussioni_puglia_calabria.py.

    python fetch/wikiquote_discussioni_nw.py <data> [--download]

Items with no translation, items already on the pages (as converted in comuni/wikiquote-proverbi and
comuni/wikiquote-detti-nord), lines of the discussion (signed with "Utente:"), explanations of the sense ("Detto
di chi ...") and translations shorter than 40% of the dialect side (cut off by the explanation filter) are left
out. --download
fetches the wikitext of every page (one request a second) into raw/.
"""
import gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikiquote_detti_sud import get
from wikiquote_discussioni_puglia_calabria import key, pairs

PAGES = {  # talk page: code
    "Discussione:Proverbi piemontesi": "pms", "Discussione:Proverbi genovesi": "lij",
    "Discussione:Proverbi milanesi": "lmo", "Discussione:Modi di dire milanesi": "lmo",
    "Discussione:Proverbi bergamaschi": "lmo_east", "Discussione:Modi di dire camuni": "lmo_east",
}


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "wikiquote-discussioni-nw"
    raw = out / "raw"
    if "--download" in sys.argv:
        raw.mkdir(parents=True, exist_ok=True)
        for p in PAGES:
            f = raw / f"{p.replace(':', '_')}.txt.gz"
            if not f.exists():
                t = urllib.parse.quote(p.replace(" ", "_"))
                f.write_bytes(gzip.compress(get(f"https://it.wikiquote.org/w/index.php?title={t}&action=raw")))
                time.sleep(1)
    known = set()  # items already taken from the pages themselves
    for d in ("wikiquote-proverbi", "wikiquote-detti-nord"):
        f = data / "comuni" / d / "pairs.tsv"
        if f.exists():
            known |= {key(line.split("\t")[1]) for line in f.read_text(encoding="utf-8").splitlines()[1:]}
    rows = []
    for p, lang in PAGES.items():
        text = gzip.decompress((raw / f"{p.replace(':', '_')}.txt.gz").read_bytes()).decode("utf-8")
        for d, it in pairs(text):
            it = re.sub(r"\s*/[^/]+/?\s*$", "", it).strip()   # a comment between slashes after the translation
            if len(it) < 0.4 * len(d) or re.match(r"(?i)(?:detto|si dice|riferito|usato)\b", it):
                continue                               # cut translations and explanations of the sense
            if key(d) not in known and not d.startswith("Proverbio in dialetto"):
                rows.append((lang, d, "it", it, "", 0, p.split(":", 1)[1]))
    write(out, rows)

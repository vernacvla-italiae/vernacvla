"""Proverbs and sayings of Campania and Abruzzo left on the talk pages of it.wikiquote (CC BY-SA 4.0): the
items without a source that the editors moved from "Proverbi napoletani", "Modi di dire napoletani",
"Proverbi abruzzesi", "Modi di dire abruzzesi" and "Proverbi paretesi" (Parete, Caserta) to their
"Discussione:" page, each with the Italian translation given there. The pages themselves are in
wikiquote_proverbi.py and wikiquote_detti_sud.py, which do not read the talk pages; the reader is the one
of wikiquote_discussioni_puglia_calabria.py. The talk pages of the Molisan and Lucanian pages do not exist.

    python fetch/wikiquote_discussioni_nap_abr_mol_luc.py <data> [--download]

Items already on the pages (as converted in comuni/wikiquote-proverbi and comuni/wikiquote-detti-sud) are
left out. --download fetches the wikitext of every page (one request a second) into raw/ (gzipped).
"""
import gzip, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikiquote_detti_sud import get
from wikiquote_discussioni_puglia_calabria import pairs, key

PAGES = {  # talk page: code
    "Discussione:Proverbi napoletani": "nap", "Discussione:Modi di dire napoletani": "nap",
    "Discussione:Proverbi paretesi": "nap",
    "Discussione:Proverbi abruzzesi": "abr", "Discussione:Modi di dire abruzzesi": "abr",
}

if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "wikiquote-discussioni-nap-abr-mol-luc"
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
    for d in ("wikiquote-proverbi", "wikiquote-detti-sud"):
        f = data / "comuni" / d / "pairs.tsv"
        if f.exists():
            known |= {key(line.split("\t")[1]) for line in f.read_text(encoding="utf-8").splitlines()[1:]}
    rows = []
    for p, lang in PAGES.items():
        text = gzip.decompress((raw / f"{p.replace(':', '_')}.txt.gz").read_bytes()).decode("utf-8")
        for d, it in pairs(text):
            if key(d) not in known and not d.startswith("Proverbio in dialetto"):
                rows.append((lang, d, "it", it, "", 0, p.split(":", 1)[1]))
    write(out, rows)

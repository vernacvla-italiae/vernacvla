"""Sayings, tongue twisters, nursery rhymes and prayers of Apulia and Calabria on it.wikiquote (pages "Modi di
dire <demonym>", "Scioglilingua ...", "Filastrocche salentine", "Preghiere calabresi"; CC BY-SA 4.0), each
with the Italian translation given by the page. The "Proverbi <demonym>" pages are in wikiquote_proverbi.py,
the pages of Campania, Abruzzo, Molise and Basilicata in wikiquote_detti_sud.py.

    python fetch/wikiquote_detti_puglia_calabria.py <data> [--download]

An item is a list line "*'''dialect'''" (also "*Variante: '''...'''") and its translation the first
following line ":''Italian''" before the next item; items with only an explanation are left out. When an
item gives variants on one line separated by <br />, and the translation gives as many, they are paired in
order; otherwise only a single-variant item is kept. --download fetches the wikitext of every page (one
request a second) into raw/.
"""
import gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikiquote_detti_sud import get, plain

PAGES = {  # page: code (the place in the comment)
    "Modi di dire pugliesi": "apu", "Modi di dire tarantini": "apu", "Scioglilingua tarantini": "apu",
    "Scioglilingua baresi": "apu", "Modi di dire gravinesi": "apu",  # Gravina in Puglia (Bari)
    "Filastrocche salentine": "sal",
    "Modi di dire calabresi": "cal", "Modi di dire reggini": "cal", "Preghiere calabresi": "cal",
    "Modi di dire pazzanesi": "cal",  # Pazzano (Reggio Calabria)
}
BR = re.compile(r"<br\s*/?>", re.I)
REF = re.compile(r"(?s)<ref[^>/]*/>|<ref[^>]*>.*?</ref>")


def pairs(text):
    """(dialect, Italian) of a page."""
    dial = None
    for line in text.split("\n"):
        line = REF.sub("", line.strip())
        if line.startswith("*"):
            body = re.sub(r"^\*+\s*(?:Variante\s*:\s*)?(?:\{\{NDR\|[^{}]*\}\}\s*)?(?:[–-]\s*)?", "", line)
            parts = [p.strip() for p in BR.split(body)]
            dial = [plain(m.group(1)) for p in parts for m in [re.match(r"'''(.+?)'''", p)] if m]
            if len(dial) != len(parts):
                dial = None
        elif dial and re.match(r":+\s*''[^']", line):
            its = [plain(p) for p in BR.split(re.sub(r"^:+\s*", "", line))]
            its = [re.sub(r"^(Letteralmente|Lett\.)\s*:?\s*", "", it) for it in its]
            if len(its) == len(dial):
                yield from zip(dial, its)
            dial = None
        elif not line.startswith(":"):
            dial = None


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "wikiquote-detti-puglia-calabria"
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

"""Sayings, tongue twisters, nursery rhymes and street cries of Emilia-Romagna, Lazio, Tuscany and Corsica on
it.wikiquote (pages "Modi di dire <demonym>", "Scioglilingua ...", "Filastrocche romane", "Voci e gridi di venditori
...", "Proverbi fiorentini"; CC BY-SA 4.0), each with the Italian translation given by the page. The other
"Proverbi <demonym>" pages are in wikiquote_proverbi.py, the pages of the South in wikiquote_detti_sud.py.

    python fetch/wikiquote_detti_centro.py <data> [--download]

An item is a list line "*dialect" (bold or not, with its <ref> dropped) and its translation the first following
line ":''Italian''" before the next item; page numbers are cut, and the note "modo di dire bonifacino" marks a
Ligurian saying of Bonifacio (lij). Items with only an explanation ({{spiegazione|...}}, "::") are left out, as
are the Tuscan sayings that the page gives without a translation (most of them are Italian already).
--download fetches the wikitext of every page (one request a second) into raw/ (gzipped).
"""
import gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikiquote_detti_sud import get, plain

PAGES = {  # page: code
    "Modi di dire ferraresi": "eml", "Voci e gridi di venditori bolognesi": "eml",
    "Voci e gridi di venditori emiliani romagnoli": "eml",
    "Modi di dire romani": "cit", "Scioglilingua romani": "cit", "Filastrocche romane": "cit",
    "Voci e gridi di venditori romani": "cit",
    "Modi di dire toscani": "cit", "Modi di dire livornesi": "cit", "Modi di dire fiorentini": "cit",
    "Modi di dire aretini": "cit", "Scioglilingua toscani": "cit", "Proverbi fiorentini": "cit",
    "Voci e gridi di venditori fiorentini": "cit",
    "Modi di dire corsi": "cos",
}


def pairs(text):
    """(dialect, Italian) of a page."""
    dial = None
    for line in text.split("\n"):
        line = re.sub(r"(?s)<ref[^>/]*/>|<ref[^>]*>.*?</ref>|<ref[^>]*>.*", "", line.strip())
        if line.startswith("*"):
            line = re.sub(r"\s*\(citato in .*?\)\s*$", "", line, flags=re.I)
            m = re.match(r"\*+\s*(?:\{\{NDR\|[^{}]*\}\}\s*)?(?:[–-]\s*)?(.+)", line)
            dial = plain(m.group(1)) if m and not line.startswith("*[[") else None
        elif dial and re.match(r":\s*''[^']", line):
            it = plain(line.lstrip(":"))
            it = re.sub(r"^(Letteralmente|Lett\.)\s*:?\s*", "", it)
            yield dial, it
            dial = None
        elif not line.startswith(":"):
            dial = None


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "wikiquote-detti-centro"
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
            lang = "lij" if "bonifacino" in d else code  # Bonifacio speaks Ligurian
            d = re.sub(r"\s*\((?:p\. \d+|modo di dire bonifacino)\)$", "", d)
            rows.append((lang, d, "it", it, "", 0, p))
    write(out, rows)

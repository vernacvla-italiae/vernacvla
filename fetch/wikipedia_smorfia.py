"""The 90 numbers of the Neapolitan and of the Sicilian smorfia (the dream book of the lotto and of the tombola) on
it.wikipedia, "La smorfia" (CC BY-SA 4.0), each dialect name with the Italian one of the table
("'A jatta", "La gatta") -> comuni/wikipedia-smorfia.

    python fetch/wikipedia_smorfia.py <data> [--download]

The page has two tables, "Nº || Italiano || Napoletano || Significato" and "Nº || Italiano || Siciliano || Note";
links, templates and references are removed, and so are the pronunciation notes in brackets ("(pronunciato
"Maronna")"); the explanation of the metaphor is not used. --download stores the wikitext, gzipped, in raw/.
clean=0, group = smorfia-<code>-<number>.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://it.wikipedia.org/w/index.php?title=La_smorfia&action=raw"
D = data_dir() / "comuni" / "wikipedia-smorfia"
RAW = D / "raw" / "la_smorfia.wiki.gz"
TABLES = {"Napoletano": "nap", "Siciliano": "scn"}


def plain(s):
    s = re.sub(r"(?s)<ref[^>/]*/>|<ref[^>]*>.*?</ref>", "", s)
    s = s.replace("{{'}}", "\x00")  # a literal apostrophe, kept apart from the '' of italics
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]*>|'''|''", "", s)
    s = re.sub(r"\((?:pronunciat|anche|o |oppure)[^()]*\)", "", s)
    return " ".join(s.replace("\x00", "'").split()).strip(" .,;")


def rows():
    text = gzip.open(RAW, "rt", encoding="utf-8").read()
    for m in re.finditer(r"\{\|.*?\n(.*?)\n\|\}", text, re.S):
        body = m.group(1)
        head = body.split("\n", 1)[0]
        code = next((c for k, c in TABLES.items() if "!! " + k in head or "!!" + k in head), None)
        if not code:
            continue
        for line in body.split("\n"):
            if not line.startswith("|") or line.startswith("|-"):
                continue
            cells = [c.strip() for c in line[1:].split("||")]
            if len(cells) < 3 or not cells[0].isdigit():
                continue
            it, dial = plain(cells[1]), plain(cells[2])
            if it and dial and it.lower() != dial.lower():
                yield code, dial, "it", it, "", 0, "smorfia-%s-%s" % (code, cells[0])


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        RAW.parent.mkdir(parents=True, exist_ok=True)
        data = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=60).read()
        with gzip.open(RAW, "wb") as f:
            f.write(data)
    write(D, rows())

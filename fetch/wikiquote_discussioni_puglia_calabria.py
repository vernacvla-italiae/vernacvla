"""Proverbs and sayings of Apulia and Calabria left on the talk pages of it.wikiquote (CC BY-SA 4.0): the
items without a source that the editors moved from "Proverbi baresi", "Proverbi salentini" and the other
pages to their "Discussione:" page, each with the Italian translation given there. The pages themselves
are in wikiquote_proverbi.py and wikiquote_detti_puglia_calabria.py, which do not read the talk pages.

    python fetch/wikiquote_discussioni_puglia_calabria.py <data> [--download]

Two layouts are read: (i) the one of the pages, an item "*'''dialect'''" and its translation on the next
line ":''Italian''" (also without the bold or the italics, as on the Tarantino page); (ii) the inline one
of the Barese page, "*''dialect'' (Italian)" or "*''dialect'' = Italian". From the translation the
explanation is cut: the part after "cioè", "ossia", "ovvero" and the like, and, when the translation is
quoted ("\"Chi ha il pane non ha i denti...\"; cioè: ..."), everything but the quotation. Items with no
translation, items already on the pages (as converted in comuni/wikiquote-proverbi and
comuni/wikiquote-detti-puglia-calabria), and lines of the discussion (signed with "Utente:"), are left out. --download fetches the
wikitext of every page (one request a second) into raw/.
"""
import gzip, re, sys, time, pathlib, urllib.parse
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from wikiquote_detti_sud import get, plain

PAGES = {  # talk page: code
    "Discussione:Proverbi baresi": "apu", "Discussione:Proverbi pugliesi": "apu",
    "Discussione:Proverbi tarantini": "apu",
    "Discussione:Proverbi salentini": "sal", "Discussione:Filastrocche salentine": "sal",
    "Discussione:Proverbi calabresi": "cal", "Discussione:Proverbi reggini": "cal",
    "Discussione:Modi di dire calabresi": "cal", "Discussione:Modi di dire reggini": "cal",
}
EXPL = re.compile(r"[\s;,.:(–-]+(?:cioè|cioe'|ossia|ovvero|ovverosia|come dire|nel senso|usato|usata|si dice|"
                  r"riferito|frase|espressione|scioglilingua|corrisponde|evidente)\b.*$", re.I)
LETT = re.compile(r"^(?:tradotto\s+)?(?:letteralmente|lett\.|alla lettera)\s*:?\s*", re.I)


def clean_it(it):
    """The translation without the explanation that follows it."""
    it = re.sub(r'\s*(?:\(lett\.[^)]*\)|-lett\.[^-]*-)', "", LETT.sub("", it.strip()))
    q = re.match(r'^["“«](.+?)["”»]\s*(?:[;,.:]|$)', it)
    if q:
        it = q.group(1)
    it = EXPL.sub("", it)
    it = re.sub(r"\s*=\s*.*$", "", it) if not q else it
    it = re.sub(r"\s+[–—]\s+.*$", "", it)  # "... – Ognuno ha quel che si merita"
    it = re.sub(r"\s*\((?:[^()]*\s){3,}[^()]*\)\s*$", "", it)  # a closing explanation in brackets
    it = LETT.sub("", it).strip(" \"“”«».,;:(")
    return "" if re.search(r"\b(lett\.|letteralmente)\b", it, re.I) and len(it) < 8 else it


def key(s):
    return re.sub(r"[^a-zà-ÿ]", "", s.lower())


def inline(body):
    """(dialect, Italian) of an inline item "''dialect'' (Italian)" or "''dialect'' = Italian"."""
    m = re.match(r"''(.+?)''\s*(?:\((.*)\)|=\s*(.+))\s*$", body)
    if not m:
        return None
    dial, it = plain(m.group(1)), m.group(2) or m.group(3)
    it = plain(it.replace("''", ""))
    return dial, clean_it(it)


def pairs(text):
    """(dialect, Italian) of a talk page."""
    dial = None
    for line in text.split("\n"):
        line = re.sub(r"(?s)<ref[^>/]*/>|<ref[^>]*>.*?</ref>", " ", line.strip()).strip()
        if "Utente:" in line or "Speciale:Contributi" in line or "non firmato" in line:
            dial = None
            continue
        if line.startswith("*"):
            body = re.sub(r"^\*+\s*", "", line).strip()
            m = re.match(r"'''(.+?)'''\s*$", body)
            if m:
                dial = plain(m.group(1))
                continue
            p = inline(body)
            if p:
                dial = None
                if p[1]:
                    yield p
                continue
            # bare item (Tarantino page): "dialect. (Italian)" on one line, or the Italian on the next line
            m = re.match(r"([^()=]+?)\s*\((.+)\)\s*$", body)
            if m and "''" not in body:
                dial = None
                it = clean_it(plain(m.group(2)))
                if it:
                    yield plain(m.group(1)), it
                continue
            dial = plain(body) if "''" not in body and "=" not in body else None
        elif dial and re.match(r":+\s*(''[^']|\")", line):
            it = re.sub(r"^:+\s*", "", line)
            it = re.split(r"''\s*\(", it)[0]  # an explanation in brackets after the italics
            it = clean_it(plain(it.replace("''", "")))
            if it and it.lower() != dial.lower():
                yield dial, it
            dial = None
        elif not line.startswith(":"):
            dial = None


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "wikiquote-discussioni-puglia-calabria"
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
    for d in ("wikiquote-proverbi", "wikiquote-detti-puglia-calabria"):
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

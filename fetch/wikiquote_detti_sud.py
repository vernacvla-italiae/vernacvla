"""Sayings, riddles, tongue twisters, nursery rhymes, prayers and street cries of Campania, Abruzzo, Molise
and Basilicata on it.wikiquote (pages "Modi di dire <demonym>", "Indovinelli ...", "Scioglilingua ...",
"Filastrocche ...", "Preghiere ...", "Voci e gridi di venditori napoletani"; CC BY-SA 4.0), each with the
Italian translation given by the page. The "Proverbi <demonym>" pages are in wikiquote_proverbi.py.

    python fetch/wikiquote_detti_sud.py <data> [--download]

An item is a list line "*'''dialect'''" (a leading {{NDR|...}} note and dash are dropped) and its
translation the first following line ":''Italian''" before the next item; items with only an explanation
({{spiegazione|...}}) are left out, and so are translations that are glosses (starting "Verso con cui",
"Nella parlesia", "Alla lettera") or explanations (more than 6 words and 3 times the words of the saying).
A footnote <ref> between two words is replaced by a space. When the note is the start of the saying
("{{NDR|Un uomo con}} '''quatte rétele de fronte'''") the same words are dropped from the start of the
translation.
--download fetches the wikitext of every page (one request a second) into raw/ (gzipped).
"""
import gzip, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
PAGES = {  # page: code (the place in the comment)
    "Modi di dire napoletani": "nap", "Modi di dire caggianesi": "nap",  # Caggiano (Salerno)
    "Modi di dire calitrani": "nap",  # Calitri (Avellino)
    "Modi di dire cilentani": "nap", "Modi di dire gaetani": "nap",  # Gaeta, southern Lazio
    "Modi di dire teggianesi": "nap",  # Teggiano (Salerno)
    "Indovinelli napoletani": "nap", "Indovinelli calitrani": "nap", "Scioglilingua napoletani": "nap",
    "Scioglilingua caggianesi": "nap", "Filastrocche napoletane": "nap", "Filastrocche caggianesi": "nap",
    "Filastrocche calitrane": "nap", "Preghiere napoletane": "nap", "Preghiere calitrane": "nap",
    "Voci e gridi di venditori napoletani": "nap",
    "Modi di dire abruzzesi": "abr", "Scioglilingua abruzzesi": "abr",
    "Modi di dire molisani": "mol",
    "Modi di dire lucani": "luc", "Indovinelli lucani": "luc", "Scioglilingua lucani": "luc",
    "Indovinelli spinosesi": "luc",  # Spinoso (Potenza)
}


GLOSS = re.compile(r"(Verso con cui|Nella parlesia|Alla lettera)")  # a sense or a gloss, not a rendering


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()


def plain(s):
    s = re.sub(r"(?s)<ref[^>/]*/>|<ref[^>]*>.*?</ref>", " ", s)
    s = re.sub(r"\{\{spiegazione\|[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^{}|]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]*>|'''?", "", s)
    s = s.replace(" | ", " / ").replace("|", " / ")
    s = re.sub(r"\s+([.,;:!?])", r"\1", " ".join(s.split()))
    return s.strip(" .,;:").lstrip("—–- ").strip()


def pairs(text):
    """(dialect, Italian) of a page."""
    dial = note = None
    for line in text.split("\n"):
        line = re.sub(r"(?s)<ref[^>/]*/>|<ref[^>]*>.*?</ref>", " ", line.strip()).strip()
        if line.startswith("*"):
            m = re.match(r"\*+\s*(?:\{\{NDR\|([^{}]*)\}\})?\s*(?:[–-]\s*)?'''(.+?)'''", line)
            dial, note = (plain(m.group(2)), plain(m.group(1) or "")) if m else (None, None)
        elif dial and re.match(r":+\s*''[^']", line):
            it = plain(re.sub(r"^:+\s*", "", line))
            it = re.sub(r"^(Letteralmente|Lett\.|Parola per parola)\s*:?\s*", "", it)
            if note and it.lower().startswith(note.lower()):
                it = it[len(note):].strip()
            if not GLOSS.match(it) and it.lower() != dial.lower() and not (
                    len(it.split()) > 6 and len(it.split()) >= 3 * len(dial.split())):
                yield dial, it
            dial = None
        elif not line.startswith(":"):
            dial = None


if __name__ == "__main__":
    data = data_dir()
    out = data / "comuni" / "wikiquote-detti-sud"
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

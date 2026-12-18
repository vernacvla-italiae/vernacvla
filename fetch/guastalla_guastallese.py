"""Entries and phrases of Angelo Guastalla, Dal dialetto guastallese alla lingua nazionale. Prontuario in ordine
alfabetico per le scuole elementari e complementari di Guastalla e dei paesi limitrofi (Guastalla, Torelli, 1929),
from the ABBYY OCR of the scan of the Università di Torino on the Internet Archive.

    python fetch/guastalla_guastallese.py [<data>] [--download]

The dictionary writes each headword "Headword. — Italian, synonyms. Explanation." ("Balòs. — Briccone, Gaglioffo")
and under it the phrases, in lowercase, "phrase — Italian" ("fàras da 'na banda — Farsi o mettersi da parte").
The OCR keeps the two columns in order, one printed line per line; a word that did not fit is printed at the end
of the next line after "[" ("Soggior- / abitàr insémm — Coabitare, [tiare."), and is put back. The pair kept is
the Guastallese headword or phrase with the first Italian rendering (up to the first comma, "||" or full stop);
cross references ("V. ..."), explanations ("Intendesi", "Dicesi", "Oltre i significati") and labels in brackets
("(v. f.)", "(D. di fanciullo)") are left out, and so are renderings cut by a line break (ending in "o", "di",
"per"...); of a headword given in two spellings ("Sosptàr, Sospetàr") the first is kept. Many pairs are single words: clean=0, group = headword.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

ID = "GuastallaDialettoGuastallese"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "emiliano" / "guastalla-guastallese"
RAW = D / "raw" / f"{ID}_djvu.txt.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://archive.org/download/{ID}/{ID}_djvu.txt"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()))

DASH = r"\s*(?:—|--|-(?= ))\s*"
HEAD = re.compile(r"^([A-ZÀ-Ý][^—]{0,60}?)(?:\.|\s*\([^)]{1,25}\)\.?)" + DASH + r"(.*)$")
PHRASE = re.compile(r"^([a-zà-ý'’][^—]{1,80}?)" + DASH + r"(.+)$")
FUNC = re.compile(r"\s(?:o|od|e|ed|di|da|a|al|in|per|con|il|lo|la|le|i|gli|un|una|che|del|della)$", re.I)
EXPL = re.compile(r"^(?:V\s*[-.,]|Vedi|Lo stesso|Intendesi|Dicesi|Si dice|Detto|Oltre|Così|E si|Cfr|Chi |Quel|Specie|Sorta|Per simil|In s\b)")


def lines(text):
    """The printed lines of the dictionary part, with the words printed after "[" put back on their line."""
    body = text[text.index("ALLA LINGUA NAZIONALE", text.index("ABBREVIAZIONI")):]
    out = []
    for ln in body.split("\n"):
        ln = ln.strip().lstrip("|!' ").strip()
        if not ln or re.fullmatch(r"[A-Z]{1,4}|— \d+ —|\d+", ln):
            continue
        m = re.search(r"\s\[([^\[\]]+)$", ln)
        if m and out:
            ln = ln[:m.start()].rstrip()
            prev = out[-1]
            out[-1] = prev[:-1] + m[1] if re.search(r"\w[-¬]$", prev) else prev + " " + m[1]
        out.append(ln)
    return out


def items(ls):
    """Joins the printed lines into entries and phrases."""
    cur = None
    for i, ln in enumerate(ls):
        nxt = ls[i + 1] if i + 1 < len(ls) else ""
        start = HEAD.match(ln) or PHRASE.match(ln) or (ln[:1].islower() and nxt.startswith("—"))
        if start or cur is None:
            if cur:
                yield cur
            cur = ln
        elif re.search(r"\w[-¬]$", cur):
            cur = cur[:-1] + ln
        else:
            cur += " " + ln
    if cur:
        yield cur


def first(it):
    it = re.sub(r"^(?:(?:in s\.\s*f|fig|scherz|fam|scient|m\.\s*c|p\.\s*c|v\.\s*[abfp])\.,?\s*)+", "", it, flags=re.I)
    it = re.split(r"\|\||\s[Vv]\.\s|\.(?=[\s\w'_°]|$)|;|:|\(", it)[0]
    return it.split(",")[0].strip(" .,-»")


def pairs(text):
    head = ""
    for p in items(lines(text)):
        p = " ".join(p.replace("¬", "").split())
        m = HEAD.match(p)
        if m:
            head = m[1].strip()
            dial = head
        else:
            m = PHRASE.match(p)
            if not m:
                continue
            dial = m[1].strip()
        it = m[2].strip()
        if not it or EXPL.match(it):
            continue
        it = first(it)
        dial = re.sub(r"\s*\([^)]*\)", "", dial).strip(" .,;")
        if not it[:1].isupper() or re.search(r"[0-9|{}<>\[\]=§*/\\]|\w[A-Z]", dial + " " + it):
            continue
        if len(it.split()) > 12 or len(dial.split()) > 12 or re.search(FUNC, it) \
                or re.search(r"(?:^|\s)[B-DF-HJ-NP-TV-Zb-df-hj-np-tv-z] \w", it):    # spaced letters ("G uasto")
            continue
        if m.re is HEAD and re.fullmatch(r"[^,]{1,25}(?:, [^,]{1,25})+", dial):
            dial = dial.split(",")[0]                       # "Sosptàr, Sospetàr": the first spelling
        yield dial, it[0].lower() + it[1:] if dial[:1].islower() and not it[1:2].isupper() else it, head


if __name__ == "__main__":
    text = gzip.decompress(RAW.read_bytes()).decode("utf-8", "replace")
    rows = [("eml", d, "it", it, "", 0, h) for d, it, h in pairs(text)]
    write(D, rows)

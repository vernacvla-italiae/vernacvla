"""Giuseppe Pitrè, Canti popolari siciliani (2nd ed., Palermo, Clausen, 1891, 2 vols.), transcribed on it.wikisource:
Pitrè's footnotes render in Italian a hard line or phrase of the Sicilian songs ("Io sugnu comu l'armi di lu
limmu<ref>Io sono (sospeso) come le anime del limbo.</ref>"), or quote a phrase in italics and give its meaning
("''Sapiri forti'', bellissima frase che significa ''rincrescer vivamente''").

    python fetch/pitre_canti_note.py [<data>] [--download]

--download reads the "Pagina:" pages of the two volumes (Index "Pitrè - Canti popolari siciliani I/II, 1891.djvu"),
50 pages a request, one request a second, and keeps those with a <ref> in raw/pages.jsonl.gz (resumable).

Two kinds of pair are taken. (i) A note whose text opens with a phrase in italics followed by a rendering in
italics or after "significa", "vale", "cioè", "=", ":" gives that phrase and that rendering. (ii) Otherwise a note
that is a plain Italian rendering (no italics, no digits, at most 25 words, not an explanation) is paired with
the run of verse before its marker on the same line, back to the previous note or to the start of the line; the
pair is kept only if the two sides have a similar number of words (ratio 0.5-2, and 0.6-1.6 for a run of several
words) and share a content-word stem (a run of several words needs 2 shared stems or 40% of the larger side),
which drops notes that explain or gloss only part of the line. Refs with "contr", "add,", "dim. di" or opening
with "Pare" (grammatical abbreviations, comments) and verse with an unbalanced "(" are dropped. lang scn, clean=0, group = pitre-<vol>:<page>.
"""
import gzip, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
PREFIX = "Pitrè - Canti popolari siciliani"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
D = DATA / "siciliano" / "pitre-canti-note"
RAW = D / "raw" / "pages.jsonl.gz"


def api(**q):
    time.sleep(1.05)
    q.update(format="json", formatversion=2)
    req = urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA)
    for attempt in range(5):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=120).read())
        except Exception:
            time.sleep(30 * (attempt + 1))
    sys.exit("too many errors, run again later")


def download(prefix=PREFIX, raw=RAW):
    raw.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    if raw.exists():
        with gzip.open(raw, "rt", encoding="utf-8") as f:
            seen = {json.loads(l)["title"] for l in f}
    cont = {}
    while True:
        r = api(action="query", generator="allpages", gapnamespace=108, gapprefix=prefix, gaplimit=50,
                prop="revisions", rvprop="content", rvslots="main", **cont)
        with gzip.open(raw, "at", encoding="utf-8") as f:
            for p in r.get("query", {}).get("pages", []):
                if p["title"] in seen or "revisions" not in p:
                    continue
                seen.add(p["title"])
                text = p["revisions"][0]["slots"]["main"]["content"]
                if "<ref" in text:
                    f.write(json.dumps({"title": p["title"], "text": text}, ensure_ascii=False) + "\n")
        if "continue" not in r:
            break
        cont = {"gapcontinue": r["continue"]["gapcontinue"]}
        print(cont["gapcontinue"], file=sys.stderr)


W = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]*)?")
STOP = {"la", "le", "il", "i", "li", "lu", "lo", "gli", "un", "una", "uno", "di", "de", "del", "a", "e", "o", "in",
        "pi", "per", "da", "al", "si", "se", "me", "mi", "ti", "te", "ve", "vi", "ne", "nni", "no", "non", "nun",
        "chi", "che", "cu", "con", "ca", "comu", "come", "cci", "ci", "è", "nel", "nella", "sua", "suo", "mè", "mio",
        "mia", "tò", "tuo", "tua", "io", "tu"}
EXPLAIN = re.compile(r"^(?:allude|allusione|voce|vocabolo|nome|gergo|motto|detto|dicesi|si dice|così|qui |"
                     r"corruzione|diminutivo|accrescitivo|vezzeggiativo|dal |dallo |dalla |v\.|vedi|cfr|var|"
                     r"forma|modo|frase|espressione|soprannome|specie di|sorta di|era |erano |è |sono |"
                     r"parola|lo stesso|intendi|luogo|termine|verso|proverbio|nota|lat\.|lett|ironic|scherz|"
                     r"sinonimo|idem|id\.|vale |significa|intende|indica|equivale|questo|questa|quest|"
                     r"altri|altra|altro|in |nel |nella |presso|secondo|anche|cioè|il canto|la canzone|"
                     r"canto|lezione|leggi|legge|manca|il popolo|si allude|ossia|o meglio|sic|forse|probabil|plur|sinc|"
                     r"dim\b|accr|apoc|afer|metat|della |dello |del |dei |degli |delle |pari a|"
                     r"aggiunta|aggiungi|ripetuto|ripetizione)",
                     re.I)


def plain(s):
    s = re.sub(r"\{\{[Pp]t\|[^|{}]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{(?:Sc|sc|Smaller|smaller|Larger|larger|Wl|wl|Ec|ec)\|([^{}|]*)(?:\|[^{}]*)?\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", " ", s)
    s = re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]*>", " ", s).replace("'''", "").replace("''", "")
    s = s.replace("’", "'")
    return " ".join(s.split()).strip(" .,;:!?«»\"“”—–-()")


def stem(w):
    w = unicodedata.normalize("NFD", w.lower())
    w = "".join(c for c in w if not unicodedata.combining(c))
    # Sicilian to Italian vowels and clusters, enough to match a stem
    w = w.replace("dd", "ll").replace("gghi", "gli").replace("ghj", "gli").replace("chj", "chi")
    return w[:3].replace("u", "o").replace("i", "e")


def content(s):
    return {stem(w) for w in W.findall(s) if w.lower() not in STOP and len(w) > 2}


def similar(a, b):
    na, nb = len(W.findall(a)), len(W.findall(b))
    if not (na and nb and 0.5 <= na / nb <= 2):
        return False
    ca, cb = content(a), content(b)
    shared = len(ca & cb)
    if na == 1 or not shared:
        return shared > 0
    # a run of verse: the note must render it, not gloss a part of it or comment on it
    return 0.6 <= na / nb <= 1.6 and (shared >= 2 or shared / max(len(ca), len(cb)) >= 0.4)


BADREF = re.compile(r"^(?:Pare|dim\. di)|\bcontr\b|\badd,|\bdim\. di\b", re.I)


ITAL = re.compile(r"^\s*''([^']+?)''\s*[,:=]?\s*(?:(?:cioè|vale|vuol dire|significa|che significa|equivale a|"
                  r"è|sta per)\s+)?(?:[^']{0,40}?(?:significa|vale|vuol dire|cioè)\s+)?(?:''([^']+?)''|([^'\n]+?))"
                  r"\s*(?:[.;]|$)")


def from_italics(note):
    m = ITAL.match(note)
    if not m:
        return None
    sc = plain(m.group(1))
    it = plain(m.group(2) or m.group(3) or "")
    if m.group(3) and re.match(r"\s*\d", note[m.end():]):
        return None
    it = re.sub(r"^(?:vale|cioè|significa)\s*:?\s*", "", it)
    it = re.split(r";|\(|\bcioè\b|\bossia\b", it)[0].strip(" .,:")
    if not sc or not it or len(W.findall(it)) > 10 or re.search(r"\d", it):
        return None
    if EXPLAIN.match(it) or any(w[:1].isupper() for w in W.findall(it)[1:]):
        return None
    if sc.lower() == it.lower() or it[:1].isupper() or (len(it.split()) == 1 and len(it) <= 4):
        return None
    return sc, it


def extract(text):
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S)
    for m in re.finditer(r"<ref(?:\s[^>/]*)?>(.*?)</ref>", text, re.S):
        note = m.group(1).strip()
        if "''" in note:
            p = from_italics(note)
            if p:
                yield p
            continue
        it = plain(note)
        if not it or re.search(r"\d|\[|:", it) or len(it.split()) > 25 or EXPLAIN.match(it):
            continue
        it = re.split(r";|\bcioè\b|\bossia\b", it)[0].strip(" .,:")
        if it.count("(") != it.count(")"):
            it = it.split("(")[0].strip(" .,:")
        head = text[max(0, m.start() - 400):m.start()]
        head = re.split(r"\n|</ref>|<poem>|<br\s*/?>", head)[-1]
        head = re.sub(r"^\s*\d+\.\s*", "", head)
        sc = plain(head)
        if not sc or not similar(sc, it) or sc.lower() == it.lower():
            continue
        if any(w[:1].isupper() for w in W.findall(it)[1:]) and not any(w[:1].isupper() for w in W.findall(sc)[1:]):
            continue
        yield sc, it[:1].upper() + it[1:] if sc[:1].isupper() else it


def keep(sc, it):
    """Drops grammatical abbreviations and comments as refs and verse cut inside a place name in parentheses."""
    return not BADREF.search(it) and sc.count("(") == sc.count(")")


def main():
    if "--download" in sys.argv:
        download()
    rows = []
    with gzip.open(RAW, "rt", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            m = re.search(r"siciliani (I+), 1891\.djvu/(\d+)", p["title"])
            grp = f"pitre-{m.group(1)}:{m.group(2)}" if m else "pitre"
            for sc, it in extract(p["text"]):
                if keep(sc, it):
                    rows.append(("scn", sc, "it", it, "", 0, grp))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")


if __name__ == "__main__":
    main()

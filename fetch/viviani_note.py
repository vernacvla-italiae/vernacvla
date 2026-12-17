"""Footnote glosses of the plays of Raffaele Viviani transcribed on nap.wikisource: each Neapolitan word or
phrase of the text with the Italian gloss of the note ("''Ha pigliato gelusia'': si è ingelosito").

    python fetch/viviani_note.py <data> [--download]

--download finds the pages of the Page namespace (Paggena) of nap.wikisource that hold a <ref> and belong
to the volume "10 commedie" (R. Viviani, ed. V. Venturini and G. Longone Viviani, Napoli, Guida, 2019:
'A musica d' 'e cecate, Circo equestre Sgueglia, Il mastro di forgia, Nullatenenti, Pescatori, Scalo
marittimo, Zingari), and saves their wikitext in raw/pages.json.gz (one request a second).

A note gives the phrase in italics, a colon and the gloss; the gloss is cut at its first full stop or
semicolon (the rest is commentary: "per estensione: sciocco", "Allude all'uso dell'amido"), parentheses
are dropped, and notes that describe instead of translating ("dim. di ...", "frase di incitamento ...",
"qui si gioca sul doppio senso", "Allude alla ...") are left out. clean=0, group = play/page.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://nap.wikisource.org/w/api.php"
DESCRIBE = re.compile(r"(?i)^(dim\.|accr\.|pegg\.|plur\.|plurale|lett\.|letteralmente|cfr|vedi|v\.|frase|espressione|"
                      r"esclamazione|interiezione|imprecazione|termine|modo di dire|voce |parola|allude|allusione|"
                      r"qui |si dice|detto|nome|soprannome|gioco|riferimento|così|come sopra|idem|id\.|"
                      r"forma|deformazione|storpiatura|storpiamento|canzone|verso|sta per|per )")


def api(**p):
    p["format"] = "json"
    for attempt in range(5):
        try:
            req = urllib.request.Request(API, data=urllib.parse.urlencode(p).encode(), headers=UA)
            r = json.load(urllib.request.urlopen(req, timeout=60))
            time.sleep(1)
            return r
        except Exception:
            time.sleep(30 * (attempt + 1))
    sys.exit("nap.wikisource: too many errors, run again later")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    titles, off = [], 0
    while off is not None:
        r = api(action="query", list="search", srsearch='insource:"<ref" Viviani', srnamespace=250,
                srlimit=500, sroffset=off)
        titles += [x["title"] for x in r["query"]["search"] if "Raffaele Viviani" in x["title"]]
        off = r.get("continue", {}).get("sroffset")
    pages = {}
    for i in range(0, len(titles), 50):
        r = api(action="query", prop="revisions", rvprop="content", rvslots="main", formatversion=2,
                titles="|".join(titles[i:i + 50]))
        for p in r["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode()))
    print(len(pages), "pages", file=sys.stderr)


def unwiki(s):
    s = re.sub(r"\{\{[^{}|]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s).replace("'''", "").replace("''", "").replace("|", " ")
    return " ".join(s.replace("’", "'").replace("‘", "'").replace("…", "...").split())


def gloss(note):
    note = note.strip()
    m = re.match(r"''(.+?)''\s*[:.]\s*(.+)$", note, re.S) or re.match(r"([^:]{1,80}):\s*(.+)$", unwiki(note), re.S)
    if not m:
        return None
    text, ref = unwiki(m.group(1)).strip(" :,"), unwiki(m.group(2))
    if DESCRIBE.match(ref):
        return None
    ref = re.sub(r"\s*\([^)]*\)", "", ref)
    ref = re.split(r"(?<!\b[A-Za-z])\.\s|;\s|\.$|,? per estensione|[.!?]? ?Cioè|, ossia|, così", ref)[0]
    ref = ref.strip(" ,:.")
    if not text or not ref or len(text.split()) > 15 or len(ref.split()) > 20:
        return None
    if re.search(r"\d{3}|ISBN|https?:", text + ref):
        return None
    return text, ref


def rows(raw):
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    for title in sorted(pages, key=lambda t: (t.rsplit("/", 1)[0], int(t.rsplit("/", 1)[1]))):
        play = re.sub(r"^Paggena:(.*?) - Raffaele Viviani.*$", r"\1", title.rsplit("/", 1)[0])
        for note in re.findall(r"<ref[^>/]*>(.*?)</ref>", pages[title], re.S):
            g = gloss(note)
            if g:
                yield "nap", g[0], "it", g[1], "", 0, f"{play}/{title.rsplit('/', 1)[1]}"


def main():
    d = data_dir() / "napoletano/viviani-note"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))


if __name__ == "__main__":
    main()

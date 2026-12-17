"""Belli's own glosses to his Sonetti romaneschi (ed. Luigi Morandi, Città di Castello, Lapi, 1886-89, 6
volumes), from the proofread transcription of it.wikisource (pages "Pagina:Sonetti romaneschi I.djvu/..." to
"VI.djvu"). Belli put a footnote under many words and phrases of the sonnets with their Italian ("Disce<ref>
Dicono, dicesi.</ref>", "Ogni cuarvorta che cce va a ffasciolo,<ref>Ogni qualvolta ci piaccia.</ref>"); Morandi's
additions are in square brackets. A note becomes a pair when its Romanesco span can be found: the span is the
suffix of the verse before the note marker (not crossing a previous note or a sentence break) most similar to
the first rendering of the note, after a rough Romanesco-to-Italian spelling normalisation (doubled initials,
j, r/l before a consonant, nn/nd), and the similarity must reach 0.55. A one-word note on a lowercase word is
also kept when no span is similar enough ("la mammana<ref>Levatrice.</ref>" gives "mammana" / "Levatrice").
Notes that explain rather than translate (historical, long, cross-references, digits) are left out. Many pairs
are single words, i.e., spelling and morphology rather than syntax. lang cit, clean=0, group = volume/page.

    python fetch/belli_sonetti.py <data> [--download]
"""
import difflib, gzip, json, re, sys, time, unicodedata, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = pathlib.Path(args[0] if args else pathlib.Path(__file__).resolve().parents[2] / "data") / "comuni" / "belli-sonetti"
RAW = OUT / "raw" / "pages.json.gz"
VOLS = "I II III IV V VI".split()


def api(**q):
    time.sleep(1.1)
    q.update(format="json", formatversion=2)
    return json.loads(urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA),
                                             timeout=120).read())


def download():
    pages = {}
    for vol in VOLS:
        q = dict(action="query", generator="allpages", gapnamespace=108, gapprefix=f"Sonetti romaneschi {vol}.djvu/",
                 gaplimit=50, prop="revisions", rvprop="content", rvslots="main")
        while True:
            d = api(**q)
            for p in d.get("query", {}).get("pages", []):
                if "revisions" in p:
                    pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
            if "continue" not in d:
                break
            q.update(d["continue"])
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode("utf-8")))


def strip(s):
    for _ in range(3):
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]+>", "", s).replace("''", "").replace("&lbrack;", "[").replace("&rbrack;", "]")
    return re.sub(r"\s+", " ", s).strip()


def N(s):
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z ]", " ", s).replace("j", "i").replace("qu", "cu").replace("mb", "m").replace("nd", "n")
    s = re.sub(r"([a-z])\1+", r"\1", s)
    s = re.sub(r"sc(?=[ei])", "c", s)
    s = re.sub(r"[rl](?=[bcdfgmnpqstvz])", "l", s)
    return re.sub(r"\s+", " ", s).strip()


def sim(a, b):
    return difflib.SequenceMatcher(None, N(a), N(b)).ratio()


PUNCT = " ,.;:!?“„”\"—–-«»()’'"
EXPLAIN = re.compile(r"\b(?:cioè|vale|qui|detto|dicesi|allude|intende|chiama|nome|chiesa|via|piazza|papa|"
                     r"cardinale|lat|frase|modo|maniera|specie|sorta|voce|espressione|parola|sonetto)\b", re.I)


STOP = set("var proverbio insomma sino sorta specie bista corri facciamo".split())


def gloss(note):
    """(first rendering of a note, words in the whole note), or None if the note explains rather than
    translates."""
    if "{{nsb" in note or re.search(r"\d", note):
        return None
    g = strip(note)
    m = re.match(r"\[([^\]]*)\]\s*:\s*(.*)", g)
    if m:                                          # "[Farabutte]: disleali.": Morandi's spelling, then the sense
        g = m[2]
    elif g.startswith("["):                        # wholly Morandi's: keep it only if it is a short rendering
        g = g.strip("[] ")
    elif "[" in g:
        g = g[:g.index("[")].strip()
    whole = g.strip(PUNCT + "[]")
    g = re.split(r"(?<=[a-zà-ù])\. |[,;:(]| o ", g)[0].strip(PUNCT)
    if not g or len(g.split()) > 8 or g.startswith(("V.", "Vedi")) or EXPLAIN.search(g):
        return None
    return g.strip("[] "), len(whole.split())


def span(seg, g, short):
    seg = re.split(r"[.!?;:]\s", seg)[-1]          # not across a sentence break
    words = seg.strip(PUNCT).split()
    best = (0.0, None)
    for k in range(1, min(len(words), 12) + 1):
        c = " ".join(words[-k:]).strip(PUNCT)
        s = sim(c, g)
        if s > best[0] + 0.02:
            best = (s, c)
    if best[0] >= 0.55 and (len(g.split()) == 1 or 0.6 <= len(N(best[1])) / max(len(N(g)), 1) <= 1.6):
        return best[1]
    if short and len(g) > 3 and g.lower() not in STOP and words:   # a note of one word only
        w = words[-1].strip(PUNCT)
        if w[:1].islower() and len(w) > 2:
            return w
    return None


def rows():
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    for title in sorted(pages, key=lambda t: (VOLS.index(t.split()[2].split(".")[0]), int(t.rsplit("/", 1)[1]))):
        vol, page = title.split()[2].split(".")[0], title.rsplit("/", 1)[1]
        for poem in re.findall(r"(?s)<poem>(.*?)</poem>", pages[title]):
            for line in poem.split("\n"):
                pos = 0
                for m in re.finditer(r"(?s)<ref>(.*?)</ref>", line):
                    seg, pos = strip(line[pos:m.start()]), m.end()
                    g = gloss(m[1])
                    if not g or not seg:
                        continue
                    g, n = g
                    c = span(seg, g, n == 1)
                    if not c:
                        continue
                    if c[:1].islower():
                        g = g[:1].lower() + g[1:]
                    yield "cit", c, "it", g, "", 0, f"{vol}/{page}"


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(OUT, rows())

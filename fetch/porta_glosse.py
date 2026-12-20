"""Footnote glosses of Carlo Porta's Poesie milanesi on it.wikisource (the annotated edition of the Index
"Porta - Poesie milanesi.djvu", whose cantos of the Inferno porta_inferno.py aligns with Dante), from the
"Pagina:" pages of the Index. (Grossi's Opere poetiche of 1877, the other Milanese Index with notes, has
29 notes, none of them a gloss.)

    python fetch/porta_glosse.py <data> [--download]

The notes repeat the Milanese word or phrase before a colon (or "=") and give its Italian after it
("nedrugava: puliva accuratamente.", "sciager e buell: essere come ceci e trippa, cioè inseparabili.");
a phrase cut with "ecc." ("fass fœura, ecc.: cavarsela onoratamente.") is completed from the verse that
carries the note marker, from the first words of the note to the marker. The Italian is the first clause
of the note, up to a full stop, a semicolon or "cioè", without the prefixes "propriam.", "letteralmente",
"qui vale,", "significa", "cioè", "in gergo," and an etymology "da <word>," ("da gogna, far visacci"); glosses that still
explain ("cioè", "vale,", "detto", "verbo", "da <Name>") or are still Milanese are dropped. Notes that
explain rather than translate (people, places, customs, etymologies: "allude", "voce", "nome", a capital
first letter of the lemma, a long or quoted explanation), Latin or Italian quotations in italics and
notes with numbers are left out. lang lmo, clean=0, group = porta.
"""
import gzip, json, re, sys, time, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
D = data_dir() / "lombardo" / "porta-glosse"
RAW = D / "raw" / "pages.json.gz"
BOOKS = {"porta": "Porta - Poesie milanesi.djvu"}
NSB = {"ppm": "porta"}
W = re.compile(r"[^\W\d_]+")
MILANESE = re.compile(r"\w(?:zada|aa|oeu)\b|œ", re.I)   # a gloss still in Milanese ("Avemaria infilzada")
EXPLAIN = re.compile(r"^(?:allude|allusione|voce|vocabolo|nome|gergo|motto|detto|dicesi|si dice|così|qui|"
                     r"corruzione|diminutivo|accrescitivo|vezzeggiativo|peggiorativo|dal |dallo |dalla |"
                     r"v\.|vedi|cfr|forma|modo|frase|espressione|maschera|soprannome|titolo|specie di|"
                     r"sorta di|era |erano |è |sono |il poeta|l'autore|parola)", re.I)


def api(**q):
    time.sleep(1.1)
    q.update(format="json", formatversion=2)
    req = urllib.request.Request(API + urllib.parse.urlencode(q), headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


def download():
    pages = {}
    for book, index in BOOKS.items():
        titles, cont = [], {}
        while True:
            d = api(action="query", list="allpages", apnamespace=108, apprefix=index + "/", aplimit=500, **cont)
            titles += [p["title"] for p in d["query"]["allpages"]]
            if "continue" not in d:
                break
            cont = {"apcontinue": d["continue"]["apcontinue"]}
        for i in range(0, len(titles), 50):
            d = api(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[i:i + 50]))
            for p in d["query"]["pages"]:
                if "revisions" in p:
                    pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode()))


def clean(s):
    s = re.sub(r"\{\{Ec\|[^|{}]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{(?:Sc|Pt|Wl)\|([^|{}]*)(?:\|[^{}]*)?\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}|<[^>]+>|\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", lambda m: m.group(1) or "", s)
    return " ".join(s.replace("’", "'").split())


def markers(pages):
    """{(book, djvu page, note number): verse line before the marker} for the {{Nsb|...}} markers."""
    out = {}
    for t, s in pages.items():
        for line in s.splitlines():
            for m in re.finditer(r"\{\{Nsb\|(\w+)\|(\d+)\|(\d+)\}\}", line):
                if m[1] in NSB:
                    before = re.sub(r"<ref>\s*$", "", line[:m.start()])
                    out[NSB[m[1]], int(m[2]), int(m[3])] = clean(re.sub(r"<ref>.*?</ref>", "", before)).lstrip(":")
    return out


def notes(pages):
    """(book, page, number or None, note text, verse before the marker or None)."""
    for t, s in pages.items():
        book = next(b for b, i in BOOKS.items() if t == f"Pagina:{i}/" + t.rsplit("/", 1)[1])
        page = int(t.rsplit("/", 1)[1])
        for m in re.finditer(r'<section begin="(\d+)"\s*/>(.*?)<section end="\1"\s*/>', s, re.S):
            yield book, page, int(m[1]), m[2], None
        for line in s.splitlines():
            for m in re.finditer(r"<ref>(.*?)</ref>", line):
                if "{{Nsb" not in m[1]:
                    yield book, page, None, m[1], clean(re.sub(r"<ref>.*?</ref>", "", line[:m.start()])).lstrip(":")


def pair(note, verse):
    if "''" in note.split(":")[0].split("=")[0]:
        return None                                    # a quotation in italics (Latin, Italian)
    n = clean(note)
    m = re.match(r"([^:=]{1,60}?)\s*[:=]\s+(.+)", n)
    if not m:
        return None
    lemma, gloss = m[1].strip(" ,;"), m[2]
    if re.search(r",?\s*ecc\.?$", lemma):
        stem = re.sub(r",?\s*ecc\.?$", "", lemma).strip()
        if not verse or stem.lower() not in verse.lower():
            return None
        lemma = verse[verse.lower().rindex(stem.lower()):].strip(" ,;:.!?")
    if not lemma or lemma[0].isupper() or re.search(r"\d|\(|\)|\"|“", lemma) or len(W.findall(lemma)) > 10:
        return None
    gloss = gloss.strip()
    while True:                                        # "qui vale, ...", "significa ...", "da gogna, ..." (etymology)
        g = re.sub(r"^(?:propriam(?:ente)?\.?|letteralm(?:ente)?\.?|lett\.|qui|vale,?|significa|cioè|in gergo,|"
                   r"da [^\W\d_]+'?(?:\s*[^\W\d_]+'?){0,2},)\s*", "", gloss, flags=re.I)
        if g == gloss:
            break
        gloss = g
    gloss = re.split(r"\s*(?:[;.:]\s|[;.:]$|,?\s+cioè\b|\s+—|\s+\()", gloss)[0].strip(" ,.;:\"“”'")
    if not gloss or EXPLAIN.match(gloss) or re.search(r"\d|''|[\"“”«»]|\bnota\b|\bA\.\)", gloss) \
            or re.search(r"\b(?:cioè|vale,|detto|verbo|sost|agg)\b|^vale\b|\b[Dd]a [A-Z]", gloss) or MILANESE.search(gloss):
        return None
    wl, wg = W.findall(lemma), W.findall(gloss)
    if not wl or not wg or len(wg) > 12 or len(wg) > 3 * len(wl) + 4 or gloss.lower() == lemma.lower():
        return None
    return lemma, gloss


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    pages = json.loads(gzip.decompress(RAW.read_bytes()))
    mk = markers(pages)
    rows = []
    for book, page, num, note, verse in notes(pages):
        if verse is None and num is not None:
            verse = mk.get((book, page, num))
        p = pair(note, verse)
        if p:
            rows.append(("lmo", p[0], "it", p[1], "", 0, book))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

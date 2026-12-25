"""Goldoni's own footnotes to the Venetian lines of his plays, in the Opere complete (Venezia, Municipio, 1907-1930)
transcribed on it.wikisource: Goldoni glossed for non-Venetian readers the dialect words and phrases of his
characters ("Fia<ref>Figlia.</ref> mia", "Co giera<ref>Quando io era.</ref> sola"), and each note gives the
Venetian span before its marker with the Italian of the note.

    python fetch/goldoni_note.py <data> [--download]

--download reads the "Pagina:" pages of the 28 volumes (Index "Goldoni - Opere complete, Venezia <year>, <vol>.djvu"),
50 pages a request, one request a second, and keeps the wikitext of the pages that have a <ref> in
raw/pages.jsonl.gz; a page already there is not fetched again (about 15,600 pages, some 6 minutes).

The note marker closes the glossed span but nothing marks where it starts, so the span is the run of words
between the marker and the nearest boundary before it (a punctuation mark, an earlier note, the speaker's name,
the start of the line), and the pair is kept only when that run has about as many words as the gloss: exactly
one word for a one-word gloss, otherwise (glosses of up to 4 words) between the gloss length minus 1 and plus 1 (a run of 4 or more words
is cut to the gloss length only for glosses of one or two words; a gloss "a, b, c" counts as the length of
"a"), and a span of several words must share a stem (first 3 letters) of a content word
with its gloss. The gloss is the first clause of the note (up to ";" or
"cioè"). Left out: notes that explain rather than translate (EXPLAIN below, longer than 8 words, with digits, a colon
or a capitalised word after the first, i.e. names), editor's notes in brackets or italics, notes on lines with no Venetian word (Italian plays, Latin, the
Bolognese or Neapolitan masks), and spans equal to the gloss. lang vec, clean=0, group = volume:page.
"""
import gzip, json, re, sys, time, unicodedata, urllib.parse, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php?"
PREFIX = "Goldoni - Opere complete"
D = data_dir() / "veneto" / "goldoni-note"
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


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if RAW.exists():
        with gzip.open(RAW, "rt", encoding="utf-8") as f:
            done = {json.loads(l)["title"] for l in f}
    seen = set(done)
    cont = {}
    while True:
        r = api(action="query", generator="allpages", gapnamespace=108, gapprefix=PREFIX, gaplimit=50,
                prop="revisions", rvprop="content", rvslots="main", **cont)
        with gzip.open(RAW, "at", encoding="utf-8") as f:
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


VEN = {"xe", "xè", "ghe", "gh", "sior", "siora", "cossa", "mo", "gnanca", "deboto", "mi", "ti", "el", "i", "co",
       "nu", "vu", "sto", "sta", "sti", "ste", "fio", "fia", "putto", "putta", "zo", "son", "semo", "xelo", "no",
       "ghe", "anca", "adesso", "cussì", "cusì", "via", "caro", "cara", "lu", "ela", "élo", "éla", "sè", "go", "ga",
       "gh'ho", "gh'è", "dise", "dir", "far", "andar", "vegnir", "star", "aver", "esser", "zorno", "puta", "puto",
       "paron", "parona", "fradelo", "fradello", "mare", "pare", "donca", "seguro", "bisogna", "tanto", "squasi"}
EXPLAIN = re.compile(r"^(?:allude|allusione|voce|vocabolo|nome|gergo|motto|detto|dicesi|si dice|così|qui |"
                     r"corruzione|diminutivo|accrescitivo|vezzeggiativo|peggiorativo|dal |dallo |dalla |"
                     r"v\.|vedi|cfr|forma|modo|frase|espressione|maschera|soprannome|titolo|specie di|"
                     r"sorta di|era |erano |è |sono |il poeta|l'autore|parola|lo stesso|intendi|ed\.|"
                     r"luogo|termine|verso|proverbio|nota|lat\.|lett\.|letteralm|ironic|scherz|abbrev|"
                     r"sinonimo|idem|id\.|come sopra|vale |significa|intende|da autor|indica|equivale)", re.I)
W = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]*)?")


def plain(s):
    s = re.sub(r"\{\{[Pp]t\|[^|{}]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{(?:Sc|sc|Smaller|smaller|Larger|larger|Wl|wl)\|([^{}|]*)(?:\|[^{}]*)?\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", " ", s)
    s = re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]*>", " ", s).replace("'''", "").replace("''", "")
    return " ".join(s.split())


def gloss_of(note):
    if re.search(r"\d|\[|^''", note.strip()):
        return None
    g = plain(note)
    g = re.split(r";|\bcioè\b|\(|\bVedi\b|\bV\.\s", g)[0].strip(" .,:!?«»\"")
    words = W.findall(g)
    if not words or len(words) > 8 or EXPLAIN.match(g) or len(plain(note).split()) > 25 or ":" in g:
        return None
    if any(w[:1].isupper() for w in words[1:]):          # names of people, places, papers
        return None
    return g


BOUND = re.compile(r"[.,;:!?()«»\"“”—–\n]|</ref>|\}\}|^\s*[A-Z][A-Z'’ .]{2,}\s")


def span_before(text, end):
    """The run of words before position end, back to the nearest boundary."""
    head = text[max(0, end - 300):end]
    cut = 0
    for m in BOUND.finditer(head):
        cut = m.end()
    run = head[cut:]
    run = re.sub(r"^\s*(?:[A-ZÀ-Ý][A-ZÀ-Ý'’]+\s+)+", "", run)      # a speaker name in capitals
    return plain(run), plain(head)


EDITOR = re.compile(r"\b(?:qui|vuol dire|volgare|bettin|ediz|zatta|paperini|pasquali|var|cod|ms|sopra|sotto|"
                    r"nel senso|per dire|anticamente|oggi|detto|detta|dicevasi|bett|comunemente|testo|forse|aug|metafora|dimin|accresc)\b|[»«]|^da ", re.I)


STOP = {"la", "le", "il", "i", "el", "lo", "gli", "un", "una", "uno", "di", "de", "del", "a", "e", "o", "in", "per",
        "da", "al", "si", "se", "me", "mi", "ti", "te", "ve", "vi", "ne", "no", "non", "ch", "che", "co", "con"}


def stem(w):
    w = unicodedata.normalize("NFD", w.lower())
    return "".join(c for c in w if not unicodedata.combining(c))[:3]


def extract(text):
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S)
    for m in re.finditer(r"<ref(?:\s[^>/]*)?>(.*?)</ref>", text, re.S):
        g = gloss_of(m.group(1))
        if not g or EDITOR.search(g):
            continue
        run, line = span_before(text, m.start())
        rw = W.findall(run)
        n = len(W.findall(g.split(",")[0]))            # "Rigattiere, venditore di ...": synonyms of one word
        if not rw or not n:
            continue
        if n == 1:
            span = [run.split()[-1]] if run.split() else []
        elif n <= 2 and len(rw) >= 4:
            span = run.split()[-n:]
        elif n <= 4 and n - 1 <= len(rw) <= n + 1:
            span = run.split()
        else:
            continue
        # a span of several words must share a content-word stem with its gloss ("Al pan de casa", "Il pane di casa")
        if len(span) > 1 and not ({stem(w) for w in W.findall(" ".join(span)) if w.lower() not in STOP}
                                  & {stem(w) for w in W.findall(g) if w.lower() not in STOP}):
            continue
        span = " ".join(span).strip(" .,;:!?")
        if g.lower().startswith(span.lower() + ","):   # "gastaldo, custode della casa"
            g = g[len(span) + 1:].strip()
        lw = {w.lower() for w in W.findall(line)}
        if not span or not g or not (lw & VEN) or span.lower() == g.lower():
            continue
        if span[:1].isupper() and not g[:1].isupper():
            g = g[:1].upper() + g[1:]
        elif span[:1].islower() and g[:1].isupper() and not (len(g.split()[0]) > 1 and g.split()[0].isupper()):
            g = g[:1].lower() + g[1:]
        yield span, g


def main():
    if "--download" in sys.argv:
        download()
    rows = []
    with gzip.open(RAW, "rt", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            m = re.search(r"Venezia \d+, ([IVXL]+)\.djvu/(\d+)", p["title"])
            grp = f"goldoni:{m.group(1)}:{m.group(2)}" if m else "goldoni"
            for span, g in extract(p["text"]):
                rows.append(("vec", span, "it", g, "", 0, grp))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")


if __name__ == "__main__":
    main()

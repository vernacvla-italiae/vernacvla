"""Italian glosses of Venetian words and phrases on vec.wikisource: the footnotes of the editions transcribed there
and the small glossaries printed at the end of some anthologies.

    python fetch/vecwikisource_glosse.py <data> [--download]

--download fetches the dump vecwikisource-latest-pages-articles.xml.bz2 (about 6 MB) and keeps in
raw/pages.jsonl.gz only the pages used below (those with a footnote, and the glossary pages); the 17 glossary
pages of Il vespaio stuzzicato, which vec.wikisource only transcludes, are read from it.wikisource.

Three kinds of pairs, group = kind:work:
  (i) notes that repeat the dialect word or phrase in italics and give its Italian after it, as most editors of
      the 19th and early 20th century do ("''s'ciafe'', schiaffi", "''Busete:'' occhielli", "''ponsar'' -
      riposare"); a note may gloss several items. The Italian is the first clause of the gloss; notes that
      explain rather than translate (people, places, customs, etymologies) are left out with the same filter as
      fetch/goldoni_note.py;
  (ii) plain notes that only give the Italian of the words before the marker, as in Goldoni's own notes
      ("Fia<ref>Figlia.</ref> mia"); the span is found as in fetch/goldoni_note.py;
  (iii) the two-column glossaries "Vocabolario veneto-toscano" of the Raccolta di poesie in dialetto veneziano
      (1845) and of the Collezione delle migliori opere scritte in dialetto veneziano (vol. 3 and 5, 1817), the
      glossary of the Poesie of Lodovico Pastò, and the "Dilucidazione d'alcune voci" and "Modi figurati, e frasi
      Veneziane dilucidate" of Il vespaio stuzzicato (1756); one pair per row, Italian up to the first ";".
Mostly words and short phrases; old Venetian, Paduan pavano, Veronese and Triestine are all filed as vec.
lang vec, clean=0.
"""
import bz2, gzip, html, json, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from goldoni_note import EXPLAIN, W, plain, extract as plain_notes

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DUMP = "https://dumps.wikimedia.org/vecwikisource/latest/vecwikisource-latest-pages-articles.xml.bz2"
D = data_dir() / "veneto" / "vecwikisource-glosse"
RAW = D / "raw" / "pages.jsonl.gz"
GLOSSARIES = {
    r"Pagina:Raccolta di poesie in dialetto veneziano 1845\.djvu/50[1-4]$": "raccolta-1845",
    r"Pagina:Collezione delle migliori opere scritte in dialetto veneziano 3\.djvu/(?:99|10[0-5])$": "collezione-3",
    r"Pagina:Collezione delle migliori opere scritte in dialetto veneziano 5\.djvu/": "collezione-5",
    r"Pagina:Poesie edite ed inedite de Lodovico Pastò venezian\.djvu/": "pasto",
    r"Pagina:Il vespaio stuzzicato\.djvu/(?:19[89]|20\d|21[0-4])$": "vespaio",
}
VESPAIO = "https://it.wikisource.org/w/index.php?action=raw&title=Pagina:Il_vespaio_stuzzicato.djvu/"


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(DUMP, headers=UA)
    xml = bz2.decompress(urllib.request.urlopen(req, timeout=600).read()).decode("utf-8")
    n = 0
    with gzip.open(RAW, "wt", encoding="utf-8") as f:
        for title, ns, text in re.findall(r"<title>(.*?)</title>\s*<ns>(\d+)</ns>.*?<text[^>]*>(.*?)</text>", xml, re.S):
            title, text = html.unescape(title), html.unescape(text)
            if ns not in ("0", "102"):
                continue
            if "{{iwpage" in text:
                continue
            if re.search(r"<ref[ >]", text) or any(re.match(p, title) for p in GLOSSARIES):
                f.write(json.dumps({"title": title, "ns": ns, "text": text}, ensure_ascii=False) + "\n")
                n += 1
        # the vec.wikisource pages of Il vespaio stuzzicato only transclude it.wikisource ({{iwpage|it}})
        for i in range(198, 215):
            time.sleep(1.05)
            text = urllib.request.urlopen(urllib.request.Request(VESPAIO + str(i), headers=UA), timeout=60).read()
            f.write(json.dumps({"title": f"Pagina:Il vespaio stuzzicato.djvu/{i}", "ns": "102",
                                "text": text.decode("utf-8")}, ensure_ascii=False) + "\n")
    print(n, "pages kept", file=sys.stderr)

WRONG = {("avrete", "ed"), ("fa", "come"), ("lì", "ella")}


def first_clause(g):
    g = plain(g)
    g = re.split(r";|\bcioè\b|\(|\bVedi\b|\bV\.\s|\.\s|\.$", g)[0]
    g = re.sub(r"[,\s]+(?:da|di|de|a|e|o|che|del|dal|dalla|della|il|la|lo|per|in)$", "", g.strip())   # cut clause
    return g.strip(" .,:!?«»\"“”'’-—–―=")


# glosses that are not Italian equivalents ("''niovo'', per ''nuovo''" names a variant form; "nel senso
# di", "per non dire" introduce a paraphrase; "verbo", "sost." are labels) and titles of works
NOT_EQ = re.compile(r"^(?:per|invece di|anziché|anziche|in luogo di|come|o|ossia|cioè|vedi|v)$|^(?:per non dire|"
                    r"nel senso di|in senso|detto di|detto per|riferito|si riferisce|qui per|qui vale|qui sta|"
                    r"usato|usata|adoperato|raccolt[io]|pubblicat[oaie]|stampat[oaie]|edit[oaie]|canti popolari|"
                    r"poesie|nome d|cognome|soprannome|villaggio|paese|frazione|contrada|chiesa|calle|campo|rio)\b", re.I)
LABEL_TAIL = re.compile(r",?\s*(?:nome proprio|verbo|sost(?:antivo)?\.?|agg(?:ettivo)?\.?|avv(?:erbio)?\.?|s\.\s*[mf]\.?)$", re.I)
FUNC1 = {"per", "di", "a", "da", "in", "con", "che", "il", "la", "lo", "le", "gli", "i", "e", "o", "un", "una", "del",
         "nel", "al", "come", "non", "se", "ma", "si"}


def good_gloss(g, lemma):
    if not g or re.search(r"\d", g) or len(W.findall(g)) > 8 or EXPLAIN.match(g) or NOT_EQ.match(g):
        return False
    ws = [w.lower() for w in W.findall(g)]
    if not ws or (len(ws) == 1 and ws[0] in FUNC1) or g.lower() == lemma.lower():
        return False
    if len(W.findall(lemma)) == 1 and len(ws) >= 5:
        return False                          # one word glossed by a sentence: an explanation
    return True


ITEM = re.compile(r"'{2,3}([^'\n]+?)'{2,3}\s*(?:[:,=]|[-–—―]|\s)\s*([^'\n]+?)(?=(?:[;.]\s*)?'{2}|$)", re.S)


def lemma_notes(note):
    """(lemma, gloss) for each item of a note written ''lemma'' gloss."""
    note = note.strip()
    if not note.startswith("''"):
        return
    note = re.sub(r"<[^>]*>", " ", note)
    for m in ITEM.finditer(note):
        lemma = LABEL_TAIL.sub("", plain(m.group(1)).strip(" .,:;=-—–")).strip(" .,:;")
        g = first_clause(m.group(2))
        if re.match(r"\s*(?:per|invece di|in luogo di|anziché)\s*'{2}", m.group(2)):
            continue                          # "''niovo'', per ''nuovo''": a variant form, not a gloss
        if not lemma or len(W.findall(lemma)) > 10 or re.search(r"\d", lemma):
            continue
        if all(w[:1].isupper() for w in W.findall(lemma)) and len(W.findall(lemma)) > 0 and lemma.lower() not in g.lower():
            # proper names and places
            if not (len(W.findall(lemma)) == 1 and g[:1].islower()):
                continue
        if good_gloss(g, lemma):
            yield lemma, g


ROW = re.compile(r"^\|+\s*(?:width=[^|]*\|)?\s*(?:style=[^|]*\|)?\s*([^|\n]+?)\s*\|\|\s*(?:style=[^|]*\|)?\s*([^|\n]+?)\s*$", re.M)


def glossary_rows(text):
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S)
    text = re.sub(r'\|width="?\d+%"?\s*\|', "|", text)
    for m in ROW.finditer(text):
        a, b = LABEL_TAIL.sub("", plain(m.group(1)).strip(" .,:;-—–")).strip(" .,:;-—–"), m.group(2)   # "-Dao": the row mark of the wiki table
        b = re.sub(r"<br\s*/?>.*", "", b)
        g = first_clause(b)
        if a and g and not re.search(r"\d|span|rowspan", a + g) and len(W.findall(a)) <= 10 and good_gloss(g, a):
            yield a, g


def work(title):
    t = re.sub(r"^Pagina:", "", title)
    return re.sub(r"\.(djvu|pdf)(/\d+)?$|/.*$", "", t)


def main():
    if "--download" in sys.argv:
        download()
    rows = []
    with gzip.open(RAW, "rt", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            title, text = p["title"], p["text"]
            kind = next((v for k, v in GLOSSARIES.items() if re.match(k, title)), None)
            if kind and not re.search(r"<ref", text):
                for a, g in glossary_rows(text):
                    rows.append(("vec", a, "it", g, "", 0, "glossario:" + kind))
                continue
            if p["ns"] == "0" and "<pages" in text:
                continue                          # the text is in the Pagina: pages
            w = work(title)
            body = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S)
            for note in re.findall(r"<ref(?:\s[^>/]*)?>(.*?)</ref>", body, re.S):
                for lemma, g in lemma_notes(note):
                    rows.append(("vec", lemma, "it", g, "", 0, "nota:" + w))
            for span, g in plain_notes(text):
                rows.append(("vec", span, "it", g, "", 0, "nota-goldoniana:" + w))
            if kind:
                for a, g in glossary_rows(text):
                    rows.append(("vec", a, "it", g, "", 0, "glossario:" + kind))
    # "- caro el mio zazzaron": the row mark of a wiki table glued to the form; and the rows that the check of
    # 01/01/2027 found wrong on the page ("avrete = ed", Italian on both sides; "fa = come" glosses "co fa";
    # "lì = ella" is said by Raimondo, who speaks Bolognese)
    rows = [(l, re.sub(r"^[-—–]\s*", "", a), pv, g, *r) for l, a, pv, g, *r in rows if (a, g) not in WRONG]
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")


if __name__ == "__main__":
    main()

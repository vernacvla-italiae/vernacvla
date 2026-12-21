"""Grazia Deledda's footnotes to the Sardinian words, sayings and songs in her novels and stories, as transcribed on
it.wikisource: the Sardinian is printed in italics (or in quotes, or spaced) and the note gives its Italian
("ad un tratto un gigante sorse sul ''patiu''<ref>Il cortile ...</ref>"; "''ogni piccola macchia porta
orecchie.''<ref>Proverbio sardo.</ref>"; "<ref>Proverbio sardo: ''cada mattichedda juchet oricredda.''</ref>"),
and the songs are followed by a note with their translation, line by line separated by dashes.

    python fetch/deledda_note.py [<data>] [--download]

--download reads the "Pagina:" pages of the Deledda indexes of it.wikisource (INDEXES below), 50 a request, one
request a second, and keeps in raw/pages.jsonl.gz the pages that have a footnote (resumable on the titles kept;
pages without notes are fetched again on a second run, about 10 minutes in all).

Pairs: (i) a span in italics, quotes or spacing right before a note that is a short rendering (at most 8 words
after cutting at ";", ", o meglio", ", cioè"; not an explanation), the span looking Sardinian (a Sardinian
function word or ending), which drops the Romagnol and Italian words of the novels set elsewhere; (ii) a note
"Proverbio sardo: ''X''" with the Italian sentence before its marker; (iii) a song of several lines before a note
whose translation has as many parts (split at dashes or line breaks), paired line by line. Names and notes that
explain are left out. lang srd (the Logudorese of Nuoro, with a few Gallurese words from the novels set in
Gallura), clean=0, group = deledda-<book>:<page>.
"""
import gzip, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402
import pitre_canti_note as wsdl  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
D = DATA / "sardo" / "deledda-note"
RAW = D / "raw" / "pages.jsonl.gz"
INDEXES = ["Deledda - ", "Fior di Sardegna (Racconti)", "Il Dio dei viventi", "La madre (1920)", "L'edera (dramma)",
           "Naufraghi in porto", "Dopo il divorzio", "L'ombra del passato", "Sino al confine", "Il tesoro.djvu",
           "Racconti sardi", "Anime oneste", "L'edera (romanzo)", "La regina delle tenebre", "Annalena Bilsini"]

W = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]*)?")
SRD_WORDS = {"su", "sa", "sos", "sas", "s", "est", "chi", "chin", "cun", "de", "e", "a", "in", "non", "bi", "mi",
             "ti", "deo", "eo", "tue", "ite", "it", "ses", "sun", "sunt", "hat", "han", "hana", "como", "cando",
             "dae", "pro", "prò", "che", "nos", "bos", "ca", "custu", "custa", "cussu", "cudda", "cuddu", "mannu",
             "manna", "bonu", "bona", "tzia", "tziu", "zia", "ziu", "ajò", "eja", "nono", "mama", "babbu"}
SRD_END = re.compile(r"(?:u|os|as|es|at|ant|ent|int|ados|adas|idos|idas|eddu|edda|ittu|itta|zu|za|rju|rja|"
                     r"oju|orju|orza|ore|ale|one|ana|anu|inu|ina)$", re.I)
EXPLAIN = re.compile(r"^(?:allude|allusione|voce|vocabolo|nome|gergo|motto|detto|dicesi|si dice|così|qui |"
                     r"corruzione|diminutivo|accrescitivo|dal |dallo |dalla |v\.|vedi|cfr|forma|modo|frase|"
                     r"espressione|soprannome|titolo|specie di|sorta di|una sorta|una specie|era |erano |è |sono |"
                     r"parola|lo stesso|intendi|luogo|termine|verso|proverbio|nota|lat\.|lett|ironic|scherz|"
                     r"usanza|uso |costume|in sardegna|i sardi|il popolo|come il|come la|vedasi|si chiama|"
                     r"chiamasi|chiamano|chiamato|chiamata|così si|le donne|gli uomini|in alcuni|nei paesi|"
                     r"letteralmente|tradotto|traduzione|abbreviativo|vezzeggiativo|ancora una volta|cancellat)",
                     re.I)


def plain(s):
    s = re.sub(r"\{\{[Pp]t\|[^|{}]*\|([^{}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{(?:[Ss]paziato|Sc|sc|Smaller|smaller|Larger|larger|Wl|wl|Ec|ec|AutoreCitato)\|"
               r"(?:[^{}|]*\|)?([^{}|]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", " ", s)
    s = re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[\[([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]*>", " ", s).replace("'''", "").replace("''", "")
    s = s.replace("’", "'").replace(":::", " ").replace("::", " ")
    return " ".join(s.split()).strip(" .,;:!?«»\"“”„—–-")


def sardinian(x):
    ws = [w.lower().replace("’", "'") for w in W.findall(x)]
    if not ws:
        return False
    hits = sum(1 for w in ws if w.split("'")[0] in SRD_WORDS or SRD_END.search(w.split("'")[-1] or w))
    return hits >= max(1, len(ws) // 2)


def gloss(note):
    g = plain(note)
    if not g or re.search(r"\d", g) or EXPLAIN.match(g):
        return None
    g = re.split(r";|, o meglio|, cioè|\bcioè\b|\(|: ", g)[0].strip(" .,:)")
    ws = W.findall(g)
    if not ws or len(ws) > 8 or any(w[:1].isupper() for w in ws[1:]):
        return None
    return g


SPAN = re.compile(r"(?:''([^'\n]+?)''|«([^»\n]+)»|“([^”„\n]+)[”„]|\{\{[Ss]paziato\|([^{}|]+)\}\})\s*[.,;:!?]*\s*$")


def extract(text):
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S)
    for m in re.finditer(r"<ref(?:\s[^>/]*)?>(.*?)</ref>", text, re.S):
        note, head = m.group(1).strip(), text[max(0, m.start() - 1500):m.start()]
        pv = re.match(r"^(?:Proverbio|Detto|Motto) sardo\s*[:,]\s*''([^']+)''", note)
        if pv:                                               # (ii) the Sardinian in the note, Italian before
            it = re.split(r"[.!?»—«:]\s+(?=[^.!?]*$)|\n|''|<ref|</ref>", head.rstrip(" .!?'"))[-1]
            sc, it = plain(pv.group(1)), plain(it)
            if sc and it and sardinian(sc) and 0.5 <= len(W.findall(sc)) / max(1, len(W.findall(it))) <= 2:
                yield sc, it[:1].upper() + it[1:] if sc[:1].isupper() else it
            continue
        sm = SPAN.search(head)
        if sm:                                               # (i) and (iii)
            span = next(g for g in sm.groups() if g)
            lines = [l for l in re.split(r"''\s*\n+\s*:*\s*''|\n+", head[sm.start():]) if plain(l)]
            # a song: several lines in italics before the note
            block = re.search(r"((?:^:*\s*''[^\n]+''[^\n]*\n?){2,})\s*$", head.rstrip() + "\n", re.M)
            if block:
                sl = [plain(l) for l in block.group(1).splitlines() if plain(l)]
                tl = [plain(t) for t in re.split(r"\s+[—–]\s+|\n+", note) if plain(t)]
                if len(sl) >= 2 and len(sl) == len(tl) and sardinian(" ".join(sl)):
                    for a, b in zip(sl, tl):
                        yield a, b
                    continue
            sc = plain(span)
            g = gloss(note)
            if not sc or not g or sc.lower().endswith("zione") or len(W.findall(sc)) > 12 or not sardinian(sc) or sc.lower() == g.lower():
                continue
            if g.lower().startswith(sc.lower() + " o ") or g.lower().startswith(sc.lower() + ","):
                continue
            if sc[:1].isupper() and len(W.findall(sc)) == 1 and g[:1].isupper() and len(W.findall(g)) == 1 \
                    and not sm.group(1):
                continue
            yield sc, g
            continue
        # a song in a <poem> block right before the note, translation split at dashes
        pm = re.search(r"<poem>((?:(?!</?poem>).)*)</poem>\s*$", head, re.S)
        if pm:
            sl = [plain(l) for l in pm.group(1).splitlines() if plain(l)]
            tl = [plain(t) for t in re.split(r"\s+[—–]\s+|\n+", note) if plain(t)]
            if len(sl) >= 2 and len(sl) == len(tl) and sardinian(" ".join(sl)):
                for a, b in zip(sl, tl):
                    yield a, b


def main():
    if "--download" in sys.argv:
        for pre in INDEXES:
            wsdl.download(pre, RAW)
        keep = [l for l in gzip.open(RAW, "rt", encoding="utf-8") if re.search(r"<ref[ >]", json.loads(l)["text"])]
        with gzip.open(RAW, "wt", encoding="utf-8") as f:
            f.writelines(keep)
    rows = []
    with gzip.open(RAW, "rt", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            book = re.sub(r"^Pagina:(?:Deledda - )?", "", p["title"]).split(",")[0].split(".djvu")[0]
            grp = "deledda-" + re.sub(r"\W+", "-", book.lower()).strip("-") + ":" + p["title"].rsplit("/", 1)[-1]
            for sc, it in extract(p["text"]):
                rows.append(("srd", sc, "it", it, "", 0, grp))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")


if __name__ == "__main__":
    main()

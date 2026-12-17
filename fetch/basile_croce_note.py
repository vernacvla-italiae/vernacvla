"""Footnote glosses of B. Croce's edition of G. B. Basile, Lo cunto de li cunti, vol. 1 (Napoli, 1891), as
transcribed on it.wikisource: each Neapolitan word of the text with Croce's Italian gloss in the note
("mperecuoccolo", "In alto"; "tiella", "Padella").

    python fetch/basile_croce_note.py <data> [--download]

--download saves the wikitext of all the pages of the Index "Basile - Lu cunto de li cunti, Vol.I.djvu"
in raw/pages.json.gz (one request a second).

Only the pages of Basile's text are read (running head "Lo cunto de li cunti", "Ntroduzzione" or "Jornata
..."), not Croce's introduction. Two kinds of note are taken: (i) a note that opens with the word in
italics and a comma or colon ("''Mierche'', impronte di ferite."), giving that word and the gloss up to
the first full stop or semicolon; (ii) a note of one word ("Tarlo.", "Propr.: beccò."), paired with the
word of the text just before the note mark. Longer notes are left out, since the span of the text they
gloss is not marked (a note "Broccoli soffritti in olio" glosses "torza strascinate", two words back); a one-word note
that is an infinitive after a word that is not, or the reverse, is left out for the same reason; and
so are references, variants of the first edition ("(EO) ''stentaro''") and comments ("Frase proverbiale",
"Allude ..."). 17th-century Neapolitan; clean=0, group = djvu page.
"""
import gzip, json, re, sys, time, pathlib, urllib.parse, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
API = "https://it.wikisource.org/w/api.php"
PREFIX = "Basile - Lu cunto de li cunti, Vol.I.djvu"
TEXT_HEAD = re.compile(r"(?i)lo cunto de li cunti|ntroduzzione|jornata")
COMMENT = re.compile(r"(?i)^(cfr|v\.|vedi|frase|allude|si dice|qui |cioè|propr\.\s*$|id\.|ivi|così|sinonim|"
                     r"modo|nome|soprannome|giuoco|gioco|due |tre |altro|altra|specie|sorta|forse|"
                     r"pare|probabilmente|corrisponde|lo stesso|la stessa|ripete|bisticcio|equivoco|"
                     r"proverbio|motto|voce|parola|termine)")


ABBREV = set("metaf fig scherz iron ironic dim dimin accr pegg plur sing idem ivi furb volg".split())


def verb_mismatch(text, ref):
    """A one-word gloss that is an infinitive after a word that is not one: the note glosses a locution."""
    inf = re.compile(r"(?i)(?:are|ere|ire|arsi|ersi|irsi|rre)$")
    return bool(inf.search(ref)) != bool(re.search(r"(?i)(?:[àèéìò]|are|ere|ire|arse|erse|irse|arese|erese|"
                                                   r"irese|à|ì)(?:se|le|lo|la|ne|nce|ce)?$", text))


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
    sys.exit("it.wikisource: too many errors, run again later")


def download(raw):
    raw.mkdir(parents=True, exist_ok=True)
    titles, cont = [], {}
    while True:
        r = api(action="query", list="allpages", apnamespace=108, apprefix=PREFIX, aplimit=500, **cont)
        titles += [x["title"] for x in r["query"]["allpages"]]
        if "continue" not in r:
            break
        cont = {"apcontinue": r["continue"]["apcontinue"]}
    pages = {}
    for i in range(0, len(titles), 50):
        r = api(action="query", prop="revisions", rvprop="content", rvslots="main", formatversion=2,
                titles="|".join(titles[i:i + 50]))
        for p in r["query"]["pages"]:
            if "revisions" in p:
                pages[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
    (raw / "pages.json.gz").write_bytes(gzip.compress(json.dumps(pages, ensure_ascii=False).encode()))


def unwiki(s):
    s = re.sub(r"<ref[^>/]*>.*?</ref>|<ref[^>]*/>", " ", s, flags=re.S)
    for _ in range(3):
        s = re.sub(r"\{\{[^{}|]*\|([^{}|]*)(?:\|[^{}]*)?\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", " ", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<[^>]+>", " ", s).replace("'''", "").replace("''", "")
    return " ".join(s.replace("’", "'").replace("‘", "'").split())


def clean_gloss(g):
    g = re.sub(r"^(?:Propr\.|Propriamente|Letter\.|Lett\.)\s*:?\s*", "", g.strip())
    g = re.sub(r"\s*\([^)]*\)", "", g)
    g = re.split(r"\.\s|;\s|\.$|\s[—-]\s", g)[0]
    return g.strip(" ,:.!?«»\"")


def rows(raw):
    pages = json.loads(gzip.decompress((raw / "pages.json.gz").read_bytes()))
    for title in sorted(pages, key=lambda t: int(t.rsplit("/", 1)[1])):
        w = pages[title]
        head = re.search(r"\{\{RigaIntestazione\|(.*?)\}\}\s*(?:</noinclude>|$)", w, re.S)
        if not head or not TEXT_HEAD.search(unwiki(head.group(1))):
            continue
        body = re.sub(r"<noinclude>.*?</noinclude>", "", w, flags=re.S)
        for m in re.finditer(r"<ref[^>/]*>(.*?)</ref>", body, re.S):
            note = m.group(1).strip()
            if re.match(r"\(E[A-Z]?\)|\d|«", note) or "«" in note or re.search(r"\d", note):
                continue
            a = re.match(r"''([^']+?)''\s*[,:]\s*(.+)$", note, re.S)
            if a:
                text, ref = unwiki(a.group(1)), clean_gloss(unwiki(a.group(2)))
            else:
                ref = clean_gloss(unwiki(note))
                if len(ref.split()) != 1 or "''" in note:
                    continue
                before = unwiki(body[:m.start()][-300:])
                toks = re.findall(r"[^\W\d_](?:[\w']*[^\W\d_])?'?", before)
                if not toks or not re.search(r"[\w']$", before.rstrip()):
                    continue
                text = toks[-1]
            if not a and (ref.lower() in ABBREV or len(ref) < 3 or verb_mismatch(text, ref)):
                continue
            if not text or not ref or COMMENT.match(ref) or len(ref.split()) > 8 or len(text.split()) > 6:
                continue
            yield "nap", text, "it", ref[0].lower() + ref[1:] if not ref[:2].isupper() else ref, "", 0, \
                f"p{title.rsplit('/', 1)[1]}"


def main():
    d = data_dir() / "napoletano/basile-croce-note"
    if "--download" in sys.argv:
        download(d / "raw")
    write(d, rows(d / "raw"))


if __name__ == "__main__":
    main()

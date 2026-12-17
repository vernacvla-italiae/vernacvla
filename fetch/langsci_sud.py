"""Glossed examples of Apulian, Salentine, Calabrian and Greek of Calabria and Salento in chapters of Language
Science Press books (CC BY 4.0), each dialect sentence with the English free translation of the example, from
the LaTeX sources that Language Science Press keeps on GitHub (langsci/raw_texfiles).

    python fetch/langsci_sud.py <data> [--download]

An example is the first line of a \\gll block (the dialect sentence) with its \\glt or \\trans line. The variety
comes from the place named in the label of the example, or of the example group it belongs to ("\\ex Africo\\\\",
"\\il{Conversanese}Conversano, Apulia"); a label naming another language, or prose between examples, ends
the place. Chapters about one variety give it as default (Campi Salentina in Calabrese's chapter). Taken out:
ungrammatical or marked examples (\\ex[*], *, #, ?), sentences with alternatives (/) and examples whose source
is plain Italian. The Greek-speaking villages give grk only when the sentence is Greek (from its function
words), otherwise the Romance of the same village. Many examples are in a phonetic transcription (IPA),
as in comuni/manzini-savoia-sud: clean=0, group = book/chapter:label.
"""
import gzip, os, re, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "comuni", "langsci-sud")
UA = "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"
BASE = "https://raw.githubusercontent.com/langsci/raw_texfiles/master/"
# chapter: default place (None: only labelled examples)
CHAPTERS = {
    "258/chapters/ledgeway.tex": None,      # Ledgeway, Schifano & Silvestri, dative marking (Pineda & Mateu 2020)
    "258/chapters/manzini.tex": None,       # Manzini, DOM and dative
    "215/chapters/06.tex": None,            # Lorusso, progressive forms in Barese (D'Alessandro et al. 2019)
    "347/chapters/calabrese.tex": "Campi Salentina",   # Calabrese, andative MVCs in Campiota
    "560/chapters/04.tex": None,            # Loporcaro, uninflectedness and agreement loss
}
PLACES = {  # place: lang
    "Conversano": "apu", "Putignano": "apu", "Minervino": "apu", "Taranto": "apu", "Bari": "apu",
    "Foggia": "apu", "Molfetta": "apu", "Bitonto": "apu", "Canosa": "apu", "Andria": "apu", "Barese": "apu",
    "Altamura": "alt", "Altamurano": "alt",
    "Brindisi": "sal", "Mesagne": "sal", "Lecce": "sal", "Scorrano": "sal", "Campi Salentina": "sal",
    "Campiota": "sal", "Salento": "sal", "Salentino": "sal", "Carmiano": "sal", "Latiano": "sal",
    "S. Ilario": "cal", "Sant'Ilario": "cal", "Africo": "cal", "Bagaladi": "cal", "Umbriatico": "cal",
    "Cosenza": "cal", "Calabrese": "cal", "Calabria": "cal", "Reggio": "cal", "Condofuri": "cal",
    "Bova": "cal", "Gioiosa Ionica": "cal", "San Luca": "cal", "Natile di Careri": "cal", "Palizzi": "cal",
    "Mattinata": "apu", "Alliste": "sal", "Gallicianò": "cal", "Roghudi": "cal", "Martano": "sal", "Calimera": "sal",
    "Sternatia": "sal", "Corigliano": "sal", "Zollino": "sal", "Griko": "sal",
}
GREEK_PLACES = {"Bova", "Gallicianò", "Roghudi", "Condofuri", "Martano", "Calimera", "Sternatia", "Corigliano",
                "Zollino", "Griko"}
GREEK = re.compile(r"(?i)(?<!\w)(?:tu|to|ta|tò|na|ná|ce|ène|ìne|en|ìmmo|ime|ti|tin|ton|ole|arte)(?!\w)")
ITALIAN = re.compile(r"(?i)(?<!\w)(?:sono|vado|il|che|di|della|stasera|ieri|ha|è)(?!\w)")
OTHER = re.compile(r"\b(?:Italian|Spanish|Catalan|French|Romanian|Albanian|English|Latin|Greek|Tsakonian|"
                   r"Sicilian|Sicily|Basilicata|Campania|Abruzzo|Molise|Neapolitan|Lucanian|Modica|Montemilone|"
                   r"Celle|Colledimacine|Punjabi|Dutch|Basque|Persian|Ancient|Standard)\b")


NOT_PLACE = re.compile(r"(?:Achievement|State|Inflected|Uninflected|Accomplishment|Activity|Imperfect|Perfect|"
                       r"Infinitive|Clitic|Speaker|Group)\b")


def get(url):
    time.sleep(1)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=120).read()


def raw_path(ch):
    return os.path.join(D, "raw", ch.replace("/", "_") + ".gz")


def strip_tex(s):
    s = re.sub(r"(?<!\\)%.*", "", s)
    s = re.sub(r"\\(?:label|citep?|citealt|citet|ref|REF|is|isi|il|index|largerpage|newpage|hspace\*?|vspace)"
               r"(?:\[[^\]]*\])*(?:\{[^}]*\})?", " ", s)
    s = re.sub(r"\\(?:ili|textit|textbf|emph|textup|textsc|enquote\*?|mbox|textnormal)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\textsubscript\{[^{}]*\}", "", s)
    s = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", s)
    s = s.replace("{", "").replace("}", "").replace("\\\\", " ").replace("~", " ")
    return re.sub(r"\s+", " ", s).strip()


def place_in(label):
    """The place named last in the label (the closest to the example), the longer name on a tie."""
    best = None
    for p in PLACES:
        for m in re.finditer(r"(?<!\w)" + re.escape(p) + r"(?!\w)", label):
            if best is None or (m.end(), len(p)) > best[0]:
                best = ((m.end(), len(p)), p)
    return best and best[1]


def translation(block):
    """The free translation of a \\gll block: the text after \\glt or \\trans, up to its closing quote."""
    m = re.search(r"\\(?:glt|trans)\b\s*(.*)", block, re.S)
    if not m:
        return None
    t = re.sub(r"\\enquote\*?\{", "\u2018", m.group(1).strip()).lstrip("{ ")
    q = re.match(r"[`\u2018'](.*?)(?:\u2019|')(?!\w)", t, re.S)
    return strip_tex(q.group(1) if q else t.split("\n\n")[0])


def examples(ch, tex, default):
    tex = re.sub(r"(?<!\\)%.*", "", tex)
    parts = re.split(r"\\gll\b", tex)
    place, prev = default, parts[0]
    for block in parts[1:]:
        # the text between this example and the previous one, minus the previous gloss lines
        between = re.split(r"\\(?:glt|trans)\b", prev)[-1]
        between = re.split(r"\n\s*\n", between, maxsplit=1)[-1] if "\\gll" not in prev else between
        prev = block
        near_raw = re.split(r"\\(?:ex|ea)\b", between)[-1]
        if re.match(r"\s*\[[^\]]+\]", near_raw):
            continue   # \ex[*], \ex[#], \ex[?]: not grammatical or not felicitous
        near = strip_tex(re.sub(r"^\s*\[\]", "", near_raw))
        near = re.sub(r"\$\s*\$|minipage\S*|\(\s*alt[^)]*\)", "", near).strip()
        label = strip_tex(between)
        last_sentence = re.split(r"(?<=[.!?])\s+(?=[A-Z])", label)[-1]   # prose: only the sentence that leads in
        p_near, p_all = place_in(near), (None if default else place_in(last_sentence))
        if p_near:
            place = p_near
        elif OTHER.search(near):
            place = default
            continue
        elif re.match(r"[A-Z]", near) and not NOT_PLACE.match(near):
            place = None   # a place we do not map
            continue
        elif p_all:
            place = p_all
        elif OTHER.search(label) or len(label.split()) >= 12:
            place = default
        if not place:
            continue
        mark = re.search(r"\\ex\[([^\]]*)\]\s*\{?\s*(?:\\label\{[^}]*\})?\s*$", between)
        if mark and mark.group(1).strip():
            continue
        src = strip_tex(block.split("\\\\")[0])
        tr = translation(block)
        if not src or not tr or re.search(r"[*#/?(\u0370-\u03ff]", src):
            continue
        tr = re.sub(r"\s*\(?(?:lit\.|=).*$", "", tr).strip(" `'\u2018\u2019\"")
        if "/" in tr or not tr or tr.startswith(("*", "#")):
            continue
        lang = PLACES[place]
        if place in GREEK_PLACES:
            lang = "grk" if GREEK.search(src) and not re.search(r"(?i)\b(?:nci|u|la|lu)\b", src) else lang
        words = re.findall(r"\w+", src.lower())
        if ITALIAN.search(src) and not re.search(r"[k\u0283\u0259]", src):
            continue
        if lang in ("sal", "cal") and sum(w.endswith(("o", "re")) for w in words) >= 2:
            continue   # Italian, or the Italian base of the example
        yield lang, src, "en", tr, "", 0, f"{ch.split('/')[0]}/{ch.rsplit('/', 1)[1][:-4]}:{place}"


if __name__ == "__main__":
    if "--download" in sys.argv:
        os.makedirs(os.path.join(D, "raw"), exist_ok=True)
        for ch in CHAPTERS:
            if not os.path.exists(raw_path(ch)):
                with gzip.open(raw_path(ch), "wb") as f:
                    f.write(get(BASE + ch))
    rows = []
    for ch, default in CHAPTERS.items():
        tex = gzip.open(raw_path(ch), "rt", encoding="utf-8").read()
        rows.extend(examples(ch, tex, default))
    write(D, rows)

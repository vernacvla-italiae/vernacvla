"""Calabrian, Salentine and Italo-Greek examples of G. Rohlfs, "Griechischer Sprachgeist in Süditalien (Zur
Geschichte der inneren Sprachform)" (München, BAdW, Sitzungsberichte 1944/46,5, printed 1947), distributed by
the BAdW as PDF under CC BY, from the text layer of the PDF.

    python fetch/rohlfs_sprachgeist.py <data> [--download]

Rohlfs compares the syntax and idiom of the Romance dialects of Calabria and of the Salento with the Greek
of Bova and of the Terra d'Otranto, quoting each phrase with its meaning in German or Italian between
„ and “ ("(Novoli) oju bbegnu „voglio venire“", "bei den Bovagriechen pisteo ti pai „ich glaube, daß er
geht“"). The phrase is the text between the previous quote (or a bracket, colon, semicolon or full stop)
and the quote. Its variety comes from the phrase itself and from the nearest place or area named before
it: a phrase whose words are mostly those of the Griko sources of data/ is grk, a Romance phrase is cal
after a Calabrian place or "kalabr...", sal after a Salentine place or "südapul...", "Terra d'Otranto",
"Salento"; phrases of Sicily, Lucania, Naples and Greece, in Greek letters, or whose nearest label is
none of these are left out. The PDF spaces out some letters ("ulim u bbrapimu", „v o g lio“): fragments
are joined when the joined word occurs in the sources of data/ or in the German prose of the book.
Phrases left with German words, digits or stray letters are dropped, and so are the pairs listed in
BAD (checked by eye: the phrase is cut short or is not the one the meaning translates). clean=0,
group = page and place.
"""
import collections, gzip, os, re, subprocess, sys, tempfile, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import data_dir, write  # noqa: E402
from _periodvocab import italian_lexicon  # noqa: E402

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
ID = "008934669"
d = data_dir() / "comuni/rohlfs-sprachgeist-puglia-calabria"
RAW = d / "raw" / f"{ID}.txt.gz"

SAL_PLACES = ("Morciano Novoli Vernole Salve Specchia Squinzano Muro Otranto Lecce Galatina Gallipoli Nardò "
              "Maglie Taurisano Ruffano Casarano Brindisi Mesagne Francavilla Manduria Ugento Presicce Tricase "
              "Taviano Racale Alessano Copertino Galatone Leverano Sava Ostuni Campi Melendugno Carpignano "
              "Uggiano Poggiardo Castro Scorrano Cutrofiano Aradeo Parabita Matino Veglie Latiano Avetrana Carovigno "
              "Salice Oria Erchie Torre Grottaglie San Pancrazio Cellino").split()
CAL_PLACES = ("Serrastretta Acri Cleto Lago Cosenza Catanzaro Reggio Nicastro Tropea Vibo Palmi Polistena "
              "Bagnara Gerace Locri Bovalino Mammola Cittanova Rossano Castrovillari Crotone Cotrone Badolato "
              "Soverato Squillace Stilo Monasterace Africo Staiti Brancaleone Melito Condofuri Rosarno "
              "Seminara Oppido Delianuova Sinopoli Scilla Siderno Gioiosa Caulonia Serra Girifalco Tiriolo "
              "Briatico Pizzo Mileto Nicotera Laureana Davoli Gagliato Monteleone Benestare Mangone Caulonia "
              "Sinopoli Catanzaro").split()
CAL_WORDS = "Calabr Kalabr kalabr Südkalabr südkalabr".split()
OTHER = ("neap. südlaz Sizil sizil Sicil Messina Catania Palermo Catenanuova Lukan lukan Basilicata Neapel neapol Kampan "
         "Abruzz Toskan toskan Rom römisch Sardin Kors Gaskog Rumän rumän Bulgar bulgar Albanes albanes "
         "Neugriech neugriech Mazedo Spani span Franz franz Frankreich Deutsch deutsch Latein latein").split()
SAL_WORDS = ["apul.", "südapul", "Südapul", "apulisch", "Apulien", "apulien", "Terra d’Otranto", "Terra d'Otranto",
             "Terra d ’Otranto", "Salento", "Salentin", "salentin", "Romanen der Terra"]
GRK_WORDS = ("Bovagriech bovagriech otrantinogriech Otrantinogriech otrantinischen Griechen griechisch Griechen Griechisch Bova "
             "Roghudi Rochudi Gallicianò Condofuri Martano Calimera Sternatia Corigliano Zollino Soleto "
             "Castrignano Martignano").split()
GERMAN = set("ich du er es wir ihr sie und oder aber auch wie man sagt heißt nicht noch nur ein eine der die "
             "das den dem des ist sind wird zu mit von im in bei für als so daß dass sondern vgl wörtlich "
             "ebenso statt gebraucht bedeutet im sinne".split())
# pairs checked by eye and found wrong (phrase cut short, or not the one the meaning translates)
BAD = {("cantandu", "wir haben gesungen"), ("na mas ipese olo", "ich will, daß du mir alles sagst"),
       ("pigghiâu esi nde jiu", "Er sagte mir"), ("’sto spiti", "er geht nach Hause"),
       ("viditi che bbèlla gente", "buona gente"), ("tu potamû, tis alea", "dell’oliva"),
       ("capa da fieumd", "sorgente di fiume")}
# words split by the OCR, checked on the page
SPLIT = {"lu fo cu": "lu focu", "ch illu": "chillu", "durm ivi": "durmivi", "srivim u": "srivimu",
         "ca s i n ni va": "ca si nni va", "eramu ala": "eramu a la", "vo glio": "voglio", "stia ddurm ia": "stia ddurmia",
         "nun j i v i m ai": "nun jivi mai"}
LEX = GER = AREA = GRK = None


def download():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "s.pdf")
        req = urllib.request.Request(f"https://publikationen.badw.de/de/{ID}/{ID}.pdf", headers=UA)
        with urllib.request.urlopen(req) as r, open(pdf, "wb") as f:
            f.write(r.read())
        txt = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, check=True).stdout
    with gzip.open(RAW, "wb") as f:
        f.write(txt)


def vocab(data):
    """Words of the variety side of the sources of data/: Griko, and Calabrian/Salentine/Sicilian/Neapolitan."""
    grk, area = collections.Counter(), collections.Counter()
    for f in data.glob("*/*/pairs.tsv"):
        if f.parent == d:
            continue
        with open(f, encoding="utf-8", errors="replace") as h:
            for line in h:
                p = line.split("\t")
                if len(p) > 2 and p[0] in ("grk", "cal", "sal", "apu", "scn", "nap"):
                    ws = re.findall(r"[^\W\d_]+", p[1].lower())
                    (grk if p[0] == "grk" else area).update(ws)
    return grk, area


def join_frag(s, known):
    """Joins the letter-spaced fragments of s ("ulim u", "p a i", „v o g lio“) when the joined word is known."""
    ws = s.split(" ")
    out, i = [], 0
    while i < len(ws):
        for j in range(min(len(ws), i + 8), i + 1, -1):
            parts = ws[i:j]
            cand = "".join(parts)
            core = re.sub(r"^\W+|\W+$", "", cand)
            if (any(len(re.sub(r"\W", "", w)) == 1 and w.lower() not in "aeiouè" for w in parts) or any(
                    not known(re.sub(r"^\W+|\W+$", "", w)) for w in parts)) and known(core):
                out.append(cand)
                i = j
                break
        else:
            out.append(ws[i])
            i += 1
    return " ".join(out)


def label(pre, form):
    """grk, cal, sal or None from the phrase and the nearest place or area named before it."""
    ws = re.findall(r"[^\W\d_]+", form.lower())
    g = sum(GRK[w] > 2 * AREA[w] for w in ws)
    r = sum(AREA[w] > 2 * GRK[w] for w in ws)
    best, where = None, -1
    for kind, names in (("sal", SAL_PLACES), ("cal", CAL_PLACES)):
        for n in names:                                   # a place in brackets or after "in", "von", "aus"
            for m in re.finditer(r"(?:\(|\b(?:in|von|aus|zu) )" + n, pre):
                if m.start() > where:
                    best, where = kind, m.start()
    for kind, names in (("sal", SAL_WORDS), ("cal", CAL_WORDS), ("grk", GRK_WORDS), (None, OTHER)):
        for n in names:
            for m in re.finditer(r"\b" + re.escape(n), pre):
                if m.start() >= where:
                    best, where = kind, m.start()
    if g > r and g >= len(ws) / 2:
        return "grk" if best in ("grk", "sal", "cal") else None
    if r > g and r >= len(ws) / 2:
        if best == "grk":                                  # Romance phrase after a Greek label: look further
            k = max([pre.rfind(n) for n in GRK_WORDS])
            return label(pre[:k], form) if k > 0 else None
        return best if best in ("cal", "sal") else None
    return None


def gloss(s):
    s = re.sub(r"\s+", " ", s).strip(" ,;")
    if re.search(r"[\d\u0370-\u03ff<>=|■•£*^]", s):
        return None, None
    for a, b in SPLIT.items():
        s = s.replace(a, b)
    s = join_frag(s, lambda w: GER[w] >= 2 or LEX[w.lower()] >= 3 or GER[w.capitalize()] >= 2)
    s = re.sub(r"\s+([?!,])", r"\1", s).strip()
    ws = re.findall(r"[^\W\d_]+", s)
    if not ws or any(len(w) == 1 and w.lower() not in "aeioè" for w in ws):
        return None, None
    if any(c in s for c in "äöüßÄÖÜ") or any(w.lower() in GERMAN for w in ws) or any(
            w[0].isupper() and i and GER[w] >= 3 for i, w in enumerate(ws)):
        return "de", s
    if sum(LEX[w.lower()] >= 3 for w in ws) >= 0.8 * len(ws):
        return "it", s
    return None, None


def form(s):
    s = re.sub(r"^.*\b(?:z\. ?B\.|vgl\.|etwa|man|heißt|sagt|wörtlich|ebenso|bei den \w+ \w+|im \w+en|auch)\s", "", s)
    s = re.sub(r"^\s*\([^)]{0,25}\)\s*", "", s).strip(" ,;.:")
    s = re.sub(r"^(?:kalabr|südapul|sûdapul|otrantinogriech|bovagriech|otr|bov|salent)\.\s*", "", s)
    if "." in s or "—" in s or "\\" in s:
        return None
    for a, b in SPLIT.items():
        s = s.replace(a, b)
    s = join_frag(s, lambda w: AREA[w.lower()] + GRK[w.lower()] >= 3)
    s = re.sub(r"-?&-?", "θ", s).replace("ä", "â").replace("ö", "ô").replace("ü", "û")
    ws = re.findall(r"[^\W\d_]+", s)
    if not ws or "y" in s or re.search(r"[\d<>=*|■•£^\[\]{}/%\"„“\u0370-\u03ff]", s):
        return None
    if any(w.lower() in GERMAN - {"a", "e", "o", "i"} or re.search(r"sch|ß", w) for w in ws):
        return None
    if any(w[0].isupper() for w in ws) or any(len(w) == 1 and w.lower() not in "aeiouèéò" for w in ws):
        return None
    if any(AREA[w.lower()] + GRK[w.lower()] == 0 for w in ws) and len(ws) <= 2:
        return None                                       # an unknown word alone: German or debris
    if all(LEX[w.lower()] >= AREA[w.lower()] + GRK[w.lower()] for w in ws):
        return None                                       # standard Italian ("sto scrivendo")
    return s


def rows():
    global LEX, GER, GRK, AREA
    LEX = italian_lexicon(d.parent.parent, [d])
    GRK, AREA = vocab(d.parent.parent)
    text = gzip.open(RAW, "rt", encoding="utf-8").read()
    GER = collections.Counter(w for w in re.findall(r"[^\W\d_]{3,}", text))
    for page, pg in enumerate(text.split("\f"), 1):
        t = re.sub(r"(?<=\w)[\u00ad-]\s*\n\s*(?=\w)", "", pg)
        t = re.sub(r"\s+", " ", t)
        for m in re.finditer(r"„([^“„]{2,90})“", t):
            pre = t[max(0, m.start() - 400):m.start()]
            b = max(pre.rfind("“"), pre.rfind(":"), pre.rfind(";"), pre.rfind("("), pre.rfind(")"),
                    max([q.end() - 2 for q in re.finditer(r"\w{3,}\. (?=[A-ZÄÖÜ])", pre)] or [-1]))
            f = form(pre[b + 1:])
            if not f:
                continue
            piv, g = gloss(m.group(1))
            if not g:
                continue
            lang = label(pre[:len(pre) - len(pre[b + 1:])] + " " + pre[b + 1:], f)
            if not lang or (f, g) in BAD:
                continue
            place = re.findall(r"\(([A-Z][\w’']+)\)", pre[-150:])
            yield lang, f, piv, g, "", 0, f"Rohlfs, Griechischer Sprachgeist 1947 p. {page}" + (
                f" ({place[-1]})" if place else "")


if __name__ == "__main__":
    if "--download" in sys.argv or not RAW.exists():
        download()
    write(d, rows())

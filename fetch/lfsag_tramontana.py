"""La tramontana e il sole: the Aesop fable in the dialects of Apulia, the Salento, Calabria and in Griko, from the
speech archive "Tramontane" of the Laboratorio di Fonetica Sperimentale "Arturo Genre" (LFSAG, University of
Turin; A. Romano, V. De Iacovo and their students), which gives for each recording the written version read by the
speaker, each aligned by sentences with the Italian text the speaker translated -> comuni/lfsag-tramontana-sud.

    python fetch/lfsag_tramontana.py [<data>] [--download]

The table of the Italian dialects (www.lfsag.unito.it/ark/table_ita.html) is loaded from /ark/ita.html: one row per
recording (area, division, region, place, then the title in bold and the text in paragraphs), many without text.
Taken: the rows of Puglia (apu), Salento (sal), Grecia Salentina (grk; the Romance versions of Calimera and Soleto
are sal) and Calabria (cal), not the Arbereshe ones. The speakers translated one of three Italian texts, all given
by the archive or by Romano: the version of the Tuscan rows of Livorno and Pisa ("Un giorno la tramontana e il sole
discutevano...", A), the one of the rows of Florence and Arezzo ("La tramontana e il sole discutevano un giorno...",
C) and the traditional text of the IPA (Migliorini, Tagliavini and Fiorelli's DOP), which Romano (2010, Sternatia)
prints beside his Griko version (D). Each version is cut into sentences and aligned with each of the three by the
length-based aligner of _align.py; the Italian whose words the version shares most (by consonant skeletons) is
kept, and D for Griko. Versions whose mean cost per bead is above 2 (the free retelling in the Griko of Calimera)
are left out. Most Salentine
versions (those with "giacca", "cappottu", "scummessa") were translated from a Salentine stimulus whose Italian is
not published, and are left out. Beads of high cost, and Romance beads sharing less than a fifth of their consonant
skeletons with the Italian, are dropped. The translations follow the Italian closely but freely in places: clean=0,
group = place (division). Licence: "Creative Commons NC", for research and cultural use, with the source named.
"""
import gzip, html, re, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from _align import gale_church, sentences
from baleani_miracoli import cognates

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://www.lfsag.unito.it/ark/ita.html"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "lfsag-tramontana-sud"
RAW = D / "raw" / "ita.html.gz"
REGION = {"Puglia": "apu", "Salento": "sal", "Grecìa Salentina": "grk", "Calabria": "cal"}
SALENTINE_STIMULUS = re.compile(r"(?i)g?giacc|cappott|scummess")
# D: the traditional Italian text of the IPA, as Romano (2010) prints it
IPA = ("Si bisticciavano un giorno il vento di tramontana e il sole, l'uno pretendendo d'esser più forte dell'altro, "
       "quando videro un viaggiatore che veniva innanzi avvolto nel mantello. I due litiganti convennero allora che si "
       "sarebbe ritenuto più forte chi fosse riuscito a far sì che il viaggiatore si togliesse il mantello di dosso. "
       "Il vento di tramontana cominciò a soffiare con violenza; ma più soffiava, più il viaggiatore si stringeva nel "
       "mantello; tanto che alla fine il povero vento dovette desistere dal suo proposito. Il sole allora si mostrò "
       "nel cielo; e poco dopo il viaggiatore, che sentiva caldo, si tolse il mantello. E la tramontana fu costretta "
       "così a riconoscere che il sole era più forte di lei. Ti è piaciuta la storiella? Vuoi che te la racconti di "
       "nuovo?")


def table():
    """[(division, region, place, title, text)] of the rows of the table."""
    h = gzip.decompress(RAW.read_bytes()).decode("utf-8")
    out = []
    for r in re.findall(r"(?s)<tr>.*?</tr>", h):
        r = re.sub(r"(?s)<!--.*?-->", "", r)
        tds = re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)
        if len(tds) < 5:
            continue
        cell = lambda t: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", t)).split())
        title = re.search(r"(?s)<b>(.*?)</b>", tds[4])
        paras = [cell(p) for p in re.findall(r"(?s)<p[^>]*>(.*?)</p>", re.sub(r"(?s)<b>.*?</b>", "", tds[4]))]
        out.append((cell(tds[1]), cell(tds[2]), cell(tds[3]), cell(title[1]) if title else "",
                    " ".join(p for p in paras if p)))
    return out


def body(title, text):
    """The text without the title, which some rows repeat at its start."""
    if title and text.startswith(title):
        text = text[len(title):]
    text = re.sub(r"\.{3}|…", "", text)                 # the speaker's hesitations ("vìttera... nu cristianu")
    text = re.sub(r"\*(?=\w)", "", text)                # the transcriber's marks of irregular forms
    return " ".join(text.split())


def italian_texts(rows):
    """The Italian texts A (Livorno) and C (Firenze) of the Tuscan rows, and D."""
    got = {}
    for div, reg, place, title, text in rows:
        if place in ("Livorno", "Firenze") and text:
            got[place] = body(title, text)
    return [sentences(got["Livorno"]), sentences(got["Firenze"]), sentences(IPA)]


def rows():
    tab = table()
    bases = italian_texts(tab)
    for div, reg, place, title, text in tab:
        lang = REGION.get(reg)
        if not lang or not text or div.startswith("Arb"):
            continue
        if lang == "grk" and div != "Griko":
            lang = "sal"
        t = body(title, text)
        if SALENTINE_STIMULUS.search(t):
            continue
        ds = sentences(t)
        best = None
        for k, it in enumerate(bases):
            if lang == "grk" and k != 2:
                continue
            al = gale_church(ds, it)
            cost = sum(c for _, _, c in al) / len(al)
            cog = sum(cognates(" ".join(a), " ".join(b)) for a, b, _ in al if a and b) / len(al)
            key = cost if lang == "grk" else -cog
            if best is None or key < best[0]:
                best = (key, cost, al)
        if best[1] > 2.0:
            continue          # a free retelling (the Griko of Calimera): no sentence follows the Italian
        for a, b, cost in best[2]:
            d, i = " ".join(a), " ".join(b)
            if not a or not b or cost > 6.0:
                continue
            if lang != "grk" and cognates(d, i) < 0.2:
                continue
            yield lang, d, "it", i, "", 0, f"{place} ({div})"


if __name__ == "__main__":
    if "--download" in sys.argv:
        RAW.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL, headers=UA)
        RAW.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=120).read()))
        time.sleep(1)
    print(write(D, rows()))

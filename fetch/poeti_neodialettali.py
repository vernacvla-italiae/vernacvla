"""Poeti neodialettali marchigiani (J. Curi and F. M. Serpilli eds., Quaderni del Consiglio regionale delle Marche
263, Ancona, 2018): poems of 22 contemporary poets of the Marche in their dialects, each followed by the poet's
Italian prose translation with the verses separated by "/" and the stanzas by "//" -> comuni/poeti-neodialettali.

    python fetch/poeti_neodialettali.py [<data>] [--download]

The text is read from the PDF of the Consiglio regionale (pdftotext -layout, see fanese_passione.py for the
certificate). A poet's section opens with the name in capitals and "(Town, year)"; a translation is a paragraph
whose first line has " / ", and its poem is the lines between it and the previous translation, a "*" separator or
the poet's heading. When the translation opens with "Title - ", the first line of the poem is its title. A poem is
taken only when its lines are as many as the verses of the translation, and the verses are then paired one to one
and joined two by two (a couplet, so that a word moved to the next verse stays in its pair), titles apart; the
glosses in brackets that the translation adds are removed. The bio of a poet, which precedes the first poem, makes
the counts differ, so that poem is left out.
Lang by the poet's town: eml for Urbino and Senigallia (Gallo-Italic Marche, as Pesaro in zuccagni_orlandini.py),
cit for the others (Ancona, Jesi, Ascoli, Fermo, Perugia...; the two poets born in Siena write in Anconetan).
clean=0 (free translations by the poets), group = poet / poem title.
"""
import re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import write
from fanese_passione import download_pdf, pdf_text

URL = "https://www.consiglio.marche.it/informazione_e_comunicazione/pubblicazioni/quaderni/pdf/263.pdf"
DATA = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else \
    pathlib.Path(__file__).resolve().parents[2] / "data"
D = DATA / "comuni" / "poeti-neodialettali"
RAW = D / "raw" / "quaderno-263.pdf.gz"
EML = {"Urbino", "Senigallia"}
PAGE = re.compile(r"\s*\d{1,3}\s*")
POET = re.compile(r"\s{6,}([A-ZÀ-Ý'’ .]{5,})\s*")
TOWN = re.compile(r"\s{6,}\(([^,()]+),[^()]*\d{4}[^()]*\)\s*")


def poems(text):
    """(poet, town, dialect title, Italian title, [(dialect verse, Italian verse)])."""
    lines = text.replace("\f", "\n").split("\n")
    poet = town = None
    block, i = [], 0
    while i < len(lines):
        l = lines[i]
        if POET.fullmatch(l) and i + 1 < len(lines) and TOWN.fullmatch(lines[i + 1]):
            poet, town, block = POET.fullmatch(l)[1].strip().title(), TOWN.fullmatch(lines[i + 1])[1].strip(), []
            i += 2
            continue
        if l.strip() == "*":
            block, i = [], i + 1
            continue
        if " / " in l and not l.startswith(" ") and poet:
            par = []
            while i < len(lines) and lines[i].strip() and not PAGE.fullmatch(lines[i]):
                par.append(lines[i].strip())
                i += 1
            tr = re.sub(r"(\w)-\s(\w)", r"\1\2", " ".join(par))
            title, sep, body = tr.partition(" - ")
            if not sep or " / " in title:
                title, body = None, tr
            verses = [x.strip() for x in re.split(r"\s/{1,2}\s?", body) if x.strip()]
            dia = [x.split("\t")[0].strip() for x in block if x.strip() and not PAGE.fullmatch(x)]
            dtitle = dia.pop(0) if title and dia else None
            if dia and len(dia) == len(verses):
                yield poet, town, dtitle, title, list(zip(dia, verses))
            block = []
            continue
        block.append(l)
        i += 1


if __name__ == "__main__":
    if "--download" in sys.argv:
        download_pdf(URL, RAW)
    rows = []
    for poet, town, dtitle, title, pairs in poems(pdf_text(RAW)):
        lang = "eml" if town in EML else "cit"
        g = f"{poet} / {title or pairs[0][1]}"
        if dtitle and title:
            rows.append((lang, dtitle, "it", title, "", 0, g))
        for k in range(0, len(pairs), 2):
            two = pairs[k:k + 2]
            d, it = " ".join(a for a, _ in two), " ".join(b for _, b in two)
            if "(" not in d:                          # the translator's glosses: "ditone (alluce)"
                it = re.sub(r"\s*\([^()]*\)", "", it)
            rows.append((lang, d, "it", it, "", 0, g))
    n = write(D, rows)
    print(sum(n.values()), "pairs ->", D / "pairs.tsv")

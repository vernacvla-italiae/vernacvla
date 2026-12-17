"""Parable of the Prodigal Son (Luke 15:11-32) in 8 Abruzzese versions of about 1835 (Aquila, Pescasseroli,
Scanno, Chieti twice, Lanciano, Vasto, Teramo), from C. Salvioni, Versioni abruzzesi della Parabola del Figliuol
Prodigo tratte dalle carte Biondelli (Teramo, Rivista Abruzzese, 1912), aligned with the Diodati 1885 and the KJV.

    python fetch/salvioni_prodigo_abr.py [<data>]

The scan is on Wikimedia Commons (File:Versioni abruzzesi della Parabola del Figliuol Prodigo.djvu) and its
nap.wikisource pages are unproofread OCR with lines out of order, so the 16 pages of the versions were
transcribed by reading the page images (raw/transcription.tsv: version, verses, text). Only the two Chieti
versions number their verses; the others run on, so every version is cut at the verse boundaries into the
same groups (11-12, 13, 14-15, 16, 17, 18-19, 20, 21, 22-24, 25-26, 27, 28, 29-30, 31-32) and each group is
paired with the joined verses of the Bible. The editor's footnotes and the glosses added in the margin are left
out, the translators' own words are kept (the Teramo version expands the text). The glossary printed after the
Vasto version (raw/glossary.tsv) gives word pairs. Bible texts from comuni/biondelli-figliol-prodigo/raw (run
fetch/biondelli_figliol_prodigo.py --download first). clean=0, group = version.
"""
import csv, re, sys, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

D = data_dir() / "abruzzese" / "salvioni-figliol-prodigo"
BIBLE = data_dir() / "comuni" / "biondelli-figliol-prodigo" / "raw"


def luke15(v):
    out = {}
    with zipfile.ZipFile(BIBLE / f"{v}_vpl.zip") as z:
        for line in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
            m = re.match(r"LUK 15:(\d+) (.*)", line)
            if m and int(m[1]) >= 11:
                out[int(m[1])] = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper()
                                        else x[2]), m[2].replace("[", "").replace("]", ""))
    return out


def span(bible, verses):
    a, _, b = verses.partition("-")
    return " ".join(bible[v] for v in range(int(a), int(b or a) + 1))


it, en = luke15("ita1885"), luke15("eng-kjv")
rows = []
with open(D / "raw" / "transcription.tsv", encoding="utf-8") as f:
    for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
        t = r["text"].replace("«", "").replace("»", "")
        rows += [("abr", t, "it", span(it, r["verses"]), "", 0, r["version"]),
                 ("abr", t, "en", span(en, r["verses"]), "", 0, r["version"])]
with open(D / "raw" / "glossary.tsv", encoding="utf-8") as f:
    rows += [("abr", r["dialect"], "it", r["italian"], "", 0, r["version"] + " glossary")
             for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)]
write(D, rows)

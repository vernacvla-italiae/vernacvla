"""Parable of the Prodigal Son (Luke 15:11-32) in four Romagnol versions of 1844-1845 (Lugo, Cervia, Cesena,
Rimini), from C. Salvioni, Versioni emiliane della parabola del Figliuol prodigo tratte dalle carte Biondelli
(Rendiconti del R. Istituto Lombardo, 1915), which prints the manuscripts sent to Bernardino Biondelli, aligned
with the Diodati 1885 and the KJV.

    python fetch/salvioni_prodigo_eml.py [<data>]

The OCR of the PHAIDRA (Padova) scan on the Internet Archive misreads apostrophes and accents in most lines, so
raw/transcription.tsv (version, verses, text) was transcribed by reading the page images (fetch/page_images.py,
leaves 13-20). Only the Cesena version numbers its verses; the others run on, and were cut at the verse
boundaries by reading them against the Italian (Cervia joins 18 and 19, which are paired with the two verses of
the Bible joined). The opening sentence that Cervia and Rimini add before verse 11 ("In che temp raccontò Gesò ai
Scrib e Farisei sta parabla"), the footnote calls of the Rimini version and Salvioni's "(?)" are left out. Left
out as well: Pavia (Lombard), Bobbio, Sestola and Comacchio (whose versions, retouched by Biondelli, are already
in comuni/biondelli-figliol-prodigo), and Faenza, a free retelling by Antonio Morri that does not follow the
verses. The Bible texts are read from comuni/biondelli-figliol-prodigo/raw (run
fetch/biondelli_figliol_prodigo.py --download first). clean=0, group = version.
"""
import csv, re, sys, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

D = data_dir() / "emiliano" / "salvioni-figliol-prodigo"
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
        rows += [("eml", r["text"], "it", span(it, r["verses"]), "", 0, f"salvioni-{r['version']}"),
                 ("eml", r["text"], "en", span(en, r["verses"]), "", 0, f"salvioni-{r['version']}")]
write(D, rows)

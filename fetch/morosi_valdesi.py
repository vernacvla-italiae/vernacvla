"""Alpine Occitan of the Waldensian valleys of Piedmont in the "Saggi letterarj" of G. Morosi, L'odierno
linguaggio dei Valdesi del Piemonte (Archivio glottologico italiano XI, 1890, p. 399-415): the Prodigal Son
(Luke 15:11-32) in the speech of Pral (Val Germanasca), Pramollo and Angrogna, the Parable of the Sower
(Matthew 13:3-9, and in Angrogna also the explanation, 13:18-23) in the Bassa Val San Martino and Angrogna,
the novella I,9 of the Decameron in the speech of Pral, and 38 proverbs and sayings of Pral with Morosi's
Italian.

    python fetch/morosi_valdesi.py [<data>]

The OCR of the Toronto scan (https://archive.org/details/archivioglottolo11fireuoft, leaves 423-436, kept in
raw/agi11_p399-415_djvu.txt.gz) garbles Morosi's phonetic notation, so raw/transcription.tsv was transcribed
from the page images (fetch/page_images.py) in a simplified spelling: macrons, the subscript marks of open
vowels and superscript glides are dropped, the palatal g with a diacritic is written g, while accents, ü, ö,
ñ and ç are kept. The versions run on without verse numbers and were cut at the verse boundaries by reading
them against the Italian; all three Prodigal Sons leave out the son's confession (Luke 15:21), and the Sower
starts at "Ecco, un seminatore" (13:3b). The parables are paired with the Diodati 1885 and the KJV (read from
comuni/biondelli-figliol-prodigo/raw), the novella by segment with the modern Italian of comuni/papanti
(italiano.txt; the Pral version leaves out segment 7), the proverbs with Morosi's Italian (the 8 proverbs he
does not translate, and his explanations in brackets, are left out). The versions of the Nobla Leyczon in
the same pages translate a medieval Waldensian poem, not Italian, and are not used. clean=0, group =
morosi-<place>-<text>.
"""
import csv, re, sys, zipfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

D = data_dir() / "comuni" / "morosi-valdesi"
BIBLE = data_dir() / "comuni" / "biondelli-figliol-prodigo" / "raw"
PAPANTI_IT = data_dir() / "comuni" / "papanti" / "italiano.txt"


def bible(v):
    out = {}
    with zipfile.ZipFile(BIBLE / f"{v}_vpl.zip") as z:
        for line in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
            m = re.match(r"(LUK) (15):(\d+) (.*)|(MAT) (13):(\d+) (.*)", line)
            if m:
                book, ch, vs, text = (m[1], m[2], m[3], m[4]) if m[1] else (m[5], m[6], m[7], m[8])
                text = re.sub(r"^(\W*)([^\W\d_]{2,})", lambda x: x[1] + (x[2].capitalize() if x[2].isupper()
                              else x[2]), text.replace("[", "").replace("]", ""))
                out[f"{book}{ch}:{vs}"] = text
    return out


def ref_text(b, ref, pivot):
    if ref.endswith("b"):  # 13:3b, the parable without its narrative frame
        t = b[ref[:-1]]
        return t.split("dicendo: ", 1)[1] if pivot == "it" else t.split("saying, ", 1)[1].rstrip(";") + "."
    return b[ref]


B = {"it": bible("ita1885"), "en": bible("eng-kjv")}
boccaccio = PAPANTI_IT.read_text(encoding="utf-8").splitlines()
rows = []
with open(D / "raw" / "transcription.tsv", encoding="utf-8") as f:
    for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
        kind = r["ref"].split(":")[0]
        if kind.startswith(("LUK", "MAT")):
            group = f"morosi-{r['version']}-{'prodigo' if kind == 'LUK15' else 'seminatore'}"
            for p in ("it", "en"):
                rows.append(("oci_alp", r["text"], p, ref_text(B[p], r["ref"], p), "", 0, group))
        elif kind == "BOC":
            rows.append(("oci_alp", r["text"], "it", boccaccio[int(r["ref"].split(":")[1]) - 1], "", 0,
                         f"morosi-{r['version']}-boccaccio"))
        else:
            rows.append(("oci_alp", r["text"], "it", r["it"], "", 0, f"morosi-{r['version']}-proverbi"))
write(D, rows)

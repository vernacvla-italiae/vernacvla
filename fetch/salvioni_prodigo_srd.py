"""Parable of the Prodigal Son (Luke 15:11-32) in the Logudorese and Campidanese versions sent to Bernardino Biondelli
(1838-1845) and published by C. Salvioni, Versioni sarde, corse e caprajese della parabola del figliuol prodigo tratte
dalle carte Biondelli (Archivio storico sardo IX, 1913), aligned by verse with the Diodati 1885 and the KJV.

    python fetch/salvioni_prodigo_srd.py [<data>]

The OCR of the PHAIDRA scan on the Internet Archive misreads most Sardinian words, so raw/versions.tsv (version,
verse, leaf, text) was transcribed by reading the page images (fetch/page_images.py, leaves 6-23). Taken: the
numbered prose versions, Logudorese A, C, D (Bosa), E and F (Bitti) and Campidanese A to E; left out: Logudorese B
(a paraphrase in verse) and G (Bitti, without verse numbers), and the Gallurese, Sassarese and Algherese versions
(no code yet). Salvioni's notes in brackets and the footnote calls are not transcribed, the misprinted verse numbers
of Campidanese B (24 twice, 30 for 29) are corrected, and a verse that joins two of the Bible ("11-12") gets the two
Bible verses joined. A verse much shorter or longer than the Diodati (the abridged ones) is left out. The Bible
texts are read from comuni/biondelli-figliol-prodigo/raw (run fetch/biondelli_figliol_prodigo.py --download first).
"""
import csv, re, sys, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
D = DATA / "sardo" / "salvioni-figliol-prodigo"
BIBLES = DATA / "comuni" / "biondelli-figliol-prodigo" / "raw"


def luke15(v):
    out = {}
    with zipfile.ZipFile(BIBLES / f"{v}_vpl.zip") as z:
        for line in z.read(f"{v}_vpl.txt").decode("utf-8-sig").splitlines():
            m = re.match(r"LUK 15:(\d+) (.*)", line)
            if m and int(m[1]) >= 11:
                t = re.sub(r"[\[\]¶]", "", m[2]).strip()
                out[int(m[1])] = re.sub(r"^(\W*)([^\W\d_]{2,})",
                                        lambda x: x[1] + (x[2].capitalize() if x[2].isupper() else x[2]), t)
    return out


def rows():
    refs = {"it": luke15("ita1885"), "en": luke15("eng-kjv")}
    kept = {}
    for r in csv.DictReader(open(D / "raw" / "versions.tsv", encoding="utf-8"), delimiter="\t",
                            quoting=csv.QUOTE_NONE):
        a, _, b = r["verse"].partition("-")
        vs = range(int(a), int(b or a) + 1)
        it = " ".join(refs["it"][v] for v in vs)
        if not 0.5 * len(it) <= len(r["text"]) <= 1.8 * len(it):
            continue
        kept[r["version"]] = kept.get(r["version"], 0) + 1
        for pivot, ref in refs.items():
            yield "srd", r["text"], pivot, " ".join(ref[v] for v in vs), "", 0, r["version"]
    for k, n in kept.items():
        print(k, n, "verses kept", file=sys.stderr)


if __name__ == "__main__":
    write(D, rows())

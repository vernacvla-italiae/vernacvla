"""Venetian equivalents of the Italian-Venetian index at the end of G. Boerio, Dizionario del dialetto veneziano
(Venezia, 3rd ed. 1867, public domain), leaves 830-980 of the scan dizionariodeldi00boergoog.

    python fetch/boerio_indice.py <data>

The index gives an Italian word or phrase in italics and its Venetian equivalent in roman type ("Andare a cane,
Vegnir al salto"). The pages were transcribed by reading the page images (fetch/page_images.py), in blocks of 20
leaves, each block checked against the images by up to two fresh readers (raw/chunks/<block>.tsv, columns leaf,
type, dialect, italian). The pairs whose Venetian side has two or more words go to pairs.tsv, the others
(a single Venetian word) to lexicon.tsv.
"""
import csv, glob, os, sys

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "veneto", "boerio-indice")


def main():
    seen, rows = set(), {"pairs.tsv": [], "lexicon.tsv": []}
    for f in sorted(glob.glob(os.path.join(D, "raw", "chunks", "*.tsv"))):
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            x, y = " ".join((r.get("dialect") or "").split()), " ".join((r.get("italian") or "").split())
            if not x or not y or x.lower() == y.lower() or (x, y) in seen:
                continue
            seen.add((x, y))
            name = "pairs.tsv" if len(x.split()) >= 2 else "lexicon.tsv"
            rows[name].append(["vec", x, "it", y, "", "0", f"leaf {r['leaf']}"])
    for name, rr in rows.items():
        with open(os.path.join(D, name), "w", encoding="utf-8") as fh:
            fh.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
            fh.writelines("\t".join(r) + "\n" for r in rr)
        print(len(rr), "->", os.path.join(D, name))


if __name__ == "__main__":
    main()

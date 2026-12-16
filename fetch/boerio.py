"""Venetian phrases and words of G. Boerio, Dizionario del dialetto veneziano (Venezia, 3rd ed. 1867, public domain).

    python fetch/boerio.py <data>

The OCR of the scan (Internet Archive dizionariodeldi00boergoog) loses the small capitals of the
Venetian and the italic Italian that tell the phrase from its equivalent, so the pages were
transcribed by reading the page images
(fetch/page_images.py), in blocks of 20 leaves, each block then checked against the images by fresh readers
(up to two rounds; raw/chunks/<block>.tsv, columns leaf, type, dialect, italian). The phrases (two or more
words on the Venetian side) go to pairs.tsv, the headwords with their italic equivalent to lexicon.tsv;
the Italian side is the first italic equivalent, never the explanation.
"""
import csv, glob, os, sys

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "veneto", "boerio")


def main():
    seen, rows = set(), {"phrase": [], "word": []}
    for f in sorted(glob.glob(os.path.join(D, "raw", "chunks", "*.tsv"))):
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            t, x, y = (r.get("type") or "").strip(), " ".join((r.get("dialect") or "").split()), " ".join((r.get("italian") or "").split())
            if t not in rows or not x or not y or x.lower() == y.lower() or (t, x, y) in seen:
                continue
            seen.add((t, x, y))
            rows[t].append(["vec", x, "it", y, "", "0", f"leaf {r['leaf']}"])
    for t, name in (("phrase", "pairs.tsv"), ("word", "lexicon.tsv")):
        with open(os.path.join(D, name), "w", encoding="utf-8") as fh:
            fh.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
            fh.writelines("\t".join(r) + "\n" for r in rows[t])
        print(len(rows[t]), t + "s ->", os.path.join(D, name))


if __name__ == "__main__":
    main()

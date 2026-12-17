"""The Tuscan versions of Papanti, I parlari italiani in Certaldo (Livorno, 1875, public domain), which
fetch/papanti.py leaves out, as Central Italian (cit): the provinces of Arezzo, Florence, Grosseto, Livorno,
Lucca, Pisa and Siena, without the Romagnol towns of the province of Florence (already eml in papanti.py), the
Lunigiana and the Garfagnana (province of Massa e Carrara), the Florentine "of the civil people" (Italian) and
the versions of the province of Siracusa, which the OCR files under Siena.

    python fetch/papanti_toscana.py <data>

It reads the raw files of data/comuni/papanti (run papanti.py --download first) and aligns each version with
the modern Italian of the novella in the same way, writing pairs.tsv and docs.tsv into
data/comuni/papanti-toscana. The OCR is noisy and all pairs are clean=0; group = page and town.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import papanti as P

TUSCAN = re.compile(r"FIRENZE|AREZZO|SIENA|PISA|LIVORNO|LUCC|GROSSETO")
NOT_TUSCAN = re.compile(r"AUGUSTA|AVOLA|MODICA|NOTO|SIRACUSA")


def main():
    out = os.path.join(os.path.dirname(P.D), "papanti-toscana")
    os.makedirs(out, exist_ok=True)
    boc = [l.strip() for l in open(os.path.join(P.D, "boccaccio.txt"), encoding="utf-8") if l.strip()]
    ita = [l.strip() for l in open(os.path.join(P.D, "italiano.txt"), encoding="utf-8") if l.strip()]
    rows, docs, seen = [], [], set()
    for v in P.versions():
        if not TUSCAN.search(v["section"]) or NOT_TUSCAN.search(v["name"]) or "civil" in v["sub"].lower():
            continue
        if P.code(v["section"], v["name"], v["sub"]) is not None:          # Romagnol towns, coded by papanti.py
            continue
        text = P.clean_ocr(v["body"])
        if not 120 <= len(text.split()) <= 650:
            continue
        g = f"{v['page']:03d}-{P.slug(v['name'] + ' ' + v['sub'])[:40]}"
        clauses = [x for x in P.CLAUSE.split(text) if x.strip()]
        beads = P.align(clauses, boc) if len(clauses) >= 2 else None
        if not beads or g in seen:
            continue
        seen.add(g)
        docs.append(("cit", text, "it", " ".join(ita), "", 0, g))
        for a, b, i, j in beads:
            rows.append(("cit", " ".join(clauses[a:b]), "it", " ".join(ita[i:j]), "", 0, g))
    for name, rr in (("pairs.tsv", rows), ("docs.tsv", docs)):
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
            for r in rr:
                f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
    print(len(rows), "pairs,", len(docs), "versions ->", out, file=sys.stderr)


if __name__ == "__main__":
    main()

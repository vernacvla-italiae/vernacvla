"""The two Francoprovençal versions of Papanti's Novella I,9 (1875) from Italian territory, Aosta and Gravere
(Val di Susa), which fetch/papanti.py leaves out: read from the same OCR (data/comuni/papanti/raw, fetched by
papanti.py --download) and aligned by clause with the modern Italian of data/comuni/papanti/italiano.txt by the
functions of papanti.py. The Savoyard versions (France) and Gressoney (Walser) are not taken."""
import os, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
DATA = pathlib.Path(__file__).resolve().parents[2] / "data"
sys.argv = [sys.argv[0], str(DATA)]
import papanti as P
from _tsvout import write

TOWNS = {510: "aosta", 514: "gravere"}  # page of the OCR: the town ("URAVEEE (Val di Susa)", most likely Gravere)


def main():
    boc = [l.strip() for l in open(os.path.join(P.D, "boccaccio.txt"), encoding="utf-8") if l.strip()]
    ita = [l.strip() for l in open(os.path.join(P.D, "italiano.txt"), encoding="utf-8") if l.strip()]
    rows = []
    for v in P.versions():
        if v["page"] not in TOWNS or not re.search(r"AOSTA|URAVE", v["name"]):
            continue
        clauses = [x for x in P.CLAUSE.split(P.clean_ocr(v["body"])) if x.strip()]
        beads = P.align(clauses, boc) or []
        print(TOWNS[v["page"]], len(clauses), "clauses,", len(beads), "pairs", file=sys.stderr)
        rows += [("frp", " ".join(clauses[a:b]), "it", " ".join(ita[i:j]), "", 0, f"papanti-{TOWNS[v['page']]}") for a, b, i, j in beads]
    write(DATA / "francoprovenzale/papanti-frp", rows)


main()

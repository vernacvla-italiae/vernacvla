"""The Tuscan versions of Papanti, I parlari italiani in Certaldo (Livorno, 1875, public domain), which
fetch/papanti.py leaves out, as Central Italian (cit): the provinces of Arezzo, Florence, Grosseto, Livorno,
Lucca, Pisa and Siena, without the Romagnol towns of the province of Florence (already eml in papanti.py), the
Lunigiana and the Garfagnana (province of Massa e Carrara), the Florentine "of the civil people", the versions of
Prato and of Pistoia "in the present language" (all three close to Italian) and the versions of the province of
Siracusa, which the OCR files under Siena.

    python fetch/papanti_toscana.py <data>

It reads the raw files of data/comuni/papanti (run papanti.py --download first) and aligns each version with
the modern Italian of the novella as papanti.py does, but pinned to anchors (see anchored()): a version without
them gives no pairs, only its row of docs.tsv. It writes pairs.tsv and docs.tsv into
data/comuni/papanti-toscana. The OCR is noisy and all pairs are clean=0; group = page and town.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import papanti as P

TUSCAN = re.compile(r"FIRENZE|AREZZO|SIENA|PISA|LIVORNO|LUCC|GROSSETO")
NOT_TUSCAN = re.compile(r"AUGUSTA|AVOLA|MODICA|NOTO|SIRACUSA")
NEAR_ITALIAN = re.compile(r"prato|pistoia.*attuale")
WEEP = re.compile(r"pi[aée]?[gn]n|piang|piagn|pign", re.I)                  # "Andò piangendo davanti a lui"
HEARD = re.compile(r"^(?:\S+\s+){0,6}?(?:s[ei]nt(?:endo|ito|uto|uta|ì\b)|intes|capit)", re.I)  # "Sentendo questo"
KING = re.compile(r"\W*(?:e'?\s+|allora\s+|il\s+|el\s+|lo\s+|i'\s+|er\s+|'l\s+)?(?:r[eèé]|b[eé]ie)\b", re.I)
KING_IN = re.compile(r"(?:\b|(?<=[a-z]))(?:[RB][eèé]|[RB]ene|R[ée]je|B[ée]ie|[RSB]eglie)\b")


def anchored(clauses, boc):
    """Beads (a, b, i, j) of the clauses with the 8 segments, the alignment pinned to anchors: the clause in which
    the woman goes weeping to the king opens segment 4, the clause after it opens her speech (segment 5) when it
    ends with a colon, the clause opening with the king after that opens segment 7, and a clause with "sentendo"
    in its first words before segment 4 opens segment 3. Between two anchors the clauses are aligned as in
    papanti.py; a stretch that does not align, or segments 0-2 when the one aligned to segment 1 (the woman resolves
    to go to the king) does not name the king, is one pair. None without the first anchor."""
    w = next((i for i in range(2, len(clauses)) if WEEP.search(clauses[i])), None)
    if w is None:
        return None
    h = next((i for i in range(2, w) if HEARD.search(clauses[i])), None)
    cuts = [(0, 0)] + ([(h, 3)] if h else []) + [(w, 4)]
    if clauses[w].rstrip().endswith(":") and w + 1 < len(clauses):
        cuts.append((w + 1, 5))
    k = next((i for i in range(cuts[-1][0] + 1, len(clauses)) if KING.match(clauses[i])), None)
    if k is not None:
        cuts.append((k, 7))
    cuts.append((len(clauses), len(boc)))
    beads = []
    for (a, i), (b, j) in zip(cuts, cuts[1:]):
        part = P.align(clauses[a:b], boc[i:j]) if j - i > 1 and b - a >= 2 else None
        if part and i == 0 and not any(u <= 1 < v and v - u == 1 and KING_IN.search(clauses[a + y - 1])
                                       for x, y, u, v in part):
            part = None
        beads += [(a + x, a + y, i + u, i + v) for x, y, u, v in part] if part else [(a, b, i, j)]
    return beads


def main():
    out = os.path.join(os.path.dirname(P.D), "papanti-toscana")
    os.makedirs(out, exist_ok=True)
    boc = [l.strip() for l in open(os.path.join(P.D, "boccaccio.txt"), encoding="utf-8") if l.strip()]
    ita = [l.strip() for l in open(os.path.join(P.D, "italiano.txt"), encoding="utf-8") if l.strip()]
    rows, docs, seen = [], [], set()
    for v in P.versions():
        if not TUSCAN.search(v["section"]) or NOT_TUSCAN.search(v["name"]) or "civil" in v["sub"].lower() or \
                NEAR_ITALIAN.search(P.slug(v["name"] + " " + v["sub"])):
            continue
        if P.code(v["section"], v["name"], v["sub"]) is not None:          # Romagnol towns, coded by papanti.py
            continue
        text = P.clean_ocr(v["body"])
        if not 120 <= len(text.split()) <= 650:
            continue
        g = f"{v['page']:03d}-{P.slug(v['name'] + ' ' + v['sub'])[:40]}"
        clauses = [x for x in P.CLAUSE.split(text) if x.strip()]
        if g in seen:
            continue
        seen.add(g)
        docs.append(("cit", text, "it", " ".join(ita), "", 0, g))
        for a, b, i, j in anchored(clauses, boc) or ():
            rows.append(("cit", " ".join(clauses[a:b]), "it", " ".join(ita[i:j]), "", 0, g))
    for name, rr in (("pairs.tsv", rows), ("docs.tsv", docs)):
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
            for r in rr:
                f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
    print(len(rows), "pairs,", len(docs), "versions ->", out, file=sys.stderr)


if __name__ == "__main__":
    main()

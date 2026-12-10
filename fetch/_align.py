"""Length-based sentence aligner (Gale and Church, 1993) shared by the fetch/ converters of literary texts."""
import math
import re

# bead (items of a, items of b) -> prior probability
BEADS = {(1, 1): 0.89, (1, 0): 0.005, (0, 1): 0.005, (2, 1): 0.0445, (1, 2): 0.0445, (2, 2): 0.011}
S2 = 6.8
SENT = re.compile(r"(?<=[.!?;:»”])\s+(?=[«“\"'A-ZÀ-ÚÈÉÌÒÙ])")


def sentences(par):
    return [s.strip() for s in SENT.split(par) if s.strip()]


def _cost(la, lb, c, bead, beads):
    if la == 0 and lb == 0:
        return 0.0
    mean = (la + lb / c) / 2
    z = abs(c * la - lb) / math.sqrt(max(mean, 1) * S2)
    pd = max(2 * (1 - 0.5 * (1 + math.erf(z / math.sqrt(2)))), 1e-12)
    return -math.log(beads[bead]) - math.log(pd)


# free literary translations: clauses merge more often than sentences do
LOOSE = {**BEADS, (1, 3): 0.01, (3, 1): 0.01, (2, 3): 0.005, (3, 2): 0.005}
CLAUSE = re.compile(r"(?<=[.!?;:])\s+")
FINAL = re.compile(r"[.!?][»”\"')]*$")


def gale_church(a, b, beads=BEADS):
    """Align two lists of strings; returns [(a_items, b_items, cost)] in order."""
    la, lb = [len(x) for x in a], [len(x) for x in b]
    c = (sum(lb) / sum(la)) if sum(la) else 1.0
    n, m = len(a), len(b)
    inf = float("inf")
    D = [[inf] * (m + 1) for _ in range(n + 1)]
    B = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            if i == j == 0:
                continue
            for (di, dj) in beads:
                if i >= di and j >= dj and D[i - di][j - dj] < inf:
                    v = D[i - di][j - dj] + _cost(sum(la[i - di:i]), sum(lb[j - dj:j]), c, (di, dj), beads)
                    if v < D[i][j]:
                        D[i][j], B[i][j] = v, (di, dj)
    out, i, j = [], n, m
    while i or j:
        di, dj = B[i][j]
        out.append((a[i - di:i], b[j - dj:j], D[i][j] - D[i - di][j - dj]))
        i, j = i - di, j - dj
    return out[::-1]


def align_text(pa, pb, max_cost=8.0):
    """Paragraphs first, then sentences inside each paragraph bead; yields (text_a, text_b) of the non-empty beads."""
    for ga, gb, _ in gale_church(pa, pb):
        if not ga or not gb:
            continue
        sa = [s for p in ga for s in sentences(p)]
        sb = [s for p in gb for s in sentences(p)]
        for xa, xb, cost in gale_church(sa, sb):
            if xa and xb and cost <= max_cost:
                yield " ".join(xa), " ".join(xb)


def align_chunks(ta, tb, max_len=300):
    """Clause-level alignment of two whole texts, merged back into chunks that end a sentence on both sides."""
    ca = [x for x in CLAUSE.split(" ".join(ta.split())) if x]
    cb = [x for x in CLAUSE.split(" ".join(tb.split())) if x]
    xa, xb = [], []
    for ga, gb, _ in gale_church(ca, cb, LOOSE):
        if not ga or not gb:  # an omission breaks the chunk
            xa, xb = [], []
            continue
        xa += ga
        xb += gb
        ja, jb = " ".join(xa), " ".join(xb)
        if (FINAL.search(ja) and FINAL.search(jb)) or min(len(ja), len(jb)) > max_len:
            yield ja, jb
            xa, xb = [], []

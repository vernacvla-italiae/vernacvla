"""Divina Commedia in Friulian by Ermes Culos (Project Gutenberg #16190) aligned by tercet with Dante (PG #1012); (c) Culos, free PG distribution."""
import os, re, sys

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "friulano", "commedia-culos")
CANTICHE = ["Inferno"] * 34 + ["Purgatorio"] * 33 + ["Paradiso"] * 33


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def keep(t, r):
    if not t or not r or t == r:
        return False
    if min(sum(c.isalpha() for c in t), sum(c.isalpha() for c in r)) < 3:
        return False
    return 1 / 3 <= len(t) / len(r) <= 3


def write(rows, path):
    seen, n = set(), 0
    with open(path, "w", encoding="utf-8") as f:
        f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
        for r in rows:
            r = [norm(str(x)) for x in r]
            if keep(r[1], r[3]) and tuple(r[:4]) not in seen:
                seen.add(tuple(r[:4]))
                f.write("\t".join(r) + "\n")
                n += 1
    print(path, n)


def cantos(fn, enc, head):
    """Verse lines (indented in both PG files) of each canto, in order."""
    out = []
    for line in open(os.path.join(D, "raw", fn), encoding=enc).read().replace("\r", "").split("\n"):
        if "END OF" in line:
            break
        if len(line.strip()) < 40 and re.match(head, line.strip()):
            out.append([])
        elif out and line.startswith(" ") and line.strip():
            out[-1].append(line.strip())
    return [c for c in out if c]  # the table of contents gives empty cantos


def rows():
    fur = cantos("16190-8.txt", "cp1252", r"Cjànt ")
    ita = cantos("1012-0.txt", "utf-8", r"(Inferno|Purgatorio|Paradiso) • Canto")
    assert len(fur) == len(ita) == 100
    num = {}
    for k, (a, b) in enumerate(zip(fur, ita)):
        num[CANTICHE[k]] = num.get(CANTICHE[k], 0) + 1
        if len(a) != len(b):  # a few cantos have split/merged lines; Paradiso 31-33 are garbled in the PG file
            continue
        a = [re.sub(r"(?<=[^\W\d]|[,.;:!?”’])\d+", "", x) for x in a]  # Culos' footnote markers
        for j in range(0, len(a) - 1, 3):
            end = j + 4 if j + 4 == len(a) else j + 3  # closing single verse goes with the last tercet
            yield ["fur", " ".join(a[j:end]), "it", " ".join(b[j:end]), "", "0", "%s-%02d" % (CANTICHE[k], num[CANTICHE[k]])]


write(rows(), os.path.join(D, "pairs.tsv"))

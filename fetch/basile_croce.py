"""Basile, Lo cunto de li cunti (Gutenberg 77385-6) with B. Croce's Italian translation of 1925 (Gutenberg 79919-20); public domain."""
import re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_chunks

d = data_dir() / "napoletano/basile-croce"
ROMAN = {r: i + 1 for i, r in enumerate("I II III IV V VI VII VIII IX X".split())}
ORD = {w: i + 1 for i, w in enumerate("PRIMO SECONDO TERZO QUARTO QUINTO SESTO SETTIMO OTTAVO NONO DECIMO".split())}
GIORN = {w: i + 1 for i, w in enumerate("PRIMA SECONDA TERZA QUARTA QUINTA".split())}
END = re.compile(r"^(EGROCA|EGLOGA|NOTE:|\*\*\* END|[A-Z]+ JORNATA|GIORNATA [A-Z]+$|FINE DELLA)")


def nap_key(line, giornata):
    if line.startswith("SCOMPETURA DE LO CUNTO"):  # the end of the frame story, Croce's V.10
        return (5, 10)
    m = re.match(r"TRATTENEMIENTO ([IVX]+) De la Jornata (Primma|[IVX]+)", line)
    return m and (ROMAN.get(m.group(2), 1), ROMAN[m.group(1)])


def ita_key(line, giornata):
    m = re.match(r"TRATTENIMENTO ([A-Z]+)(?: DELLA GIORNATA ([A-Z]+))?\.?$", line)
    return m and (GIORN[m.group(2)] if m.group(2) else giornata, ORD[m.group(1)])


def tales(files, key):
    """{(giornata, tale): [paragraphs]} from the text between a tale header and the next header."""
    out, cur, giornata, buf = {}, None, 0, []
    lines = [l for f in files for l in (d / "raw" / f).read_text(encoding="utf-8").splitlines()]
    for line in lines + [""]:
        m = re.match(r"GIORNATA ([A-Z]+)$", line)
        if m and m.group(1) in GIORN:
            giornata = GIORN[m.group(1)]
        k = key(line, giornata)
        if k or END.match(line):
            cur = k
            out.setdefault(k, []) if k else None
            continue
        if cur:
            out[cur].append(line)
    for k, ls in out.items():
        pars = re.split(r"\n\s*\n", "\n".join(ls))
        pars = [re.sub(r"\[\d+\]|\[Illustrazione[^\]]*\]|_", "", p) for p in pars]
        # drop the tale titles (all capitals)
        out[k] = [" ".join(p.split()) for p in pars if p.strip() and not p.strip().isupper()]
    return out


nap = tales(["77385-0.txt", "77386-0.txt"], nap_key)
ita = tales(["79919-0.txt", "79920-0.txt"], ita_key)
print(len(nap), len(ita), sorted(set(nap) ^ set(ita)), file=sys.stderr)


def rows():
    for k in sorted(set(nap) & set(ita)):
        # the first paragraph is the argument of the tale, then frame and tale run in the same order
        pairs = [(nap[k][0], ita[k][0])] + list(align_chunks(" ".join(nap[k][1:]), " ".join(ita[k][1:])))
        for t, r in pairs:
            # Croce's translation is faithful but free and the alignment is by length only: clean=0
            yield "nap", t, "it", r, "", 0, "%d.%d" % k


write(d, rows())

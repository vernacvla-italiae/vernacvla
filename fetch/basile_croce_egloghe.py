"""The eclogues of G. B. Basile's Lo cunto de li cunti (La Tenta, La Stufa, La Volpara, at the end of days 2, 3 and 4)
aligned with B. Croce's Italian translation (Laterza 1925), from the Project Gutenberg texts that basile_croce.py
downloads into napoletano/basile-croce/raw (77385, 77386 Neapolitan; 79919, 79920 Italian). basile_croce.py leaves
the eclogues out; the fourth one, La Coppella (day 1), is missing from the Neapolitan Gutenberg text.

    python fetch/basile_croce_egloghe.py [<data>]

Each eclogue is a verse dialogue of two speakers; the speeches are split at the speaker labels (Neapolitan "_Col._",
"_C._"; Italian "COL.", also in the middle of a line), the speakers identified by the first letter of the label, and
the speeches of the two versions aligned with the same programme as basile_pastor_fido.py (same speaker only, close
lengths, shared letter trigrams); long speeches are split into clause chunks ending a sentence on both sides. The
prose that closes each eclogue (and the day) is aligned as one more chunk. clean=0; group = egloga-<day>."""
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _tsvout import write  # noqa: E402
from _align import align_chunks  # noqa: E402
from basile_pastor_fido import align, keep, MAX_SPEECH  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
DATA = Path(args[0]) if args else Path(__file__).resolve().parents[2] / "data"
RAW = DATA / "napoletano/basile-croce/raw"
OUT = DATA / "napoletano/basile-croce-egloghe"
# day: (Neapolitan file, n-th EGROCA in it), (Italian file, n-th EGLOGA in it)
ECLOGUES = {2: (("77385-0.txt", 0), ("79919-0.txt", 1)), 3: (("77385-0.txt", 1), ("79920-0.txt", 0)),
            4: (("77386-0.txt", 0), ("79920-0.txt", 1))}
NAP_LABEL = re.compile(r"_([A-Z][a-z’']{0,9})\._")
IT_LABEL = re.compile(r"(?:(?<=^)|(?<=\s))([A-Z]{2,6})\.(?=\s)")


def block(name, k, head):
    """Verse lines (indented) and closing prose of the k-th eclogue of a file."""
    lines = (RAW / name).read_text(encoding="utf-8").replace("\r", "").split("\n")
    starts = [i for i, l in enumerate(lines) if re.match(head, l)]
    i = starts[k] + 1
    verse, prose = [], []
    while i < len(lines):
        l = lines[i]
        if re.match(r"^[A-ZÀ-Ü][A-ZÀ-Ü ’'.,]{3,}$", l.strip()) and not l.startswith(" "):
            break
        if l.strip() and not prose and (l.startswith("    ") or not verse):
            verse.append(l)
        elif l.strip() and verse:
            prose.append(l.strip())
        i += 1
    return verse, prose


def clean(t):
    t = re.sub(r"\[\d+\]", "", t)
    t = re.sub(r"\s+\d+\s*$", "", t)  # Croce's line numbers
    return t.replace("_", "").strip()


def speeches(verse, label):
    text = " ".join(clean(l) if label is IT_LABEL else l.strip() for l in verse)
    parts = label.split(text)
    out = []
    for k in range(1, len(parts) - 1, 2):
        t = re.sub(r"\s+", " ", parts[k + 1]).replace("_", "").strip()
        if t:
            out.append((parts[k][0].lower(), t))
    return out


def rows():
    for day, ((nf, nk), (itf, ik)) in ECLOGUES.items():
        nv, np_ = block(nf, nk, r"^EGROCA")
        iv, ip = block(itf, ik, r"^EGLOGA")
        A, B = speeches(nv, NAP_LABEL), speeches(iv, IT_LABEL)
        kept = 0
        for i, j in align(A, B):
            x, y = A[i][1], B[j][1]
            for cx, cy in ([(x, y)] if max(len(x), len(y)) <= MAX_SPEECH else align_chunks(x, y, 250)):
                if keep(cx, cy):
                    kept += 1
                    yield "nap", cx, "it", cy, "", 0, f"egloga-{day}"
        np_ = [p for p in np_ if not re.match(r"_?Scompetura", p)]
        ip = [p for p in ip if not p.startswith("FINE")]
        for cx, cy in align_chunks(clean(" ".join(np_)), clean(" ".join(ip)), 250):
            if keep(cx, cy):
                kept += 1
                yield "nap", cx, "it", cy, "", 0, f"egloga-{day}"
        print(f"day {day}: {len(A)}/{len(B)} speeches, kept {kept}", file=sys.stderr)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    write(OUT, rows())

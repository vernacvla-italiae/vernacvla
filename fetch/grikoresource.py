"""Griko-Italian narrative corpus (bitbucket.org/antonis/grikoresource, Anastasopoulos et al. 2018); CC BY-NC-SA 4.0."""
import re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

d = data_dir() / "griko/grikoresource"
src = d / "raw/grikoresource/data"


def detok(s, elide):
    s = re.sub(r" ([,.;:!?)»])", r"\1", s)
    s = re.sub(r"([(«]) ", r"\1", s)
    return re.sub(r"(\w)' (?=\w)", r"\1'", s) if elide else s


def rows():
    # the uoi-corpus folder is the 330-sentence speech corpus we already have: only the 114 narratives
    for g in sorted(src.glob("griko/story-*.txt"), key=lambda p: int(p.stem.split("-")[1])):
        gr = g.read_text(encoding="utf-8").splitlines()
        it = (src / "italian" / g.name).read_text(encoding="utf-8").splitlines()
        assert len(gr) == len(it), g
        for t, r in zip(gr, it):
            yield "grk", detok(t, False), "it", detok(r, True), "", 1, g.stem


write(d, rows())

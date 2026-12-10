"""Piötòst (github.com/edoardosignoroni/piotost): WikiMatrix lmo-it revised by hand, no license stated."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

d = data_dir() / "lombardo/piotost"
lmo = open(d / "raw/train.lmo", encoding="utf-8").read().splitlines()
ita = open(d / "raw/train.ita", encoding="utf-8").read().splitlines()
assert len(lmo) == len(ita)
write(d, (("lmo", t, "it", r, "", 1, "") for t, r in zip(lmo, ita)))

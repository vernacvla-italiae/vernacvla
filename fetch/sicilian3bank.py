"""Sicilian3bank (Di Nuovo et al., CLiC-it 2025): three Sicilian short stories with their Italian translation, aligned by sentence; CC0."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "siciliano", "sicilian3bank")


def sents(lang):
    out = {}
    for line in open(os.path.join(D, "raw", f"Sicilian3bank_{lang}_gold_segmentation.txt"), encoding="utf-8"):
        if line.count("|") >= 2:
            tid, sid, text = line.rstrip("\n").split("|", 2)
            out[(tid.split("=")[1], sid.split("=")[1])] = (text, tid.split("=")[1])
    return out


sic, ita = sents("SIC"), sents("ITA")
write(D, (("scn", sic[k][0], "it", ita[k][0], "", 1, sic[k][1]) for k in sic if k in ita))

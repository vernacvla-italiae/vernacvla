"""WikiMatrix it-scn pairs edited by hand by Napizia (HF Napizia/Good-Sicilian-from-WikiMatrix); CC BY-SA 4.0."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "siciliano", "wikimatrix-napizia")
it = open(os.path.join(D, "raw", "wm.it"), encoding="utf-8").read().splitlines()
scn = open(os.path.join(D, "raw", "wm.scn"), encoding="utf-8").read().splitlines()
write(D, (("scn", s, "it", i, "", 1, "") for s, i in zip(scn, it)))

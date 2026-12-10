"""UD_Sicilian-STB (github.com/UniversalDependencies/UD_Sicilian-STB), Sicilian with corrected Italian translations; CC BY-SA 4.0."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

d = data_dir() / "siciliano/ud-stb"


def rows():
    doc = info = text = None
    for line in open(d / "raw/UD_Sicilian-STB/scn_stb-ud-test.conllu", encoding="utf-8"):
        key, _, val = line.partition(" = ")
        if key == "# newdoc id":
            doc, info = val.strip(), None
        elif key == "# doc_info":
            info = val.strip()
        elif key == "# text":
            text = val
        elif key == "# translation":
            # UD ships the treebank as a single test file; the group keeps each text (or dialect variant) together
            yield "scn", text, "it", val, "test", 1, info or doc


write(d, rows())

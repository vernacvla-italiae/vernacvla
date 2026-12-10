"""google/smol (SmolSent, SmolDoc, GATITOS) for the varieties of Italy, en pivot, CC BY 4.0."""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write


def rows(raw):
    for f in sorted(raw.glob("*/en_*.jsonl")):
        kind = f.parent.name
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            lang = r["tl"]
            if kind == "gatitos":    # word/phrase lexicon: not sentence-level
                for t in r["trgs"]:
                    yield lang, t, "en", r["src"], "", 0, ""
            elif kind == "smolsent":
                yield lang, r["trg"], "en", r["src"], "", 1, ""
            elif kind == "smoldoc":  # documents translated sentence by sentence
                for s, t in zip(r["srcs"], r["trgs"]):
                    yield lang, t, "en", s, "", 1, f"smoldoc-{r['id']}"


d = data_dir() / "comuni/smol"
write(d, rows(d / "raw"))

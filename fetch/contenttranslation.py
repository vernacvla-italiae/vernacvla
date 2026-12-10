"""Wikipedia Content Translation dump 20261204 (it/en -> regional languages of Italy), CC BY-SA 4.0."""
from collections import Counter
import gzip, json, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write, norm

LANGS = {"vec": "vec", "lij": "lij", "eml": "eml", "lmo": "lmo", "pms": "pms", "nap": "nap", "scn": "scn",
         "fur": "fur", "sc": "srd", "lld": "lld", "co": "cos"}  # wiki code -> our code
SPLIT = re.compile(r"(?<=[.!?…])\s+(?=[\"«(\[A-ZÀ-ÖØ-Þ])")


def text(r, k):
    return norm(re.sub(r"\[\d+\]", "", (r.get(k) or {}).get("content") or ""))


def sim(a, b):
    """Dice overlap of word multisets: cheap stand-in for an edit ratio."""
    x, y = Counter(a.lower().split()), Counter(b.lower().split())
    return 2 * sum((x & y).values()) / max(1, sum(x.values()) + sum(y.values()))


def rows(raw):
    for f in sorted(raw.glob("cx-corpora.*.text.json.gz")):
        for r in json.load(gzip.open(f)):
            lang, pivot = LANGS.get(r["targetLanguage"]), r["sourceLanguage"]
            src, tgt, mt = text(r, "source"), text(r, "target"), text(r, "mt")
            if not lang or pivot not in ("it", "en") or not src or not tgt:
                continue
            if mt and sim(mt, tgt) > 0.98 or sim(src, tgt) > 0.95:  # unedited MT or untranslated copy
                continue
            group = f"cx-{r['id'].split('/')[0]}"
            ss, ts = SPLIT.split(src), SPLIT.split(tgt)
            if len(ss) == len(ts) == 1:   # one human-edited sentence on both sides
                yield lang, tgt, pivot, src, "", 1, group
            elif len(ss) == len(ts):      # aligned by sentence count only
                for s, t in zip(ss, ts):
                    yield lang, t, pivot, s, "", 0, group
            elif len(tgt) <= 600:         # short multi-sentence paragraph kept whole
                yield lang, tgt, pivot, src, "", 0, group


d = data_dir() / "comuni/contenttranslation"
write(d, rows(d / "raw"))

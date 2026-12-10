"""MediaWiki interface messages (translatewiki.net volunteers): core languages/i18n and the i18n of the extensions deployed by
Wikimedia, aligned by key with it.json and en.json; GPL-2.0-or-later. sc goes to srd, sdc (Sassarese) to cos, egl, rgn and eml to eml."""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "comuni", "mediawiki")
CODES = {"lij": "lij", "vec": "vec", "pms": "pms", "lmo": "lmo", "nap": "nap", "scn": "scn", "fur": "fur", "lld": "lld",
         "sc": "srd", "sdc": "cos", "co": "cos", "egl": "eml", "rgn": "eml", "eml": "eml"}
MARKUP = re.compile(r"\{\{|\}\}|<[a-zA-Z/!]|\[\[|\]\]|\[https?:|__|^\s*[*#:;]|&[a-z]+;|''")


def load(f):
    try:
        return {k: v for k, v in json.load(open(f, encoding="utf-8")).items() if not k.startswith("@") and isinstance(v, str)}
    except (OSError, ValueError):
        return {}


def usable(s):
    return s and not MARKUP.search(s) and "\n" not in s.strip()


def dirs():
    yield from sorted(glob.glob(os.path.join(D, "raw", "core", "languages", "i18n", "**", "en.json"), recursive=True))
    yield from sorted(glob.glob(os.path.join(D, "raw", "ext", "*", "en.json")))


def rows():
    for en_f in dirs():
        d = os.path.dirname(en_f)
        group = os.path.relpath(d, os.path.join(D, "raw"))
        piv = {"en": load(en_f), "it": load(os.path.join(d, "it.json"))}
        for code, lang in CODES.items():
            msgs = load(os.path.join(d, code + ".json"))
            for k, t in msgs.items():
                for p, ref in piv.items():
                    r = ref.get(k)
                    if usable(t) and usable(r) and t != piv["it"].get(k):
                        yield lang, t, p, r, "", 1, group


write(D, rows())

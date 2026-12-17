"""MediaWiki interface messages in Francoprovençal (frp, translatewiki.net volunteers), aligned by key with it.json and
en.json; GPL-2.0-or-later. The frp of translatewiki is written by a few Lyonnais and Bressan contributors in the
supradialectal spelling (ORB), not in Valdôtain: kept for the vocabulary and the morphology, clean=0.

    python fetch/mediawiki_frp.py <data> [--download]

The core messages are read from comuni/mediawiki/raw (which already holds core/languages/i18n with frp.json); the
extensions there have no frp.json, so --download fetches i18n/frp.json of each extension in comuni/mediawiki/raw/ext
from the Wikimedia GitHub mirror (one request a second, gzipped into raw/ext/<name>.json.gz; resumable). Messages with
wikitext, HTML, placeholders ($1) or the same text as the Italian are left out. group = message file.
"""
import glob, gzip, json, os, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
DATA = data_dir()
MW = DATA / "comuni" / "mediawiki" / "raw"
OUT = DATA / "francoprovenzale" / "mediawiki-frp"
RAW = OUT / "raw" / "ext"
MARKUP = re.compile(r"\{\{|\}\}|<[a-zA-Z/!]|\[\[|\]\]|\[https?:|__|^\s*[*#:;]|&[a-z]+;|''|\$\d")

if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    for d in sorted(glob.glob(str(MW / "ext" / "*"))):
        name = os.path.basename(d)
        dest = RAW / (name + ".json.gz")
        if dest.exists():
            continue
        url = f"https://raw.githubusercontent.com/wikimedia/mediawiki-extensions-{name}/master/i18n/frp.json"
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except urllib.error.HTTPError as e:
            body = b"{}" if e.code == 404 else None
        if body is not None:
            dest.write_bytes(gzip.compress(body))
        time.sleep(1)


def load(f):
    try:
        op = gzip.open if str(f).endswith(".gz") else open
        with op(f, "rt", encoding="utf-8") as h:
            return {k: v for k, v in json.load(h).items() if not k.startswith("@") and isinstance(v, str)}
    except (OSError, ValueError):
        return {}


def usable(s):
    return s and not MARKUP.search(s) and "\n" not in s.strip()


def files():
    for f in sorted(glob.glob(str(MW / "core" / "languages" / "i18n" / "**" / "frp.json"), recursive=True)):
        yield os.path.relpath(os.path.dirname(f), MW), f, os.path.dirname(f)
    for f in sorted(glob.glob(str(RAW / "*.json.gz"))):
        name = os.path.basename(f)[:-len(".json.gz")]
        yield "ext/" + name, f, str(MW / "ext" / name)


def rows():
    for group, frp_f, d in files():
        msgs = load(frp_f)
        piv = {"it": load(os.path.join(d, "it.json")), "en": load(os.path.join(d, "en.json"))}
        for k, t in msgs.items():
            for p, ref in piv.items():
                r = ref.get(k)
                if usable(t) and usable(r) and t != piv["it"].get(k) and t != piv["en"].get(k):
                    yield "frp", t, p, r, "", 0, group


write(OUT, rows())

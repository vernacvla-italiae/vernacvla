"""Ubuntu interface strings (Launchpad translations, OPUS Ubuntu v14.10) in Francoprovençal, Piedmontese and Ligurian
with their Italian and English, a corpus of OPUS that comuni/opus does not hold; GPL like the software it comes from.

    python fetch/opus_ubuntu_nw.py <data> [--download]

--download fetches the moses zips of OPUS (one request a second) into raw/. Accelerator marks (_, & and ~) and HTML
tags are removed; pairs that are equal, made only of placeholders or punctuation, or of very different lengths are
dropped, and so are strings that still contain English words and strings already in comuni/opus (GNOME,
translatewiki), release names ("Ubuntu 7.04 'Feisty Fawn'") and strings where two place names were glued
together by the export ("At Ta'ifDhahranAz Zahran", a lowercase letter followed by a capital). The alignment
of OPUS Ubuntu has shifted lines, so a string is kept only if it shares a word stem with its Italian (and with
English only if its Italian pair passed). clean=0 (interface strings), group = ubuntu-<pivot>.
"""
import io, re, sys, time, unicodedata, zipfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://object.pouta.csc.fi/OPUS-Ubuntu/v14.10/moses/%s.txt.zip"
PAIRS = {"frp-it": ("frp", "it"), "en-frp": ("frp", "en"), "it-pms": ("pms", "it"), "en-pms": ("pms", "en"),
         "it-lij": ("lij", "it"), "en-lij": ("lij", "en")}
D = data_dir() / "comuni" / "ubuntu-nw"
RAW = D / "raw"
NOISE = re.compile(r"</?[a-zA-Z][^>]*>|_(?=\w)|&(?=\w)|~(?=\w)|\^(?=\w)")
RELEASE = re.compile(r"\bUbuntu \d")
GLUED = re.compile(r"[a-zà-ÿ][A-Z]")
SLOT = re.compile(r"%[\d$]*[sdiuxXfgc]|%\(\w+\)\w|\$\w+|\{\w*\}|<[^>]*>")


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for p in PAIRS:
        f = RAW / ("%s.txt.zip" % p)
        if not f.exists():
            time.sleep(1)
            f.write_bytes(urllib.request.urlopen(urllib.request.Request(URL % p, headers=UA), timeout=120).read())


def tidy(s):
    return re.sub(r"\s+", " ", NOISE.sub("", s)).strip()


ENGLISH = re.compile(r"\b(?:the|of|and|is|for|with|your|please|enter|location|server|file|show|click|next|before|every|which|are|"
                     r"called|port|security|query|device|data|new|edit|cancel|bridge|settings|this|that|you)\b|^[a-z]+-[a-z-]+$", re.I)


def known():
    """Strings already in comuni/opus (GNOME, translatewiki), so that the same string is not added twice."""
    seen = set()
    for f in (D.parent / "opus").glob("*/*/*.*-*.*"):
        if f.suffix[1:] in ("frp", "pms", "lij"):
            seen |= {tidy(x) for x in open(f, encoding="utf-8")}
    return seen


def stems(x):
    x = unicodedata.normalize("NFKD", x.lower())
    return {w[:4] for w in re.findall(r"[a-z]{3,}", "".join(c for c in x if not unicodedata.combining(c)))}


def candidates():
    old = known()
    for p, (lang, piv) in PAIRS.items():
        z = zipfile.ZipFile(RAW / ("%s.txt.zip" % p))
        a, b = sorted([lang, piv])
        la = io.TextIOWrapper(z.open("Ubuntu.%s-%s.%s" % (a, b, lang)), encoding="utf-8")
        lb = io.TextIOWrapper(z.open("Ubuntu.%s-%s.%s" % (a, b, piv)), encoding="utf-8")
        for t, r in zip(la, lb):
            t, r = tidy(t), tidy(r)
            if t.lower() == r.lower() or sum(c.isalpha() for c in SLOT.sub("", t)) < 3 or t in old:
                continue
            if ENGLISH.search(t) or t.lower() in r.lower():  # strings left in English in the localisation
                continue
            if RELEASE.search(t) or GLUED.search(t):
                continue
            if 1 / 3 <= (len(t) + 5) / (len(r) + 5) <= 3:
                yield lang, t, piv, r


def rows():
    """OPUS Ubuntu has misaligned lines: a string is kept with Italian only if the two share a word stem, and with
    English only if the same string passed that test with Italian."""
    cand = list(candidates())
    good = {(l, t) for l, t, piv, r in cand if piv == "it" and stems(t) & stems(r)}
    for l, t, piv, r in cand:
        if (l, t) in good:
            yield l, t, piv, r, "", 0, "ubuntu-" + piv


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    else:
        write(D, rows())

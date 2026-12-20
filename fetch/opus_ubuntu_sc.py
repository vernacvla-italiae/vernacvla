"""Ubuntu interface strings (Launchpad translations, OPUS Ubuntu v14.10) in Sardinian (sc, LSC-type spelling) with
their Italian and English, a corpus of OPUS that comuni/opus does not hold; GPL like the software it comes from.

    python fetch/opus_ubuntu_sc.py <data> [--download]

Same cleaning as fetch/opus_ubuntu.py (accelerators and tags removed; equal pairs, placeholder-only strings,
strings left in English and pairs of very different lengths dropped), plus the strings already in comuni/opus
(sardware, translatewiki) and sardo/weblate. The OPUS alignment has shifted lines, so a string is kept only if it
shares a word stem with its Italian (and with English only if its Italian pair passed). clean=0, group = ubuntu-<pivot>.
"""
import csv, io, sys, time, zipfile, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from opus_ubuntu import UA, URL, ENGLISH, SLOT, tidy, stems

PAIRS = {"it-sc": ("sc", "it"), "en-sc": ("sc", "en")}
D = data_dir() / "sardo" / "ubuntu-sc"
RAW = D / "raw"


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for p in PAIRS:
        f = RAW / ("%s.txt.zip" % p)
        if not f.exists():
            time.sleep(1)
            f.write_bytes(urllib.request.urlopen(urllib.request.Request(URL % p, headers=UA), timeout=120).read())


def known():
    """Sardinian strings already in comuni/opus and sardo/weblate."""
    seen = set()
    for f in (D.parent.parent / "comuni" / "opus").glob("*/*/*.sc"):
        seen |= {tidy(x) for x in open(f, encoding="utf-8")}
    w = D.parent / "weblate" / "pairs.tsv"
    if w.exists():
        with open(w, encoding="utf-8") as f:
            seen |= {tidy(r["text"].strip('"')) for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}
    return seen


def candidates():
    old = known()
    for p, (lang, piv) in PAIRS.items():
        z = zipfile.ZipFile(RAW / ("%s.txt.zip" % p))
        la = io.TextIOWrapper(z.open("Ubuntu.%s.%s" % (p, lang)), encoding="utf-8")
        lb = io.TextIOWrapper(z.open("Ubuntu.%s.%s" % (p, piv)), encoding="utf-8")
        for t, r in zip(la, lb):
            t, r = tidy(t), tidy(r)
            if t.lower() == r.lower() or sum(c.isalpha() for c in SLOT.sub("", t)) < 3 or t in old:
                continue
            if ENGLISH.search(t) or t.lower() in r.lower() or "launchpad" in t.lower():
                continue
            if 1 / 3 <= (len(t) + 5) / (len(r) + 5) <= 3:
                yield t, piv, r


def rows():
    cand = list(candidates())
    good = {t for t, piv, r in cand if piv == "it" and stems(t) & stems(r)}
    for t, piv, r in cand:
        if t in good:
            yield "srd", t, piv, r, "", 0, "ubuntu-" + piv


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    else:
        write(D, rows())

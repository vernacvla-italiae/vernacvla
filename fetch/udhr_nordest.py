"""The Universal Declaration of Human Rights in Friulian, Venetian and Val Badia Ladin, from the
XML of the Unicode UDHR project (eric-muller/udhr on GitHub, texts identified as OHCHR translations),
aligned with the Italian version of the same project paragraph by paragraph.

    python fetch/udhr_nordest.py <data> [--download]

Each paragraph and list item is keyed by its place in the document (preamble or article number,
then the position of the item in it); a pair is kept only when both versions have that key and
the article has the same number of items in the two languages, so a paragraph split differently
in one version drops the whole article rather than misaligning it. The document and preamble
titles are kept, the "Articolo N" headings are not. The
paragraphs are translations of the same official text, one sentence or a few; all pairs are
clean=0 (training only), so that they do not change the test sets. --download fetches the four XML files.
"""
import gzip, os, re, sys, pathlib, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://raw.githubusercontent.com/eric-muller/udhr/main/data/udhr/udhr_{}.xml"
LANGS = {"fur": "fur", "vec": "vec", "lld": "lld"}   # UDHR key: our code
D = data_dir() / "comuni" / "udhr-nordest"
RAW = D / "raw"
NS = "{http://efele.net/udhr}"

if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    for k in ["ita", *LANGS]:
        data = urllib.request.urlopen(urllib.request.Request(URL.format(k), headers=UA), timeout=60).read()
        with gzip.open(RAW / f"udhr_{k}.xml.gz", "wb") as f:
            f.write(data)


def units(key):
    """{section: [(item key, text)]} of one language."""
    root = ET.fromstring(gzip.open(RAW / f"udhr_{key}.xml.gz").read())
    out = {}
    title = root.find(NS + "title")
    if title is not None:
        out["title"] = [("title", title.text or "")]
    for sec in root:
        tag = sec.tag.replace(NS, "")
        if tag not in ("preamble", "article"):
            continue
        name = tag if tag == "preamble" else "art" + sec.get("number")
        items = []
        for el in sec.iter():
            t = el.tag.replace(NS, "")
            if t == "title" and tag == "article":
                items.append((t, ""))                   # "Articolo 5": kept as a slot, not paired
            elif t in ("title", "para") and el.text and el.text.strip():
                items.append((t, "".join(el.itertext())))
        out[name] = items
    return out


def sentences(s):
    return len(re.findall(r"[.;:!?](?:\s|$)", s.strip()))


it = units("ita")
rows = []
for key, code in LANGS.items():
    other = units(key)
    for sec, items in other.items():
        ref = it.get(sec)
        if not ref or [t for t, _ in ref] != [t for t, _ in items]:
            continue
        for (_, a), (_, b) in zip(items, ref):
            clean = sentences(a) <= 1 and sentences(b) <= 1
            rows.append((code, a, "it", b, "", 0, "udhr-" + sec))  # training only: clean pairs would change the test sets
write(D, rows)

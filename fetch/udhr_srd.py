"""The Universal Declaration of Human Rights in Logudorese Sardinian (UDHR key "src", the OHCHR
translation), from the XML of the Unicode UDHR project (eric-muller/udhr on GitHub), aligned paragraph
by paragraph with the Italian and the English versions of the same project.

    python fetch/udhr_srd.py <data> [--download]

Paragraphs and list items are keyed by section (title, preamble, article number) and position; an
article is used only when it has the same sequence of items in both languages. All pairs are clean=0 (training only), and the
paragraphs keep group = udhr-<section>. There is no Campidanese
or Sicilian version in the project.
"""
import gzip, re, sys, time, pathlib, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://raw.githubusercontent.com/eric-muller/udhr/main/data/udhr/udhr_{}.xml"
PIVOTS = {"ita": "it", "eng": "en"}
D = data_dir() / "sardo" / "udhr"
RAW = D / "raw"
NS = "{http://efele.net/udhr}"

if "--download" in sys.argv:
    RAW.mkdir(parents=True, exist_ok=True)
    for k in ["src", *PIVOTS]:
        data = urllib.request.urlopen(urllib.request.Request(URL.format(k), headers=UA), timeout=60).read()
        (RAW / f"udhr_{k}.xml.gz").write_bytes(gzip.compress(data))
        time.sleep(1)


def units(key):
    root = ET.fromstring(gzip.open(RAW / f"udhr_{key}.xml.gz").read())
    out = {}
    title = root.find(NS + "title")
    if title is not None:
        out["title"] = [("title", title.text or "")]
    for sec in root:
        tag = sec.tag.replace(NS, "")
        if tag not in ("preamble", "article"):
            continue
        items = []
        for el in sec.iter():
            t = el.tag.replace(NS, "")
            if t == "title" and tag == "article":
                items.append((t, ""))
            elif t in ("title", "para") and el.text and el.text.strip():
                items.append((t, "".join(el.itertext())))
        out[tag if tag == "preamble" else "art" + sec.get("number")] = items
    return out


def sentences(s):
    return len(re.findall(r"[.;:!?](?:\s|$)", s.strip()))


srd = units("src")
rows = []
for key, pivot in PIVOTS.items():
    ref = units(key)
    for sec, items in srd.items():
        other = ref.get(sec)
        if not other or [t for t, _ in other] != [t for t, _ in items]:
            continue
        for (_, a), (_, b) in zip(items, other):
            if a and b:
                rows.append(("srd", a, pivot, b, "", 0, "udhr-" + sec))  # training only: clean pairs would change the test sets
write(D, rows)

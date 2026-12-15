"""The Universal Declaration of Human Rights in Corsican and in Romagnol (the eml file of the UDHR in
Unicode project), aligned with the Italian and English versions of the same project, paragraph by
paragraph inside each article.

    python fetch/udhr.py <data> [--download]

The texts are the OHCHR translations as encoded in XML by the UDHR in Unicode project
(https://github.com/eric-muller/udhr). Paragraphs and list items are taken in order inside the
preamble and inside each article; where the two versions of an article have a different number of
paragraphs, the whole article is taken as one pair. --download fetches the XML files into raw/ (gzipped).
"""
import gzip, sys, time, pathlib, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
URL = "https://raw.githubusercontent.com/eric-muller/udhr/master/data/udhr/udhr_{}.xml"
VARIETIES = {"cos": ("cos", "corso"), "eml": ("eml", "emiliano")}  # file: (lang, folder)
PIVOTS = {"ita": "it", "eng": "en"}
NS = "{http://efele.net/udhr}"


def sections(path):
    """{section: [paragraph, ...]}, the section being 'preamble' or the article number."""
    root = ET.parse(gzip.open(path)).getroot()
    out = {}
    for el in root:
        tag = el.tag.replace(NS, "")
        if tag not in ("preamble", "article"):
            continue
        key = "preamble" if tag == "preamble" else el.get("number")
        paras = []
        for p in el.iter():
            if p.tag.replace(NS, "") in ("para",) and p.text:
                paras.append(" ".join("".join(p.itertext()).split()))
        out[key] = paras
    return out


def main():
    d = data_dir()
    for f, (lang, folder) in VARIETIES.items():
        raw = d / folder / "udhr/raw"
        raw.mkdir(parents=True, exist_ok=True)
        if "--download" in sys.argv:
            for name in [f, *PIVOTS]:
                if not (raw / f"udhr_{name}.xml.gz").exists():
                    req = urllib.request.Request(URL.format(name), headers=UA)
                    (raw / f"udhr_{name}.xml.gz").write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=60).read()))
                    time.sleep(1)
        src = sections(raw / f"udhr_{f}.xml.gz")
        rows = []
        for pv, code in PIVOTS.items():
            ref = sections(raw / f"udhr_{pv}.xml.gz")
            for key, paras in src.items():
                rp = ref.get(key)
                if not rp or not paras:
                    continue
                group = "preamble" if key == "preamble" else f"article {key}"
                if len(rp) == len(paras):
                    rows += [(lang, a, code, b, "", 0, group) for a, b in zip(paras, rp)]
                else:
                    rows.append((lang, " ".join(paras), code, " ".join(rp), "", 0, group))
        write(d / folder / "udhr", rows)


if __name__ == "__main__":
    main()

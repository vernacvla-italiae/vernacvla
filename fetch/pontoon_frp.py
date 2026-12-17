"""Mozilla Pontoon translation memory en-US -> frp (all projects), Mozilla UI strings (MPL 2.0). The frp of Pontoon is
the supradialectal Arpitan spelling (ORB), not Valdôtain: clean=0, group = project.

    python fetch/pontoon_frp.py <data> [--download]
"""
import gzip, html, re, sys, pathlib, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
XL = "{http://www.w3.org/XML/1998/namespace}lang"
PH = re.compile(r"\{|\}|%\d*\$?[sdfS@]|\$[A-Za-z]|&[a-z]+;|\\n|\[\[|\]\]")
D = data_dir() / "francoprovenzale" / "pontoon-frp"
RAW = D / "raw" / "frp.all-projects.tmx.gz"

if "--download" in sys.argv:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    url = "https://pontoon.mozilla.org/translation-memory/frp.all-projects.tmx"
    RAW.write_bytes(gzip.compress(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()))


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return None if PH.search(s) else s


def rows():
    for tu in ET.parse(gzip.open(RAW)).iter("tu"):
        seg = {tuv.get(XL): "".join(tuv.find("seg").itertext()) for tuv in tu.iter("tuv")}
        en, frp = clean(seg.get("en-US", "")), clean(seg.get("frp", ""))
        if en and frp and en.strip() != frp.strip():
            yield "frp", frp, "en", en, "", 0, tu.get("tuid", "").split(":")[0]


write(D, rows())

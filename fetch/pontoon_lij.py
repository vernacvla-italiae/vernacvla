"""Mozilla Pontoon translation memory en-US -> lij (all projects), Mozilla UI strings (MPL 2.0)."""
import html, re, sys, pathlib
import xml.etree.ElementTree as ET
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

XL = "{http://www.w3.org/XML/1998/namespace}lang"
PH = re.compile(r"\{|\}|%\d*\$?[sdf@]|\$[A-Za-z]|&[a-z]+;|\\n|\[\[|\]\]")


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return None if PH.search(s) else s


def rows(d):
    for tu in ET.parse(d / "raw/lij.all-projects.tmx").iter("tu"):
        seg = {tuv.get(XL): "".join(tuv.find("seg").itertext()) for tuv in tu.iter("tuv")}
        en, lij = clean(seg.get("en-US", "")), clean(seg.get("lij", ""))
        if en and lij:
            yield "lij", lij, "en", en, "", 0, tu.get("tuid", "").split(":")[0]


d = data_dir() / "ligure/pontoon"
write(d, rows(d))

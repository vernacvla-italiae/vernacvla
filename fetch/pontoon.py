"""Mozilla Pontoon translation memory, en-US -> fur and vec (pontoon.mozilla.org/translation-memory); MPL 2.0 / project licenses."""
import os, re, sys
import xml.etree.ElementTree as ET

ROOT = sys.argv[1] if len(sys.argv) > 1 else "data"
XL = "{http://www.w3.org/XML/1998/namespace}lang"
TAG = re.compile(r"<[^>]{1,200}>")


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def keep(t, r):
    if not t or not r or t == r:
        return False
    if min(sum(c.isalpha() for c in t), sum(c.isalpha() for c in r)) < 3:
        return False
    return 1 / 3 <= len(t) / len(r) <= 3


def write(rows, path):
    seen, n = set(), 0
    with open(path, "w", encoding="utf-8") as f:
        f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
        for r in rows:
            r = [norm(str(x)) for x in r]
            if keep(r[1], r[3]) and tuple(r[:4]) not in seen:
                seen.add(tuple(r[:4]))
                f.write("\t".join(r) + "\n")
                n += 1
    print(path, n)


def rows(path, loc):
    for _, tu in ET.iterparse(path):
        if tu.tag != "tu":
            continue
        seg = {tuv.get(XL): TAG.sub(" ", tuv.findtext("seg") or "") for tuv in tu.findall("tuv")}
        if seg.get("en-US") and seg.get(loc):
            # UI strings: short, with placeholders; never for valid/test
            yield [loc, seg[loc], "en", seg["en-US"], "", "0", (tu.get("tuid") or "").split(":")[0]]
        tu.clear()


for loc, folder in (("fur", "friulano"), ("vec", "veneto")):
    d = os.path.join(ROOT, folder, "pontoon")
    write(rows(os.path.join(d, "raw", loc + ".all-projects.tmx"), loc), os.path.join(d, "pairs.tsv"))

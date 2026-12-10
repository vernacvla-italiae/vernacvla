"""Motorola Mobility Ladin (Val Badia) UI localization, en-US -> lld (wpa_supplier.motorola.com, 2024-06-04); license not stated."""
import os, re, sys, zipfile
import xml.etree.ElementTree as ET

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "ladino", "motorola")
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
TAG = re.compile(r"<[^>]{1,200}>")


def unesc(v):
    """Android string escapes: \\uXXXX, \\n, \\t, backslash before any other char."""
    v = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), v)
    return re.sub(r"\\(.)", r"\1", re.sub(r"\\[nt]", " ", v))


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


def rows():
    z = zipfile.ZipFile(os.path.join(D, "raw", "MotorolaMobility_All-en_US-lld_IT-2024-06-04.xlsx"))
    sst = ["".join(t.text or "" for t in si.iter(NS + "t"))
           for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(NS + "si")]
    sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    for row in list(sheet.iter(NS + "row"))[1:]:  # first row is the Source/Target header
        cell = {}
        for c in row.iter(NS + "c"):
            v = c.findtext(NS + "v")
            if v is None:
                v = "".join(t.text or "" for t in c.iter(NS + "t"))
            elif c.get("t") == "s":
                v = sst[int(v)]
            cell[re.sub(r"\d", "", c.get("r"))] = unesc(TAG.sub(" ", v))  # drops xliff:g tags, keeps their content
        if cell.get("A") and cell.get("B"):
            yield ["lld", cell["B"], "en", cell["A"], "", "0", ""]


write(rows(), os.path.join(D, "pairs.tsv"))

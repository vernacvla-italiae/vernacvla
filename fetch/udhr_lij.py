"""The Universal Declaration of Human Rights in Ligurian (the lij file of the UDHR in Unicode project), aligned with
the Italian and English versions of the same project paragraph by paragraph inside each article, as fetch/udhr.py
does for Corsican and Romagnol (whose VARIETIES table this converter leaves untouched).

    python fetch/udhr_lij.py <data> [--download]
"""
import gzip, sys, time, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from udhr import PIVOTS, UA, URL, sections

d = data_dir() / "ligure" / "udhr"
raw = d / "raw"
if "--download" in sys.argv:
    raw.mkdir(parents=True, exist_ok=True)
    for name in ["lij", *PIVOTS]:
        f = raw / f"udhr_{name}.xml.gz"
        if not f.exists():
            req = urllib.request.Request(URL.format(name), headers=UA)
            f.write_bytes(gzip.compress(urllib.request.urlopen(req, timeout=60).read()))
            time.sleep(1)
src = sections(raw / "udhr_lij.xml.gz")
rows = []
for pv, code in PIVOTS.items():
    ref = sections(raw / f"udhr_{pv}.xml.gz")
    for key, paras in src.items():
        rp = ref.get(key)
        if not rp or not paras:
            continue
        group = "preamble" if key == "preamble" else f"article {key}"
        if len(rp) == len(paras):
            rows += [("lij", a, code, b, "", 0, group) for a, b in zip(paras, rp)]
        else:
            rows.append(("lij", " ".join(paras), code, " ".join(rp), "", 0, group))
write(d, rows)

"""UD_Neapolitan-RB (Universal Dependencies, CC BY-SA 4.0): the 20 "Cairo" sentences translated into
Neapolitan by a native speaker (R. Basile), each with the English sentence of the set (# text_en).

    python fetch/ud_nap_rb.py <data> [--download]

--download fetches nap_rb-ud-test.conllu (branch dev) into raw/. The breves of the reduced vowels
(ă, ĕ, ŏ, a spelling of this treebank only) are dropped. clean=0, as everywhere.
"""
import gzip, re, sys, pathlib, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BREVE = str.maketrans("ăĕĭŏŭĂĔĬŎŬ", "aeiouAEIOU")
URL = "https://raw.githubusercontent.com/UniversalDependencies/UD_Neapolitan-RB/dev/nap_rb-ud-test.conllu"


def rows(raw):
    text = None
    for line in gzip.open(raw / "nap_rb-ud-test.conllu.gz", "rt", encoding="utf-8"):
        m = re.match(r"# (text|text_en) = (.*)", line.strip())
        if m and m.group(1) == "text":
            text = m.group(2)
        elif m and text:
            yield "nap", text.translate(BREVE), "en", m.group(2), "", 0, "ud-nap-rb"
            text = None


if __name__ == "__main__":
    d = data_dir() / "napoletano" / "ud-nap-rb"
    (d / "raw").mkdir(parents=True, exist_ok=True)
    if "--download" in sys.argv:
        data = urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=60).read()
        with gzip.open(d / "raw" / "nap_rb-ud-test.conllu.gz", "wb") as f:
            f.write(data)
    write(d, rows(d / "raw"))

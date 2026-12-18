"""SID4LR, the Neapolitan extension of the xSID slot and intent detection corpus (Aepli et al., VarDial 2023):
the 800 English requests to a digital assistant of the xSID validation (300) and test (500) sets, translated by
hand into Neapolitan, each with the English original and the xSID Italian translation ("Is it going to rain
today?", "Pioverà oggi?", "Oggi chiove' ?"), from the release on Zenodo (record 7986834, files nap.valid.conll
and nap.test.conll).

    python fetch/sid4lr_nap.py <data> [--download]

Each sentence block gives "# text-en", "# text-it" and "# text" (Neapolitan, tokenized: the space before
punctuation is removed). Both pairs nap-it and nap-en are kept. These are the evaluation sets of a shared task,
so they suit evaluation as well as training. group = valid/test, clean=0.
--download fetches the release zip into raw/.
"""
import io, os, re, sys, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "sid4lr")
RAW = os.path.join(D, "raw", "SID4LR_extension-v1.0.zip")
URL = "https://zenodo.org/records/7986834/files/noe-eva/SID4LR_extension-v1.0.zip?download=1"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    open(RAW, "wb").write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read())


def detok(s):
    s = re.sub(r"\s+([?.!,;:])", r"\1", " ".join(s.split()))
    return re.sub(r"([¿¡(\"])\s+", r"\1", s)


rows = []
with zipfile.ZipFile(RAW) as z:
    for split in ("valid", "test"):
        name = next(n for n in z.namelist() if n.endswith(f"nap.{split}.conll"))
        for block in z.read(name).decode("utf-8").split("\n\n"):
            f = dict(re.findall(r"^# (text-en|text-it|text): (.*)$", block, re.M))
            if "text" not in f:
                continue
            nap = detok(f["text"])
            for pivot, key in (("it", "text-it"), ("en", "text-en")):
                if f.get(key):
                    rows.append(("nap", nap, pivot, detok(f[key]), "", 0, split))
counts = write(D, rows)
print(sum(counts.values()), "pairs ->", os.path.join(D, "pairs.tsv"))

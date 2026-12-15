"""English-Ladin (Val Badia) test set of the WMT26 General MT task: 376 English paragraphs (news, social
media, speech transcripts, software) with the human reference translation into Ladin, taken from the
"pairs" table of HF wmt/wmt26-mteval-data (one row per item and MT system; the reference is the same in
every row of an item). A paragraph whose lines (<br>) are as many on both sides is split into lines.
Benchmark data: the README says so, so that build.py can hold it out. Needs pyarrow.

    python fetch/wmt26_lld.py [data] [--download]
"""
import html, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else os.path.join(os.path.dirname(__file__), "..", "..", "data"), "ladino", "wmt26-lld")
RAW = os.path.join(D, "raw", "evaluation-eng-lld.parquet")
URL = "https://huggingface.co/datasets/wmt/wmt26-mteval-data/resolve/main/data/pairs/evaluation-eng-lld.parquet"
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}


def lines(s):
    s = re.sub(r"</?p>", "", s or "")
    return [html.unescape(re.sub(r"<[^>]+>", " ", x)).strip() for x in re.split(r"<br\s*/?>", s)]


def main():
    if "--download" in sys.argv:
        os.makedirs(os.path.dirname(RAW), exist_ok=True)
        with open(RAW, "wb") as f:
            f.write(urllib.request.urlopen(urllib.request.Request(URL, headers=UA), timeout=120).read())
        return
    import pyarrow.parquet as pq
    items = {}
    for r in pq.read_table(RAW, columns=["item_id", "domain", "doc_id", "para_idx", "src", "ref_text"]).to_pylist():
        items[r["item_id"]] = r
    rows = []
    for r in items.values():
        s, t = [x for x in lines(r["src"]) if x], [x for x in lines(r["ref_text"]) if x]
        group = f"{r['domain']}:{r['doc_id']}:{r['para_idx']}"
        if len(s) == len(t) and len(s) > 1:
            rows += [("lld", b, "en", a, "", 0, group) for a, b in zip(s, t)]
        else:
            rows.append(("lld", " ".join(t), "en", " ".join(s), "", 0, group))
    write(D, rows)


if __name__ == "__main__":
    main()

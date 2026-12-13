"""Phrases of the Vocabolario napoletano-italiano of Raffaele Andreoli (Torino, Paravia, 1887, public
domain), from the OCR of the scan of the Phaidra library of the University of Padova on the Internet
Archive.

    python fetch/andreoli.py <data> [--download]

In each entry the phrases follow a long dash, "— Neapolitan phrase, [explanation,] Italian phrase.",
where the Italian equivalent is the first clause after the Neapolitan one that starts with a capital
letter (the explanations start lowercase): "— Sta cosa ccà, Questa cosa qui." The OCR has errors,
so the pairs are marked as not clean.
"""
import json, os, re, sys, urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "napoletano", "andreoli")
ID = "Vocabolario-napoletano-italiano-PHAIDRA_o_84154"
RAW = os.path.join(D, "raw", "andreoli.txt")

if "--download" in sys.argv:
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    files = json.load(urllib.request.urlopen(f"https://archive.org/metadata/{ID}/files"))["result"]
    name = next(f["name"] for f in files if f["name"].endswith("_djvu.txt"))
    urllib.request.urlretrieve(f"https://archive.org/download/{ID}/{name}", RAW)

WORD = re.compile(r"[^\W\d_]+", re.U)
lines = [l.strip() for l in open(RAW, encoding="utf-8", errors="replace")]
# page furniture: running heads (three capitals) and page numbers ("— 155 —")
lines = [l for l in lines if l and not re.fullmatch(r"[A-Z]{2,4}|—\s*\d+\s*—|\d+", l)]
text = " ".join(lines)
text = re.sub(r"(\w)[¬-]\s+(\w)", r"\1\2", text)   # words cut at the end of a line
text = " ".join(text.split())

rows, seen = [], set()
for seg in text.split(" — ")[1:]:
    seg = seg.strip()
    if not seg[:1].isupper():
        continue                                   # a sense or a note of the entry, not a phrase
    parts = [p.strip() for p in seg.split(", ")]
    nap, it = parts[0], None
    for p in parts[1:]:
        if p[:1].isupper():
            it = re.split(r"\.\s?—|\. |: |;", p)[0].strip(" .:;")
            break
        if re.search(r"\. [A-Z]", p):            # the phrase ended without an Italian equivalent
            break
    if not it or "." in nap:
        continue
    nn, ni = len(WORD.findall(nap)), len(WORD.findall(it))
    if not (2 <= nn <= 25 and 1 <= ni <= 30) or nap.lower() == it.lower():
        continue
    if sum(c.isdigit() or c in "■|{}[]<>^" for c in nap + it) > 0:
        continue
    if (nap, it) not in seen:
        seen.add((nap, it))
        rows.append(["nap", nap, "it", it, "", "0", ""])
with open(os.path.join(D, "pairs.tsv"), "w", encoding="utf-8") as f:
    f.write("lang\ttext\tpivot\tref\tsplit\tclean\tgroup\n")
    for r in rows:
        f.write("\t".join(r) + "\n")
print(len(rows), "pairs ->", os.path.join(D, "pairs.tsv"))

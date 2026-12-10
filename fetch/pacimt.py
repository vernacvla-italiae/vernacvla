"""PacìMT (HF Audhwer/paci-mt-data, Signoroni 2026), eastern Lombard; CC BY-SA 4.0: gold pairs, and Kimi
translations (all of kimi_bt, 25,000 of kimi_itwiki drawn by a fixed seed) as noisy training pairs."""
import gzip, json, os, random, re, sys

D = os.path.join(sys.argv[1] if len(sys.argv) > 1 else "data", "lombardo", "pacimt")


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
    with gzip.open(os.path.join(D, "raw", "lmo-east-gold-public.jsonl.gz"), "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            # Brescian sayings come with an Italian equivalent, not a translation
            clean = "0" if d["source"] == "sayings_bs_web" else "1"
            for piv, key in (("it", "ita"), ("en", "eng")):
                if d.get(key):
                    yield ["lmo", d["lmo"], piv, d[key], "", clean, ""]


def kimi():
    for name, n in (("kimi-bt", None), ("kimi-itwiki", 25000)):
        with gzip.open(os.path.join(D, "raw", f"lmo-east-{name}.jsonl.gz"), "rt", encoding="utf-8") as f:
            ds = [json.loads(line) for line in f]
        if n:
            ds = random.Random(13).sample(ds, n)
        for d in ds:
            for piv, key in (("it", "ita"), ("en", "eng")):
                if d.get(key):
                    yield ["lmo", d["lmo"], piv, d[key], "", "0", ""]


write(rows(), os.path.join(D, "pairs.tsv"))
os.makedirs(D + "-kimi", exist_ok=True)
write(kimi(), os.path.join(D + "-kimi", "pairs.tsv"))

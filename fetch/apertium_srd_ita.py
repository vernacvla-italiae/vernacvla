"""Human translations Italian <-> Sardinian (LSC) of the Apertium srd-ita language pair
(github.com/apertium/apertium-srd-ita): the gold translations of its test sentences, the parallel
texts used to evaluate it, and the multiword entries of its Italian-Sardinian glossary.

    python fetch/apertium_srd_ita.py <data> [--download]

(i) test/: each *-input.txt holds one sentence a line, and the matching *-postgen-gold.txt the gold
translations in the apertium-regtest format, a block "[<id>] ... [/option] [/<id>]" for each input,
where <id> is the first 12 characters of the URL-safe base64 of the SHA-256 of the input line; the
first option is kept. (ii) texts/ and texts_bi/: short texts (a tale, Guernica, recipes, a press
release of the Coordinamentu pro su Sardu Ufitziale) in Italian and Sardinian, aligned by line where
the two files have the same number of non-empty lines and otherwise by Gale-Church on sentences.
(iii) dev/glossariu.ita-srd.spaces.txt: "Italian<TAB>Sardinian<TAB>(note)", kept when one side has
two words or more. group = test-<suite> | text-<name> | glossariu; clean=0. GPL-3.0 (the licence
of the language pair).
"""
import base64, hashlib, os, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import gale_church, sentences

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://raw.githubusercontent.com/apertium/apertium-srd-ita/master/"
SUITES = {"ita-srd": "it", "ita-srd-pending": "it", "ita-srd-regression": "it",
          "srd-ita": "srd", "srd-ita-pending": "srd"}  # suite -> language of the input
# texts/pompia and texts/sogliola are left out: the two sides are different texts, not translations
TEXTS = [("texts/cuento", "cuento"), ("texts/guernica", "guernica"), ("texts/pintxo", "pintxo")]
FILES = ([f"test/{s}-input.txt" for s in SUITES] + [f"test/{s}-postgen-gold.txt" for s in SUITES]
         + [f"{t}.{l}.txt" for t, _ in TEXTS for l in ("ita", "srd")]
         + ["texts_bi/comunicadu_ita.txt", "texts_bi/comunicadu_srd.txt", "dev/glossariu.ita-srd.spaces.txt"])


def download(raw):
    for f in FILES:
        p = os.path.join(raw, f.replace("/", "_"))
        if not os.path.exists(p):
            os.makedirs(raw, exist_ok=True)
            urllib.request.urlretrieve(BASE + f, p)  # noqa: S310
            time.sleep(1.1)


def read(raw, f):
    return open(os.path.join(raw, f.replace("/", "_")), encoding="utf-8").read()


def key(line):
    return base64.urlsafe_b64encode(hashlib.sha256(line.encode("utf-8")).digest()).decode()[:12]


def tests(raw):
    for suite, src in SUITES.items():
        gold = {}
        for m in re.finditer(r"(?ms)^\[([^/\]][^\]]*)\]\n(.*?)^\[/\1\]", read(raw, f"test/{suite}-postgen-gold.txt")):
            opt = m.group(2).split("[/option]")[0].strip()
            gold[m.group(1)] = opt
        for line in read(raw, f"test/{suite}-input.txt").split("\n"):
            g = gold.get(key(line))
            if not line.strip() or not g:
                continue
            it, sc = (line, g) if src == "it" else (g, line)
            yield sc, it, 1, "test-" + suite


def cognates(a, b):
    """Share of the words of four letters or more of the shorter side whose first four letters start
    a word of the other side (Sardinian and Italian share most stems)."""
    wa, wb = (re.findall(r"[^\W\d_]{4,}", x.lower()) for x in (a, b))
    if len(wa) > len(wb):
        wa, wb = wb, wa
    pb = {w[:4] for w in wb}
    return sum(w[:4] in pb for w in wa) / len(wa) if wa else 0.0


def texts(raw):
    pairs = [(f"{t}.ita.txt", f"{t}.srd.txt", n) for t, n in TEXTS]
    pairs.append(("texts_bi/comunicadu_ita.txt", "texts_bi/comunicadu_srd.txt", "comunicadu"))
    for fi, fs, name in pairs:
        li = [re.sub(r"^\d+\t", "", l).strip(" <>") for l in read(raw, fi).split("\n") if l.strip()]
        ls = [re.sub(r"^\d+\t", "", l).strip(" <>") for l in read(raw, fs).split("\n") if l.strip()]
        if len(li) == len(ls):
            for it, sc in zip(li, ls):
                if cognates(it, sc) >= 0.3:
                    yield sc, it, 1, "text-" + name
            continue
        si = [s for l in li for s in sentences(l)]
        ss = [s for l in ls for s in sentences(l)]
        for a, b, cost in gale_church(si, ss):
            if a and b and cost < 3 and cognates(" ".join(a), " ".join(b)) >= 0.3:
                yield " ".join(b), " ".join(a), 0, "text-" + name


def glossary(raw):
    for line in read(raw, "dev/glossariu.ita-srd.spaces.txt").split("\n"):
        f = [x.strip() for x in line.split("\t")]
        if len(f) < 2 or not f[0] or not f[1]:
            continue
        it, sc = f[0], f[1]
        sc = re.sub(r"\s*\([^)]*\)", "", sc).strip()
        if ", " in it or "…" in sc or "..." in sc:  # index forms ("effetto, per") and elided entries
            continue
        if max(len(it.split()), len(sc.split())) >= 2:
            yield sc, it, 0, "glossariu"


def rows(raw):
    for gen in (tests, texts, glossary):
        for sc, it, clean, group in gen(raw):
            sc = sc.replace("*", "")  # words the translator marked as unknown
            yield "srd", sc, "it", it, "", 0, group


if __name__ == "__main__":
    data = data_dir()
    out = data / "sardo" / "apertium-srd-ita"
    raw = out / "raw"
    if "--download" in sys.argv:
        download(raw)
    n = write(out, rows(raw))
    print(sum(n.values()), "pairs ->", out / "pairs.tsv")

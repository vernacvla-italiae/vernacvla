"""Inferno cantos I-VII in Genoese by A. Gazzo (1909, lij.wikisource) aligned by tercet with Dante (it.wikisource); public domain, transcriptions CC BY-SA."""
import html, re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write

CANTOS = {"I": 136, "II": 142, "III": 136, "IV": 151, "V": 142, "VI": 115, "VII": 130}


def lines(path):
    s = open(path, encoding="utf-8").read()
    s = re.sub(r"<!--.*?-->|<style.*?</style>|<span[^>]*numeropagina.*?</span>|<sup.*?</sup>", "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>|</(p|div|dd|li)>", "\n", s)
    return [html.unescape(re.sub(r"<[^>]+>", "", l)).replace("\xa0", " ").strip() for l in s.split("\n")]


def gazzo(path):
    L = [l for l in lines(path) if l]
    start = next(i for i, l in enumerate(L) if re.match(r"1 \D", l))
    out = []
    for l in L[start:]:
        l = re.sub(r"\[p\.\s*\d+\s*modifica\]", "", l).strip()
        if re.match(r"\d+\s*A Diviña|↑", l) or not re.search(r"\w", l):  # page headers, footnotes
            continue
        out.append(re.sub(r"^\d+\s+", "", l))
    return out


def dante(path):
    L = [l for l in lines(path) if l]
    start = max(i for i, l in enumerate(L) if l == "Citazioni di questo testo") + 1
    start = L.index("►", start) + 2  # skip the navigation bar and the rubric
    end = L.index("Altri progetti") if "Altri progetti" in L else len(L)
    return [re.sub(r"\s+\d+$", "", l) for l in L[start:end]]


def rows(raw):
    for c, n in CANTOS.items():
        g, d = gazzo(raw / f"lij_canto_{c}.html"), dante(raw / f"it_canto_{c}.html")
        if len(g) != n or len(d) != n:
            print(f"canto {c}: lij {len(g)} it {len(d)} lines, expected {n}: skipped", file=sys.stderr)
            continue
        for i in range(0, n - 1, 3):
            j = i + 4 if i + 4 == n else i + 3   # the closing line joins the last tercet
            yield "lij", " ".join(g[i:j]), "it", " ".join(d[i:j]), "", 0, f"inferno-{c}"


d = data_dir() / "ligure/inferno-gazzo"
write(d, rows(d / "raw"))

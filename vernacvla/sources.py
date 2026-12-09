"""Readers of the parallel sources, one function per source.

Each reader yields Pair records; `build.py` writes them out per variety. Paths are relative to
the data folder (`--data`), laid out as in the project's `data/` directory.
"""
from __future__ import annotations
import ast
import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Pair:
    lang: str      # the variety, e.g. "lij"
    text: str      # the sentence in the variety
    pivot: str     # "it" or "en"
    ref: str       # the same sentence in the pivot language
    source: str
    license: str
    split: str = "train"
    clean: bool = True  # False for mined pairs, which never go to validation or test


def _parquet(path):
    import pandas as pd
    return pd.read_parquet(path).to_dict("records")


def oldi_seed(data: Path, lang: str):
    """OLDI Seed: 6,193 sentences translated into many languages, aligned by line."""
    d = data / "comuni/oldi_seed/seed"
    code = {"it": "ita", "en": "eng"}
    rows = [json.loads(l)["text"] for l in open(d / f"{lang}_Latn.jsonl", encoding="utf-8")]
    for pivot in ("it", "en"):
        refs = [json.loads(l)["text"] for l in open(d / f"{code[pivot]}_Latn.jsonl", encoding="utf-8")]
        for t, r in zip(rows, refs):
            yield Pair(lang, t, pivot, r, "oldi-seed", "CC BY-SA 4.0")


def zenamt(data: Path):
    """ZenaMT (Conseggio Ligure): Genoese Ligurian with Italian and English, with its splits."""
    split = {"validation": "valid", "dev": "valid"}
    for pivot, col in (("it", "ita"), ("en", "eng")):
        for f in sorted((data / f"ligure/zenamt/sentence-{col}-lij").glob("*.parquet")):
            for r in _parquet(f):
                yield Pair("lij", r["lij"], pivot, r[col], "zenamt", "CC BY 4.0",
                           split.get(f.name.split("-")[0], f.name.split("-")[0]))


def micura(data: Path):
    """Ladin dictionaries of the Istitut Ladin Micurá de Rü (Val Badia and Gherdëina)."""
    for f, key in (("ladino/lld_valbadia-ita/dizionar.parquet", "lld_valbadia"),
                   ("ladino/lld_gherd-ita/dizionar-lgh-ita.parquet", "lld_gherd")):
        for r in _parquet(data / f):
            t = r["translation"]
            t = ast.literal_eval(t) if isinstance(t, str) else t
            yield Pair("lld", t[key], "it", t["ita"], f"micura-{key}", "CC BY-NC-SA 4.0")


def pms_wiki(data: Path):
    """Italian-Piedmontese sentences mined from the two Wikipedias."""
    with open(data / "piemontese/pms-wiki-mined-corpora/wiki_mined_clean.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            yield Pair("pms", r["target"], "it", r["source"], "pms-wiki-mined", "CC BY-SA 4.0",
                       clean=False)


def wikimatrix(data: Path, lang: str, folder: str):
    """WikiMatrix pairs mined from Wikipedia (OPUS moses files): noisy, training only."""
    d = data / folder / "wikimatrix"
    for pivot in ("it", "en"):
        a, b = sorted([pivot, lang])
        stem = f"WikiMatrix.{a}-{b}"
        if not (d / f"{stem}.{lang}").exists():
            continue
        for t, r in zip(open(d / f"{stem}.{lang}", encoding="utf-8"),
                        open(d / f"{stem}.{pivot}", encoding="utf-8")):
            yield Pair(lang, t.strip(), pivot, r.strip(), "wikimatrix", "CC BY-SA 4.0", clean=False)


def altamura_ieri(data: Path):
    """Proverbs of Altamura by Vito and Giuseppe Ciccimarra (altamuraieri.it), with their permission."""
    with open(data / "altamurano/altamura-ieri/proverbi.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            yield Pair("alt", r["altamurano"], "it", r["italiano"], "altamura-ieri",
                       "permission of the authors")


def vito_barone(data: Path):
    """Proverbs of Altamura published by Vito Barone (vitobarone.it), with his permission."""
    with open(data / "altamurano/vito-barone/proverbi.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            yield Pair("alt", r["altamurano"], "it", r["italiano"], "vito-barone",
                       "permission of the author")


OPUS_CODE = {"srd": "sc"}
OPUS_LICENSE = {"translatewiki": "CC BY 3.0", "wikimedia": "CC BY-SA 3.0", "Tatoeba": "CC BY 2.0 FR",
                "GNOME": "GPL", "sardware": "GPL"}
_NOISE = re.compile(r"\[\d+\]|</?[a-zA-Z][^>]*>|_(?=\w)")
_SLOT = re.compile(r"\$\d+|%\w|\{\w+\}|\{\{[^}]*\}\}")


def _tidy(t: str) -> str:
    return re.sub(r"\s+", " ", _NOISE.sub("", t)).strip()


def opus(data: Path, lang: str, corpus: str, pivot: str):
    """An OPUS corpus (moses files): interface strings (translatewiki, GNOME, sardware), sentences
    translated on Wikipedia (wikimedia) or Tatoeba. Pairs that are equal, made only of placeholders,
    or of very different lengths are dropped; only Tatoeba and wikimedia go to validation and test."""
    code = OPUS_CODE.get(lang, lang)
    a, b = sorted([code, pivot])
    d = data / "comuni/opus" / corpus / f"{a}-{b}"
    if not d.exists():
        return
    stem = f"{corpus}.{a}-{b}"
    for t, r in zip(open(d / f"{stem}.{code}", encoding="utf-8"), open(d / f"{stem}.{pivot}", encoding="utf-8")):
        t, r = _tidy(t), _tidy(r)
        bare = _SLOT.sub("", t)
        if t == r or sum(c.isalpha() for c in bare) < 3:
            continue
        if not 1 / 3 <= (len(t) + 5) / (len(r) + 5) <= 3:
            continue
        yield Pair(lang, t, pivot, r, f"opus-{corpus}", OPUS_LICENSE.get(corpus, ""),
                   clean=corpus in ("Tatoeba", "wikimedia"))


def _opus_all(lang):
    return [lambda d, c=c, p=p: opus(d, lang, c, p)
            for c in ("translatewiki", "wikimedia", "Tatoeba", "GNOME", "sardware") for p in ("it", "en")]


SOURCES = {
    "lij": [zenamt, lambda d: oldi_seed(d, "lij")] + _opus_all("lij"),
    "lmo": [lambda d: oldi_seed(d, "lmo"), lambda d: wikimatrix(d, "lmo", "lombardo")] + _opus_all("lmo"),
    "scn": [lambda d: oldi_seed(d, "scn")] + _opus_all("scn"),
    "vec": [lambda d: oldi_seed(d, "vec")] + _opus_all("vec"),
    "fur": [lambda d: oldi_seed(d, "fur")] + _opus_all("fur"),
    "srd": [lambda d: oldi_seed(d, "srd")] + _opus_all("srd"),
    "lld": [micura] + _opus_all("lld"),
    "pms": [pms_wiki] + _opus_all("pms"),
    "nap": _opus_all("nap"),
    "eml": _opus_all("eml"),
    "alt": [altamura_ieri, vito_barone],
}

"""Readers of the parallel sources, one function per source.

Each reader yields Pair records; `build.py` writes them out per variety. Paths are relative to
the data folder (`--data`), laid out as in the project's `data/` directory.
"""
from __future__ import annotations
import ast
import csv
import json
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


SOURCES = {
    "lij": [zenamt, lambda d: oldi_seed(d, "lij")],
    "lmo": [lambda d: oldi_seed(d, "lmo"), lambda d: wikimatrix(d, "lmo", "lombardo")],
    "scn": [lambda d: oldi_seed(d, "scn")],
    "vec": [lambda d: oldi_seed(d, "vec")],
    "fur": [lambda d: oldi_seed(d, "fur")],
    "srd": [lambda d: oldi_seed(d, "srd")],
    "lld": [micura],
    "pms": [pms_wiki],
    "alt": [altamura_ieri, vito_barone],
}

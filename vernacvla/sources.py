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
    group: str = ""     # pairs of one group (a comune, a chapter) go to the same split


def table(data: Path, rel: str, lang: str, source: str, license: str):
    """A pairs.tsv written by one of the scripts in fetch/ (columns lang, text, pivot, ref, split, clean, group)."""
    split = {"validation": "valid", "dev": "valid"}
    if not (data / rel / "pairs.tsv").exists():
        return
    with open(data / rel / "pairs.tsv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            if r["lang"] == lang:
                yield Pair(lang, r["text"], r["pivot"], r["ref"], source, license,
                           split.get(r["split"], r["split"]) or "train", r["clean"] == "1",
                           f"{source}:{r['group']}" if r.get("group") else "")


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
            yield Pair("lld" if key == "lld_valbadia" else "lld_gherd", t[key], "it", t["ita"], f"micura-{key}", "CC BY-NC-SA 4.0")


def pms_wiki(data: Path):
    """Italian-Piedmontese sentences mined from the two Wikipedias."""
    with open(data / "piemontese/pms-wiki-mined-corpora/wiki_mined_clean.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            yield Pair("pms", r["target"], "it", r["source"], "pms-wiki-mined", "CC BY-SA 4.0",
                       clean=False)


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


# (folder, source, license) of the pairs.tsv files written by fetch/; each holds one or more varieties
NC = "research use only, not redistributed"
TABLES = [
    ("comuni/codet", "codet-asit", "CC BY-NC-SA 3.0"),
    ("comuni/contenttranslation", "wikipedia-cx", "CC BY-SA 4.0"),
    ("comuni/smol", "google-smol", "CC BY 4.0"),
    ("comuni/minecraft", "minecraft", NC),
    ("comuni/bouquet", "bouquet", "CC BY 4.0"),
    ("comuni/mediawiki", "mediawiki", "GPL-2.0-or-later"),
    ("comuni/bonaparte-matteo", "bonaparte-matteo", "public domain"),
    ("comuni/trabalza-noci", "trabalza-noci", "public domain"),
    ("comuni/biondelli-figliol-prodigo", "biondelli-figliol-prodigo", "public domain"),
    ("comuni/papanti", "papanti", "public domain"),
    ("comuni/wikiquote-proverbi", "wikiquote-proverbi", "CC BY-SA 4.0"),
    ("comuni/dialettando", "dialettando", NC),
    ("francoprovenzale/patoisvda", "patoisvda", "permission of the holder"),
    ("lucano/rizza", "rizza", NC),
    ("altamurano/dialettoaltamura", "dialettoaltamura", "permission of the holder"),
    ("emiliano/bonaparte-matteo", "bonaparte-matteo", "public domain"),
    ("lombardo/bonaparte-matteo", "bonaparte-matteo", "public domain"),
    ("veneto/bonaparte-matteo", "bonaparte-matteo", "public domain"),
    ("ligure/pontoon", "pontoon", "MPL 2.0"),
    ("ligure/inferno-gazzo", "inferno-gazzo", "public domain"),
    ("ligure/casaccia", "casaccia", "public domain"),
    ("lombardo/piotost", "piotost", NC),
    ("lombardo/pacimt", "pacimt", "CC BY-SA 4.0"),
    ("lombardo/banfi", "banfi", "public domain"),
    ("lombardo/tiraboschi", "tiraboschi", "public domain"),
    ("lombardo/peri", "peri", "public domain"),
    ("lombardo/pacimt-kimi", "pacimt-kimi", "CC BY-SA 4.0"),
    ("piemontese/bibbia", "bibia-pms", "CC BY-SA 4.0"),
    ("piemontese/weblate", "weblate", "free software licenses"),
    ("veneto/pontoon", "pontoon", "MPL 2.0"),
    ("veneto/weblate", "weblate", "free software licenses"),
    ("veneto/pajello", "pajello", "public domain"),
    ("veneto/boerio", "boerio", "public domain"),
    ("veneto/boerio-indice", "boerio-indice", "public domain"),
    ("veneto/kosovitz", "kosovitz", "CC BY-SA 4.0"),
    ("friulano/pontoon", "pontoon", "MPL 2.0"),
    ("friulano/weblate", "weblate", "free software licenses"),
    ("friulano/atti", "atti-fvg", "public domain (art. 5 L. 633/1941)"),
    ("friulano/commedia-culos", "commedia-culos", "public domain"),
    ("friulano/bibie", "bibie-furlane", NC),
    ("friulano/nllb-md", "nllb-md", "CC BY-SA 4.0"),
    ("ladino/pinocchio-lld_valbadia-ita", "pinocchio-lld", NC),
    ("ladino/autonomia-lld_valbadia-ita", "autonomia-lld", NC),
    ("ladino/stiftungsparkasse-lld_valbadia-ita", "stiftungsparkasse-lld", NC),
    ("ladino/fassano-valer", "fassano-valer", "MIT"),
    ("ladino/alton", "alton", "public domain"),
    ("ladino/dilf", "dilf", "permission of the holder"),
    ("ladino/motorola", "motorola-lld", NC),
    ("ladino/trento-fassano", "trento-fassano", NC),
    ("cimbro/trento", "trento-cimbro", NC),
    ("cimbro/zimbarbort", "zimbarbort", NC),
    ("cimbro/khlumma_printz", "khlumma-printz", NC),
    ("cimbro/kulturinstitut", "kulturinstitut", NC),
    ("cimbro/foldjo", "foldjo", NC),
    ("cimbro/treffan", "treffan", NC),
    ("mocheno/trento", "trento-mocheno", NC),
    ("mocheno/bersntol", "bersntol", "permission of the holder"),
    ("emiliano/coronedi-berti", "coronedi-berti", "public domain"),
    ("emiliano/ferri", "ferri", "public domain"),
    ("napoletano/andreoli", "andreoli", "public domain"),
    ("sardo/weblate", "weblate", "free software licenses"),
    ("sardo/sardegnacultura", "sardegnacultura", NC),
    ("sardo/spano-proverbi", "spano-proverbi", "public domain"),
    ("sardo/casu", "casu", "CC BY 4.0 (ISRE edition; Casu's text public domain)"),
    ("piemontese/santalbino", "santalbino", "public domain"),
    ("corso/weblate", "weblate", "free software licenses"),
    ("siciliano/weblate", "weblate", "free software licenses"),
    ("siciliano/ud-stb", "ud-sicilian-stb", "CC BY-SA 4.0"),
    ("siciliano/sicilian3bank", "sicilian3bank", "CC0"),
    ("siciliano/wikimatrix-napizia", "wikimatrix-napizia", "CC BY-SA 4.0"),
    ("siciliano/traina", "traina", "CC BY-SA 3.0"),
    ("napoletano/weblate", "weblate", "free software licenses"),
    ("napoletano/basile-croce", "basile-croce", "public domain"),
    ("napoletano/inferno-jaccarino", "inferno-jaccarino", "public domain"),
    ("napoletano/canzoni", "canzoni-napoletane", NC),
    ("griko/grikoresource", "grikoresource", "CC BY-NC-SA 4.0"),
    ("griko/comparetti", "comparetti", "public domain"),
    ("griko/morosi", "morosi", "public domain"),
    # sources found by the rounds of search of 15/12 (see each README for licence and holder)
    ("comuni/duringsfeld-isole", "duringsfeld-isole", "public domain"),
    ("comuni/poetidelparco-isole", "poetidelparco-isole", NC),
    ("sardo/mango-novelline", "mango-novelline", "public domain"),
    ("comuni/wikipedia-citazioni-isole", "wikipedia-citazioni-isole", "CC BY-SA 4.0"),
    ("comuni/wikipedia-dialetti-isole", "wikipedia-dialetti-isole", "CC BY-SA 4.0"),
    ("comuni/paremiorom-isole", "paremiorom-isole", NC),
    ("sardo/casciu-vocabulariu", "casciu-vocabulariu", NC),
    ("sardo/melis-onnis-esempi", "melis-onnis-esempi", NC),
    ("sardo/sterzi-delogu-ibba", "sterzi-delogu-ibba", NC),
    ("comuni/wikibooks-isole", "wikibooks-isole", "CC BY-SA 4.0"),
    ("siciliano/rizza-aggiunte-vs", "rizza-aggiunte-vs", NC),
    ("ligure/wikisource-varie", "wikisource-varie", NC),
    ("lombardo/porta-inferno", "porta-inferno", "public domain"),
    ("comuni/antiwarsongs-puglia-calabria", "antiwarsongs-puglia-calabria", NC),
    ("salentino/terradotranto", "terradotranto", NC),
    ("pugliese/poetidelparco-ebook", "poetidelparco-ebook", NC),
    ("emiliano/fanese-miracul", "fanese-miracul", NC),
    ("emiliano/peschieri-vol2", "peschieri-vol2", "public domain"),
    ("comuni/amerine-loqui", "amerine-loqui", NC),
    ("comuni/vohabolario-fiorentino", "vohabolario-fiorentino", NC),
    ("comuni/dialettando-poesie-ne", "dialettando-poesie-ne", NC),
    ("friulano/regolament-liste-regjonal", "regolament-liste-regjonal", "public domain (art. 5 L. 633/1941)"),
    ("napoletano/viviani-note", "viviani-note", NC),
    ("napoletano/eco-di-napoli", "eco-di-napoli", "public domain"),
    ("comuni/paremiorom-puglia-calabria", "paremiorom-puglia-calabria", NC),
    ("griko/grikamilume-traudia", "grikamilume-traudia", NC),
    ("comuni/baleani-nativita", "baleani-nativita", NC),
    ("emiliano/salvioni-figliol-prodigo", "salvioni-figliol-prodigo", "public domain"),
    ("comuni/langsci-sud", "langsci-sud", "CC BY 4.0"),
    ("comuni/bonaffini-nap-abr-mol-luc", "bonaffini-nap-abr-mol-luc", NC),
    ("napoletano/casilli-domestico", "casilli-domestico", "public domain"),
    ("piemontese/dunsany-elfland", "dunsany-elfland", NC),
    ("corso/colonna-pruverbii", "colonna-pruverbii", NC),
    ("emiliano/bulgnais", "bulgnais", NC),
    ("comuni/dialettando-poesie-nw", "dialettando-poesie-nw", NC),
    ("piemontese/corso-wikisource", "corso-wikisource", "CC BY-SA 4.0"),
    ("piemontese/classici-wikisource", "classici-wikisource", "public domain"),
    ("sardo/carta-de-logu", "carta-de-logu", "public domain"),
    ("siciliano/favara-canti", "favara-canti", "public domain"),
    ("comuni/atheme-verona-trento", "atheme-verona-trento", "CC BY-NC-SA 4.0"),
    ("ladino/comun-general-fascia", "comun-general-fascia", NC),
    ("veneto/pinochio-venessian", "pinochio-venessian", NC),
    ("comuni/antiwarsongs-centro-sud", "antiwarsongs-centro-sud", NC),
    ("salentino/pepe-metodico", "pepe-metodico", "public domain"),
    ("salentino/barba-gallipolino", "barba-gallipolino", "public domain"),
    ("comuni/antiwarsongs-isole", "antiwarsongs-isole", NC),
    ("napoletano/contursi-domestico", "contursi-domestico", "public domain"),
    ("napoletano/gusumpaur-botanico", "gusumpaur-botanico", "public domain"),
    ("napoletano/piantieri-cilento", "piantieri-cilento", "public domain"),
    ("ladino/provincia-bz-usp", "provincia-bz-usp", NC),
    ("friulano/consei-regjonal", "consei-regjonal", NC),
    ("comuni/ubuntu-nordest", "ubuntu-nordest", "GPL"),
    ("veneto/conti-frasi", "conti-frasi", "public domain"),
    ("corso/bibbia-dubois", "bibbia-dubois", NC),
    ("napoletano/sid4lr", "sid4lr", NC),
    ("comuni/paremiorom-nw", "paremiorom-nw", NC),
    ("ladino/vll-ladin-leterar", "vll-ladin-leterar", "CC BY-SA 4.0"),
    ("cimbro/pasqualigo-sette-comuni", "pasqualigo-sette-comuni", "public domain"),
    ("ladino/alton-wikisource", "alton-wikisource", "public domain"),
    ("comuni/petroselli-blera", "petroselli-blera", NC),
    ("comuni/petroselli-viterbese", "petroselli-viterbese", NC),
    ("comuni/donnaglamour-centro", "donnaglamour-centro", NC),
    ("comuni/manzini-savoia-isole", "manzini-savoia-isole", NC),
    ("comuni/dialettando-poesie-isole", "dialettando-poesie-isole", NC),
    ("francoprovenzale/mediawiki-frp", "mediawiki-frp", "GPL-2.0-OR-LATER"),
    ("francoprovenzale/pontoon-frp", "pontoon-frp", "MPL 2.0"),
    ("piemontese/gramatica-esercissi", "gramatica-esercissi", "CC BY-SA 4.0"),
    ("emiliano/ercolani-romagnolo", "ercolani-romagnolo", NC),
    ("emiliano/pariset", "pariset", "public domain"),
    ("corso/lucciardi-canti", "lucciardi-canti", "public domain"),
    ("comuni/papanti-toscana", "papanti-toscana", "public domain"),
    ("siciliano/meli-gazzino", "meli-gazzino", "public domain"),
    ("comuni/canti-wikisource-isole", "canti-wikisource-isole", "CC BY-SA 4.0"),
    ("siciliano/rohlfs-sicilia", "rohlfs-sicilia", "CC BY"),
    ("calabrese/caligiuri-proverbi", "caligiuri-proverbi", NC),
    ("pugliese/mediawiki-roa-tara", "mediawiki-roa-tara", "GPL-2.0-OR-LATER"),
    ("friulano/arlef-documenti", "arlef-documenti", "permission of the holder"),
    ("comuni/canti-wikisource-ne", "canti-wikisource-ne", "CC BY-SA 4.0"),
    ("comuni/parabola-nordest", "parabola-nordest", "public domain"),
    ("ladino/leges-wikisource", "leges-wikisource", "CC BY-SA 3.0"),
    ("ladino/promessi-sposi-ampezzano", "promessi-sposi-ampezzano", NC),
    ("lombardo/cherubini", "cherubini", "public domain"),
    ("corso/adecec-lessichi", "adecec-lessichi", "permission of the holder"),
    ("comuni/tacconi-didone", "tacconi-didone", "public domain"),
    ("emiliano/peschieri", "peschieri", "public domain"),
    ("comuni/manzini-savoia-sud", "manzini-savoia-sud", NC),
    ("pugliese/wiktionary-glosse-tarantino", "wiktionary-glosse-tarantino", "CC BY-SA 4.0"),
    ("veneto/orlando-clario", "orlando-clario", "public domain"),
    ("veneto/daschio-figliol-prodigo", "daschio-figliol-prodigo", "public domain"),
    ("ladino/parabola-ladina-haller", "parabola-ladina-haller", "public domain"),
    ("ladino/sistem-formatif", "sistem-formatif", "CC BY-SA 4.0"),
    ("lombardo/rosa-proverbi", "rosa-proverbi", "public domain"),
    ("ligure/wmt26-lij", "wmt26-lij", NC),
    ("comuni/wikibooks-nw", "wikibooks-nw", "CC BY-SA 4.0"),
    ("comuni/manzini-savoia-centro-sud", "manzini-savoia-centro-sud", NC),
    ("comuni/canti-wikisource-centro-sud", "canti-wikisource-centro-sud", "CC BY-SA 4.0"),
    ("veneto/angeli-veronese", "angeli-veronese", "public domain"),
    ("sardo/atzeni-domestico", "atzeni-domestico", NC),
    ("piemontese/dissionari-wikisource", "dissionari-wikisource", "CC BY-SA 4.0"),
    ("comuni/manzini-savoia-nw", "manzini-savoia-nw", NC),
    ("ligure/carlini-traduzioni", "carlini-traduzioni", "public domain"),
    ("piemontese/carta-europenga", "carta-europenga", "CC BY-SA 4.0"),
    ("ligure/fioreti-1465", "fioreti-1465", "public domain"),
    ("napoletano/ceraso-vocabolario", "ceraso-vocabolario", "public domain"),
    ("napoletano/molinaro-canti", "molinaro-canti", "public domain"),
    ("napoletano/nsc-lessico", "nsc-lessico", "CC BY-NC 4.0"),
    ("napoletano/gusumpaur-uccelli", "gusumpaur-uccelli", "public domain"),
    ("molisano/altobello-fronte", "altobello-fronte", "public domain"),
    ("veneto/salgari-pegola", "salgari-pegola", "CC BY-SA 4.0"),
    ("comuni/wikiquote-detti-nordest", "wikiquote-detti-nordest", "CC BY-SA 4.0"),
    ("siciliano/bronte-insieme", "bronte-insieme", NC),
    ("siciliano/dieli", "dieli", NC),
    ("sardo/apertium-srd-ita", "apertium-srd-ita", "GPL-3.0"),
    ("napoletano/panlex", "panlex", "CC BY-NC-SA 4.0"),
    ("napoletano/volpe-vocabolario", "volpe-vocabolario", "public domain"),
    ("sardo/spano-cantica", "spano-cantica", "public domain"),
    ("sardo/turtas-vangelios", "turtas-vangelios", NC),
    ("napoletano/didomenico-metodico", "didomenico-metodico", NC),
    ("napoletano/kopisch-agrumi", "kopisch-agrumi", "public domain"),
    ("griko/karanastasis-casile", "karanastasis-casile", NC),
    ("griko/casile-greko-lezioni", "casile-greko-lezioni", NC),
    ("comuni/bonaffini-puglia-calabria", "bonaffini-puglia-calabria", NC),
    ("comuni/dialettando-poesie-sud", "dialettando-poesie-sud", NC),
    ("comuni/poetidelparco-sud", "poetidelparco-sud", NC),
    ("corso/infcor", "infcor", "permission of the holder"),
    ("emiliano/fanese-passione", "fanese-passione", NC),
    ("comuni/poeti-neodialettali", "poeti-neodialettali", NC),
    ("comuni/baleani-miracoli", "baleani-miracoli", NC),
    ("emiliano/guerrini-sonetti", "guerrini-sonetti", "public domain"),
    ("emiliano/cherubini-mantovano", "cherubini-mantovano", "public domain"),
    ("griko/rohlfs-sprichwoerter", "rohlfs-sprichwoerter", "CC BY "),
    ("salentino/pellizzari-maglie", "pellizzari-maglie", NC),
    ("comuni/dialettando-poesie-centro", "dialettando-poesie-centro", NC),
    ("emiliano/wiktionary-glosse", "wiktionary-glosse", "CC BY-SA 4.0"),
    ("corso/wiktionary-glosse", "wiktionary-glosse", "CC BY-SA 4.0"),
    ("corso/wikivoyage", "wikivoyage", "CC BY-SA 4.0"),
    ("siciliano/nllb-napizia", "nllb-napizia", "ODC-BY"),
    ("sardo/spano-vocabolario", "spano-vocabolario", "public domain"),
    ("sardo/arbanasich-luca", "arbanasich-luca", NC),
    ("siciliano/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("sardo/udhr", "udhr", "OHCHR, free to reproduce"),
    ("sardo/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("salentino/rohlfs-vds", "rohlfs-vds", "permission of the holder"),
    ("calabrese/rohlfs-calabrie", "rohlfs-calabrie", "permission of the holder"),
    ("griko/pellegrini", "pellegrini", "public domain"),
    ("veneto/nazari-vicentino", "nazari-vicentino", "public domain"),
    ("veneto/nazari-veneziano", "nazari-veneziano", "public domain"),
    ("friulano/salvioni-figliol-prodigo", "salvioni-figliol-prodigo", "public domain"),
    ("friulano/mainati-tergestino", "mainati-tergestino", "public domain"),
    ("ladino/apollonio-ampezzano", "apollonio-ampezzano", NC),
    ("comuni/udhr-nordest", "udhr-nordest", "OHCHR, free to reproduce"),
    ("ligure/bonaparte-matteo", "bonaparte-matteo", "public domain"),
    ("ligure/carlini-bibbia", "carlini-bibbia", NC),
    ("ligure/gerusalemme-zeneize", "gerusalemme-zeneize", "public domain"),
    ("ligure/tatoeba", "tatoeba", "CC BY 2.0 FR"),
    ("piemontese/tatoeba", "tatoeba", "CC BY 2.0 FR"),
    ("lombardo/tatoeba", "tatoeba", "CC BY 2.0 FR"),
    ("piemontese/proverbi-wikisource", "proverbi-wikisource", "CC BY-SA 4.0"),
    ("piemontese/poesie-tradotte", "poesie-tradotte", NC),
    ("piemontese/pavese", "pavese", NC),
    ("lombardo/traduzioni-wikisource", "traduzioni-wikisource", NC),
    ("francoprovenzale/papanti-frp", "papanti-frp", "public domain"),
    ("comuni/wikiquote-detti-sud", "wikiquote-detti-sud", "CC BY-SA 4.0"),
    ("napoletano/vocabolario-tascabile-1888", "vocabolario-tascabile-1888", "public domain"),
    ("lucano/mennonna", "mennonna", "permission of the holder"),
    ("abruzzese/anelli-vasto", "anelli-vasto", "public domain"),
    ("comuni/donnaglamour", "donnaglamour", NC),
    ("comuni/zuccagni-orlandini", "zuccagni-orlandini", "public domain"),
    ("emiliano/udhr", "udhr", "OHCHR, free to reproduce"),
    ("corso/udhr", "udhr", "OHCHR, free to reproduce"),
    ("emiliano/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("corso/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("abruzzese/finamore-wikisource", "finamore-wikisource", "public domain"),
    ("abruzzese/de-titta", "de-titta", "public domain"),
    ("napoletano/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("napoletano/tatoeba", "tatoeba", "CC BY 2.0 FR"),
    ("lucano/mennonna-vocabolario", "mennonna-vocabolario", "permission of the holder"),
    ("friulano/bonaparte-matteo", "bonaparte-matteo", "public domain"),
    ("cimbro/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("veneto/contarini", "contarini", "public domain"),
    ("ladino/pinochio-anpezan", "pinochio-anpezan", NC),
    ("ladino/leges-gherdeina", "leges-gherdeina", "CC BY-SA 3.0"),
    ("ladino/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("veneto/tatoeba", "tatoeba", "CC BY 2.0 FR"),
    ("ladino/parabola-ladina", "parabola-ladina", "public domain"),
    ("veneto/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("friulano/lr15-1996", "lr15-1996", "CC BY-SA 3.0"),
    ("friulano/tatoeba", "tatoeba", "CC BY 2.0 FR"),
    ("calabrese/paradiso-limarzi", "paradiso-limarzi", "public domain"),
    ("calabrese/commedia-scervini", "commedia-scervini", "public domain"),
    ("griko/morosi-bova", "morosi-bova", "public domain"),
    ("emiliano/tatoeba", "tatoeba", "CC BY 2.0 FR"),
    ("corso/tatoeba", "tatoeba", "CC BY 2.0 FR"),
    ("corso/salvioni-figliol-prodigo", "salvioni-figliol-prodigo", "public domain"),
    ("comuni/wikiquote-detti-centro", "wikiquote-detti-centro", "CC BY-SA 4.0"),
    ("piemontese/gentile", "gentile", NC),
    ("lombardo/samarani-proverbi", "samarani-proverbi", "public domain"),
    ("comuni/parole-di-piemonte", "parole-di-piemonte", NC),
    ("comuni/minoranze-piemonte-oci", "minoranze-piemonte-oci", NC),
    ("francoprovenzale/minoranze-piemonte", "minoranze-piemonte", NC),
    ("comuni/chambradoc", "chambradoc", NC),
    ("francoprovenzale/chambradoc", "chambradoc", NC),
    ("francoprovenzale/giaglionese", "giaglionese", NC),
    ("francoprovenzale/barbazachi", "barbazachi", NC),
    ("francoprovenzale/nostou-patoua", "nostou-patoua", NC),
    ("ligure/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("piemontese/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("lombardo/wiktionary-esempi", "wiktionary-esempi", "CC BY-SA 4.0"),
    ("napoletano/dipietro-morra", "dipietro-morra", NC),
    ("napoletano/canzonette-morresi", "canzonette-morresi", NC),
    ("comuni/poetidelparco", "poetidelparco", NC),
    ("napoletano/polito-forio", "polito-forio", NC),
    ("comuni/wikiquote-detti-puglia-calabria", "wikiquote-detti-puglia-calabria", "CC BY-SA 4.0"),
    ("calabrese/sisca-ciucciu", "sisca-ciucciu", "public domain"),
    ("calabrese/marzano", "marzano", "public domain"),
    ("siciliano/pirandello-liola", "pirandello-liola", "public domain"),
    ("sardo/bonaparte-giona", "bonaparte-giona", "public domain"),
    ("sardo/deledda-nuoro", "deledda-nuoro", "public domain"),
    ("corso/alfonsi", "alfonsi", "public domain"),
    ("emiliano/malaspina", "malaspina", "public domain"),
    ("emiliano/ferrari-bolognese", "ferrari-bolognese", "public domain"),
    ("lombardo/tiraboschi-proverbi", "tiraboschi-proverbi", "public domain"),
    ("ligure/giaimo", "giaimo", NC),
    ("comuni/canti-wikisource-nw", "canti-wikisource-nw", "CC BY-SA 4.0"),
    ("comuni/wikiquote-detti-nord", "wikiquote-detti-nord", "CC BY-SA 4.0"),
    ("comuni/espaci-occitan", "espaci-occitan", NC),
    ("calabrese/la-calabria", "la-calabria", "public domain"),
    ("molisano/cremonese-agnone", "cremonese-agnone", "public domain"),
    ("napoletano/rocco-wikisource", "rocco-wikisource", "public domain"),
    ("napoletano/wiktionary-glosse", "wiktionary-glosse", "CC BY-SA 4.0"),
    ("comuni/wikibooks-sud", "wikibooks-sud", "CC BY-SA 4.0"),
    ("sardo/bonaparte-matteo", "bonaparte-matteo", NC),
    ("sardo/salvioni-figliol-prodigo", "salvioni-figliol-prodigo", "public domain"),
    ("siciliano/scalia-cantica", "scalia-cantica", "public domain"),
    ("friulano/arlef", "arlef", "permission of the holder"),
    ("ladino/istladin", "istladin", "permission of the holder"),
    ("veneto/gerusalemme-mondini", "gerusalemme-mondini", "public domain"),
    ("emiliano/meschieri-mirandolese", "meschieri-mirandolese", "public domain"),
    ("corso/voceri-ortoli", "voceri-ortoli", "public domain"),
    ("corso/filippi-sentences", "filippi-sentences", "public domain"),
    ("corso/marcaggi-chants", "marcaggi-chants", "public domain"),
    ("piemontese/testament-neuv-1834", "testament-neuv-1834", NC),
    ("ligure/peripateta", "peripateta", NC),
    ("lombardo/balestrieri", "balestrieri", "public domain"),
    ("lombardo/ducato-pontida", "ducato-pontida", NC),
    ("lombardo/noarese-prosa", "noarese-prosa", NC),
    ("ligure/udhr", "udhr", "OHCHR, free to reproduce"),
    ("ladino/wmt26-lld", "wmt26-lld", NC),
    ("veneto/fontana-veronese", "fontana-veronese", NC),
    ("siciliano/scalia-matteu", "scalia-matteu", "public domain"),
    ("sardo/ferraro-bitti", "ferraro-bitti", "public domain"),
    ("comuni/wikiquote-detti-isole", "wikiquote-detti-isole", "CC BY-SA 4.0"),
    ("comuni/tatoeba-isole", "tatoeba-isole", "CC BY 2.0 FR"),
    ("comuni/paremiorom-nap-abr-mol-luc", "paremiorom-nap-abr-mol-luc", NC),
    ("molisano/meo-agnone", "meo-agnone", NC),
    ("napoletano/schiappa-mondragone", "schiappa-mondragone", "CC BY-NC-ND 4.0"),
    ("comuni/wikiquote-discussioni-nap-abr-mol-luc", "wikiquote-discussioni-nap-abr-mol-luc", "CC BY-SA 4.0"),
    ("napoletano/pentamerone-sarnese", "pentamerone-sarnese", "CC BY-ND 4.0"),
    ("lucano/bonaffini-pierro", "bonaffini-pierro", NC),
    ("napoletano/nap-wikisource-traduzzione", "nap-wikisource-traduzzione", "CC BY-SA 4.0"),
    ("ligure/paganini-domestico", "paganini-domestico", "public domain"),
    ("emiliano/guastalla-guastallese", "guastalla-guastallese", NC),
    ("comuni/wikiquote-discussioni-puglia-calabria", "wikiquote-discussioni-puglia-calabria", "CC BY-SA 4.0"),
    ("griko/lexicon-graecanicum", "lexicon-graecanicum", NC),
    ("piemontese/ponza", "ponza", "public domain"),
    ("comuni/antiwarsongs-centro-corsica", "antiwarsongs-centro-corsica", NC),
    ("comuni/bonaffini-centro", "bonaffini-centro", NC),
    ("comuni/poetidelparco-centro", "poetidelparco-centro", NC),
    ("comuni/wikipedia-citazioni-centro", "wikipedia-citazioni-centro", "CC BY-SA 4.0"),
    ("siciliano/bfbs-scalia", "bfbs-scalia", "public domain"),
    ("sardo/mereu-poesie", "mereu-poesie", NC),
    ("comuni/donnaglamour-sud", "donnaglamour-sud", NC),
    ("veneto/patuzzi-veronese", "patuzzi-veronese", "public domain"),
    ("sardo/esterzili-comedias", "esterzili-comedias", NC),
    ("sardo/purqueddu-tesoru", "purqueddu-tesoru", NC),
    ("sardo/predumura-poesias", "predumura-poesias", NC),
    ("napoletano/basile-pastor-fido", "basile-pastor-fido", "public domain"),
    ("napoletano/basile-croce-egloghe", "basile-croce-egloghe", "public domain"),
    ("veneto/vecwikisource-glosse", "vecwikisource-glosse", "CC BY-SA 4.0"),
    ("comuni/dialettando-poesie-nap-abr-mol-luc", "dialettando-poesie-nap-abr-mol-luc", NC),
    ("comuni/wikipedia-nap-abr-mol-luc", "wikipedia-nap-abr-mol-luc", "CC BY-SA 4.0"),
    ("comuni/lfsag-tramontana-nap", "lfsag-tramontana-nap", "permission of the holder"),
    ("cimbro/tesoro-isole-germaniche", "tesoro-isole-germaniche", NC),
    ("ladino/geschichte-leteratura", "geschichte-leteratura", "CC BY-SA 4.0"),
    ("veneto/gotquestions", "gotquestions-ven", NC),
    ("comuni/pensieriparole-centro", "pensieriparole-centro", NC),
    ("napoletano/finetranslations-nap", "finetranslations-nap", NC),
    ("napoletano/napule-de-canzone", "napule-de-canzone", NC),
    ("comuni/pensieriparole-nap-abr-mol-luc", "pensieriparole-nap-abr-mol-luc", NC),
    ("molisano/altosannio-wayback", "altosannio-wayback", NC),
    ("napoletano/ud-nap-rb", "ud-nap-rb", "CC BY-SA 4.0"),
    ("comuni/guardiano-nomi-nudi-sud", "guardiano-nomi-nudi-sud", "CC BY 4.0"),
    ("ligure/carlini-cantico", "carlini-cantico", "CC BY-SA 4.0"),
    ("piemontese/egeria", "egeria", "public domain"),
    ("emiliano/lenguamedra", "lenguamedra", NC),
    ("emiliano/casa-daltri-reggiano", "casa-daltri-reggiano", NC),
    ("comuni/lfsag-tramontana-sud", "lfsag-tramontana-sud", "permission of the holder"),
    ("comuni/granatiero-sud", "granatiero-sud", NC),
    ("sardo/lingua-casteddu", "lingua-casteddu", NC),
    ("sardo/ubuntu-sc", "ubuntu-sc", "GPL"),
    ("ladino/forni-gherdeina", "forni-gherdeina", "permission of the holder"),
    ("ladino/micura-valbadia", "micura-valbadia", NC),
    ("cimbro/nostre-parole", "nostre-parole", "permission of the holder"),
    ("sardo/bottiglioni-leggende", "bottiglioni-leggende", NC),
    ("comuni/minoranze-piemonte-oci-testi", "minoranze-piemonte-oci-testi", NC),
    ("francoprovenzale/minoranze-piemonte-testi", "minoranze-piemonte-testi", NC),
    ("comuni/pinerolese-occitano", "pinerolese-occitano", NC),
    ("lombardo/milanofree", "milanofree", NC),
    ("calabrese/dechiara-dante", "dechiara-dante", "public domain"),
    ("pugliese/andriani-bari", "andriani-bari", NC),
    ("comuni/pensieriparole-isole", "pensieriparole-isole", NC),
    ("siciliano/gotquestions", "gotquestions-sic", NC),
    ("piemontese/zalli", "zalli", "public domain"),
    ("lombardo/porta-glosse", "porta-glosse", "public domain"),
    ("comuni/bentley-esistenziali-puglia-calabria", "bentley-esistenziali-puglia-calabria", "CC BY-NC-ND 4.0"),
    ("comuni/ildeposito-sud", "ildeposito-sud", NC),
    ("francoprovenzale/finetranslations-frp", "finetranslations-frp", "CC BY-SA 4.0"),
    ("griko/ledgeway-progressive", "ledgeway-progressive", NC),
    ("ligure/wiktionary-traduzioni", "wiktionary-traduzioni-ligure", "CC BY-SA 4.0"),
    ("lucano/rizza-vocabolario", "rizza-vocabolario", NC),
    ("piemontese/castellina-pelerin", "castellina-pelerin", NC),
    ("sardo/finetranslations-srd", "finetranslations-srd", NC),
    ("siciliano/pitre-canti-note", "pitre-canti-note", "public domain"),
    ("veneto/feltrino-rustico", "feltrino-rustico", NC),
    ("veneto/vocabolario-buie", "vocabolario-buie", NC),
    ("cimbro/dizionario-sette-comuni", "dizionario-sette-comuni", NC),
    ("comuni/finetranslations-sud", "finetranslations-sud", "CC BY-SA 4.0"),
    ("comuni/wikipedia-nordest", "wikipedia-nordest", "CC BY-SA 4.0"),
    ("friulano/wiktionary-traduzioni", "wiktionary-traduzioni-friulano", "CC BY-SA 4.0"),
    ("ligure/crawford-leopardi", "crawford-leopardi", NC),
    ("lucano/mennonna-gallitalici-vocabolario", "mennonna-gallitalici-vocabolario", "permission of the holder"),
    ("napoletano/giacco-schedario", "giacco-schedario", NC),
    ("sardo/cian-nurra-canti", "cian-nurra-canti", "public domain"),
    ("siciliano/finetranslations-scn", "finetranslations-scn", NC),
    ("veneto/dizionario-italiano-buiese", "dizionario-italiano-buiese", NC),
    ("veneto/ninni-rusticana", "ninni-rusticana", "public domain"),
    ("calabrese/artese-crucoli", "artese-crucoli", NC),
    ("comuni/duringsfeld-puglia-calabria", "duringsfeld-puglia-calabria", "public domain"),
    ("comuni/pensieriparole-puglia-calabria", "pensieriparole-puglia-calabria", NC),
    ("friulano/scala-domestico", "scala-domestico", "public domain"),
    ("ladino/wiktionary-traduzioni", "wiktionary-traduzioni-ladino", "CC BY-SA 4.0"),
    ("lombardo/wiktionary-traduzioni", "wiktionary-traduzioni-lombardo", "CC BY-SA 4.0"),
    ("napoletano/basile-burton", "basile-burton", "public domain"),
    ("piemontese/wiktionary-traduzioni", "wiktionary-traduzioni-piemontese", "CC BY-SA 4.0"),
    ("sardo/puddu-ditzionariu", "puddu-ditzionariu", NC),
    ("veneto/dizionario-capodistria", "dizionario-capodistria", NC),
    ("veneto/kosovitz-bozze", "kosovitz-bozze", "public domain"),
    ("cimbro/wiktionary-traduzioni", "wiktionary-traduzioni-cimbro", "CC BY-SA 4.0"),
    ("comuni/ildeposito-nap-abr-mol-luc", "ildeposito-nap-abr-mol-luc", NC),
    ("comuni/wikipedia-smorfia", "wikipedia-smorfia", "CC BY-SA 4.0"),
    ("griko/ledgeway-perfettivo", "ledgeway-perfettivo", "CC BY-SA 4.0"),
    ("ligure/olivieri-genovese", "olivieri-genovese", "public domain"),
    ("lucano/rizza-grammatica", "rizza-grammatica", NC),
    ("piemontese/agagliate-giacosa", "agagliate-giacosa", NC),
    ("sardo/deledda-note", "deledda-note", "public domain"),
    ("siciliano/martoglio-note", "martoglio-note", "public domain"),
    ("veneto/dizionario-pola", "dizionario-pola", NC),
    ("veneto/paoletti", "paoletti", "public domain"),
    ("comuni/morosi-valdesi", "morosi-valdesi", "public domain"),
    ("francoprovenzale/wiktionary-traduzioni", "wiktionary-traduzioni-francoprovenzale", "CC BY-SA 4.0"),
    ("griko/wiktionary-griko", "wiktionary-griko", "CC BY-SA 4.0"),
    ("lombardo/monti-comasco", "monti-comasco", "public domain"),
    ("napoletano/argenziano-turrese", "argenziano-turrese", NC),
    ("piemontese/messa-superga", "messa-superga", "CC BY-SA 4.0"),
    ("sardo/marcialis-vocabolari", "marcialis-vocabolari", NC),
    ("veneto/bindoni-trevigiano", "bindoni-trevigiano", "public domain"),
    ("veneto/grassi-montagne", "grassi-montagne", "CC BY-NC-ND 4.0"),
    ("veneto/wiktionary-traduzioni", "wiktionary-traduzioni-veneto", "CC BY-SA 4.0"),
    ("abruzzese/finamore-documenti-dialettali", "finamore-documenti-dialettali", "public domain"),
    ("calabrese/degregorio-grecita", "degregorio-grecita", "public domain"),
    ("comuni/rohlfs-sprachgeist-puglia-calabria", "rohlfs-sprachgeist-puglia-calabria", "CC BY"),
    ("corso/viale-canti", "viale-canti", "public domain"),
    ("corso/wiktionary-traduzioni", "wiktionary-traduzioni-corso", "CC BY-SA 4.0"),
    ("emiliano/aureli-bolognese", "aureli-bolognese", "public domain"),
    ("emiliano/azzi-ferrarese", "azzi-ferrarese", "public domain"),
    ("emiliano/galvani-modenese", "galvani-modenese", "public domain"),
    ("emiliano/pop-piacentino", "pop-piacentino", NC),
    ("emiliano/wiktionary-traduzioni", "wiktionary-traduzioni-emiliano", "CC BY-SA 4.0"),
    ("francoprovenzale/cerlogne-dictionnaire", "cerlogne-dictionnaire", "public domain"),
    ("griko/lfsag-calimera-ali", "lfsag-calimera-ali", "permission of the holder"),
    ("griko/lfsag-proverbi", "lfsag-proverbi", "permission of the holder"),
    ("griko/rohlfs-grammatik", "rohlfs-grammatik", "CC BY"),
    ("ligure/defranchi-moliere", "defranchi-moliere", "public domain"),
    ("lombardo/assonica-goffredo", "assonica-goffredo", "public domain"),
    ("lombardo/grossi-fuggitiva", "grossi-fuggitiva", "public domain"),
    ("lombardo/stalder-prodigo", "stalder-prodigo", "public domain"),
    ("lombardo/varon-milanes", "varon-milanes", "public domain"),
    ("napoletano/gotquestions", "gotquestions-nap", NC),
    ("napoletano/wikiquote-note", "wikiquote-note-nap", "CC BY-SA 4.0"),
    ("napoletano/wiktionary-traduzioni", "wiktionary-traduzioni-napoletano", "CC BY-SA 4.0"),
    ("piemontese/serra-baudelaire", "serra-baudelaire", "CC BY-SA 4.0"),
    ("salentino/ponzio-qohelet", "ponzio-qohelet", NC),
    ("salentino/urgese-paratattici", "urgese-paratattici", NC),
    ("sardo/manuale-conversazione", "manuale-conversazione", NC),
    ("calabrese/dorsa-calabria", "dorsa-calabria", "public domain"),
    ("comuni/antiwarsongs-nw", "antiwarsongs-nw", NC),
    ("comuni/baleani-nativita-centro", "baleani-nativita-centro", NC),
    ("comuni/bonaffini-nw", "bonaffini-nw", NC),
    ("comuni/donnaglamour-nw", "donnaglamour-nw", NC),
    ("comuni/ildeposito-nw", "ildeposito-nw", NC),
    ("comuni/pensieriparole-nw", "pensieriparole-nw", NC),
    ("comuni/poetidelparco-nw", "poetidelparco-nw", NC),
    ("comuni/ubuntu-nw", "ubuntu-nw", "GPL"),
    ("comuni/wikipedia-citazioni-nw", "wikipedia-citazioni-nw", "CC BY-SA 4.0"),
    ("comuni/wikiquote-discussioni-nw", "wikiquote-discussioni-nw", "CC BY-SA 4.0"),
    ("corso/wikivoyage-fr", "wikivoyage-fr", "CC BY-SA 4.0"),
    ("griko/comparetti-bova", "comparetti-bova", "public domain"),
    ("griko/grecanico-dizionario", "grecanico-dizionario", NC),
    ("ladino/majoni-ampezzano", "majoni-ampezzano", NC),
    ("ligure/isola-voci-genovesi", "isola-voci-genovesi", "public domain"),
    ("napoletano/amalfi-piano-sorrento", "amalfi-piano-sorrento", "public domain"),
    ("napoletano/bonaparte-matteo-wayback", "bonaparte-matteo-wayback", "public domain"),
    ("napoletano/digiacomo-poesie-glossario", "digiacomo-poesie-glossario", "public domain"),
    ("napoletano/imbriani-pomiglianesi", "imbriani-pomiglianesi", "public domain"),
    ("piemontese/bersezio-travet", "bersezio-travet", "public domain"),
    ("piemontese/pipino-proverbi", "pipino-proverbi", "public domain"),
    ("piemontese/wiktionary-incubator", "wiktionary-incubator-pms", "CC BY-SA 4.0"),
    ("salentino/lfsag-cdi", "lfsag-cdi", "permission of the holder"),
    ("sardo/rolla-fauna", "rolla-fauna", "public domain"),
    ("veneto/nardo-ugolino", "nardo-ugolino", "public domain"),
    ("veneto/vecwiktionary", "vecwiktionary", "CC BY-SA 4.0"),
    ("calabrese/asica-calabria", "asica-calabria", NC),
    ("comuni/rusconi-prodigo", "rusconi-prodigo", "public domain"),
    ("ligure/gazzo-commedia", "gazzo-commedia", "public domain"),
    ("lombardo/candiani-inferno", "candiani-inferno", "public domain"),
    ("piemontese/azeglio-ignorante", "azeglio-ignorante", "public domain"),
    ("piemontese/noste-reis", "noste-reis", NC),
    ("sardo/farina-frasi", "farina-frasi", NC),
    ("lombardo/lmowiktionary", "lmowiktionary", "CC BY-SA 4.0"),
    ("lombardo/ducato-pontida-voci", "ducato-pontida-voci", NC),
    ("comuni/chambradoc-archivio", "chambradoc-archivio", NC),
    ("francoprovenzale/chambradoc-archivio", "chambradoc-archivio", NC),
    ("francoprovenzale/tapazovaldoten", "tapazovaldoten", NC),
    ("francoprovenzale/patoisvda-frasi", "patoisvda-frasi", "permission of the holder"),
    ("comuni/vento-sole-nw", "vento-sole-nw", NC),
    ("comuni/lfsag-tramontana-nw", "lfsag-tramontana-nw", "permission of the holder"),
    ("piemontese/lfsag-bagnolo", "lfsag-bagnolo", "permission of the holder"),
    # lexicons of the search "come si dice" (28/12), cleaned and checked on two samples of 100 rows
    # against the scans, at most 3% of wrong rows left (see each README)
    ("siciliano/traina-lemmi", "traina-lemmi", "CC BY-SA 3.0"),
    ("siciliano/mortillaro", "mortillaro", "public domain"),
    ("lombardo/cherubini-voci", "cherubini-voci", "public domain"),
    ("lombardo/banfi-voci", "banfi-voci", "public domain"),
    ("lombardo/itwiktionary-equivalenti", "itwiktionary-equivalenti", "CC BY-SA 4.0"),
    ("friulano/pirona", "pirona", "public domain"),
    ("friulano/pirona-botanico", "pirona-botanico", "public domain"),
    ("mocheno/wiktionary-pivot-en", "wiktionary-pivot-en", "CC BY-SA 4.0"),
    ("cimbro/wiktionary-incubator", "wiktionary-incubator", "CC BY-SA 4.0"),
    ("friulano/wiktionary-incubator", "wiktionary-incubator", "CC BY-SA 4.0"),
    ("sardo/spano-italiano-sardo", "spano-italiano-sardo", "public domain"),
    ("sardo/porru-dizionariu", "porru-dizionariu", "public domain"),
    ("corso/apertium-cos-ita", "apertium-cos-ita", "GPL-3.0"),
    ("veneto/ricci-trentino", "ricci-trentino", "public domain"),
    ("veneto/patuzzi-lemmi", "patuzzi-lemmi", "public domain"),
    ("veneto/pajello-lemmi", "pajello-lemmi", "public domain"),
    ("veneto/itwiktionary-glosse", "itwiktionary-glosse", "CC BY-SA 4.0"),
    ("pugliese/devincentiis-tarantino", "devincentiis-tarantino", "public domain"),
    ("griko/itwiki-grico-glossario", "itwiki-grico-glossario", "CC BY-SA 4.0"),
    ("calabrese/malara", "malara", "public domain"),
    ("calabrese/marzano-lemmi", "marzano-lemmi", "public domain"),
    ("abruzzese/finamore-1880", "finamore-1880", "public domain"),
    ("comuni/crocioni-arcevia", "crocioni-arcevia", "public domain"),
    ("ligure/deize", "deize", "permission of the holder"),
    # second round of the word hunt (28/12/2026), checked in the same way
    ("pugliese/caccia-de-vincentiis-apu", "caccia-de-vincentiis-apu", "public domain"),
    ("comuni/caccia-avolio-cit", "caccia-avolio-cit", NC),
    ("comuni/caccia-chierichini-and-cit", "caccia-chierichini-and-cit", NC),
    ("comuni/caccia-crocioni-cit", "caccia-crocioni-cit", "public domain"),
    ("comuni/caccia-en-wiktionary-cit", "caccia-en-wiktionary-cit", "CC BY-SA 4.0"),
    ("comuni/caccia-laziali-cit", "caccia-laziali-cit", NC),
    ("corso/caccia-wiktionary-cos", "caccia-wiktionary-cos", "CC BY-SA 4.0"),
    ("griko/caccia-rize-griche-grk", "caccia-rize-griche-grk", NC),
    ("griko/caccia-s-tommasi-grk", "caccia-s-tommasi-grk", "CC BY-NC 4.0"),
    ("molisano/caccia-it-wikipedia-mol", "caccia-it-wikipedia-mol", "CC BY-SA 4.0"),
    ("molisano/caccia-wikibooks-mol", "caccia-wikibooks-mol", "CC BY-SA 4.0"),
    ("molisano/caccia-ziccardi-mol", "caccia-ziccardi-mol", NC),
    ("napoletano/caccia-d-ambra-nap", "caccia-d-ambra-nap", "public domain"),
    ("napoletano/caccia-wiktionary-nap", "caccia-wiktionary-nap", "CC BY-SA 4.0"),
    # third round of the word hunt (29/12/2026), checked in the same way
    ("abruzzese/caccia-ais-abr", "caccia-ais-abr", "permission of the holder"),
    ("abruzzese/caccia-bindi-abr", "caccia-bindi-abr", "public domain"),
    ("abruzzese/caccia-de-nino-abr", "caccia-de-nino-abr", "public domain"),
    ("abruzzese/caccia-dialettando-com-abr", "caccia-dialettando-com-abr", NC),
    ("abruzzese/caccia-fecondo-abr", "caccia-fecondo-abr", NC),
    ("abruzzese/caccia-gen-ziana-abr", "caccia-gen-ziana-abr", NC),
    ("abruzzese/caccia-notte-dei-serpenti-abr", "caccia-notte-dei-serpenti-abr", NC),
    ("abruzzese/caccia-pescarapost-abr", "caccia-pescarapost-abr", NC),
    ("abruzzese/caccia-tontodonati-abr", "caccia-tontodonati-abr", NC),
    ("abruzzese/caccia-treppecore-abr", "caccia-treppecore-abr", NC),
    ("calabrese/caccia-accattatis-cal", "caccia-accattatis-cal", "public domain"),
    ("calabrese/caccia-ais-cal", "caccia-ais-cal", "permission of the holder"),
    ("calabrese/caccia-caligiuri-cal", "caccia-caligiuri-cal", NC),
    ("calabrese/caccia-en-wikipedia-cal", "caccia-en-wikipedia-cal", "CC BY-SA 4.0"),
    ("calabrese/caccia-it-wikipedia-cal", "caccia-it-wikipedia-cal", "CC BY-SA 4.0"),
    ("calabrese/caccia-limarzi-cal", "caccia-limarzi-cal", "public domain"),
    ("calabrese/caccia-paternostro-cal", "caccia-paternostro-cal", NC),
    ("calabrese/caccia-scerbo-cal", "caccia-scerbo-cal", "public domain"),
    ("cimbro/caccia-cipolla-cim", "caccia-cipolla-cim", "public domain"),
    ("cimbro/caccia-geyer-cim", "caccia-geyer-cim", NC),
    ("cimbro/caccia-schmeller-cim", "caccia-schmeller-cim", "public domain"),
    ("cimbro/caccia-wiktionary-cim", "caccia-wiktionary-cim", "CC BY-SA 4.0"),
    ("cimbro/caccia-zingerle-cim", "caccia-zingerle-cim", "public domain"),
    ("comuni/caccia-ais-cit", "caccia-ais-cit", "permission of the holder"),
    ("comuni/caccia-assandro-cit", "caccia-assandro-cit", NC),
    ("comuni/caccia-baleani-cit", "caccia-baleani-cit", NC),
    ("comuni/caccia-belli-cit", "caccia-belli-cit", "CC BY-SA 4.0"),
    ("comuni/caccia-curzi-cit", "caccia-curzi-cit", NC),
    ("comuni/caccia-di-carlo-cit", "caccia-di-carlo-cit", NC),
    ("comuni/caccia-dialetto-cornetano-cit", "caccia-dialetto-cornetano-cit", NC),
    ("comuni/caccia-en-wikipedia-cit", "caccia-en-wikipedia-cit", "CC BY-SA 4.0"),
    ("comuni/caccia-galeotti-and-nappo-cit", "caccia-galeotti-and-nappo-cit", NC),
    ("comuni/caccia-giangiacomi-cit", "caccia-giangiacomi-cit", "public domain"),
    ("comuni/caccia-lupini-cit", "caccia-lupini-cit", NC),
    ("comuni/caccia-patrascu-cit", "caccia-patrascu-cit", NC),
    ("comuni/caccia-petroselli-cit", "caccia-petroselli-cit", NC),
    ("comuni/caccia-pigorini-beri-cit", "caccia-pigorini-beri-cit", "public domain"),
    ("comuni/caccia-torelli-cit", "caccia-torelli-cit", "public domain"),
    ("comuni/caccia-torquati-cit", "caccia-torquati-cit", "public domain"),
    ("comuni/caccia-vitali-and-pioggia-cit", "caccia-vitali-and-pioggia-cit", NC),
    ("comuni/caccia-zanazzo-cit", "caccia-zanazzo-cit", "public domain"),
    ("comuni/caccia-zuccagni-orlandini-cit", "caccia-zuccagni-orlandini-cit", "public domain"),
    ("corso/caccia-alfonsi-cos", "caccia-alfonsi-cos", NC),
    ("corso/caccia-falcucci-cos", "caccia-falcucci-cos", "public domain"),
    ("corso/caccia-guarnerio-cos", "caccia-guarnerio-cos", "public domain"),
    ("corso/caccia-it-wikipedia-cos", "caccia-it-wikipedia-cos", "CC BY-SA 4.0"),
    ("corso/caccia-salvioni-cos", "caccia-salvioni-cos", "public domain"),
    ("emiliano/caccia-eml-wikipedia-eml", "caccia-eml-wikipedia-eml", "CC BY-SA 4.0"),
    ("emiliano/caccia-ferri-eml", "caccia-ferri-eml", "public domain"),
    ("emiliano/caccia-maranesi-eml", "caccia-maranesi-eml", "public domain"),
    ("emiliano/caccia-mattioli-eml", "caccia-mattioli-eml", "public domain"),
    ("emiliano/caccia-vocabolario-reggiano-italiano-eml", "caccia-vocabolario-reggiano-italiano-eml", "public domain"),
    ("francoprovenzale/caccia-ais-frp", "caccia-ais-frp", "permission of the holder"),
    ("francoprovenzale/caccia-amis-du-patois-frp", "caccia-amis-du-patois-frp", NC),
    ("francoprovenzale/caccia-cerlogne-frp", "caccia-cerlogne-frp", "public domain"),
    ("griko/caccia-ais-grk", "caccia-ais-grk", "permission of the holder"),
    ("griko/caccia-glossario-griko-grk", "caccia-glossario-griko-grk", NC),
    ("griko/caccia-palumbo-corvo-grk", "caccia-palumbo-corvo-grk", "public domain"),
    ("griko/caccia-palumbo-grk", "caccia-palumbo-grk", "CC BY-NC 4.0"),
    ("griko/caccia-rohlfs-grk", "caccia-rohlfs-grk", "CC BY"),
    ("griko/caccia-romano-grk", "caccia-romano-grk", "permission of the holder"),
    ("griko/caccia-stomeo-grk", "caccia-stomeo-grk", NC),
    ("griko/caccia-zanon-boito-grk", "caccia-zanon-boito-grk", NC),
    ("ladino/caccia-alton-lld", "caccia-alton-lld", "public domain"),
    ("ladino/caccia-alton-lld-fassan", "caccia-alton-lld-fassan", "public domain"),
    ("ladino/caccia-gartner-lld-gherd", "caccia-gartner-lld-gherd", "public domain"),
    ("ladino/caccia-videsott-lld-fassan", "caccia-videsott-lld-fassan", "CC BY-SA 4.0"),
    ("ligure/caccia-paganini-lij", "caccia-paganini-lij", "public domain"),
    ("lombardo/caccia-arrighi-lmo", "caccia-arrighi-lmo", "public domain"),
    ("lombardo/caccia-ducato-di-piazza-pontida-lmo-east", "caccia-ducato-di-piazza-pontida-lmo-east", NC),
    ("lombardo/caccia-gigante-lmo-east", "caccia-gigante-lmo-east", NC),
    ("lombardo/caccia-rosa-lmo-east", "caccia-rosa-lmo-east", "public domain"),
    ("lombardo/caccia-scaramella-lmo-east", "caccia-scaramella-lmo-east", NC),
    ("lucano/caccia-ais-luc", "caccia-ais-luc", "permission of the holder"),
    ("lucano/caccia-alba-luc", "caccia-alba-luc", NC),
    ("lucano/caccia-balzano-luc", "caccia-balzano-luc", NC),
    ("lucano/caccia-del-puente-luc", "caccia-del-puente-luc", NC),
    ("lucano/caccia-iccd-luc", "caccia-iccd-luc", "CC BY 4.0"),
    ("lucano/caccia-it-wikipedia-luc", "caccia-it-wikipedia-luc", "CC BY-SA 4.0"),
    ("lucano/caccia-wikiquote-luc", "caccia-wikiquote-luc", "CC BY-SA 4.0"),
    ("mocheno/caccia-cognola-mhn", "caccia-cognola-mhn", NC),
    ("mocheno/caccia-geyer-mhn", "caccia-geyer-mhn", NC),
    ("mocheno/caccia-rowley-mhn", "caccia-rowley-mhn", NC),
    ("mocheno/caccia-wbo-mhn", "caccia-wbo-mhn", NC),
    ("mocheno/caccia-wiktionary-mhn", "caccia-wiktionary-mhn", "CC BY-SA 4.0"),
    ("molisano/caccia-ais-mol", "caccia-ais-mol", "permission of the holder"),
    ("molisano/caccia-breu-mol", "caccia-breu-mol", NC),
    ("molisano/caccia-cirese-mol", "caccia-cirese-mol", NC),
    ("molisano/caccia-dell-armi-mol", "caccia-dell-armi-mol", NC),
    ("molisano/caccia-dialetto-collese-mol", "caccia-dialetto-collese-mol", NC),
    ("molisano/caccia-dialetto-venafrano-mol", "caccia-dialetto-venafrano-mol", NC),
    ("molisano/caccia-lei-mol", "caccia-lei-mol", NC),
    ("molisano/caccia-memoria-di-monacilioni-mol", "caccia-memoria-di-monacilioni-mol", NC),
    ("molisano/caccia-meo-mol", "caccia-meo-mol", NC),
    ("molisano/caccia-poesia-dialettale-molise-mol", "caccia-poesia-dialettale-molise-mol", NC),
    ("napoletano/caccia-ceraso-nap", "caccia-ceraso-nap", "public domain"),
    ("napoletano/caccia-de-ritis-nap", "caccia-de-ritis-nap", "public domain"),
    ("napoletano/caccia-volpe-nap", "caccia-volpe-nap", "public domain"),
    ("piemontese/caccia-dep-pms", "caccia-dep-pms", NC),
    ("pugliese/caccia-ais-apu", "caccia-ais-apu", "permission of the holder"),
    ("pugliese/caccia-di-gregorio-apu", "caccia-di-gregorio-apu", NC),
    ("pugliese/caccia-dialettando-italia-apu", "caccia-dialettando-italia-apu", NC),
    ("pugliese/caccia-dizionario-italiano-bitontino-apu", "caccia-dizionario-italiano-bitontino-apu", NC),
    ("pugliese/caccia-en-wiktionary-apu", "caccia-en-wiktionary-apu", "CC BY-SA 4.0"),
    ("pugliese/caccia-it-wikibooks-apu", "caccia-it-wikibooks-apu", "CC BY-SA 4.0"),
    ("pugliese/caccia-it-wikipedia-apu", "caccia-it-wikipedia-apu", "CC BY-SA 4.0"),
    ("pugliese/caccia-mangiarella-apu", "caccia-mangiarella-apu", NC),
    ("pugliese/caccia-saracino-apu", "caccia-saracino-apu", NC),
    ("pugliese/caccia-sereno-apu", "caccia-sereno-apu", NC),
    ("pugliese/caccia-zingarelli-apu", "caccia-zingarelli-apu", "public domain"),
    ("salentino/caccia-ais-sal", "caccia-ais-sal", "permission of the holder"),
    ("salentino/caccia-dialettando-italia-sal", "caccia-dialettando-italia-sal", NC),
    ("salentino/caccia-it-wikipedia-sal", "caccia-it-wikipedia-sal", "CC BY-SA 4.0"),
    ("salentino/caccia-pellizzari-sal", "caccia-pellizzari-sal", "public domain"),
    ("salentino/caccia-presicce-sal", "caccia-presicce-sal", NC),
    ("salentino/caccia-romano-sal", "caccia-romano-sal", "permission of the holder"),
    ("sardo/caccia-porru-srd", "caccia-porru-srd", "public domain"),
    ("sardo/caccia-rubattu-srd", "caccia-rubattu-srd", NC),
    ("siciliano/caccia-mortillaro-scn", "caccia-mortillaro-scn", "public domain"),
    ("veneto/caccia-bassano-eu-vec", "caccia-bassano-eu-vec", NC),
    ("veneto/caccia-pajello-vec", "caccia-pajello-vec", "public domain"),
    # fourth hunt (atlases and old scans, 30/12/2026), checked in the same way; the AIS maps with the
    # permission of the holder
    ("calabrese/caccia-papanti-cal", "caccia-papanti-cal", "public domain"),
    ("calabrese/caccia-zuccagni-orlandini-cal", "caccia-zuccagni-orlandini-cal", "public domain"),
    ("comuni/caccia-anonimo-romano-cit", "caccia-anonimo-romano-cit", "public domain"),
    ("comuni/caccia-berneri-cit", "caccia-berneri-cit", "public domain"),
    ("comuni/caccia-compagnoni-cit", "caccia-compagnoni-cit", "public domain"),
    ("comuni/caccia-de-nino-cit", "caccia-de-nino-cit", "public domain"),
    ("comuni/caccia-gianandrea-cit", "caccia-gianandrea-cit", "public domain"),
    ("comuni/caccia-mazzatinti-cit", "caccia-mazzatinti-cit", "public domain"),
    ("comuni/caccia-sindici-cit", "caccia-sindici-cit", "public domain"),
    ("francoprovenzale/caccia-nigra-frp", "caccia-nigra-frp", "public domain"),
    ("griko/caccia-morosi-grk", "caccia-morosi-grk", "public domain"),
    ("ligure/caccia-ais-lij", "caccia-ais-lij", "permission of the holder"),
    ("lombardo/caccia-ais-lmo-east", "caccia-ais-lmo-east", "permission of the holder"),
    ("lombardo/caccia-assonica-lmo-east", "caccia-assonica-lmo-east", "public domain"),
    ("lucano/caccia-casetti-e-imbriani-luc", "caccia-casetti-e-imbriani-luc", "public domain"),
    ("lucano/caccia-de-salvio-luc", "caccia-de-salvio-luc", "public domain"),
    ("lucano/caccia-ordine-luc", "caccia-ordine-luc", "public domain"),
    ("lucano/caccia-papanti-luc", "caccia-papanti-luc", "public domain"),
    ("lucano/caccia-pasquarelli-luc", "caccia-pasquarelli-luc", "public domain"),
    ("mocheno/caccia-schmeller-mhn", "caccia-schmeller-mhn", "public domain"),
    ("mocheno/caccia-tirolischer-sprachatlas-mhn", "caccia-tirolischer-sprachatlas-mhn", "CC BY-SA 4.0"),
    ("molisano/caccia-amorosa-mol", "caccia-amorosa-mol", "public domain"),
    ("molisano/caccia-fruscella-mol", "caccia-fruscella-mol", "public domain"),
    ("molisano/caccia-garbini-mol", "caccia-garbini-mol", "public domain"),
    ("molisano/caccia-melillo-mol", "caccia-melillo-mol", "public domain"),
    ("molisano/caccia-papanti-mol", "caccia-papanti-mol", "public domain"),
    ("molisano/caccia-vivaldi-mol", "caccia-vivaldi-mol", NC),
    ("pugliese/caccia-abbatescianni-apu", "caccia-abbatescianni-apu", "public domain"),
    ("pugliese/caccia-anonimo-canosa-apu", "caccia-anonimo-canosa-apu", "public domain"),
    ("pugliese/caccia-de-noto-apu", "caccia-de-noto-apu", "public domain"),
    ("pugliese/caccia-papanti-apu", "caccia-papanti-apu", "public domain"),
    ("pugliese/caccia-rossignoli-apu", "caccia-rossignoli-apu", "public domain"),
    ("pugliese/caccia-salvioni-apu", "caccia-salvioni-apu", "public domain"),
    ("pugliese/caccia-schneegans-apu", "caccia-schneegans-apu", "public domain"),
    ("pugliese/caccia-villani-apu", "caccia-villani-apu", "public domain"),
    ("pugliese/caccia-zuccagni-orlandini-apu", "caccia-zuccagni-orlandini-apu", "public domain"),
    ("salentino/caccia-gorgoni-sal", "caccia-gorgoni-sal", "public domain"),
    ("salentino/caccia-pepe-sal", "caccia-pepe-sal", "public domain"),
    ("veneto/caccia-ais-vec", "caccia-ais-vec", "permission of the holder"),
    ("veneto/caccia-sografi-vec", "caccia-sografi-vec", "public domain"),
    # fifth hunt (extended list of basic concepts: Swadesh, Leipzig-Jakarta, De Mauro; 30/12/2026),
    # Germanic minorities and Ladin, checked in the same way; the AIS maps with the permission of the holder
    ("cimbro/caccia-bidese-cim", "caccia-bidese-cim", "CC BY 4.0"),
    ("cimbro/caccia-dalla-costa-cim", "caccia-dalla-costa-cim", "public domain"),
    ("cimbro/caccia-fr-wiktionary-cim", "caccia-fr-wiktionary-cim", "CC BY-SA 4.0"),
    ("cimbro/caccia-it-wikipedia-cim", "caccia-it-wikipedia-cim", "CC BY-SA 4.0"),
    ("cimbro/caccia-omniglot-cim", "caccia-omniglot-cim", NC),
    ("cimbro/caccia-pezzo-cim", "caccia-pezzo-cim", "public domain"),
    ("cimbro/caccia-verbaalpina-cim", "caccia-verbaalpina-cim", "CC BY-SA 4.0"),
    ("ladino/caccia-ais-lld", "caccia-ais-lld", "permission of the holder"),
    ("ladino/caccia-ais-lld-fassan", "caccia-ais-lld-fassan", "permission of the holder"),
    ("ladino/caccia-ais-lld-gherd", "caccia-ais-lld-gherd", "permission of the holder"),
    ("ladino/caccia-ald-lld", "caccia-ald-lld", "CC BY-SA 4.0"),
    ("ladino/caccia-ald-lld-fassan", "caccia-ald-lld-fassan", "CC BY-SA 4.0"),
    ("ladino/caccia-ald-lld-gherd", "caccia-ald-lld-gherd", "CC BY-SA 4.0"),
    ("ladino/caccia-alton-lld-gherd", "caccia-alton-lld-gherd", "public domain"),
    ("ladino/caccia-apertium-lld-ita-lld", "caccia-apertium-lld-ita-lld", NC),
    ("ladino/caccia-comun-general-fascia-lld-fassan", "caccia-comun-general-fascia-lld-fassan", NC),
    ("ladino/caccia-en-wiktionary-lld-fassan", "caccia-en-wiktionary-lld-fassan", "CC BY-SA 4.0"),
    ("ladino/caccia-en-wiktionary-lld-gherd", "caccia-en-wiktionary-lld-gherd", "CC BY-SA 4.0"),
    ("ladino/caccia-lld-wikipedia-lld-fassan", "caccia-lld-wikipedia-lld-fassan", "CC BY-SA 4.0"),
    ("ladino/caccia-lld-wikipedia-lld-gherd", "caccia-lld-wikipedia-lld-gherd", "CC BY-SA 4.0"),
    ("ladino/caccia-vian-lld-fassan", "caccia-vian-lld-fassan", "public domain"),
    ("ladino/caccia-vian-lld-gherd", "caccia-vian-lld-gherd", "public domain"),
    ("ladino/caccia-videsott-lld", "caccia-videsott-lld", "CC BY-SA 4.0"),
    ("ladino/caccia-videsott-lld-gherd", "caccia-videsott-lld-gherd", "CC BY-SA 4.0"),
    ("mocheno/caccia-bersntoler-kulturinstitut-mhn", "caccia-bersntoler-kulturinstitut-mhn", NC),
    # forms of 603 basic Italian concepts missing from the dictionaries, hunted online on 28/12 and checked
    # on the source pages by an independent checker (see each README); the holders of the sources that are
    # not open gave their permission by telephone on 28/12/2026
    ("abruzzese/caccia-finamore-abr", "caccia-finamore-abr", "public domain"),
    ("abruzzese/caccia-it-wikipedia-abr", "caccia-it-wikipedia-abr", "CC BY-SA 4.0"),
    ("abruzzese/caccia-savini-abr", "caccia-savini-abr", "public domain"),
    ("abruzzese/caccia-volgarmente-abr", "caccia-volgarmente-abr", "permission of the holder"),
    ("altamurano/caccia-petronella-and-fiorenzo-alt", "caccia-petronella-and-fiorenzo-alt", "permission of the holder"),
    ("calabrese/caccia-malara-cal", "caccia-malara-cal", "public domain"),
    ("calabrese/caccia-marzano-cal", "caccia-marzano-cal", "public domain"),
    ("calabrese/caccia-rohlfs-cal", "caccia-rohlfs-cal", "permission of the holder"),
    ("cimbro/caccia-ferracin-cim", "caccia-ferracin-cim", "permission of the holder"),
    ("cimbro/caccia-le-nostre-parole-cim", "caccia-le-nostre-parole-cim", "permission of the holder"),
    ("cimbro/caccia-panieri-cim", "caccia-panieri-cim", "permission of the holder"),
    ("cimbro/caccia-zimbarbort-cim", "caccia-zimbarbort-cim", "CC BY 4.0"),
    ("comuni/caccia-campanelli-cit", "caccia-campanelli-cit", "permission of the holder"),
    ("comuni/caccia-it-wikipedia-cit", "caccia-it-wikipedia-cit", "CC BY-SA 4.0"),
    ("comuni/caccia-trabalza-cit", "caccia-trabalza-cit", "public domain"),
    ("comuni/caccia-volgarmente-cit", "caccia-volgarmente-cit", "permission of the holder"),
    ("corso/caccia-apertium-cos-ita-cos", "caccia-apertium-cos-ita-cos", "GPL-3.0"),
    ("corso/caccia-infcor-cos", "caccia-infcor-cos", "permission of the holder"),
    ("emiliano/caccia-coronedi-berti-eml", "caccia-coronedi-berti-eml", "public domain"),
    ("emiliano/caccia-foresti-eml", "caccia-foresti-eml", "public domain"),
    ("emiliano/caccia-morri-eml", "caccia-morri-eml", "public domain"),
    ("emiliano/caccia-peschieri-eml", "caccia-peschieri-eml", "public domain"),
    ("francoprovenzale/caccia-patoisvda-frp", "caccia-patoisvda-frp", "permission of the holder"),
    ("friulano/caccia-grant-dizionari-bilengal-fur", "caccia-grant-dizionari-bilengal-fur", "permission of the holder"),
    ("griko/caccia-lfsag-grk", "caccia-lfsag-grk", "permission of the holder"),
    ("ladino/caccia-dilf-lld-fassan", "caccia-dilf-lld-fassan", "permission of the holder"),
    ("ladino/caccia-dizionario-italiano-ladino-lld", "caccia-dizionario-italiano-ladino-lld", "permission of the holder"),
    ("ladino/caccia-forni-lld-gherd", "caccia-forni-lld-gherd", "permission of the holder"),
    ("ligure/caccia-casaccia-lij", "caccia-casaccia-lij", "public domain"),
    ("ligure/caccia-deize-lij", "caccia-deize-lij", "permission of the holder"),
    ("ligure/caccia-frisoni-lij", "caccia-frisoni-lij", "public domain"),
    ("ligure/caccia-wiktionary-lij", "caccia-wiktionary-lij", "CC BY-SA 4.0"),
    ("lombardo/caccia-angiolini-lmo", "caccia-angiolini-lmo", "public domain"),
    ("lombardo/caccia-banfi-lmo", "caccia-banfi-lmo", "public domain"),
    ("lombardo/caccia-gagliardi-lmo-east", "caccia-gagliardi-lmo-east", "public domain"),
    ("lombardo/caccia-melchiori-lmo-east", "caccia-melchiori-lmo-east", "public domain"),
    ("lombardo/caccia-tiraboschi-lmo-east", "caccia-tiraboschi-lmo-east", "public domain"),
    ("lombardo/caccia-zappettini-lmo-east", "caccia-zappettini-lmo-east", "public domain"),
    ("lucano/caccia-d-ercole-luc", "caccia-d-ercole-luc", "permission of the holder"),
    ("lucano/caccia-mennonna-luc", "caccia-mennonna-luc", "permission of the holder"),
    ("lucano/caccia-molfese-luc", "caccia-molfese-luc", "permission of the holder"),
    ("lucano/caccia-rohlfs-luc", "caccia-rohlfs-luc", "permission of the holder"),
    ("mocheno/caccia-bersntoler-beirterponk-mhn", "caccia-bersntoler-beirterponk-mhn", "permission of the holder"),
    ("mocheno/caccia-le-nostre-parole-mhn", "caccia-le-nostre-parole-mhn", "permission of the holder"),
    ("molisano/caccia-cremonese-mol", "caccia-cremonese-mol", "public domain"),
    ("molisano/caccia-d-ovidio-mol", "caccia-d-ovidio-mol", "public domain"),
    ("molisano/caccia-volgarmente-mol", "caccia-volgarmente-mol", "permission of the holder"),
    ("napoletano/caccia-andreoli-nap", "caccia-andreoli-nap", "public domain"),
    ("piemontese/caccia-dissionari-italian-piemonteis-pms", "caccia-dissionari-italian-piemonteis-pms", "CC BY-SA 4.0"),
    ("piemontese/caccia-ponza-pms", "caccia-ponza-pms", "public domain"),
    ("piemontese/caccia-sant-albino-pms", "caccia-sant-albino-pms", "public domain"),
    ("pugliese/caccia-nitti-di-vito-apu", "caccia-nitti-di-vito-apu", "permission of the holder"),
    ("pugliese/caccia-roa-tara-wikipedia-apu", "caccia-roa-tara-wikipedia-apu", "CC BY-SA 4.0"),
    ("salentino/caccia-lfsag-sal", "caccia-lfsag-sal", "permission of the holder"),
    ("salentino/caccia-rohlfs-sal", "caccia-rohlfs-sal", "CC BY"),
    ("sardo/caccia-apertium-srd-ita-srd", "caccia-apertium-srd-ita-srd", "GPL-3.0"),
    ("sardo/caccia-spano-srd", "caccia-spano-srd", "public domain"),
    ("sardo/caccia-wikizionario-srd", "caccia-wikizionario-srd", "CC BY-SA 4.0"),
    ("siciliano/caccia-traina-scn", "caccia-traina-scn", "public domain"),
    ("veneto/caccia-boerio-vec", "caccia-boerio-vec", "public domain"),
]


def _tables(lang):
    return [lambda d, r=r, s=s, l=l: table(d, r, lang, s, l) for r, s, l in TABLES]


SOURCES = {
    "lij": [zenamt, lambda d: oldi_seed(d, "lij")] + _opus_all("lij"),
    "lmo": [lambda d: oldi_seed(d, "lmo")] + _opus_all("lmo"),
    "scn": [lambda d: oldi_seed(d, "scn")] + _opus_all("scn"),
    "vec": [lambda d: oldi_seed(d, "vec")] + _opus_all("vec"),
    "fur": [lambda d: oldi_seed(d, "fur")] + _opus_all("fur"),
    "srd": [lambda d: oldi_seed(d, "srd")] + _opus_all("srd"),
    "lld": [micura] + _opus_all("lld"),
    "pms": [pms_wiki] + _opus_all("pms"),
    "nap": _opus_all("nap"),
    "eml": _opus_all("eml"),
    "cos": [],
    "alt": [altamura_ieri, vito_barone],
}
for _l in ("apu", "sal", "cal", "luc", "abr", "mol", "cit", "grk", "oci", "cim", "mhn", "frp"):
    SOURCES[_l] = []
for _l in SOURCES:
    SOURCES[_l] += _tables(_l)

# Ladin is four varieties, each with its own language token: Val Badia ("lld", as in FLORES+), Gherdëina,
# Fassa, and the rest (Wikipedia and MediaWiki, which mix the valleys, and the ASIt points of Agordino,
# Cadore and Val di Non). A pair goes to its variety by source, or by comune for ASIt.
LADIN = ("lld", "lld_gherd", "lld_fassan", "lld_misc")
_BY_SOURCE = {"pinocchio-lld": "lld", "autonomia-lld": "lld", "stiftungsparkasse-lld": "lld", "motorola-lld": "lld",
              "fassano-valer": "lld_fassan", "trento-fassano": "lld_fassan"}
_BY_COMUNE = {"corvara": "lld", "san_leonardo": "lld", "selva_di_val_gardena": "lld_gherd", "ortisei": "lld_gherd",
              "cazet": "lld_fassan", "pozza_di_fassa": "lld_fassan"}


_OWN_VARIETY = {"bouquet", "papanti", "alton", "dilf", "wikiquote-proverbi", "dialettando", "wiktionary-esempi",
                "parabola-ladina", "leges-gherdeina", "istladin", "apollonio-ampezzano", "pinochio-anpezan",
                "udhr-nordest", "wmt26-lld", "leges-wikisource", "promessi-sposi-ampezzano",
                "parabola-ladina-haller", "sistem-formatif", "provincia-bz-usp", "comun-general-fascia",
                "vll-ladin-leterar", "alton-wikisource"}   # tables that write the variety in each row


def _ladin_variety(p):
    if p.source.startswith("micura-") or p.source in _OWN_VARIETY:
        return p.lang
    if p.source == "codet-asit":
        return _BY_COMUNE.get(p.group.split(":", 1)[1], "lld_misc")
    return _BY_SOURCE.get(p.source, "lld_misc")


def _route(data: Path, code: str, readers, variety):
    for read in readers:
        for p in read(data):
            if variety(p) == code:
                p.lang = code
                yield p


_LADIN_READERS = SOURCES["lld"] + _tables("lld_gherd") + _tables("lld_fassan") + _tables("lld_misc")
for _l in LADIN:
    SOURCES[_l] = [lambda d, c=_l: _route(d, c, _LADIN_READERS, _ladin_variety)]

# Lombard is two: the western form NLLB-200 learnt ("lmo", as in FLORES-200) and the eastern one in the
# LORUNIF spelling of FLORES+ lmo_Latn_east2276 (PacìMT and its Kimi data, the Bergamasque Gospel, and
# the ASIt points of the provinces of Bergamo and Brescia). With one token the adapter learnt the eastern
# form, the larger in our data, and wrote it for FLORES-200 too.
_LMO_EAST_SOURCES = {"pacimt", "pacimt-kimi"}
_LMO_EAST_COMUNI = {"borgonato", "iseo", "malonno", "monno", "vione", "lonato", "calcinate"}


def _lombard_variety(p):
    group = p.group.split(":", 1)[1] if ":" in p.group else ""
    if p.lang == "lmo_east":                              # tables that mark the eastern rows themselves
        return "lmo_east"
    if p.source in _LMO_EAST_SOURCES or (p.source == "bonaparte-matteo" and group.startswith("bergamasco")) \
            or (p.source == "codet-asit" and group in _LMO_EAST_COMUNI):
        return "lmo_east"
    return "lmo"


_LMO_READERS = SOURCES["lmo"] + _tables("lmo_east")
for _l in ("lmo", "lmo_east"):
    SOURCES[_l] = [lambda d, c=_l: _route(d, c, _LMO_READERS, _lombard_variety)]

# Our Occitan is that of the Alpine valleys of Piedmont (the ASIt points); FLORES-200 and NLLB-200 have
# Languedocien, so the Alpine one takes its own token and oci_Latn is left as NLLB-200 learnt it.
_OCI_READERS = SOURCES["oci"] + _tables("oci_alp")
SOURCES["oci"] = []
SOURCES["oci_alp"] = [lambda d: _route(d, "oci_alp", _OCI_READERS, lambda p: "oci_alp")]

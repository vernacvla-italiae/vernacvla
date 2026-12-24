[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/vernacvla-italiae/vernacvla/blob/main/one_model_per_variety.ipynb)
[![Sponsor](https://img.shields.io/badge/sponsor-30363D?logo=githubsponsors&logoColor=EA4AAA)](https://github.com/sponsors/vernacvla-italiae)

# Vernacvla Italiæ: translation for the regional languages and dialects of Italy

The pipeline of [SicilianNMT](https://github.com/vernacvla-italiae/SicilianNMT) (NLLB-200 adapted with
LoRA), extended to the other varieties of Italy for which parallel text exists. The translator
is online at [vernacvla-italiae.github.io](https://vernacvla-italiae.github.io), with a page for each variety.

`build.py` collects the parallel sources of one variety (`vernacvla/sources.py`, one reader per
source, with its license; the scripts in `fetch/` download and convert the others into `pairs.tsv`
files) into `train`, `valid` and `test` TSV files, and `train.py` fine-tunes
NLLB-200 on them in both directions with Italian and English, then scores each direction with
BLEU and chrF. Varieties that NLLB-200 does not cover get a new language token initialised from
the closest covered one (`vernacvla/varieties.py`).

```
python build.py lij --data <data folder> --out corpus
python train.py lij --corpus corpus --out runs --flores <FLORES-200 devtest> --zero-shot
```

`one_model_per_variety.ipynb` runs both steps on Colab for the first varieties. `train_joint.py` trains instead
one adapter on several varieties together, with the direct pairs between varieties of the OLDI
Seed, so that one model translates between any two of them (`one_model_all_varieties.ipynb`, NLLB-200 3.3B on an
A100).

| variety | sources | pairs |
|---|---|---|
| Lombard, western (lmo) | OLDI Seed, Piötòst of Edoardo Signoroni, SMOL, Wikipedia Content Translation, CoDET (ASIt atlas), Minecraft, OPUS, MediaWiki messages, Bonaparte's Gospel of Matthew (Milanese), Trabalza's miracle of the walnut tree, Biondelli's prodigal son | 59,694 |
| Lombard, eastern (lmo_east) | PacìMT of Edoardo Signoroni (with its Kimi translations), Bonaparte's Gospel of Matthew (Bergamasque), CoDET (ASIt atlas, provinces of Bergamo and Brescia) | 106,169 |
| Ligurian (lij) | BOUQuET of Meta, ZenaMT, OLDI Seed, Pontoon, SMOL, Wikipedia Content Translation, CoDET (ASIt atlas), Inferno of Gazzo, OPUS, MediaWiki messages, Trabalza's miracle of the walnut tree, Biondelli's prodigal son | 125,872 |
| Friulian (fur) | OLDI Seed, Pontoon, Statute of FVG and LR 29/2007, Divine Comedy of Culos, Friulian Bible of the Istitût Pio Paschini, NLLB-MD of Meta, Minecraft, SMOL, Wikipedia Content Translation, CoDET (ASIt atlas), Weblate, OPUS, MediaWiki messages, Trabalza's miracle of the walnut tree | 114,787 |
| Sardinian (srd) | BOUQuET of Meta, OLDI Seed, SardegnaCultura, Weblate, Wikipedia Content Translation, CoDET (ASIt atlas), OPUS, MediaWiki messages, Trabalza's miracle of the walnut tree | 103,263 |
| Ladin of Val Badia (lld) | Motorola, Micurá de Rü dictionary, BOUQuET of Meta, Frontull's texts (Pinocchio, statute of autonomy, Stiftung Sparkasse), CoDET (ASIt atlas) | 49,735 |
| Ladin of Gherdëina (lld_gherd) | Micurá de Rü dictionary, BOUQuET of Meta, CoDET (ASIt atlas) | 23,036 |
| Ladin, other varieties (lld_misc) | CoDET (ASIt atlas: Agordino, Cadore, Val di Non), OPUS, MediaWiki messages, Wikipedia Content Translation | 4,600 |
| Ladin of Fassa (lld_fassan) | Fassan Ladin of Valer, press releases of the Province of Trento, CoDET (ASIt atlas) | 3,521 |
| Venetian (vec) | OLDI Seed, CoDET (ASIt atlas), SMOL, Wikipedia Content Translation, Pontoon, Weblate, Minecraft, OPUS, MediaWiki messages, Bonaparte's Gospel of Matthew, Trabalza's miracle of the walnut tree | 78,750 |
| Piedmontese (pms) | Bible (pms.wikisource) with the Riveduta 1927, Wikipedia mined, CoDET (ASIt atlas), Wikipedia Content Translation, Weblate, OPUS, MediaWiki messages, Trabalza's miracle of the walnut tree, Biondelli's prodigal son | 68,380 |
| Sicilian (scn) | BOUQuET of Meta, OLDI Seed, SMOL, UD Sicilian-STB, Sicilian3bank, WikiMatrix edited by Napizia, CoDET (ASIt atlas), Wikipedia Content Translation, Pontoon, OPUS; the Sicilian translator is SicilianNMT | 44,430 |
| Neapolitan (nap) | Neapolitan songs, Basile's Cunto with Croce's translation, Inferno of Jaccarino, CoDET (ASIt atlas), Wikipedia Content Translation, OPUS, MediaWiki messages, Trabalza's miracle of the walnut tree | 33,980 |
| Corsican (cos) | Weblate, Wikipedia Content Translation, MediaWiki messages, Trabalza's miracle of the walnut tree | 13,388 |
| Emilian-Romagnol (eml) | CoDET (ASIt atlas), Wikipedia Content Translation, OPUS, MediaWiki messages, Bonaparte's Gospel of Matthew, Trabalza's miracle of the walnut tree, Biondelli's prodigal son | 11,768 |
| Griko (grk) | Griko tales of grikoresource | 9,945 |
| Central Italian (cit) | CoDET (ASIt atlas), Bonaparte's Gospel of Matthew, Trabalza's miracle of the walnut tree | 3,646 |
| Cimbrian of Lusérn (cim) | examples of the Zimbarbort dictionary of the Kulturinstitut Lusérn, press releases of the Province of Trento | 2,855 |
| Salentino (sal) | CoDET (ASIt atlas), Trabalza's miracle of the walnut tree | 2,663 |
| Apulian (apu) | CoDET (ASIt atlas) | 2,407 |
| Altamurano (alt) | proverbs of Altamura Ieri, by Vito and Giuseppe Ciccimarra, and of Vito Barone | 1,505 |
| Calabrian (cal) | CoDET (ASIt atlas), Trabalza's miracle of the walnut tree | 1,302 |
| Abruzzese (abr) | CoDET (ASIt atlas), Trabalza's miracle of the walnut tree | 1,276 |
| Mòcheno (mhn) | press releases of the Province of Trento, site of the Bersntoler Kulturinstitut | 811 |
| Occitan of the Alpine valleys (oci_alp) | CoDET (ASIt atlas) | 756 |
| Lucanian (luc) | CoDET (ASIt atlas) | 314 |
| Molisan (mol) | CoDET (ASIt atlas) | 227 |

## Citing

If Vernacvla is useful in a publication, one can cite it as below (or by the
"Cite this repository" of GitHub, which reads `CITATION.cff`)

```bibtex
@software{Vernacvla,
  author = {Meoli, Donato and Wdowiak, Eryk},
  title  = {{Vernacvla Italiæ}: translation for the regional languages and dialects of Italy},
  url    = {https://github.com/vernacvla-italiae/vernacvla},
  year   = {2026}
}
```

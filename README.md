[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/vernacvla-italiae/vernacvla/blob/main/one_model_per_variety.ipynb)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25614647.svg)](https://doi.org/10.5281/zenodo.25614647)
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
the closest covered one (`vernacvla/varieties.py`). With `--split-by-ref` validation and test are drawn by
the pivot sentence, and with `--frozen <folder>` they are read from files stored once, so that they stay the same
when the sources change.

```
python build.py lij --data <data folder> --out corpus
python train.py lij --corpus corpus --out runs --flores <FLORES-200 devtest> --zero-shot
```

`one_model_per_variety.ipynb` runs both steps on Colab for the first varieties. `train_joint.py` trains instead
one adapter on several varieties together, with the direct pairs between varieties of the OLDI
Seed, so that one model translates between any two of them (`one_model_all_varieties.ipynb`, NLLB-200 3.3B on an
A100); since the multiparallel sources give the same Italian sentence in several varieties, it keeps out of training
every pair whose Italian or English sentence is held out by any variety. With `--hints`, the source of a training pair is followed by the senses that the dictionaries of the site
give to up to 3 of its words and by the Italian equivalent of a saying it contains (`vernacvla/hints.py`), so
that the model learns to choose the sense from the context; `hints_tests.py` writes the test sets of polysemy
and sayings kept out of training (`data/hints-tests`).

The pairs and the sources of each variety are counted from the data by `scripts/sources.py` of the site, and
listed in the table of the varieties of [vernacvla-italiae.github.io](https://vernacvla-italiae.github.io/#varieties)
(a click on a row gives its sources, with their licenses).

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

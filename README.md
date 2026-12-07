[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/vernacula-italiae/vernacula/blob/main/colab.ipynb)

# Vernacula Italiæ: translation for the regional languages and dialects of Italy

The pipeline of [SicilianNMT](https://github.com/vernacula-italiae/SicilianNMT) (NLLB-200 adapted with
LoRA), extended to the other varieties of Italy for which parallel text exists.

`build.py` collects the parallel sources of one variety (`vernacula/sources.py`, one reader per
source, with its license) into `train`, `valid` and `test` TSV files, and `train.py` fine-tunes
NLLB-200 on them in both directions with Italian and English, then scores each direction with
BLEU and chrF. Varieties that NLLB-200 does not cover get a new language token initialised from
the closest covered one (`vernacula/varieties.py`).

```
python build.py lij --data <data folder> --out corpus
python train.py lij --corpus corpus --out runs --flores <FLORES-200 devtest> --zero-shot
```

`colab.ipynb` runs both steps on Colab for the first varieties.

| variety | sources | pairs |
|---|---|---|
| Ligurian (lij) | ZenaMT, OLDI Seed | 77,936 |
| Ladin (lld) | Micurá de Rü dictionaries | 37,247 |
| Lombard (lmo) | OLDI Seed, WikiMatrix | 34,411 |
| Piedmontese (pms) | Wikipedia mined | 4,714 |

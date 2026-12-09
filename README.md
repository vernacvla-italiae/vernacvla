[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/vernacvla-italiae/vernacvla/blob/main/one_model_per_variety.ipynb)

# Vernacvla Italiæ: translation for the regional languages and dialects of Italy

The pipeline of [SicilianNMT](https://github.com/vernacvla-italiae/SicilianNMT) (NLLB-200 adapted with
LoRA), extended to the other varieties of Italy for which parallel text exists.

`build.py` collects the parallel sources of one variety (`vernacvla/sources.py`, one reader per
source, with its license) into `train`, `valid` and `test` TSV files, and `train.py` fine-tunes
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
| Ligurian (lij) | ZenaMT, OLDI Seed | 77,936 |
| Ladin (lld) | Micurá de Rü dictionaries | 37,247 |
| Lombard (lmo) | OLDI Seed, WikiMatrix | 34,411 |
| Piedmontese (pms) | Wikipedia mined | 4,714 |
| Altamurano (alt) | proverbs of Altamura Ieri, by Vito and Giuseppe Ciccimarra, and of Vito Barone (with their permission) | 1,505 |
| Sicilian (scn) | OLDI Seed (for the joint model; the Sicilian translator is SicilianNMT) | 6,193 |

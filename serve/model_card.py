"""The model card (README.md) of the joint model on Hugging Face, written from the results.json of
train_joint.py: chrF++ of NLLB-200 without and with the adapter on the test set of each variety,
and of the adapter on FLORES-200 and FLORES+ devtest.

    python serve/model_card.py <results.json> <out/README.md> [--repo <namespace/name>]
"""
import json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from vernacvla.varieties import VARIETIES

args = [a for a in sys.argv[1:] if not a.startswith("--")]
R = json.load(open(args[0]))
REPO = sys.argv[sys.argv.index("--repo") + 1] if "--repo" in sys.argv else "vernacvla-italiae/nllb-200-3.3B-varieties-of-italy"
NAME = {k: v[0] for k, v in VARIETIES.items()}


def score(k):
    return R[k]["chrf++"] if k in R else None


def f(x):
    return "" if x is None else f"{x:.1f}"


rows = []
for k in R:
    m = re.fullmatch(r"lora test (\w+)->(\w+)", k)
    if m:
        s, t = m.groups()
        rows.append((s, t, score(f"zero-shot test {s}->{t}"), score(k), R[k]["n"]))
varieties = sorted({s if s not in ("it", "en") else t for s, t, *_ in rows}, key=lambda v: list(VARIETIES).index(v))
flores = [(k.split()[-1], R[k]["chrf++"]) for k in R if k.startswith("lora flores ") and "->it->" not in k]
plus = [(k.split()[-1], R[k]["chrf++"]) for k in R if k.startswith("lora flores+ ")]

out = [f"""---
license: cc-by-nc-sa-4.0
base_model: facebook/nllb-200-3.3B
library_name: peft
pipeline_tag: translation
tags: [translation, nllb, lora, italian-dialects, regional-languages]
language: [it, en, scn, lij, lmo, vec, fur, srd, lld, pms, nap, eml, cos, oci]
---

# NLLB-200 3.3B for the regional languages of Italy

One LoRA adapter on NLLB-200 3.3B, trained by [Vernacvla Italiæ](https://vernacvla-italiae.github.io) on {len(varieties)} varieties of Italy together with Italian and English, so that one model translates between any two of them; the varieties that NLLB-200 lacks have their own language token, initialised from the closest language it has. Code, data sources and licenses: [github.com/vernacvla-italiae/vernacvla](https://github.com/vernacvla-italiae/vernacvla).

The license is that of NLLB-200 (non-commercial) and of the share-alike sources of the training data.

## Use

```python
from peft import PeftModel
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

tok = AutoTokenizer.from_pretrained("{REPO}")
model = AutoModelForSeq2SeqLM.from_pretrained("facebook/nllb-200-3.3B")
model.resize_token_embeddings(len(tok))
model = PeftModel.from_pretrained(model, "{REPO}").merge_and_unload()
tok.src_lang = "ita_Latn"
x = tok("Dove c'è cuore, c'è speranza.", return_tensors="pt")
y = model.generate(**x, forced_bos_token_id=tok.convert_tokens_to_ids("scn_Latn"), num_beams=5)
print(tok.decode(y[0], skip_special_tokens=True))
```

## Languages

| code | variety | NLLB token |
|---|---|---|
"""]
out += [f"| {v} | {NAME[v]} | `{VARIETIES[v][1]}`{' (new)' if VARIETIES[v][2] else ''} |\n" for v in varieties]
out.append("""
## Scores

chrF++ on the test set of each variety (held out from the training data), NLLB-200 3.3B without the adapter and with it; n is the number of sentences.

| direction | NLLB-200 | this model | n |
|---|---|---|---|
""")
out += [f"| {s}→{t} | {f(z)} | {f(o)} | {n} |\n" for s, t, z, o, n in rows]
if flores:
    out.append("\nchrF++ on FLORES-200 devtest, for the varieties it covers:\n\n| direction | chrF++ |\n|---|---|\n")
    out += [f"| {d.replace('->', '→')} | {c:.1f} |\n" for d, c in flores]
if plus:
    out.append("\nchrF++ on FLORES+ devtest (Ladin of Val Badia, eastern Lombard and others):\n\n| direction | chrF++ |\n|---|---|\n")
    out += [f"| {d.replace('->', '→')} | {c:.1f} |\n" for d, c in plus]
open(args[1], "w", encoding="utf-8").write("".join(out))
print(args[1], len(rows), "test directions,", len(flores), "FLORES,", len(plus), "FLORES+")

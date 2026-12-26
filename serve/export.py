"""Merge the joint adapter into NLLB-200 and convert the merged model to CTranslate2 with int8
weights, keeping its tokenizer (with the new language tokens) next to it, so that the output
folder is all the server needs.

    python serve/export.py <adapter> <out>

<adapter> can also be a model of the Hub (e.g. facebook/nllb-200-distilled-600M), exported with the language
tokens of varieties.py and no adapter.
"""
import os, shutil, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from vernacvla.nllb import load_base


def export(adapter, out, tmp="/tmp/vernacvla-merged"):
    if os.path.exists(os.path.join(out, "model.bin")):
        return out
    import ctranslate2, json
    if os.path.exists(os.path.join(adapter, "adapter_config.json")):
        base = json.load(open(os.path.join(adapter, "adapter_config.json")))["base_model_name_or_path"]
        model, tok = load_base(base, adapter)
    else:   # a model without adapter (the base model, to score it as the adapters are scored)
        model, tok = load_base(adapter)
    model.save_pretrained(tmp)
    tok.save_pretrained(tmp)
    del model
    ctranslate2.converters.TransformersConverter(tmp).convert(out, quantization="int8", force=True)
    tok.save_pretrained(out)
    shutil.rmtree(tmp)
    return out


if __name__ == "__main__":
    print(export(sys.argv[1], sys.argv[2]))

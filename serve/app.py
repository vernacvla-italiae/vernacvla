"""The translator of Vernacvla Italiæ as a service on Cloud Run: the CTranslate2 model written by
export.py (NLLB-200 3.3B with the joint adapter merged, int8 weights), baked into the image in
MODEL_DIR, answers POST /translate {text, src, tgt} with the codes of vernacvla/varieties.py, and
GET /languages with the codes and names it accepts."""
import os
import unicodedata

import ctranslate2
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from transformers import AutoTokenizer

from varieties import VARIETIES

APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "‛": "'", "ʼ": "'"})

MODEL_DIR = os.environ.get("MODEL_DIR", "/model")
BEAM = int(os.environ.get("BEAM", "5"))

translator = ctranslate2.Translator(MODEL_DIR, device="cpu", compute_type="int8",
                                    intra_threads=os.cpu_count() or 2)
tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR)
# only the languages whose token the model knows (an adapter trained before a variety was added
# does not have it); Spanish is there only to score Sardinian
LANG = {k: v[1] for k, v in VARIETIES.items() if k not in ("es", "fr", "de") and v[1] in tokenizer.get_vocab()}

# Words that only Corsican writes, kept out of the Sicilian output: the joint model of December 2026 writes
# Corsican for about 45% of the FLORES sentences asked in Sicilian; without these words, 6% (chrF++ en->scn
# 38.2 -> 43.0, it->scn 35.4 -> 39.4 on the devtest)
NOT_SICILIAN = ["hè", "hà", "ùn", "chì", "micca", "nantu", "avà", "u", "à", "sò", "anu", "eranu", "duttore", "ancu",
                "induve", "quandu", "ellu", "ella", "elli", "ch'ellu", "issu", "isse", "aghju"]
SUPPRESS = {"scn": [tokenizer.tokenize(" " + v) for w in NOT_SICILIAN for v in (w, w.capitalize())]
                   + [[p] for p in tokenizer.get_vocab() if p.lstrip("▁")[:3] in ("ghj", "chj", "Ghj", "Chj")]}

app = FastAPI(title="Vernacvla Italiæ")
app.add_middleware(CORSMiddleware, allow_methods=["POST", "GET"], allow_headers=["*"],
                   allow_origins=["https://dmeoli.github.io", "https://vernacvla-italiae.github.io",
                                  "http://localhost:8771"])


class Req(BaseModel):
    text: str
    src: str = "it"
    tgt: str = "scn"


@app.get("/")
def health():
    return {"ok": True}


@app.get("/languages")
def languages():
    return {k: VARIETIES[k][0] for k in LANG}


@app.post("/translate")
def translate(r: Req):
    if r.src not in LANG or r.tgt not in LANG or r.src == r.tgt:
        raise HTTPException(400, f"src and tgt must be two of {list(LANG)}")
    # the normalisation of the training data (NFKC, straight apostrophes): a typographic apostrophe,
    # the default of iOS and macOS keyboards, would otherwise become <unk>
    text = unicodedata.normalize("NFKC", r.text).translate(APOSTROPHES).strip()[:1000]
    if not text:
        return {"translation": ""}
    tokenizer.src_lang = LANG[r.src]
    toks = tokenizer.convert_ids_to_tokens(tokenizer.encode(text))
    res = translator.translate_batch([toks], target_prefix=[[LANG[r.tgt]]], beam_size=BEAM,
                                     max_decoding_length=256, suppress_sequences=SUPPRESS.get(r.tgt))
    out = res[0].hypotheses[0][1:]
    return {"translation": tokenizer.decode(tokenizer.convert_tokens_to_ids(out), skip_special_tokens=True)}

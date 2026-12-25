"""The translator of Vernacvla Italiæ as a service on Cloud Run: the CTranslate2 model written by
export.py (NLLB-200 3.3B with the joint adapter merged, int8 weights), baked into the image in
MODEL_DIR, answers POST /translate {text, src, tgt} with the codes of vernacvla/varieties.py, and
GET /languages with the codes and names it accepts."""
import datetime
import json
import os
import urllib.parse
import urllib.request
import uuid
import re
import unicodedata

import ctranslate2
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from transformers import AutoTokenizer

from varieties import VARIETIES
import langid

APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "‛": "'", "ʼ": "'"})

MODEL_DIR = os.environ.get("MODEL_DIR", "/model")
BEAM = int(os.environ.get("BEAM", "5"))
# the hints of the dictionaries (vernacvla/hints.py), for a model trained with them: HINTS_DIR is the folder of
# tables that went with its adapter; unset, the sentences are translated as they are
HINTS = None
if os.environ.get("HINTS_DIR"):
    from hints import Hints
    HINTS = Hints(os.environ["HINTS_DIR"])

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
                "induve", "quandu", "ellu", "ella", "elli", "ch'ellu", "issu", "isse", "aghju", "duie", "trà", "inglese"]
SUPPRESS = {"scn": [tokenizer.tokenize(sp + v) for w in NOT_SICILIAN for v in (w, w.capitalize()) for sp in (" ", "")]
                   + [tokenizer.tokenize(" " + x) for x in ("di e", "di a", "di u", "di i")]
                   + [[p] for p in tokenizer.get_vocab() if p.lstrip("▁")[:3] in ("ghj", "chj", "Ghj", "Chj")]}

app = FastAPI(title="Vernacvla Italiæ")
app.add_middleware(CORSMiddleware, allow_methods=["POST", "GET"], allow_headers=["*"],
                   allow_origins=["https://dmeoli.github.io", "https://vernacvla-italiae.github.io",
                                  "http://localhost:8771"])


# the corrections proposed by readers, one JSON object each, in a private bucket of the project: the text,
# the two languages, the translation of the model and the proposed one, and nothing about the reader
BUCKET = os.environ.get("SUGGESTIONS", "bots-500321-vernacvla-suggestions")


class Suggestion(BaseModel):
    text: str
    src: str
    tgt: str
    model: str
    correction: str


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


# a sentence ends at . ! ? or … followed by a space and a capital, a quote or a bracket; the model was
# trained on sentences, and on a whole paragraph it drops clauses and drifts into a neighbouring variety
SENTENCE = re.compile(r"(?<=[.!?…])[\"»”)]*\s+(?=[\"«“(¿¡]?[A-ZÀ-ÖØ-Þ0-9])")
# abbreviations and initials after which a full stop does not end the sentence
ABBREV = re.compile(r"(?:\b(?:dott|dr|sig|sigg|prof|ing|avv|on|st|mr|mrs|ms|sr|jr|ecc|etc|vol|cap|pag|n|nr|art|fig)|\b[A-Z])\.$", re.I)
MAX_CHARS = 5000


def sentences(text):
    """The text as (line, sentences of the line), the empty lines kept so that paragraphs stay apart."""
    out = []
    for line in text.split("\n"):
        parts = []
        for s in SENTENCE.split(line.strip()):
            if parts and ABBREV.search(parts[-1]):
                parts[-1] += " " + s
            elif s.strip():
                parts.append(s)
        out.append(parts)
    return out


@app.post("/translate")
def translate(r: Req):
    if r.src not in LANG or r.tgt not in LANG or r.src == r.tgt:
        raise HTTPException(400, f"src and tgt must be two of {list(LANG)}")
    # the normalisation of the training data (NFKC, straight apostrophes): a typographic apostrophe,
    # the default of iOS and macOS keyboards, would otherwise become <unk>
    text = unicodedata.normalize("NFKC", r.text).translate(APOSTROPHES).strip()[:MAX_CHARS]
    if not text:
        return {"translation": ""}
    lines = sentences(text)
    flat = [s for line in lines for s in line]
    tokenizer.src_lang = LANG[r.src]
    src = [s + HINTS.suffix(s, r.src, r.tgt) for s in flat] if HINTS else flat
    toks = [tokenizer.convert_ids_to_tokens(tokenizer.encode(s)) for s in src]
    # one sentence: the next best translations of the beam too, as alternatives
    alts = 3 if len(flat) == 1 else 1
    res = translator.translate_batch(toks, target_prefix=[[LANG[r.tgt]]] * len(toks), beam_size=BEAM,
                                     max_decoding_length=256, max_batch_size=16, num_hypotheses=alts,
                                     suppress_sequences=SUPPRESS.get(r.tgt))
    dec = lambda h: tokenizer.decode(tokenizer.convert_tokens_to_ids(h[1:]), skip_special_tokens=True)
    out = iter(dec(x.hypotheses[0]) for x in res)
    translation = "\n".join(" ".join(next(out) for _ in line) for line in lines)
    others = []
    for h in (res[0].hypotheses[1:] if alts > 1 else []):
        t = dec(h)
        if t.strip() and t != translation and t not in others:
            others.append(t)
    return {"translation": translation, "alternatives": others}


def _token():
    req = urllib.request.Request("http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
                                 headers={"Metadata-Flavor": "Google"})
    return json.load(urllib.request.urlopen(req, timeout=5))["access_token"]


@app.post("/suggest")
def suggest(r: Suggestion):
    if r.src not in LANG or r.tgt not in LANG:
        raise HTTPException(400, "unknown language")
    fields = [r.text, r.model, r.correction]
    if not r.correction.strip() or r.correction.strip() == r.model.strip() or any(len(f) > MAX_CHARS for f in fields):
        raise HTTPException(400, "empty, unchanged or too long")
    now = datetime.datetime.now(datetime.timezone.utc)
    body = json.dumps({"time": now.isoformat(timespec="seconds"), "src": r.src, "tgt": r.tgt, "text": r.text,
                       "model": r.model, "correction": r.correction}, ensure_ascii=False).encode("utf-8")
    name = f"{now:%Y/%m}/{now:%d%H%M%S}-{uuid.uuid4().hex[:8]}.json"
    url = f"https://storage.googleapis.com/upload/storage/v1/b/{BUCKET}/o?uploadType=media&name={urllib.parse.quote(name, safe='')}"
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Authorization": f"Bearer {_token()}", "Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10).read()
    return {"ok": True}


LID = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "langid.json"), encoding="utf-8"))


class Text(BaseModel):
    text: str


@app.post("/detect")
def detect(r: Text):
    """The language of a text, when the model is sure of it (else null), and the three most likely."""
    t = unicodedata.normalize("NFKC", r.text).translate(APOSTROPHES).strip()[:MAX_CHARS]
    if len(t.split()) < 3:
        return {"lang": None, "top": []}
    return {"lang": langid.sure(LID, t), "top": [l for l in langid.guess(LID, t) if l in LANG]}

"""NLLB-200 + LoRA fine-tuning and translation, from SicilianNMT, for any variety of Italy.

The only change from SicilianNMT is `load_base`, which adds the language tokens that NLLB-200
does not have (see `varieties.py`). GPU-oriented but CPU-safe.

Typical use:
    from nllb_pipeline import load_base, attach_lora, build_dataset, finetune, translate, score
    model, tok = load_base()
    ft = attach_lora(model)
    ds = build_dataset(tok, [(train_lij, train_it, 'lij', 'it'),
                             (train_it, train_lij, 'it', 'lij')])   # bidirectional
    finetune(ft, tok, ds, out_dir='adapter-bidir', epochs=2)
    hyp = translate(ft, tok, test_lij, 'lij', 'it')
    bleu, chrf = score(hyp, test_it)
"""
from __future__ import annotations
import gc
import os

import torch

from .varieties import LANG, NEW
DEFAULT_MODEL = "facebook/nllb-200-1.3B"


APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "‛": "'", "ʼ": "'"})


def clean(s: str) -> str:
    """The normalisation that build.py applies to the training data (NFKC, straight apostrophes): the
    input of a translation must get it too, or a typographic apostrophe becomes <unk>."""
    import unicodedata
    return unicodedata.normalize("NFKC", s).translate(APOSTROPHES).strip()


def _free():
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def add_languages(model, tok):
    """Add the language tokens NLLB-200 lacks, each initialised from its seed language."""
    new = [t for t in NEW if t not in tok.get_vocab()]
    if not new:
        return
    tok.add_tokens(new, special_tokens=True)
    # the new rows are overwritten below, so the mean-and-covariance initialisation is not needed (and
    # it does not fit in the 12.7 GB of RAM of a T4 runtime with the 3.3B model)
    model.resize_token_embeddings(len(tok), mean_resizing=False)
    emb = model.get_input_embeddings().weight
    with torch.no_grad():
        for t in new:
            emb[tok.convert_tokens_to_ids(t)] = emb[tok.convert_tokens_to_ids(NEW[t])]


def load_base(model_id: str = DEFAULT_MODEL, adapter: str | None = None, dtype=None):
    """Load NLLB (fp16 on GPU, fp32 on the CPU unless `dtype` says otherwise, OOM-safe), add the
    missing language tokens, and optionally merge a trained LoRA adapter."""
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    _free()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else (dtype or torch.float32)
    # an adapter saved with its tokenizer keeps the language tokens it was trained with, in
    # its order, even after NEW has changed (the first joint run has 14 of the 19 tokens)
    own = adapter and os.path.exists(os.path.join(adapter, "tokenizer_config.json"))
    tok = AutoTokenizer.from_pretrained(adapter if own else model_id)
    # eager attention: with SDPA, recent torch can pick a different kernel when gradient
    # checkpointing recomputes a layer, and the non-reentrant checkpoint then fails
    # ("a different number of tensors was saved"); eager computes the same in one way
    model = AutoModelForSeq2SeqLM.from_pretrained(model_id, torch_dtype=dtype, low_cpu_mem_usage=True,
                                                  attn_implementation="eager")
    if own:
        model.resize_token_embeddings(len(tok))  # the trained rows come with the adapter
    else:
        add_languages(model, tok)
    if adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter).merge_and_unload()
    return model.to(device).eval(), tok


ATTN = ("q_proj", "k_proj", "v_proj", "out_proj")
ATTN_FFN = ATTN + ("fc1", "fc2")


def attach_lora(model, r: int = 32, alpha: int = 64, dropout: float = 0.05,
                targets=ATTN, adapter: str | None = None, tok=None, native=()):
    """Wrap with a LoRA adapter (on the attention projections by default; ATTN_FFN adds the
    feed-forward layers), or reopen a saved `adapter` for further training. The adapter
    parameters are kept in fp32. With `tok`, the embeddings of the language tokens added by
    add_languages are trained too: frozen, each would stay equal to its seed language. `native` adds
    language tokens NLLB-200 already has (e.g. scn_Latn): in the joint run of December 2026 the new
    Corsican token, trained, came close to the frozen Sicilian one, and Sicilian output drifted into
    Corsican for 45% of the FLORES sentences."""
    from peft import LoraConfig, PeftModel, get_peft_model
    if adapter:
        ft = PeftModel.from_pretrained(model, adapter, is_trainable=True)
    else:
        ft = get_peft_model(model, LoraConfig(
            r=r, lora_alpha=alpha, lora_dropout=dropout, bias="none",
            target_modules=list(targets), task_type="SEQ_2_SEQ_LM",
            trainable_token_indices=tok.convert_tokens_to_ids(list(NEW) + list(native)) if tok else None))
    for p in ft.parameters():
        if p.requires_grad:
            p.data = p.data.float()
    ft.config.use_cache = False
    ft.enable_input_require_grads()
    ft.print_trainable_parameters()
    return ft


def build_dataset(tok, directions, max_len: int = 256, seed: int = 13):
    """directions: list of (src_lines, tgt_lines, src_code, tgt_code). Concatenated+shuffled.
    A pair whose source or target is longer than max_len tokens is dropped, not truncated: truncating
    the two sides separately leaves two halves that do not correspond."""
    from datasets import Dataset, concatenate_datasets
    parts, dropped = [], 0
    for src, tgt, sc, tc in directions:
        tok.src_lang, tok.tgt_lang = LANG[sc], LANG[tc]
        d = Dataset.from_dict({"src": src, "tgt": tgt}).map(
            lambda b: tok(b["src"], text_target=b["tgt"]), batched=True, remove_columns=["src", "tgt"])
        n = len(d)
        d = d.filter(lambda x: len(x["input_ids"]) <= max_len and len(x["labels"]) <= max_len)
        dropped += n - len(d)
        parts.append(d)
    if dropped:
        print(f"{dropped} pairs longer than {max_len} tokens dropped")
    return concatenate_datasets(parts).shuffle(seed=seed)


def finetune(ft, tok, dataset, out_dir: str, epochs: int = 2, lr: float = 2e-4,
             batch_size: int = 4, grad_accum: int = 4, save: str = "no", save_steps: int = 2000,
             max_steps: int = -1, seed: int = 42, keep: int = 2, dev=None, bf16: bool = False,
             stop_after: float | None = None):
    """LoRA fine-tune (fp16 on GPU, with `bf16` bf16 autocast on the CPU; gradient checkpointing). Saves the
    adapter to out_dir.

    save="steps" writes a checkpoint every `save_steps` steps (the last `keep` are kept) and
    save="epoch" one per epoch (all kept, for choosing the epoch on validation); in both
    cases a run cut short (e.g. a Colab disconnection) resumes from its last checkpoint.
    With a `dev` dataset its loss is computed at every checkpoint, and the adapter saved is
    that of the checkpoint with the lowest loss (kept besides the last `keep`).
    With `stop_after` (seconds), training stops at the first step past that time, saves a checkpoint and returns
    None without saving the adapter, so that a session with a time limit (Kaggle) ends cleanly and the next one
    resumes; the schedule of the learning rate stays that of the whole run."""
    import time
    from transformers import DataCollatorForSeq2Seq, Seq2SeqTrainer, Seq2SeqTrainingArguments, TrainerCallback
    from transformers.trainer_utils import get_last_checkpoint
    _free()
    import accelerate, transformers
    print(f"torch {torch.__version__}, transformers {transformers.__version__}, accelerate {accelerate.__version__}")
    trainer_dir = f"{out_dir}-trainer"
    # transformers 5 replaced group_by_length=True with train_sampling_strategy="group_by_length"
    fields = Seq2SeqTrainingArguments.__dataclass_fields__
    group = ({"train_sampling_strategy": "group_by_length"} if "train_sampling_strategy" in fields
             else {"group_by_length": True})
    args = Seq2SeqTrainingArguments(
        output_dir=trainer_dir, num_train_epochs=epochs, max_steps=max_steps,
        per_device_train_batch_size=batch_size, gradient_accumulation_steps=grad_accum,
        gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
        learning_rate=lr, seed=seed, fp16=torch.cuda.is_available(),
        bf16=bf16 and not torch.cuda.is_available(), use_cpu=not torch.cuda.is_available(), logging_steps=100,
        **group,   # batches of similar lengths: far less padding, more steps per hour
        save_strategy=save, save_steps=save_steps,
        save_total_limit=keep if save == "steps" else None, report_to=[],
        **(dict(eval_strategy=save, eval_steps=save_steps, per_device_eval_batch_size=batch_size,
                load_best_model_at_end=True, metric_for_best_model="eval_loss", greater_is_better=False)
           if dev is not None else {}))
    last = get_last_checkpoint(trainer_dir) if save != "no" and os.path.isdir(trainer_dir) else None
    t0, stopped = time.time(), []

    class Deadline(TrainerCallback):
        def on_step_end(self, args, state, control, **kw):
            if stop_after and time.time() - t0 > stop_after and state.global_step < state.max_steps:
                control.should_save = control.should_training_stop = True
                stopped.append(state.global_step)

    trainer = Seq2SeqTrainer(model=ft, args=args, train_dataset=dataset, eval_dataset=dev,
                             data_collator=DataCollatorForSeq2Seq(tok, model=ft), callbacks=[Deadline()])
    trainer.train(resume_from_checkpoint=last)
    if stopped:
        print(f"time limit: stopped at step {stopped[0]} of {trainer.state.max_steps}, checkpoint saved")
        return None
    if dev is not None:
        print(f"best checkpoint on dev: {trainer.state.best_model_checkpoint} (loss {trainer.state.best_metric:.4f})")
    ft.save_pretrained(out_dir)
    tok.save_pretrained(out_dir)
    ft.eval()
    ft.config.use_cache = True
    return ft


@torch.no_grad()
def translate(model, tok, texts, src: str, tgt: str, bs: int = 8, max_len: int = 256, beams: int = 5):
    tok.src_lang = LANG[src]
    tgt_id = tok.convert_tokens_to_ids(LANG[tgt])
    device = next(model.parameters()).device
    texts = [clean(t) for t in texts]
    out = []
    for i in range(0, len(texts), bs):
        enc = tok(texts[i:i+bs], return_tensors="pt", padding=True, truncation=True,
                  max_length=max_len).to(device)
        gen = model.generate(**enc, forced_bos_token_id=tgt_id, num_beams=beams,
                             max_new_tokens=min(2 * max_len, 2 * enc["input_ids"].shape[1] + 10))
        out += tok.batch_decode(gen, skip_special_tokens=True)
    _free()
    return out



def load_ct2(path: str, inter: int = 1, intra: int = 0, device: str = "cpu"):
    """The CTranslate2 export of serve/export.py with int8 weights, on the CPU as the server runs it (or on the
    GPU with device="cuda", the same int8 weights): inter replicas of the model translate batches in parallel,
    intra threads each."""
    import ctranslate2
    from transformers import AutoTokenizer
    return (ctranslate2.Translator(path, device=device, compute_type="int8", inter_threads=inter, intra_threads=intra),
            AutoTokenizer.from_pretrained(path))


def translate_ct2(translator, tok, texts, src: str, tgt: str, bs: int = 8, max_len: int = 256, beams: int = 5):
    """translate() with a CTranslate2 model: the same truncation, beam and length limit, on batches of
    sentences of similar length, all queued at once so that the replicas share them."""
    tok.src_lang = LANG[src]
    toks = [tok.convert_ids_to_tokens(tok(clean(t), truncation=True, max_length=max_len)["input_ids"]) for t in texts]
    order = sorted(range(len(toks)), key=lambda i: len(toks[i]))
    jobs = []
    for i in range(0, len(order), bs):
        idx = order[i:i+bs]
        batch = [toks[j] for j in idx]
        jobs.append((idx, translator.translate_batch(batch, target_prefix=[[LANG[tgt]]] * len(batch), beam_size=beams,
                                                     max_decoding_length=min(2 * max_len, 2 * max(map(len, batch)) + 10),
                                                     asynchronous=True)))
    out = [""] * len(texts)
    for idx, res in jobs:
        for j, r in zip(idx, res):
            out[j] = tok.decode(tok.convert_tokens_to_ids(r.result().hypotheses[0][1:]), skip_special_tokens=True)
    return out

@torch.no_grad()
def logprob(model, tok, srcs, tgts, src: str, tgt: str, bs: int = 8, max_len: int = 256):
    """The log-probability of each target given its source (forced decoding), summed over its tokens: to
    compare a reference with copies of it, as in the contrastive test sets."""
    tok.src_lang, tok.tgt_lang = LANG[src], LANG[tgt]
    device = next(model.parameters()).device
    out = []
    for i in range(0, len(srcs), bs):
        enc = tok([clean(s) for s in srcs[i:i+bs]], text_target=[clean(t) for t in tgts[i:i+bs]], return_tensors="pt",
                  padding=True, truncation=True, max_length=max_len).to(device)
        labels = enc.pop("labels")
        labels[labels == tok.pad_token_id] = -100
        logits = model(**enc, labels=labels).logits.float().log_softmax(-1)
        lp = logits.gather(-1, labels.clamp(min=0).unsqueeze(-1)).squeeze(-1) * (labels != -100)
        out += lp.sum(-1).tolist()
    _free()
    return out


def logprob_ct2(translator, tok, srcs, tgts, src: str, tgt: str, bs: int = 8, max_len: int = 256):
    """logprob() with a CTranslate2 model."""
    tok.src_lang, tok.tgt_lang = LANG[src], LANG[tgt]
    s = [tok.convert_ids_to_tokens(tok(clean(x), truncation=True, max_length=max_len)["input_ids"]) for x in srcs]
    # the target as the model writes it: the language token, the sentence, then </s>, added by score_batch
    t = [[LANG[tgt]] + tok.convert_ids_to_tokens(tok(clean(y), add_special_tokens=False, truncation=True,
                                                     max_length=max_len)["input_ids"]) for y in tgts]
    return [sum(r.log_probs) for r in translator.score_batch(s, t, max_batch_size=bs)]


def translate_mbr(model, tok, texts, src: str, tgt: str, n: int = 8, bs: int = 8, max_len: int = 256):
    """Minimum Bayes risk decoding: the n best of a beam of width n are the candidates, and the one
    with the highest mean chrF against the others is kept. bs is scaled down so that the
    sequences in flight are about those of translate() with 5 beams."""
    from sacrebleu.metrics import CHRF
    chrf = CHRF()
    tok.src_lang = LANG[src]
    tgt_id = tok.convert_tokens_to_ids(LANG[tgt])
    device = next(model.parameters()).device
    bs = max(1, bs * 5 // n)
    texts = [clean(t) for t in texts]
    out = []
    for i in range(0, len(texts), bs):
        enc = tok(texts[i:i+bs], return_tensors="pt", padding=True, truncation=True,
                  max_length=max_len).to(device)
        gen = model.generate(**enc, forced_bos_token_id=tgt_id, num_beams=n, num_return_sequences=n,
                             max_new_tokens=min(2 * max_len, 2 * enc["input_ids"].shape[1] + 10))
        cand = tok.batch_decode(gen, skip_special_tokens=True)
        for j in range(0, len(cand), n):
            c = cand[j:j+n]
            out.append(max(c, key=lambda h: sum(chrf.sentence_score(h, [o]).score for o in c if o is not h)))
    _free()
    return out


def average_adapters(dirs, out_dir: str):
    """Average the parameters of the adapters in `dirs` (checkpoints of one run, same shape) and
    save the result to out_dir as an adapter, with the configuration of the first."""
    import shutil
    from safetensors.torch import load_file, save_file
    sds = [load_file(os.path.join(d, "adapter_model.safetensors")) for d in dirs]
    avg = {k: sum(sd[k].float() for sd in sds) / len(sds) for k in sds[0]}
    os.makedirs(out_dir, exist_ok=True)
    save_file({k: v.to(sds[0][k].dtype) for k, v in avg.items()}, os.path.join(out_dir, "adapter_model.safetensors"))
    shutil.copy(os.path.join(dirs[0], "adapter_config.json"), out_dir)
    return out_dir


def chrfpp(hyp, ref):
    """Return chrF++ (word order 2) with sacreBLEU, the metric of the FLORES+ papers."""
    from sacrebleu.metrics import CHRF
    return round(CHRF(word_order=2).corpus_score(hyp, [ref]).score, 2)


def score(hyp, ref):
    """Return (BLEU, chrF) with sacreBLEU (tok:13a)."""
    from sacrebleu.metrics import BLEU, CHRF
    return (round(BLEU().corpus_score(hyp, [ref]).score, 2),
            round(CHRF().corpus_score(hyp, [ref]).score, 2))

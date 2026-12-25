"""Hints from the dictionaries of the site, appended to the source sentence so that the model learns to read
them (proposals A and B of the report "Conoscenza lessicale nel training"): for up to 3 words of the
source, all the senses that the dictionary gives them, in random order during training, and for a saying
recognised in the source its Italian equivalent. The model is trained to choose the sense that fits the
context, or none, from the likelihood of the target alone; half of the training sentences get no hints, so
that the model translates as well without them.

    sentence || word1 = sense1 / sense2 ; word2 = sense1 || saying = equivalent

The separators are characters that the NLLB-200 vocabulary already has, so that no token is added and the
export to CTranslate2 does not change. The tables are compiled once from the dict/ folder of the site and
the training corpus, and read in the same way by training, scoring and the server:

    python -m vernacvla.hints compile <site>/dict --corpus corpus --thesaurus th_it_IT_v2.dat --out hints

writes <out>/fwd/<lang>.json (a word of the variety: its senses, each a list of glosses, in Italian and
English), <out>/rev/<lang>.json (an Italian or English word: the forms of the variety that translate it,
grouped by spelling), <out>/sayings/<lang>.json (sayings with their Italian equivalent) and
<out>/common.json (the commonest words of each language in the corpus, which get no hints, and the
counts of the next ones, which make rare words preferred).
"""
from __future__ import annotations

import collections
import csv
import functools
import json
import random
import re
import unicodedata
from pathlib import Path

SEP, WSEP, SSEP, EQ = " || ", " ; ", " / ", " = "
MAX_WORDS, MAX_SENSES, MAX_GLOSSES = 3, 4, 2
COMMON = 500           # the commonest words of a language get no hints (as in DiPMT)
COUNTED = 5000         # words whose count is kept, to prefer rare words; the others count as 0
DROP = 0.5             # share of training sentences without hints
ATTESTED = 0.8         # share of hinted training sentences with at least one sense found in the target
SYN_MIN = 3            # two glosses given together to at least this many headwords are one sense
SAYING_MATCH = 0.75    # share of the word bigrams of a saying that must be in the sentence
PIVOTS = ("it", "en")
ARTICLE = re.compile(r"^(il|lo|la|i|gli|le|l'|un|uno|una|un'|the|a|an|to) ", re.I)
WORD = re.compile(r"\w+(?:'\w+)*")


@functools.lru_cache(maxsize=1 << 20)
def key(w: str) -> str:
    """A word up to case and accents, as the keys of dict/<lang>/<initial>.json (scripts/dictionary.py of the site)."""
    w = unicodedata.normalize("NFD", w.lower())
    return unicodedata.normalize("NFC", "".join(c for c in w if unicodedata.category(c) != "Mn")).strip(" .,;:!?'’\"")


def words(s: str):
    return WORD.findall(s.replace("’", "'"))


def similar(a: str, b: str) -> bool:
    """Two keyed words that are the same word up to inflection: equal, or (both at least 4 letters long)
    sharing all but the last letter of the shorter one (casa, case), or all but the last 2 when it is
    longer than 5 letters (dimenticare, dimenticato)."""
    if a == b:
        return True
    n = min(len(a), len(b))
    if n < 4:
        return False
    p = 0
    while p < n and a[p] == b[p]:
        p += 1
    return p >= max(3, n - 1 if n <= 5 else n - 2)


def variant(a: str, b: str) -> bool:
    """Two keyed glosses that are spellings of one word (piagnere, piangere; braciola, braciuola): at most 1
    edit apart when the shorter has 6 letters or more (pesca and pesce stay apart), at most 2 from 8 letters on."""
    n = min(len(a), len(b))
    k = 2 if n >= 8 else 1 if n >= 6 else 0
    if not k or abs(len(a) - len(b)) > k:
        return a == b
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        if min(cur) > k:
            return False
        prev = cur
    return prev[-1] <= k


def found(gloss: str, target_keys) -> bool:
    """Whether a gloss (one or more words) appears in a target sentence, given as its keyed words, up to
    inflection: every word of the gloss of at least 3 letters has a similar word in the target."""
    ws = [key(w) for w in words(gloss)]
    ws = [w for w in ws if len(w) >= 3] or ws
    return bool(ws) and all(any(similar(w, t) for t in target_keys) for w in ws)


def glosses(raw: str):
    """The glosses of a dictionary entry: without parentheses and leading article, split at ';' into
    separate glosses and at ',' into synonyms, which are returned together as one group."""
    raw = re.sub(r"\([^)]*\)|\[[^]]*\]", " ", raw)
    out = []
    for part in raw.split(";"):
        syn = [ARTICLE.sub("", s.strip().lower()).strip(" .!?:\"'") for s in part.split(",")]
        syn = [s for s in syn if s and len(s.split()) <= 4]
        if syn:
            out.append(syn)
    return out


class _Union:
    def __init__(self, items):
        self.p = {x: x for x in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def join(self, a, b):
        self.p[self.find(a)] = self.find(b)

    def groups(self, order):
        g = collections.OrderedDict()
        for x in order:
            g.setdefault(self.find(x), []).append(x)
        return list(g.values())


def thesaurus(path):
    """The synonyms of the Italian thesaurus of LibreOffice (th_it_IT_v2.dat, MyThes format, GPL 3):
    a word and the synonyms of all its meanings."""
    syn = collections.defaultdict(set)
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[1:]
    head = None
    for line in lines:
        parts = line.split("|")
        if not line.startswith("("):
            head = key(parts[0])
        elif head:
            syn[head].update(key(w) for w in parts[1:])
    return syn


def senses(groups, synonyms, thes=None):
    """Group the glosses of one word into senses: glosses written together (a, b), glosses that are the
    same word up to inflection or spelling, glosses that the dictionaries give together often, and glosses that the
    thesaurus gives as synonyms are one sense. The order is that of the dictionary, the first gloss of each
    sense first."""
    thes = thes or {}
    order = list(dict.fromkeys(g for grp in groups for g in grp))
    u = _Union(order)
    for grp in groups:
        for g in grp[1:]:
            u.join(grp[0], g)
    for a, b in ((a, b) for i, a in enumerate(order) for b in order[i + 1:]):
        ka, kb = [key(w) for w in words(a)], [key(w) for w in words(b)]
        if (any(similar(x, y) for x in ka for y in kb if len(x) >= 4 and len(y) >= 4) or variant(key(a), key(b))
                or synonyms.get(tuple(sorted((key(a), key(b)))), 0) >= SYN_MIN
                or key(b) in thes.get(key(a), ()) or key(a) in thes.get(key(b), ())):
            u.join(a, b)
    return u.groups(order)


def _dict_langs(dict_dir: Path):
    return sorted(p.name for p in dict_dir.iterdir() if p.is_dir())


def _dict(dict_dir: Path, l: str):
    """The dictionary of variety l, which the site splits by the initial of the word (dict/<l>/<initial>.json)."""
    d = {}
    for f in sorted((dict_dir / l).glob("*.json")):
        d.update(json.loads(f.read_text(encoding="utf-8")))
    return d


def compile_tables(dict_dir: Path, out: Path, corpus: Path | None = None, thes: Path | None = None):
    """Write the tables of the hints (see the module docstring); with thes, the Italian senses are grouped
    with the synonyms of the thesaurus too."""
    dict_dir, out = Path(dict_dir), Path(out)
    th = thesaurus(thes) if thes else None
    langs = _dict_langs(dict_dir)
    dicts = {l: _dict(dict_dir, l) for l in langs}
    # glosses given to the same headword, counted over all dictionaries: frequent pairs are synonyms
    pairs = collections.Counter()
    for l, d in dicts.items():
        for entries in d.values():
            for p in PIVOTS:
                ks = sorted({key(g) for e in entries if e[2] == p for grp in glosses(e[1]) for g in grp})
                pairs.update((a, b) for i, a in enumerate(ks) for b in ks[i + 1:])
    synonyms = {k: n for k, n in pairs.items() if n >= SYN_MIN}
    for sub in ("fwd", "rev", "sayings"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    for l, d in dicts.items():
        fwd, rev = {}, collections.defaultdict(lambda: {p: [] for p in PIVOTS})
        merged = collections.defaultdict(list)
        for w, entries in d.items():
            merged[key(w)] += entries
        for w, entries in merged.items():
            if " " in w or not w:
                continue
            row = {}
            for p in PIVOTS:
                groups = [grp for e in entries if e[2] == p for grp in glosses(e[1])]
                if groups:
                    row[p] = [s[:MAX_GLOSSES + 2] for s in senses(groups, synonyms, th if p == "it" else None)]
                    for e in entries:
                        for grp in glosses(e[1]) if e[2] == p else ():
                            for g in grp:
                                if " " not in g:
                                    rev[key(g)][p].append(e[0])
            if row:
                fwd[w] = row
        # the forms of the variety for an Italian or English word, graphic variants (same key up to
        # inflection) as one candidate
        revc = {}
        for g, by in rev.items():
            r = {}
            for p, forms in by.items():
                # a headword written with a capital by its source is written lowercase, as in a sentence
                forms = [f.strip() for f in forms if f.strip() and len(f.split()) <= 3]
                forms = list(dict.fromkeys(f[:1].lower() + f[1:] if f[1:] == f[1:].lower() else f for f in forms))
                if forms:
                    u = _Union(forms)
                    for i, a in enumerate(forms):
                        for b in forms[i + 1:]:
                            if similar(key(a), key(b)):
                                u.join(a, b)
                    r[p] = [grp[:MAX_GLOSSES] for grp in u.groups(forms)]
            if r:
                revc[g] = r
        (out / "fwd" / f"{l}.json").write_text(json.dumps(fwd, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (out / "rev" / f"{l}.json").write_text(json.dumps(revc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        idioms = dict_dir / f"{l}.idioms.json"
        say = []
        if idioms.exists():
            for s, lit, _, _, eq in json.loads(idioms.read_text(encoding="utf-8")):
                if eq.strip() and len(words(s)) >= 3:
                    say.append([s.strip(), lit.strip(), eq.strip()])
        (out / "sayings" / f"{l}.json").write_text(json.dumps(say, ensure_ascii=False, indent=0), encoding="utf-8")
    common = {}
    if corpus:
        counts = collections.defaultdict(collections.Counter)
        for f in sorted(Path(corpus).glob("*/train.tsv")):
            l = f.parent.name
            with open(f, encoding="utf-8") as fh:
                for r in csv.DictReader(fh, delimiter="\t"):
                    counts[l].update(key(w) for w in words(r.get(l) or ""))
                    counts[r["pivot"]].update(key(w) for w in words(r.get("ref") or ""))
        for l, c in counts.items():
            top = c.most_common(COUNTED)
            common[l] = {"common": [w for w, _ in top[:COMMON]], "counts": dict(top[COMMON:])}
    (out / "common.json").write_text(json.dumps(common, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return langs


def _bigrams(s):
    """The word bigrams of a text up to spelling (case, accents, double letters), to recognise a saying."""
    ws = [re.sub(r"(.)\1+", r"\1", key(w)) for w in words(s)]
    return {f"{a} {b}" for a, b in zip(ws, ws[1:])}


def _contains(text, part):
    g = _bigrams(part)
    return bool(g) and len(g & _bigrams(text)) / len(g) >= SAYING_MATCH


class Sayings:
    """A set of sayings, to tell whether a text contains one of them (SAYING_MATCH of its word bigrams)."""

    def __init__(self, sayings):
        self.grams, self.index = [], collections.defaultdict(list)
        for s in sayings:
            g = _bigrams(s)
            for x in g:
                self.index[x].append(len(self.grams))
            self.grams.append(g)

    def __contains__(self, text):
        hits = collections.Counter(i for x in _bigrams(text) for i in self.index.get(x, ()))
        return any(n / len(self.grams[i]) >= SAYING_MATCH for i, n in hits.items())


class Hints:
    """The tables of compile_tables, read lazily per language, and the hints of a sentence."""

    def __init__(self, folder, words_on=True, sayings_on=True):
        self.dir = Path(folder)
        self.words_on, self.sayings_on = words_on, sayings_on
        common = json.loads((self.dir / "common.json").read_text(encoding="utf-8")) if (self.dir / "common.json").exists() else {}
        self.common = {l: set(v["common"]) for l, v in common.items()}
        self.counts = {l: v["counts"] for l, v in common.items()}
        self._fwd, self._rev, self._say = {}, {}, {}

    def _load(self, cache, sub, l):
        if l not in cache:
            f = self.dir / sub / f"{l}.json"
            cache[l] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
        return cache[l]

    def fwd(self, l):
        return self._load(self._fwd, "fwd", l)

    def rev(self, l):
        return self._load(self._rev, "rev", l)

    def sayings(self, l):
        """The sayings of a variety, with an index of their word bigrams for recognition."""
        if l not in self._say:
            rows = self._load({}, "sayings", l) or []
            index = collections.defaultdict(list)
            grams = []
            # a text of 3 words at least (2 bigrams), so that one common bigram does not make a saying
            for i, r in enumerate(rows):
                g = _bigrams(r[0])
                grams.append(g)
                for x in g if len(g) >= 2 else ():
                    index[x].append(i)
            # Italian equivalents too, to recognise them in an Italian source (towards the variety)
            eq_index, eq_grams = collections.defaultdict(list), []
            for i, r in enumerate(rows):
                g = _bigrams(r[2])
                eq_grams.append(g)
                for x in g if len(g) >= 2 else ():
                    eq_index[x].append(i)
            self._say[l] = (rows, (index, grams), (eq_index, eq_grams))
        return self._say[l]

    # -- candidates -------------------------------------------------------------------------------------------
    def candidates(self, src: str, s: str, t: str):
        """The words of the source that the dictionaries know, each with its candidate senses in the
        language of the target: [(word as written, [sense, ...])], a sense being a list of glosses (or of
        forms of the target variety)."""
        if not self.words_on or s == t or (s in PIVOTS and t in PIVOTS):
            return []
        common = self.common.get(s, set())
        out, seen = [], set()
        for w in words(src):
            k = key(w)
            if not k or k in seen or k in common or k.isdigit() or len(k) < 3:
                continue
            seen.add(k)
            sens = self._senses(k, s, t)
            if sens:
                out.append((w, sens))
        return out

    def _senses(self, k, s, t):
        if s not in PIVOTS:                            # from a variety: its dictionary
            fw = self.fwd(s)
            row = fw.get(k) if fw else None
            if not row:
                return []
            if t in PIVOTS:
                return row.get(t) or row.get("it") or []
            rv = self.rev(t)                           # into another variety, through the Italian sense
            if not rv or "it" not in row:
                return []
            out = []
            for sense in row["it"]:
                forms = list(dict.fromkeys(f for g in sense if " " not in g for grp in rv.get(key(g), {}).get("it", [])
                                           for f in grp))
                if forms:
                    out.append(forms[:MAX_GLOSSES])
            return out
        rv = self.rev(t)                               # from Italian or English into a variety
        if not rv:
            return []
        return rv.get(k, {}).get(s, [])

    def saying(self, src: str, s: str, t: str):
        """The saying recognised in the source, as (saying, hint): from a variety into Italian or English the
        Italian equivalent; from Italian into a variety the saying of the variety."""
        if not self.sayings_on:
            return None
        if s not in PIVOTS and t in PIVOTS:
            rows, (index, grams), _ = self.sayings(s)
            col, out = 0, 2
        elif s == "it" and t not in PIVOTS:
            rows, _, (index, grams) = self.sayings(t)
            col, out = 2, 0
        else:
            return None
        g = _bigrams(src)
        hits = collections.Counter(i for x in g for i in index.get(x, ()))
        best = max(((n / len(grams[i]), -i) for i, n in hits.items() if grams[i]), default=None)
        if best and best[0] >= SAYING_MATCH:
            r = rows[-best[1]]
            return r[col], r[out]
        return None

    # -- the suffix -----------------------------------------------------------------------------------------
    def _rarity(self, w, s):
        return self.counts.get(s, {}).get(key(w), 0)

    @staticmethod
    def render(chosen, saying=None):
        """The suffix: chosen is [(word, [sense, ...])], a sense a list of glosses written with ', '."""
        parts = []
        if chosen:
            parts.append(WSEP.join(f"{w}{EQ}" + SSEP.join(", ".join(g[:MAX_GLOSSES]) for g in sens) for w, sens in chosen))
        if saying:
            parts.append(f"{saying[0]}{EQ}{saying[1]}")
        return "".join(SEP + p for p in parts)

    def suffix(self, src: str, s: str, t: str) -> str:
        """The hints of a sentence for translation: the 3 words with the most senses, rarest first among equals,
        each with its first 4 senses in the order of the dictionary, and the saying recognised."""
        cands = self.candidates(src, s, t)
        cands.sort(key=lambda c: (-len(c[1]), self._rarity(c[0], s)))
        chosen = [(w, sens[:MAX_SENSES]) for w, sens in cands[:MAX_WORDS]]
        chosen.sort(key=lambda c: src.find(c[0]))
        return self.render(chosen, self.saying(src, s, t))

    def train_suffix(self, src: str, tgt: str, s: str, t: str, rng: random.Random, stats=None, keep=False) -> str:
        """The hints of a training pair: none for DROP of the sentences (unless keep); else 1 to 3 words drawn
        with weights that prefer many senses and rare words, for ATTESTED of the sentences at least one of them
        with a sense found in the target, each with all its senses (at most 4, the attested one kept) in random
        order. A saying is hinted only when the target has its hint (a pair of a saying with its equivalent),
        so that the pairs with the literal translation teach no contradiction."""
        stats = stats if stats is not None else collections.Counter()
        stats["pairs"] += 1
        if not keep and rng.random() < DROP:
            return ""
        cands = self.candidates(src, s, t)
        say = self.saying(src, s, t)
        if say and not _contains(tgt, say[1]):
            say = None
        if not cands and not say:
            return ""
        tk = [key(w) for w in words(tgt)]
        att = [any(any(found(g, tk) for g in sense) for sense in sens) for _, sens in cands]
        chosen = []
        if cands and rng.random() < ATTESTED:
            yes = [i for i in range(len(cands)) if att[i]]
            if not yes and not say:
                return ""
            if yes:
                chosen.append(self._draw(yes, cands, s, rng))
        n = rng.randint(1, MAX_WORDS)
        while len(chosen) < min(n, len(cands)):
            chosen.append(self._draw([i for i in range(len(cands)) if i not in chosen], cands, s, rng))
        picked = []
        for i in sorted(chosen, key=lambda i: src.find(cands[i][0])):
            w, sens = cands[i]
            sens = list(sens)
            if len(sens) > MAX_SENSES:
                hit = [j for j, sense in enumerate(sens) if any(found(g, tk) for g in sense)][:1]
                sens = [sens[j] for j in hit + rng.sample([j for j in range(len(sens)) if j not in hit], MAX_SENSES - len(hit))]
            rng.shuffle(sens)
            picked.append((w, sens))
        stats["hinted"] += 1
        stats["words"] += len(picked)
        stats["attested"] += any(att[i] for i in chosen)
        stats["sayings"] += bool(say)
        return self.render(picked, say)

    def _draw(self, idx, cands, s, rng):
        weights = [len(cands[i][1]) / (1 + self._rarity(cands[i][0], s)) ** 0.5 for i in idx]
        return rng.choices(idx, weights)[0]


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("compile")
    c.add_argument("dict", type=Path)
    c.add_argument("--corpus", type=Path)
    c.add_argument("--out", type=Path, default=Path("hints"))
    c.add_argument("--thesaurus", type=Path, help="th_it_IT_v2.dat of LibreOffice, to group Italian synonyms")
    sh = sub.add_parser("show", help="the hints of a sentence")
    sh.add_argument("tables", type=Path)
    sh.add_argument("src")
    sh.add_argument("tgt")
    sh.add_argument("text")
    a = ap.parse_args()
    if a.cmd == "compile":
        print("compiled:", " ".join(compile_tables(a.dict, a.out, a.corpus, a.thesaurus)))
    else:
        print(a.text + Hints(a.tables).suffix(a.text, a.src, a.tgt))


if __name__ == "__main__":
    main()

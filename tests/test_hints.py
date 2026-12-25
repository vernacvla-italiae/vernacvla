"""Unit tests of vernacvla/hints.py, on a small dictionary written for them.

    python -m unittest discover tests
"""
import collections
import json
import random
import tempfile
import unittest
from pathlib import Path

from vernacvla import hints as H

# a toy Neapolitan dictionary in the format of dict/<lang>/<initial>.json of the site: [headword, gloss, pivot, source]
NAP = {
    "sensa": [["sensa", "ascensione", "it", 1], ["sensa", "senza", "it", 2], ["sensa", "ascenso", "it", 3]],
    "scurda": [["scurda", "dimenticare, scordare", "it", 1], ["scurdato", "scordato, dimenticato", "it", 2]],
    "casa": [["casa", "casa", "it", 1], ["casa", "house", "en", 1]],
    "ccà": [["ccà", "qui", "it", 1], ["ccà", "qua", "it", 2]],
    "banca": [["banca", "banca", "it", 1], ["banca", "panchina", "it", 2], ["banca", "riva", "it", 3],
              ["banca", "sponda", "it", 4], ["banca", "bancone", "it", 5], ["banca", "argine", "it", 6]],
    "e": [["e", "e", "it", 1], ["e", "ed", "it", 2]],
}
# glosses given together often enough elsewhere to count as synonyms (qui, qua)
SCN = {f"x{i}": [[f"x{i}", "qui", "it", 9], [f"x{i}", "qua", "it", 9]] for i in range(H.SYN_MIN)}
SAYINGS = [["'A buscia esce 'ncopp' 'o naso", "La bugia esce sul naso", "", "Proverbi napoletani",
            "le bugie hanno le gambe corte"]]


class Tables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name) / "dict"
        d.mkdir()
        for l, t in (("nap", NAP), ("scn", SCN)):
            (d / l).mkdir()
            (d / l / "a.json").write_text(json.dumps(t))
        (d / "nap.idioms.json").write_text(json.dumps(SAYINGS))
        (d / "sources.json").write_text(json.dumps({}))
        (d / "idioms-sources.json").write_text(json.dumps({}))
        corpus = Path(cls.tmp.name) / "corpus" / "nap"
        corpus.mkdir(parents=True)
        with open(corpus / "train.tsv", "w") as f:
            f.write("nap\tpivot\tref\tsource\tlicense\n")
            f.write("e e e e casa\tit\te e e casa\tx\ty\n")
        cls.out = Path(cls.tmp.name) / "hints"
        H.compile_tables(d, cls.out, Path(cls.tmp.name) / "corpus")
        cls.h = H.Hints(cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_normalisation(self):
        self.assertEqual(H.key("Ccà"), "cca")
        self.assertEqual(H.key("'Sènsa,"), "sensa")
        self.assertTrue(H.similar("dimenticare", "dimenticato"))
        self.assertTrue(H.similar("casa", "case"))
        self.assertFalse(H.similar("senza", "sensa"))
        self.assertFalse(H.similar("qui", "qua"))
        self.assertTrue(H.variant("piagnere", "piangere"))
        self.assertTrue(H.variant("braciola", "braciuola"))
        self.assertFalse(H.variant("pipistrello", "scorpione"))
        self.assertFalse(H.variant("pesca", "pesce"))

    def test_senses(self):
        fwd = json.loads((self.out / "fwd" / "nap.json").read_text())
        # ascensione and ascenso are one sense, senza another
        self.assertEqual(len(fwd["sensa"]["it"]), 2)
        # glosses written together, and the same word inflected, are one sense
        self.assertEqual(len(fwd["scurda"]["it"]), 1)
        # qui and qua are given together by 3 headwords: synonyms
        self.assertEqual(len(fwd["cca"]["it"]), 1)
        self.assertEqual(len(fwd["banca"]["it"]), 5)   # bancone is banca up to its ending

    def test_reverse(self):
        rev = json.loads((self.out / "rev" / "nap.json").read_text())
        self.assertEqual(rev["senza"]["it"], [["sensa"]])
        self.assertIn(["casa"], rev["house"]["en"])

    def test_frequency_filter(self):
        common = json.loads((self.out / "common.json").read_text())
        self.assertIn("e", common["nap"]["common"])
        self.assertEqual([w for w, _ in self.h.candidates("e sensa", "nap", "it")], ["sensa"])

    def test_suffix_format(self):
        s = self.h.suffix("Vaco sensa 'o cappiello", "nap", "it")
        self.assertEqual(s, " || sensa = ascensione, ascenso / senza")
        self.assertEqual(self.h.suffix("Niente da fare", "it", "en"), "")
        self.assertEqual(self.h.suffix("Vado senza cappello", "it", "nap"), " || senza = sensa")

    def test_at_most_three_words_and_four_senses(self):
        src = "sensa scurda banca ccà casa"
        s = self.h.suffix(src, "nap", "it")
        body = s.split(H.SEP)[1]
        ws = body.split(H.WSEP)
        self.assertEqual(len(ws), H.MAX_WORDS)
        for w in ws:
            self.assertLessEqual(len(w.split(H.EQ)[1].split(H.SSEP)), H.MAX_SENSES)
        self.assertTrue(body.startswith("sensa") or body.startswith("banca"))

    def test_train_dropout_and_attested(self):
        rng, stats = random.Random(0), collections.Counter()
        out = [self.h.train_suffix("Vaco sensa 'o cappiello", "Vado senza il cappello", "nap", "it", rng, stats)
               for _ in range(2000)]
        empty = sum(not o for o in out) / len(out)
        self.assertAlmostEqual(empty, H.DROP, delta=0.05)
        # every hint carries both senses, in both orders
        hinted = [o for o in out if o]
        self.assertTrue(all("ascensione, ascenso" in o and "senza" in o for o in hinted))
        self.assertTrue(any(o.endswith("senza") for o in hinted) and any(o.endswith("ascenso") for o in hinted))
        self.assertEqual(stats["attested"], stats["hinted"])

    def test_attested_sense_kept_when_more_than_four(self):
        rng = random.Random(1)
        for _ in range(200):
            o = self.h.train_suffix("Assettate ncopp'a banca", "Siediti sulla panchina", "nap", "it", rng)
            if o:
                self.assertIn("panchina", o)
                self.assertEqual(len(o.split(H.EQ)[1].split(H.SSEP)), H.MAX_SENSES)

    def test_unattested_hints_too(self):
        # a sentence whose target has none of the senses gets hints only in the share 1 - ATTESTED
        rng, n = random.Random(2), 4000
        got = sum(bool(self.h.train_suffix("Vaco sensa 'o cappiello", "Parto domani", "nap", "it", rng)) for _ in range(n))
        self.assertAlmostEqual(got / n, (1 - H.DROP) * (1 - H.ATTESTED), delta=0.03)

    def test_saying(self):
        s = self.h.suffix("'A buscia esce 'ncopp' 'o naso, dice mammà.", "nap", "it")
        self.assertTrue(s.endswith(" || 'A buscia esce 'ncopp' 'o naso = le bugie hanno le gambe corte"), s)
        s = self.h.suffix("Le bugie hanno le gambe corte.", "it", "nap")
        self.assertTrue(s.endswith(" = 'A buscia esce 'ncopp' 'o naso"), s)
        self.assertEqual(H.Hints(self.out, sayings_on=False).suffix("'A buscia esce 'ncopp' 'o naso", "nap", "it"), "")

    def test_saying_in_training_only_with_its_equivalent(self):
        # the pair with the equivalent gets the hint, the pair with the literal translation does not
        rng, src = random.Random(3), "'A buscia esce 'ncopp' 'o naso"
        eq = [self.h.train_suffix(src, "Le bugie hanno le gambe corte", "nap", "it", rng, keep=True) for _ in range(20)]
        lit = [self.h.train_suffix(src, "La bugia esce sul naso", "nap", "it", rng, keep=True) for _ in range(20)]
        self.assertTrue(all(o.endswith("= le bugie hanno le gambe corte") for o in eq))
        self.assertFalse(any("gambe corte" in o for o in lit))

    def test_through_italian(self):
        # Neapolitan into Sicilian: the Italian senses of the word, given as Sicilian forms (none here)
        self.assertEqual(self.h.candidates("sensa", "nap", "scn"), [])


class Tokenizer(unittest.TestCase):
    """The separators are read by the NLLB-200 tokenizer without unknown tokens (skipped without the model)."""

    def test_no_unknown_tokens(self):
        try:
            from transformers import AutoTokenizer
            tok = AutoTokenizer.from_pretrained("facebook/nllb-200-distilled-600M", local_files_only=True)
        except Exception as e:   # noqa: BLE001
            self.skipTest(f"no tokenizer: {e}")
        s = "Vaco sensa 'o cappiello" + " || sensa = ascensione, ascenso / senza ; ccà = qui || detto = equivalente"
        ids = tok(s)["input_ids"]
        self.assertNotIn(tok.unk_token_id, ids)
        self.assertEqual(tok.decode(ids, skip_special_tokens=True), s)


if __name__ == "__main__":
    unittest.main()

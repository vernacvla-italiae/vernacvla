"""Unit tests of the held-out sets of build.py: the pivot sentences held out by any variety, and --frozen.

    python -m pytest tests
"""
import contextlib
import csv
import io
import sys
import tempfile
import unittest
from pathlib import Path

import build
from vernacvla.sources import Pair

def tsv(path, lang, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow([lang, "pivot", "ref", "source", "license"])
        w.writerows([x, pv, r, "s", "l"] for x, pv, r in rows)


def read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


class HeldPivots(unittest.TestCase):
    """A pivot sentence in the validation or test set of one variety is the pivot of no training pair of another."""

    def test_any_variety(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d)
            tsv(c / "sal" / "test.tsv", "sal", [("Addu vai?", "it", "Dove vai?")])
            tsv(c / "sal" / "valid.tsv", "sal", [])
            tsv(c / "nap" / "test.tsv", "nap", [])
            tsv(c / "nap" / "valid.tsv", "nap", [("Che ora è?", "en", "What time is it?")])
            tsv(c / "cal" / "train.tsv", "cal", [("Dunni vai?", "it", "dove vai"),          # case, punctuation
                                                 ("Chi ura è?", "en", "What time is it!"),
                                                 ("Dunni vai ora?", "it", "Dove vai ora?"),  # another sentence
                                                 ("Bonasira", "it", "Buonasera")])
            held = build.held_pivots(c, ["Buonasera."])
            self.assertEqual(held, {"dove vai", "what time is it", "buonasera"})
            train, dropped = build.drop_held({"cal": read(c / "cal" / "train.tsv")}, held)
            self.assertEqual([r["ref"] for r in train["cal"]], ["Dove vai ora?"])
            self.assertEqual(dropped, {"cal": 3})

    def test_nothing_held(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(build.held_pivots(Path(d)), set())
            rows = {"cal": [{"ref": "Dove vai?"}]}
            self.assertEqual(build.drop_held(rows, set()), (rows, {}))


def pairs(n, extra=()):
    """n clean pairs of a toy variety, each with its own Italian sentence, plus extra (text, ref, split, source)."""
    out = [Pair("xx", f"Frase numero {i} de la proa", "it", f"Frase numero {i} della prova", "a", "CC0")
           for i in range(n)]
    out += [Pair("xx", t, "it", r, src, "CC0", split=sp) for t, r, sp, src in extra]
    return out


class Frozen(unittest.TestCase):
    """build.py --frozen: the first run stores validation and test, the next ones take them as they are."""

    def run_build(self, data, out, frozen, sources):
        argv, saved = sys.argv, build.SOURCES
        sys.argv = ["build.py", "xx", "--data", str(data), "--out", str(out), "--frozen", str(frozen),
                    "--valid", "5", "--test", "10"]
        build.SOURCES = {"xx": [lambda _: sources()]}
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                build.main()
        finally:
            sys.argv, build.SOURCES = argv, saved
        return {sp: read(out / "xx" / f"{sp}.tsv") for sp in ("train", "valid", "test")}

    def test_frozen_across_corpus_changes(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "data" / "comuni" / "flores_plus").mkdir(parents=True)
            first = self.run_build(d / "data", d / "c1", d / "frozen", lambda: pairs(100))
            self.assertTrue((d / "frozen" / "xx" / "test.tsv").exists())
            self.assertEqual(len(first["test"]), 10)
            self.assertEqual(len(first["valid"]), 5)
            t0 = first["test"][0]
            # the corpus grows: a new source, a copy of a test sentence with another spelling of the variety side,
            # the same Italian sentence of a test pair with another translation, and an official test set of a
            # source added later
            more = [(t0["xx"] + "!", "Un'altra frase italiana qualunque", "train", "b"),
                    ("Una traduzione diversa del tutto", t0["ref"], "train", "b"),
                    ("Frase di un test ufficiale nuovo", "Frase di un test ufficiale nuovo it", "test", "c")]
            second = self.run_build(d / "data", d / "c2", d / "frozen", lambda: pairs(400, more))
            # the frozen sets are those of the first corpus, row by row
            self.assertEqual(second["test"], first["test"])
            self.assertEqual(second["valid"], first["valid"])
            train = second["train"]
            held = {r["xx"] for r in first["test"] + first["valid"]}
            refs = {build.norm(r["ref"]) for r in first["test"] + first["valid"]}
            self.assertFalse(held & {r["xx"] for r in train})
            self.assertFalse(refs & {build.norm(r["ref"]) for r in train})
            self.assertNotIn(t0["xx"] + "!", {r["xx"] for r in train})                # nearly equal variety side
            self.assertNotIn("Una traduzione diversa del tutto", {r["xx"] for r in train})   # held-out pivot
            self.assertNotIn("Frase di un test ufficiale nuovo", {r["xx"] for r in train + second["test"]})
            self.assertEqual(len(train), 400 - 15)

    def test_unfrozen_draw_moves(self):
        """Why --frozen: without it the test set changes when the corpus grows."""
        a = {p.text for p in build.draw(pairs(100), 5, 10, by_ref=True) if p.split == "test"}
        b = {p.text for p in build.draw(pairs(400), 5, 10, by_ref=True) if p.split == "test"}
        self.assertNotEqual(a, b)


if __name__ == "__main__":
    unittest.main()

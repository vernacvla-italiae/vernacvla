"""Shared writer of pairs.tsv for the fetch/ converters: cleans, filters and dedupes the rows.

A row whose variety side is spelled as its gloss (Neapolitan casa = casa) or has fewer than 3 letters
(Piedmontese ca = casa) teaches nothing to a translation model, so it stays out of pairs.tsv; if it is a
word or two it goes to dict-only.tsv, same columns, which the site's dictionary reads and build.py does not."""
import re
import sys
from pathlib import Path

HEADER = ("lang", "text", "pivot", "ref", "split", "clean", "group")


def norm(s):
    """One line, no tabs, collapsed spaces."""
    return re.sub(r"\s+", " ", s or "").strip()


def ok(text, ref):
    if not text or not ref or text == ref:
        return False
    if sum(c.isalpha() for c in text) < 3 or sum(c.isalpha() for c in ref) < 3:
        return False
    return 1 / 3 <= len(text) / len(ref) <= 3


def dict_only(text, ref):
    """A word or two that ok() leaves out only for being spelled as its gloss or for being short."""
    if not text or not ref or len(text.split()) > 2 or not any(c.isalpha() for c in text) or not any(c.isalpha() for c in ref):
        return False
    return text == ref or 1 / 3 <= len(text) / len(ref) <= 3


_started = set()   # dict-only.tsv files begun by this process: a converter may call write() twice on one folder


def write(out_dir, rows):
    """rows: iterables (lang, text, pivot, ref, split, clean, group); returns {(lang, pivot, clean): count}."""
    seen, counts, extra = set(), {}, []
    path = Path(out_dir) / "pairs.tsv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(HEADER) + "\n")
        for lang, text, pivot, ref, split, clean, group in rows:
            text, ref, group = norm(text), norm(ref), norm(group)
            key = (lang, pivot, text, ref)
            if key in seen:
                continue
            seen.add(key)
            row = "\t".join((lang, text, pivot, ref, split, str(int(clean)), group)) + "\n"
            if not ok(text, ref):
                if dict_only(text, ref):
                    extra.append(row)
                continue
            f.write(row)
            k = (lang, pivot, int(clean))
            counts[k] = counts.get(k, 0) + 1
    lex = (Path(out_dir) / "dict-only.tsv").resolve()
    if lex not in _started:
        _started.add(lex)
        lex.unlink(missing_ok=True)
    if extra:
        new = not lex.exists()
        with open(lex, "a", encoding="utf-8", newline="") as f:
            f.write("\t".join(HEADER) + "\n" if new else "")
            f.writelines(extra)
    for k in sorted(counts):
        print(*k, counts[k], file=sys.stderr)
    if extra:
        print("dict-only", len(extra), file=sys.stderr)
    return counts


def data_dir():
    return Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "data"

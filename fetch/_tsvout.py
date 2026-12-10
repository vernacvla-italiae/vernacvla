"""Shared writer of pairs.tsv for the fetch/ converters: cleans, filters and dedupes the rows."""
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


def write(out_dir, rows):
    """rows: iterables (lang, text, pivot, ref, split, clean, group); returns {(lang, pivot, clean): count}."""
    seen, counts = set(), {}
    path = Path(out_dir) / "pairs.tsv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\t".join(HEADER) + "\n")
        for lang, text, pivot, ref, split, clean, group in rows:
            text, ref, group = norm(text), norm(ref), norm(group)
            key = (lang, pivot, text, ref)
            if not ok(text, ref) or key in seen:
                continue
            seen.add(key)
            f.write("\t".join((lang, text, pivot, ref, split, str(int(clean)), group)) + "\n")
            k = (lang, pivot, int(clean))
            counts[k] = counts.get(k, 0) + 1
    for k in sorted(counts):
        print(*k, counts[k], file=sys.stderr)
    return counts


def data_dir():
    return Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "data"

"""Examples of the Vocabolario sardo logudorese-italiano of Pietro Casu (1878-1954), in the edition of the
ISRE (Istituto Superiore Regionale Etnografico, Nuoro) consultable on isresardegna.org (research use only,
permission requested).

    python fetch/casu.py <data> [--download]

The consultation page asks the WordPress admin-ajax.php of the site: vocabolario_get_words gives the
entries of a letter ([id, lemma]), vocabolario_get_info the HTML of an entry. In an entry the Logudorese
examples are in italics, each followed in roman by its Italian translation ("<em>Est unu runzinu
appuppadittu, no ti fides</em> è un ronzino che s'adombra per ogni nonnulla, non fidarti."): the pair kept
is an italic run beginning with a capital (runs separated only by commas are one) with the roman text after
it, up to the end of the sentence or the next italic. Italics in lower case are forms and variants, not
examples. The editors' corrections of the manuscript are applied ("[replaced]" and "<added>" kept
without the signs, "{deleted}" taken out); examples with a gap ("[...]") or a "[sic]" are left out.
--download fetches the lists and the entries (one request a second) into raw/, gzipped, one file a
letter; what is there is not fetched again.
"""
import gzip, html, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from _tsvout import write

args = [a for a in sys.argv[1:] if not a.startswith("--")]
D = os.path.join(args[0] if args else "data", "sardo", "casu")
R = os.path.join(D, "raw")
UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
AJAX = "https://www.isresardegna.org/wp-admin/admin-ajax.php"
LETTERS = "abcdefghijklmnopqrstuvz"


def post(**data):
    body = urllib.parse.urlencode(data).encode()
    for attempt in range(5):
        try:
            r = urllib.request.urlopen(urllib.request.Request(AJAX, data=body, headers=UA), timeout=120).read()
            time.sleep(1)
            return json.loads(r)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                sys.exit(f"HTTP {e.code}, stopping")
            time.sleep(30 * (attempt + 1))
        except (OSError, ValueError):
            time.sleep(30 * (attempt + 1))
    sys.exit("too many errors, run again later")


def entries(letter):
    """The entries of a letter fetched so far (a member cut by an interruption is skipped)."""
    f = os.path.join(R, f"entries-{letter}.jsonl.gz")
    if not os.path.exists(f):
        return
    with gzip.open(f, "rt", encoding="utf-8") as g:
        try:
            for line in g:
                if line.endswith("\n"):
                    yield json.loads(line)
        except (EOFError, gzip.BadGzipFile):
            pass


def download():
    os.makedirs(R, exist_ok=True)
    for letter in LETTERS:
        lf = os.path.join(R, f"list-{letter}.json.gz")
        if not os.path.exists(lf):
            rows = post(action="vocabolario_get_words", letter=letter)["rows"]
            with gzip.open(lf, "wt", encoding="utf-8") as g:
                json.dump(rows, g, ensure_ascii=False)
    for letter in LETTERS:
        with gzip.open(os.path.join(R, f"list-{letter}.json.gz"), "rt", encoding="utf-8") as g:
            rows = json.load(g)
        have = {e["id"] for e in entries(letter)}
        todo = [r[0] for r in rows if r[0] not in have]
        print(letter, len(rows), "entries,", len(todo), "to fetch", file=sys.stderr)
        for i in todo:
            r = post(action="vocabolario_get_info", id_parola=i) or {}
            with gzip.open(os.path.join(R, f"entries-{letter}.jsonl.gz"), "at", encoding="utf-8") as g:
                g.write(json.dumps({"id": i, "lemma": r.get("lemma", ""), "html": r.get("html", "")},
                                   ensure_ascii=False) + "\n")


def plain(s):
    s = re.sub(r"<span class=\"quadratino\">.*?</span>", " □ ", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    return " ".join(s.split())


def examples(h):
    """(Logudorese, Italian) pairs of the HTML of an entry."""
    h = re.sub(r"</em>\s*\((?:<em>[^<]*</em>\.?\s*)+\)", "</em>", h)  # "(<em>iron</em>.)" after an example
    h = re.sub(r"</em>(\s*,\s*)<em>", r"\1", h)               # italic runs separated by commas are one
    parts = re.split(r"<em>(.*?)</em>", h, flags=re.S)        # roman, italic, roman, italic, ...
    for k in range(1, len(parts), 2):
        srd, after = plain(parts[k]), plain(parts[k + 1]) if k + 1 < len(parts) else ""
        if not re.match(r"[’'«\"]?[A-ZÀ-Ý]", srd) or not after or after[0] in ".,;:|□→(":
            continue
        nxt = plain(parts[k + 2]) if k + 2 < len(parts) else ""
        if nxt[:1].islower() and not re.search(r"[.!?;:|□→]", after):
            continue                                          # the translation goes on past an italic ("al fig.")
        # up to the end of the sentence, not at "S." or "SS." (santo, santissima)
        seg = re.split(r"[|□→]|(?<!\b[A-Z]\.)(?<!SS\.)(?<=[.!?])\s|\s\((?=[A-Z])", after)[0]
        if seg.count("(") > seg.count(")"):                  # a note cut at an abbreviation: "(poesia ant."
            seg = seg[:seg.rindex("(")]
        it = re.sub(r"\s*\([^)]*\)\s*$", "", seg).strip(" .,;:")
        if not it or re.match(r"(nella|nelle|nel|nei|negli|detto|detta|anche|cfr|v\.|vedi|lo stesso|id\.)\b", it, re.I):
            continue
        srd = srd.strip(" .,;:")
        if "..." in srd + seg or "…" in srd + seg or "[sic]" in srd + seg:
            continue
        yield edited(srd), edited(it)


def edited(s):
    """The text as corrected by the editors: {deletions} out, [replacements] and <additions> kept."""
    s = re.sub(r"\{[^}]*\}", "", s)
    return " ".join(re.sub(r"[\[\]<>]", "", s).split())


def pairs():
    for letter in LETTERS:
        for e in entries(letter):
            for srd, it in examples(e["html"]):
                if srd.lower() == it.lower() or re.match(r"come in it\b", it):
                    continue                                  # Italian on both sides, or "as in Italian"
                if " " not in srd and re.match(r"(per|di|da|in|a|con|su|tra|fra|vale)\b", it):
                    continue                                  # a form with a fragment of the entry, not a translation
                yield ["srd", srd, "it", it, "", "0", e["lemma"]]


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    os.makedirs(D, exist_ok=True)
    print(sum(write(D, pairs()).values()), "pairs ->", os.path.join(D, "pairs.tsv"))

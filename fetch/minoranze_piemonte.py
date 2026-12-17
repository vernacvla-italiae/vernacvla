"""Songs, stories and recordings in Alpine Occitan and Francoprovençal with their Italian, from the
audio and video items of the portal of the historical linguistic minorities of the Regione Piemonte
(minoranzelinguistiche.regione.piemonte.it): each item gives an Italian text (after a line or two
that describe the recording) and, under "Traduzione", the text in the language of the valley.

    python fetch/minoranze_piemonte.py <data> [--download]

--download reads the item lists of the audio and video sections and saves each item's two text
fields to raw/items.jsonl.gz (one request per 1.1 s; a later run fetches only the missing items).
Songs and poems are aligned by line when, after dropping the descriptive paragraphs that open the
Italian side, both sides have the same number of lines and most chunks share some word stems, and
are cut into chunks of at most 4 lines (fetch/chambradoc.py); other texts are aligned by paragraph
and sentence (Gale and Church). Pairs of 6 words or more whose sides share less than a fifth of
their word stems are taken as misaligned and dropped. For Francoprovençal, no sentence is broken after an
abbreviation ("S.", "sec.", "fraz.", an initial), and a pair whose Italian is less than 0.7 or more than 1.4 times
as long in characters as the Francoprovençal is dropped (the radio scripts were often shortened in patois, leaving
an extra sentence on the Italian side), and so is a pair with no stem in common (a closing greeting misaligned). Each side is in the spelling of its writer
(classical or local): clean=0, group = item path.
"""
import gzip, html, json, re, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from _tsvout import data_dir, write
from _align import align_text
from chambradoc import chunks, foreign, lines_match, overlap, related

UA = {"User-Agent": "VernacvlaItaliae/0.1 (https://github.com/vernacvla-italiae/vernacvla)"}
BASE = "https://minoranzelinguistiche.regione.piemonte.it"
D = data_dir()
OUT = {"occitano": ("oci_alp", D / "comuni" / "minoranze-piemonte-oci"),
       "francoprovenzale": ("frp", D / "francoprovenzale" / "minoranze-piemonte")}
RAW = OUT["occitano"][1] / "raw" / "items.jsonl.gz"


def get(path):
    time.sleep(1.1)
    return urllib.request.urlopen(urllib.request.Request(BASE + path, headers=UA), timeout=60).read().decode()


def field(page, name):
    m = re.search(r'<div[^>]*field--name-field-%s[^>]*>(.*?)(?=<div[^>]*field--name-|<div class="block|</article>)'
                  % name, page, re.S)
    return m.group(1) if m else ""


def records():
    try:
        for l in gzip.open(RAW, "rt"):
            yield json.loads(l)
    except (EOFError, json.JSONDecodeError, OSError):
        pass


def download():
    old = list(records()) if RAW.exists() else []
    RAW.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(RAW, "wt") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in old)
    done = {r["path"] for r in old}
    with gzip.open(RAW, "at") as f:
        for lang in OUT:
            for kind in ("audio", "video"):
                items = []
                for n in range(50):
                    found = re.findall(r'href="(/(?:index\.php/)?contenuti/%s/%s/[^"#?]+)"' % (lang, kind),
                                       get(f"/contenuti/{lang}/{kind}?page={n}"))
                    found = [p.replace("/index.php", "") for p in found]
                    new = [p for p in dict.fromkeys(found) if p not in items]
                    if not new:
                        break
                    items += new
                for path in items:
                    if path in done:
                        continue
                    page = get(path)
                    f.write(json.dumps({"path": path, "lang": lang, "it": field(page, "descrizione"),
                                        "other": field(page, "traduzione")}, ensure_ascii=False) + "\n")
                    f.flush()
                    done.add(path)


def lines(fragment):
    s = re.sub(r'<div class="field__label">.*?</div>', "", fragment, flags=re.S)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</p>|</div>|</h\d>|</li>", "\n\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    s = "\n".join(" ".join(l.split()) for l in s.split("\n"))
    s = "\n".join("" if re.fullmatch(r"[.…\s]*", l) else l for l in s.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", s).strip()


ABBR = re.compile(r"(?<![\w.])((?:[A-Z]|SS?|St|Sta|Sto|Ste|sec|secc|fraz|loc|Sig|Mons|don|dott|prof|cfr|es|n|nr|p|pp|ca|"
                  r"séc|sécoul)\.) (?=\S)")
GLUE = "\u2060"                                         # word joiner: not a space, so no sentence break there


def pairs(it, other, abbr=False):
    if abbr:                                            # no sentence break after an abbreviation (Francoprovençal)
        it, other = ABBR.sub(r"\1" + GLUE, it), ABBR.sub(r"\1" + GLUE, other)
        for a, b in pairs(it, other):
            yield a.replace(GLUE, " "), b.replace(GLUE, " ")
        return
    pa = [p for p in re.split(r"\n\s*\n", it) if p.strip()]
    pb = [p for p in re.split(r"\n\s*\n", other) if p.strip()]
    lb = [l for p in pb for l in p.split("\n")]
    if lb and sum(map(len, lb)) / len(lb) < 60 and len(lb) >= 4:
        for k in range(min(4, len(pa))):              # paragraphs describing the recording
            la = [l for p in pa[k:] for l in p.split("\n")]
            if len(la) == len(lb):
                xa = "\n\n".join(pa[k:]).split("\n")
                xb = "\n\n".join(pb).split("\n")
                if len(xa) != len(xb):
                    xa, xb = la, lb
                got = list(chunks(xa, xb))
                if lines_match(got):
                    yield from ((b, a) for a, b in got)
                    return
        return                                          # verse whose lines do not match
    yield from ((b, a) for a, b in align_text([p.replace("\n", " ") for p in pa],
                                              [p.replace("\n", " ") for p in pb]))


if __name__ == "__main__":
    if "--download" in sys.argv:
        download()
    rows = {k: [] for k in OUT}
    for r in records():
        it, other = lines(r["it"]), lines(r["other"])
        if not it or not other:
            continue
        if foreign(other) and not foreign(it):            # the Italian is in the second field
            it, other = other, it
        lang = OUT[r["lang"]][0]
        for t, ref in pairs(it, other, abbr=lang == "frp"):
            if foreign(t) or len(t) > 600 or len(ref) > 600 or not related(t, ref):
                continue
            if lang == "frp" and (not 0.7 <= len(ref) / len(t) <= 1.4 or overlap(t, ref) == 0):
                continue                                  # a sentence more on one side, a sign-off misaligned
            rows[r["lang"]].append((lang, t, "it", ref, "", 0, r["path"].split("/")[-1]))
    for key, (lang, out) in OUT.items():
        out.mkdir(parents=True, exist_ok=True)
        write(out, rows[key])
